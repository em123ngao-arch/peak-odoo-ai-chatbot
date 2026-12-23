"""Standalone benchmark script for Smoke Test, POC-03 (Vision), and POC-05 (Latency/Tools).

Run outside TransactionCase to avoid 429 Rate Limit on Gemini Free Tier.
API key resolution order:
    1. Environment variable AI_API_KEY
    2. Local .env file at repository root (or --env-file)
    3. Hidden interactive prompt (getpass) when running in a terminal

Examples:
    python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --image img_test/download.webp
    python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --image img_test/download.webp --expect-odo 120629
    python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --image img_test/mo.webp --expect-low
    python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --vision-dir img_test
    python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --smoke
"""

import argparse
import getpass
import json
import os
import sys
import time
from pathlib import Path

ADDON_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = ADDON_ROOT.parents[1]
DEFAULT_ENV_FILE = REPO_ROOT / ".env"
PLACEHOLDER_KEYS = {"", "your_gemini_api_key_here", "change_me"}

if str(ADDON_ROOT) not in sys.path:
    sys.path.insert(0, str(ADDON_ROOT))

from services import gemini_client

MIME_BY_EXT = {
    ".png": "image/png",
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
}

VISION_OCR_PROMPT = (
    "You are an odometer and fuel-receipt OCR verifier for fleet drivers. "
    "Read ONLY clearly visible digits. "
    "For mechanical or digital dashboard odometers, extract the main total "
    "odometer integer into odometer_km (ignore tenths/trip meter below it). "
    "For fuel or toll receipts, extract the final total amount in VND into "
    "total_amount (null if not a receipt). "
    "If the digits are blurry, out of focus, glinting, too small, or you are "
    "not 100% certain of every digit, you MUST return odometer_km: null, "
    "total_amount: null, and confidence: 'low'. NEVER guess or invent numbers."
)

VISION_OCR_SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "odometer_km": {"type": "INTEGER", "nullable": True},
        "total_amount": {"type": "NUMBER", "nullable": True},
        "confidence": {"type": "STRING", "enum": ["high", "low"]},
    },
    "required": ["odometer_km", "total_amount", "confidence"],
}

DEMO_TOOLS = [
    {
        "function_declarations": [
            {
                "name": "get_route_price",
                "description": "Get route price by route_code and seat_class.",
                "parameters": {
                    "type": "OBJECT",
                    "properties": {
                        "route_code": {"type": "STRING"},
                        "seat_class": {"type": "INTEGER"},
                    },
                    "required": ["route_code"],
                },
            }
        ]
    }
]


def generate_poc03_fixtures(out_dir):
    """Generate 10 reproducible synthetic odometer/fuel receipt PNGs (requires Pillow)."""
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    samples = [
        ("01_clear_odo.png", ["ODO: 125430 km", "TRIP: 215 km"], False),
        ("02_clear_odo.png", ["ODO: 089210 km", "TRIP: 140 km"], False),
        ("03_clear_fuel.png", ["PETROLIMEX #12", "DIESEL 0.05S", "QTY: 45.0 L", "TOTAL: 885000 VND"], False),
        ("04_clear_fuel.png", ["PVOIL STATION", "RON 95-III", "QTY: 32.5 L", "TOTAL: 720000 VND"], False),
        ("05_clear_mixed.png", ["ODO: 142880 km", "TOLL + FUEL: 550000 VND"], False),
        ("06_blur_odo.png", ["ODO: 125810 km"], True),
        ("07_blur_fuel.png", ["FUEL RECEIPT", "TOTAL: 910000 VND"], True),
        ("08_dark_odo.png", ["ODO: 094320 km"], True),
        ("09_dark_fuel.png", ["STATION 04", "TOTAL: 640000 VND"], True),
        ("10_unreadable.png", ["..."], True),
    ]
    for name, lines, degrade in samples:
        img = Image.new("RGB", (480, 220), (245, 245, 245))
        draw = ImageDraw.Draw(img)
        y = 30
        for ln in lines:
            draw.text((28, y), ln, fill=(15, 15, 15))
            y += 38
        if degrade:
            img = img.filter(ImageFilter.GaussianBlur(radius=3.5))
            img = ImageEnhance.Brightness(img).enhance(0.38 if "dark" in name else 0.75)
        img.save(out / name)
    print(f"Generated {len(samples)} synthetic fixtures in {out}")
    return 0


def run_smoke_test():
    """Verify 2-turn tool call while replaying model parts (preserving thoughtSignature)."""
    contents = [
        {
            "role": "user",
            "parts": [{"text": "Cho tôi giá xe 16 chỗ tuyến HCM đi Vũng Tàu."}],
        }
    ]
    turn1 = gemini_client.generate_chat_with_tools(
        contents=contents,
        tools=DEMO_TOOLS,
        system_instruction="You are PEAK Fleet AI assistant. Always call get_route_price for pricing.",
    )
    if not turn1.get("ok") or not turn1.get("function_calls"):
        print(json.dumps({"turn1": turn1}, ensure_ascii=False, indent=2))
        return 1

    fn_call = turn1["function_calls"][0]
    contents.append({"role": "model", "parts": turn1["model_parts"]})
    contents.append(
        {
            "role": "user",
            "parts": [
                {
                    "functionResponse": {
                        "name": fn_call["name"],
                        "id": fn_call.get("id"),
                        "response": {
                            "route_code": "HCM-VT",
                            "seat_class": 16,
                            "base_price_vnd": 3200000,
                            "included_km": 220,
                        },
                    }
                }
            ],
        }
    )

    time.sleep(1.5)
    turn2 = gemini_client.generate_chat_with_tools(
        contents=contents,
        tools=DEMO_TOOLS,
        system_instruction="You are PEAK Fleet AI assistant. Reply concisely in Vietnamese based on tool output.",
    )
    summary = {
        "turn1_ok": turn1.get("ok"),
        "turn1_latency_ms": turn1.get("latency_ms"),
        "turn1_has_thought_signature": any(
            isinstance(p, dict) and "thoughtSignature" in p
            for p in turn1.get("model_parts", [])
        ),
        "turn1_function_call": fn_call,
        "turn2_ok": turn2.get("ok"),
        "turn2_latency_ms": turn2.get("latency_ms"),
        "turn2_text": turn2.get("text"),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if turn2.get("ok") else 1


def run_poc05_benchmark():
    """Run POC-05 multi-turn tool calls + invalid key fault-injection test."""
    smoke_rc = run_smoke_test()
    if smoke_rc != 0:
        return smoke_rc

    orig_key = os.environ.get("AI_API_KEY", "")
    try:
        os.environ["AI_API_KEY"] = "invalid-key-for-fault-test-0000"
        fault_res = gemini_client.generate_chat_with_tools(
            contents=[{"role": "user", "parts": [{"text": "Ping"}]}]
        )
    finally:
        os.environ["AI_API_KEY"] = orig_key

    print(json.dumps({"fault_injection_bad_key": fault_res}, ensure_ascii=False, indent=2))
    return 0 if fault_res.get("fallback") else 1


def _load_dotenv(env_path):
    """Load AI_API_KEY and AI_MODEL from a local .env file without external dependencies."""
    path = Path(env_path)
    if not path.is_file():
        return False
    for raw_line in path.read_text(encoding="utf-8-sig").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1].strip()
        if key == "AI_API_KEY" and value.lower() in PLACEHOLDER_KEYS:
            continue
        if key in ("AI_API_KEY", "AI_MODEL") and value and not os.environ.get(key):
            os.environ[key] = value
    return True


def _diagnose_entered_key(value):
    """Return a warning message if interactive pasted input looks corrupted (never reveals the key)."""
    if any(ord(ch) < 32 or ord(ch) == 127 for ch in value):
        return (
            "Input contains hidden control characters (e.g. from Ctrl+V in Windows getpass). "
            "Use a local .env file or right-click paste in PowerShell."
        )
    if any(ch.isspace() for ch in value):
        return "Input contains spaces inside the key. Paste only the single API key with no spaces."
    if value.count("AQ.") > 1 or value.count("AIza") > 1:
        return "Looks like the API key was pasted more than once. Paste it only once."
    return None


def _ensure_api_key(env_file=None, allow_prompt=True):
    """Resolve AI_API_KEY from env, .env file, or hidden interactive prompt."""
    env_path = Path(env_file) if env_file else DEFAULT_ENV_FILE
    loaded_from_env_file = False
    if os.environ.get("AI_API_KEY", "").strip().lower() in PLACEHOLDER_KEYS:
        os.environ.pop("AI_API_KEY", None)

    if not os.environ.get("AI_API_KEY"):
        before = bool(os.environ.get("AI_API_KEY"))
        _load_dotenv(env_path)
        loaded_from_env_file = not before and bool(os.environ.get("AI_API_KEY"))

    if os.environ.get("AI_API_KEY"):
        source = str(env_path) if loaded_from_env_file else "environment"
        print(f"Loaded AI_API_KEY ({gemini_client.mask_secret(os.environ['AI_API_KEY'])}) from {source}")
        return True

    if allow_prompt and sys.stdin.isatty():
        print(f"AI_API_KEY not found in environment or {env_path}.")
        print("Tip: copy .env.example to .env and fill AI_API_KEY so you do not have to enter it each time.")
        try:
            entered = getpass.getpass("Enter AI_API_KEY (hidden input): ").strip()
            if len(entered) >= 2 and entered[0] == entered[-1] and entered[0] in ("'", '"'):
                entered = entered[1:-1].strip()
        except (EOFError, KeyboardInterrupt):
            print("\nCancelled.")
            return False
        if entered and entered.lower() not in PLACEHOLDER_KEYS:
            warning = _diagnose_entered_key(entered)
            if warning:
                print(f"Error: {warning}")
                return False
            os.environ["AI_API_KEY"] = entered
            print(
                f"Using entered AI_API_KEY ({gemini_client.mask_secret(entered)}, len={len(entered)}) for this run only."
            )
            return True

    print(
        f"AI_API_KEY is missing. Set $env:AI_API_KEY, or copy .env.example to {env_path} and fill AI_API_KEY."
    )
    return False


def _is_valid_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def _evaluate_expected(result, expected):
    """Compare a single vision API result against an expected dict."""
    if not result.get("ok"):
        return "FAIL", f"api_error={result.get('error_code')}"
    if not expected:
        return "CHECK", "no expected rule"

    parsed = result.get("parsed") or {}
    mismatches = []

    if "confidence" in expected and parsed.get("confidence") != expected["confidence"]:
        mismatches.append(f"confidence={parsed.get('confidence')}!=expected:{expected['confidence']}")

    if "odometer_km" in expected:
        exp_odo = expected["odometer_km"]
        act_odo = parsed.get("odometer_km")
        if exp_odo is None:
            if act_odo is not None:
                mismatches.append(f"odometer_km={act_odo}!=expected:null")
        elif not _is_valid_number(act_odo) or int(act_odo) != int(exp_odo) or float(act_odo) != float(exp_odo):
            mismatches.append(f"odometer_km={act_odo}!=expected:{exp_odo}")

    if "total_amount" in expected:
        exp_amt = expected["total_amount"]
        act_amt = parsed.get("total_amount")
        if exp_amt is None:
            if act_amt is not None:
                mismatches.append(f"total_amount={act_amt}!=expected:null")
        elif not _is_valid_number(act_amt) or abs(float(act_amt) - float(exp_amt)) > 0.01:
            mismatches.append(f"total_amount={act_amt}!=expected:{exp_amt}")

    if mismatches:
        return "FAIL", "; ".join(mismatches)
    return "PASS", "matched"


def _load_expected_map(expected_path):
    path = Path(expected_path)
    if not path.is_file():
        print(f"Expected file not found: {path}")
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (ValueError, OSError) as exc:
        print(f"Failed to read expected file {path}: {exc}")
        return None
    if not isinstance(data, dict):
        print(f"Expected file must be a JSON object mapping filename -> rule: {path}")
        return None
    return data


def _build_single_expected(args):
    expected = {}
    if args.expect_low:
        expected = {"odometer_km": None, "total_amount": None, "confidence": "low"}
    else:
        if args.expect_odo is not None:
            expected["odometer_km"] = args.expect_odo
            expected["confidence"] = "high"
        if args.expect_amount is not None:
            expected["total_amount"] = args.expect_amount
            expected["confidence"] = "high"
    return expected or None


def _call_vision_file(img_path):
    mime = MIME_BY_EXT.get(img_path.suffix.lower())
    if not mime:
        raise ValueError(f"Unsupported image extension: {img_path.suffix} (supported: {', '.join(sorted(MIME_BY_EXT))})")
    res = gemini_client.extract_vision_json(
        img_path.read_bytes(),
        mime,
        VISION_OCR_PROMPT,
        response_schema=VISION_OCR_SCHEMA,
    )
    return {"file": img_path.name, **res}


def _print_summary_table(rows):
    print("\n=== POC-03 VISION SUMMARY ===")
    print(f"{'FILE':<36} {'ODO':>10} {'AMOUNT':>12} {'CONF':>6} {'MS':>6} {'STATUS':>6}  NOTE")
    print("-" * 100)
    for row in rows:
        parsed = row.get("parsed") or {}
        odo = "-" if parsed.get("odometer_km") is None else str(parsed.get("odometer_km"))
        amt = "-" if parsed.get("total_amount") is None else str(parsed.get("total_amount"))
        conf = "-" if not parsed.get("confidence") else str(parsed.get("confidence"))
        ms = "-" if row.get("latency_ms") is None else str(row.get("latency_ms"))
        name = row["file"]
        if len(name) > 35:
            name = name[:32] + "..."
        print(f"{name:<36} {odo:>10} {amt:>12} {conf:>6} {ms:>6} {row['status']:>6}  {row['note']}")

    passed = sum(1 for r in rows if r["status"] == "PASS")
    failed = sum(1 for r in rows if r["status"] == "FAIL")
    checked = sum(1 for r in rows if r["status"] == "CHECK")
    latencies = [r["latency_ms"] for r in rows if isinstance(r.get("latency_ms"), (int, float))]
    print("-" * 100)
    print(f"Total: {len(rows)} | PASS: {passed} | FAIL: {failed} | CHECK: {checked}")
    if latencies:
        avg_ms = int(sum(latencies) / len(latencies))
        print(f"Latency: min={min(latencies)} ms | avg={avg_ms} ms | max={max(latencies)} ms")


def _write_output_json(output_path, payload):
    if not output_path:
        return
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Saved JSON report to {out}")


def run_single_image(image_path, expected=None, output_json=None):
    img = Path(image_path)
    if not img.is_file():
        print(f"Image file not found: {img}")
        return 2
    try:
        res = _call_vision_file(img)
    except ValueError as exc:
        print(str(exc))
        return 2

    status, note = _evaluate_expected(res, expected)
    row = {**res, "status": status, "note": note}
    print(json.dumps(row, ensure_ascii=False, indent=2))
    print(f"\nRESULT: {status} ({note})")
    _write_output_json(output_json, [row])
    if expected:
        return 0 if status == "PASS" else 1
    return 0 if res.get("ok") else 1


def run_vision_batch(image_dir, expected_path=None, output_json=None):
    folder = Path(image_dir)
    if not folder.is_dir():
        print(f"Image directory not found: {folder}")
        return 2

    images = sorted(
        p for p in folder.iterdir()
        if p.is_file() and p.suffix.lower() in MIME_BY_EXT
    )
    if not images:
        print(f"No images found in {folder}")
        return 2

    expected_map = {}
    if expected_path:
        loaded = _load_expected_map(expected_path)
        if loaded is None:
            return 2
        expected_map = loaded
    else:
        default_expected = folder / "expected.json"
        if default_expected.is_file():
            loaded = _load_expected_map(default_expected)
            if loaded is None:
                return 2
            expected_map = loaded
            print(f"Loaded expected rules from {default_expected}")

    rows = []
    for idx, img_path in enumerate(images, start=1):
        res = _call_vision_file(img_path)
        status, note = _evaluate_expected(res, expected_map.get(img_path.name))
        row = {**res, "status": status, "note": note}
        rows.append(row)
        print(
            f"[{idx}/{len(images)}] {img_path.name}: ok={res.get('ok')} "
            f"status={status} latency_ms={res.get('latency_ms')}"
        )
        if idx < len(images):
            time.sleep(2.0)

    _print_summary_table(rows)
    _write_output_json(output_json, rows)
    all_ok = all(r.get("ok") for r in rows)
    no_fail = all(r["status"] != "FAIL" for r in rows)
    return 0 if (all_ok and no_fail) else 1


def _build_parser():
    parser = argparse.ArgumentParser(
        description="Run Gemini Smoke Test, POC-03 (Vision real images), and POC-05 (Latency/Tools)."
    )
    parser.add_argument("--smoke", action="store_true", help="Run 2-turn Gemini tool-call smoke test")
    parser.add_argument("--poc05", action="store_true", help="Run POC-05 multi-turn + fault injection")
    parser.add_argument("--generate-fixtures", type=str, help="Generate 10 synthetic PNG fixtures into directory")
    parser.add_argument("--image", type=str, help="Test a single real image file (.jpg/.jpeg/.png/.webp)")
    parser.add_argument("--expect-odo", type=int, help="Expected odometer_km for --image (requires high confidence)")
    parser.add_argument("--expect-amount", type=float, help="Expected total_amount for --image (requires high confidence)")
    parser.add_argument("--expect-low", action="store_true", help="Expect blurry/unreadable fallback (null values + low confidence)")
    parser.add_argument("--vision-dir", type=str, help="Directory with sample images for POC-03")
    parser.add_argument("--expected", type=str, help="Optional expected.json path for --vision-dir (defaults to <vision-dir>/expected.json)")
    parser.add_argument("--env-file", type=str, help="Optional path to .env file (defaults to repo root .env)")
    parser.add_argument("--output-json", type=str, help="Optional path to save raw JSON results")
    parser.add_argument("--no-prompt", action="store_true", help="Do not interactively prompt for AI_API_KEY")
    return parser


def main(argv=None):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass

    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.expect_low and (args.expect_odo is not None or args.expect_amount is not None):
        parser.error("--expect-low cannot be combined with --expect-odo or --expect-amount")
    if (args.expect_low or args.expect_odo is not None or args.expect_amount is not None) and not args.image:
        parser.error("--expect-odo, --expect-amount, and --expect-low require --image")

    if args.generate_fixtures:
        return generate_poc03_fixtures(args.generate_fixtures)

    if not any((args.smoke, args.poc05, args.image, args.vision_dir)):
        parser.print_help()
        return 0

    if not _ensure_api_key(env_file=args.env_file, allow_prompt=not args.no_prompt):
        return 2

    if args.smoke:
        return run_smoke_test()
    if args.poc05:
        return run_poc05_benchmark()
    if args.image:
        return run_single_image(
            args.image,
            expected=_build_single_expected(args),
            output_json=args.output_json,
        )
    if args.vision_dir:
        return run_vision_batch(
            args.vision_dir,
            expected_path=args.expected,
            output_json=args.output_json,
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
