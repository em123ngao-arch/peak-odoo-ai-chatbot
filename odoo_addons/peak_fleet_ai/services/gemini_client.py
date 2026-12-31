import base64
import json
import logging
import os
import time

import requests

_logger = logging.getLogger(__name__)

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_ENDPOINT_TMPL = (
    "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
)
DEFAULT_TIMEOUT = (5, 15)


def mask_secret(secret):
    """Mask an API key so secrets never appear in logs or error messages."""
    if not secret:
        return "[MISSING]"
    if len(secret) <= 4:
        return "****"
    return f"***{secret[-4:]}"


def _read_icp_str(icp, key, default=""):
    """Read an ir.config_parameter string safely on Odoo 20 (get_str) and older (get_param)."""
    getter = getattr(icp, "get_str", None) or getattr(icp, "get_param", None)
    if getter is None:
        return default
    return getter(key, default) or default


def _resolve_config(env=None):
    """Resolve Gemini model and API key from env vars, with ir.config_parameter fallback."""
    model = os.environ.get("AI_MODEL") or DEFAULT_GEMINI_MODEL
    api_key = os.environ.get("AI_API_KEY") or ""
    if env is not None:
        icp = env["ir.config_parameter"].sudo()
        if not api_key:
            api_key = _read_icp_str(icp, "peak_fleet_ai.gemini_api_key", default="")
        if not os.environ.get("AI_MODEL"):
            model = _read_icp_str(icp, "peak_fleet_ai.gemini_model", default=model)
    return model, api_key


def _is_invalid_api_key_400(resp):
    """Detect Gemini HTTP 400 responses caused by an invalid API key."""
    try:
        body = resp.json()
    except (ValueError, TypeError):
        return False
    if not isinstance(body, dict):
        return False
    err = body.get("error")
    if not isinstance(err, dict):
        return False
    for detail in err.get("details") or []:
        if isinstance(detail, dict) and detail.get("reason") == "API_KEY_INVALID":
            return True
    msg = (err.get("message") or "").lower()
    return "api key not valid" in msg or "api_key_invalid" in msg


def _post_generate_content(payload, env=None, max_retries=1, max_503_retries=2):
    """Send a generateContent request with timeout, retry on 429/503/ConnectionError, and safe fallback."""
    model, api_key = _resolve_config(env=env)
    if not api_key:
        return {
            "ok": False,
            "fallback": True,
            "error_code": "MISSING_API_KEY",
            "message": "AI_API_KEY is not configured.",
        }

    url = GEMINI_ENDPOINT_TMPL.format(model=model)
    headers = {
        "Content-Type": "application/json",
        "x-goog-api-key": api_key,
    }

    last_error = None
    retries_other = 0
    retries_503 = 0
    max_attempts = max(0, int(max_retries)) + max(0, int(max_503_retries)) + 1
    for _attempt in range(max_attempts):
        started = time.monotonic()
        try:
            resp = requests.post(
                url, headers=headers, json=payload, timeout=DEFAULT_TIMEOUT
            )
            latency_ms = int((time.monotonic() - started) * 1000)

            if resp.status_code == 200:
                return {
                    "ok": True,
                    "fallback": False,
                    "data": resp.json(),
                    "latency_ms": latency_ms,
                    "model": model,
                }

            if resp.status_code in (401, 403) or (
                resp.status_code == 400 and _is_invalid_api_key_400(resp)
            ):
                _logger.warning(
                    "Gemini auth error (%s) for model=%s key=%s",
                    resp.status_code,
                    model,
                    mask_secret(api_key),
                )
                return {
                    "ok": False,
                    "fallback": True,
                    "error_code": "AUTH_ERROR",
                    "status_code": resp.status_code,
                    "latency_ms": latency_ms,
                }

            if resp.status_code == 429:
                last_error = {
                    "ok": False,
                    "fallback": True,
                    "error_code": "RATE_LIMIT",
                    "status_code": 429,
                    "latency_ms": latency_ms,
                }
                if retries_other < max_retries:
                    retries_other += 1
                    time.sleep(1.5 * retries_other)
                    continue
                _logger.warning("Gemini rate limit (429) for model=%s", model)
                return last_error

            if resp.status_code == 503:
                last_error = {
                    "ok": False,
                    "fallback": True,
                    "error_code": "HTTP_503",
                    "status_code": 503,
                    "latency_ms": latency_ms,
                }
                if retries_503 < max_503_retries:
                    retries_503 += 1
                    _logger.info(
                        "Gemini HTTP 503 transient overload for model=%s (retry %s/%s)",
                        model,
                        retries_503,
                        max_503_retries,
                    )
                    time.sleep(1.5 * retries_503)
                    continue
                _logger.warning(
                    "Gemini HTTP 503 for model=%s after %s retries",
                    model,
                    retries_503,
                )
                return last_error

            _logger.warning(
                "Gemini HTTP %s for model=%s", resp.status_code, model
            )
            return {
                "ok": False,
                "fallback": True,
                "error_code": f"HTTP_{resp.status_code}",
                "status_code": resp.status_code,
                "latency_ms": latency_ms,
            }

        except requests.exceptions.Timeout:
            _logger.warning("Gemini request timed out for model=%s", model)
            return {
                "ok": False,
                "fallback": True,
                "error_code": "TIMEOUT",
            }
        except requests.exceptions.ConnectionError as exc:
            last_error = {
                "ok": False,
                "fallback": True,
                "error_code": "NETWORK_ERROR",
            }
            if retries_other < max_retries:
                retries_other += 1
                time.sleep(0.5)
                continue
            _logger.warning(
                "Gemini network error for model=%s key=%s: %s",
                model,
                mask_secret(api_key),
                exc.__class__.__name__,
            )
            return last_error
        except requests.exceptions.RequestException as exc:
            _logger.warning(
                "Gemini request error for model=%s key=%s: %s",
                model,
                mask_secret(api_key),
                exc.__class__.__name__,
            )
            return {
                "ok": False,
                "fallback": True,
                "error_code": "NETWORK_ERROR",
            }

    return last_error or {
        "ok": False,
        "fallback": True,
        "error_code": "UNKNOWN_ERROR",
    }


def generate_chat_with_tools(
    contents, tools=None, system_instruction=None, env=None
):
    """Call Gemini generateContent and preserve raw model parts (including thoughtSignature)."""
    payload = {"contents": contents}
    if tools:
        payload["tools"] = tools
    if system_instruction:
        payload["system_instruction"] = {
            "parts": [{"text": system_instruction}]
        }

    result = _post_generate_content(payload, env=env)
    if not result.get("ok"):
        return result

    candidates = result["data"].get("candidates") or []
    if not candidates:
        return {
            "ok": False,
            "fallback": True,
            "error_code": "EMPTY_CANDIDATES",
            "latency_ms": result.get("latency_ms"),
        }

    parts = (candidates[0].get("content") or {}).get("parts") or []
    text_chunks = [p["text"] for p in parts if isinstance(p, dict) and "text" in p]
    function_calls = [
        p["functionCall"]
        for p in parts
        if isinstance(p, dict) and "functionCall" in p
    ]

    return {
        "ok": True,
        "fallback": False,
        "model": result.get("model"),
        "latency_ms": result.get("latency_ms"),
        "text": "\n".join(text_chunks).strip(),
        "function_calls": function_calls,
        "model_parts": parts,
    }


def extract_vision_json(
    image_bytes, mime_type, prompt, response_schema=None, env=None
):
    """Extract structured JSON object from an image via Gemini inline_data."""
    encoded = base64.b64encode(image_bytes).decode("ascii")
    generation_config = {"responseMimeType": "application/json"}
    if response_schema:
        generation_config["responseSchema"] = response_schema

    payload = {
        "contents": [
            {
                "role": "user",
                "parts": [
                    {"text": prompt},
                    {
                        "inline_data": {
                            "mime_type": mime_type,
                            "data": encoded,
                        }
                    },
                ],
            }
        ],
        "generationConfig": generation_config,
    }

    result = _post_generate_content(payload, env=env)
    if not result.get("ok"):
        return result

    candidates = result["data"].get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts") or [] if candidates else []
    raw_text = "".join(
        p.get("text", "") for p in parts if isinstance(p, dict)
    ).strip()

    try:
        parsed = json.loads(raw_text)
    except (ValueError, TypeError):
        return {
            "ok": False,
            "fallback": True,
            "error_code": "INVALID_JSON",
            "latency_ms": result.get("latency_ms"),
        }

    if not isinstance(parsed, dict):
        return {
            "ok": False,
            "fallback": True,
            "error_code": "INVALID_JSON_SCHEMA",
            "latency_ms": result.get("latency_ms"),
        }

    return {
        "ok": True,
        "fallback": False,
        "model": result.get("model"),
        "latency_ms": result.get("latency_ms"),
        "parsed": parsed,
    }
