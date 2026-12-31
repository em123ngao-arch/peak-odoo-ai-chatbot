import base64
import json
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import requests

ADDON_ROOT = Path(__file__).resolve().parents[1]
if str(ADDON_ROOT) not in sys.path:
    sys.path.insert(0, str(ADDON_ROOT))

try:
    from odoo.addons.peak_fleet_ai.services import gemini_client
    from odoo.tests.common import TransactionCase, tagged

    BaseTestCase = TransactionCase
except ImportError:
    from services import gemini_client

    BaseTestCase = unittest.TestCase

    def tagged(*_args):
        return lambda cls: cls


@tagged("post_install", "-at_install")
class TestGeminiClientMock(BaseTestCase):
    def setUp(self):
        super().setUp()
        self._old_key = os.environ.get("AI_API_KEY")
        os.environ["AI_API_KEY"] = "test-secret-key-9876"

    def tearDown(self):
        if self._old_key is None:
            os.environ.pop("AI_API_KEY", None)
        else:
            os.environ["AI_API_KEY"] = self._old_key
        super().tearDown()

    @patch("requests.post")
    def test_01_chat_preserves_thought_signature(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "role": "model",
                        "parts": [
                            {
                                "functionCall": {
                                    "name": "get_route_price",
                                    "args": {"route_code": "HCM-VT", "seat_class": 16},
                                    "id": "call_1",
                                },
                                "thoughtSignature": "EqQBCqEB_sig_abc_123",
                            }
                        ],
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "Bao gia HCM-VT"}]}]
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["fallback"])
        self.assertEqual(res["function_calls"][0]["name"], "get_route_price")
        self.assertEqual(res["model_parts"][0]["thoughtSignature"], "EqQBCqEB_sig_abc_123")

    @patch("requests.post")
    def test_02_vision_valid_json(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"odometer_km": 125430, "confidence": "high"}'
                            }
                        ]
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.extract_vision_json(
            b"fake-image", "image/jpeg", "Read odometer"
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["parsed"]["odometer_km"], 125430)

    @patch("requests.post")
    def test_03_vision_invalid_or_non_dict_json_fallback(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "not-json{{"}]}}]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.extract_vision_json(
            b"fake-image", "image/jpeg", "Read odometer"
        )
        self.assertFalse(res["ok"])
        self.assertTrue(res["fallback"])
        self.assertEqual(res["error_code"], "INVALID_JSON")

        mock_resp.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "[1, 2, 3]"}]}}]
        }
        res_list = gemini_client.extract_vision_json(
            b"fake-image", "image/jpeg", "Read odometer"
        )
        self.assertFalse(res_list["ok"])
        self.assertTrue(res_list["fallback"])
        self.assertEqual(res_list["error_code"], "INVALID_JSON_SCHEMA")

    @patch("requests.post")
    def test_04_timeout_and_400_401_auth_fallback_masks_key(self, mock_post):
        mock_post.side_effect = requests.exceptions.Timeout("timed out")
        res_timeout = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "hi"}]}]
        )
        self.assertFalse(res_timeout["ok"])
        self.assertTrue(res_timeout["fallback"])
        self.assertEqual(res_timeout["error_code"], "TIMEOUT")
        self.assertEqual(mock_post.call_count, 1)

        mock_post.side_effect = None
        mock_resp_400 = MagicMock()
        mock_resp_400.status_code = 400
        mock_resp_400.json.return_value = {
            "error": {
                "code": 400,
                "message": "API key not valid. Please pass a valid API key.",
                "details": [{"reason": "API_KEY_INVALID"}],
            }
        }
        mock_post.return_value = mock_resp_400

        with self.assertLogs(gemini_client._logger, level="WARNING") as cm:
            res_auth_400 = gemini_client.generate_chat_with_tools(
                contents=[{"role": "user", "parts": [{"text": "hi"}]}]
            )
        self.assertFalse(res_auth_400["ok"])
        self.assertEqual(res_auth_400["error_code"], "AUTH_ERROR")
        self.assertEqual(res_auth_400["status_code"], 400)
        joined_logs = "\n".join(cm.output)
        self.assertNotIn("test-secret-key-9876", joined_logs)
        self.assertIn("***9876", joined_logs)

        mock_resp_401 = MagicMock()
        mock_resp_401.status_code = 401
        mock_post.return_value = mock_resp_401
        with self.assertLogs(gemini_client._logger, level="WARNING") as cm_401:
            res_auth_401 = gemini_client.generate_chat_with_tools(
                contents=[{"role": "user", "parts": [{"text": "hi"}]}]
            )
        self.assertFalse(res_auth_401["ok"])
        self.assertTrue(res_auth_401["fallback"])
        self.assertEqual(res_auth_401["error_code"], "AUTH_ERROR")
        self.assertEqual(res_auth_401["status_code"], 401)
        joined_401 = "\n".join(cm_401.output)
        self.assertNotIn("test-secret-key-9876", joined_401)
        self.assertIn("***9876", joined_401)

    @patch("time.sleep", return_value=None)
    @patch("requests.post")
    def test_05_rate_limit_429_fallback(self, mock_post, _mock_sleep):
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_post.return_value = mock_resp

        res = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "hi"}]}]
        )
        self.assertFalse(res["ok"])
        self.assertTrue(res["fallback"])
        self.assertEqual(res["error_code"], "RATE_LIMIT")
        self.assertEqual(mock_post.call_count, 2)

    @patch("time.sleep", return_value=None)
    @patch("requests.post")
    def test_06_connection_error_retries_once(self, mock_post, _mock_sleep):
        mock_post.side_effect = requests.exceptions.ConnectionError("reset")
        res = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "hi"}]}]
        )
        self.assertFalse(res["ok"])
        self.assertTrue(res["fallback"])
        self.assertEqual(res["error_code"], "NETWORK_ERROR")
        self.assertEqual(mock_post.call_count, 2)

    @patch("requests.post")
    def test_07_vision_encodes_real_or_sample_image_and_schema(self, mock_post):
        repo_root = Path(__file__).resolve().parents[3]
        img_dir = repo_root / "img_test"
        mime_map = {
            ".png": "image/png",
            ".webp": "image/webp",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }
        candidate = None
        if img_dir.is_dir():
            files = sorted(
                p for p in img_dir.iterdir()
                if p.is_file() and p.suffix.lower() in mime_map
            )
            if files:
                candidate = files[0]

        if candidate is not None:
            img_bytes = candidate.read_bytes()
            mime_type = mime_map[candidate.suffix.lower()]
        else:
            # Inside Docker Odoo only ./odoo_addons is mounted, so fall back to a 1x1 PNG.
            img_bytes = base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
            )
            mime_type = "image/png"

        schema = {
            "type": "OBJECT",
            "properties": {
                "odometer_km": {"type": "INTEGER", "nullable": True},
                "total_amount": {"type": "NUMBER", "nullable": True},
                "confidence": {"type": "STRING", "enum": ["high", "low"]},
            },
            "required": ["odometer_km", "total_amount", "confidence"],
        }
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": json.dumps(
                                    {
                                        "odometer_km": 349999,
                                        "total_amount": None,
                                        "confidence": "high",
                                    }
                                )
                            }
                        ]
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.extract_vision_json(
            img_bytes, mime_type, "Read odometer", response_schema=schema
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["parsed"]["odometer_km"], 349999)

        sent_payload = mock_post.call_args.kwargs["json"]
        inline_data = sent_payload["contents"][0]["parts"][1]["inline_data"]
        self.assertEqual(inline_data["mime_type"], mime_type)
        self.assertEqual(base64.b64decode(inline_data["data"]), img_bytes)
        self.assertEqual(
            sent_payload["generationConfig"]["responseMimeType"],
            "application/json",
        )
        self.assertEqual(
            sent_payload["generationConfig"]["responseSchema"],
            schema,
        )

    @patch("requests.post")
    def test_08_vision_low_confidence_null_passthrough(self, mock_post):
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {
                                "text": '{"odometer_km": null, "total_amount": null, "confidence": "low"}'
                            }
                        ]
                    }
                }
            ]
        }
        mock_post.return_value = mock_resp

        res = gemini_client.extract_vision_json(
            b"blur-bytes", "image/webp", "Read odometer"
        )
        self.assertTrue(res["ok"])
        self.assertFalse(res["fallback"])
        self.assertIsNone(res["parsed"]["odometer_km"])
        self.assertIsNone(res["parsed"]["total_amount"])
        self.assertEqual(res["parsed"]["confidence"], "low")

    def test_09_resolve_config_supports_odoo20_get_str(self):
        class _FakeOdoo20Icp:
            def sudo(self):
                return self

            def get_str(self, key, default=""):
                mapping = {
                    "peak_fleet_ai.gemini_api_key": "icp-secret-1234",
                    "peak_fleet_ai.gemini_model": "gemini-3.5-flash-lite",
                }
                return mapping.get(key, default)

        old_key = os.environ.pop("AI_API_KEY", None)
        old_model = os.environ.pop("AI_MODEL", None)
        try:
            model, api_key = gemini_client._resolve_config(
                env={"ir.config_parameter": _FakeOdoo20Icp()}
            )
            self.assertEqual(model, "gemini-3.5-flash-lite")
            self.assertEqual(api_key, "icp-secret-1234")
        finally:
            if old_key is not None:
                os.environ["AI_API_KEY"] = old_key
            if old_model is not None:
                os.environ["AI_MODEL"] = old_model

    @patch("time.sleep", return_value=None)
    @patch("requests.post")
    def test_10_http_503_retries_and_recovers(self, mock_post, _mock_sleep):
        resp_503 = MagicMock()
        resp_503.status_code = 503
        resp_200 = MagicMock()
        resp_200.status_code = 200
        resp_200.json.return_value = {
            "candidates": [
                {"content": {"parts": [{"text": "Recovered after transient 503."}]}}
            ]
        }
        mock_post.side_effect = [resp_503, resp_503, resp_200]

        res = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "hi"}]}]
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["text"], "Recovered after transient 503.")
        self.assertEqual(mock_post.call_count, 3)

        # Exhausting all 503 retries falls back cleanly with HTTP_503
        mock_post.reset_mock()
        mock_post.side_effect = [resp_503, resp_503, resp_503]
        res_fail = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "hi"}]}]
        )
        self.assertFalse(res_fail["ok"])
        self.assertTrue(res_fail["fallback"])
        self.assertEqual(res_fail["error_code"], "HTTP_503")
        self.assertEqual(mock_post.call_count, 3)


if __name__ == "__main__":
    unittest.main()
