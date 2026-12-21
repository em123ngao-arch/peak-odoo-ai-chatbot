"""Standalone benchmark script for Smoke Test, POC-03 (Vision), and POC-05 (Latency/Tools).

Run outside TransactionCase to avoid 429 Rate Limit on Gemini Free Tier:
    $env:AI_API_KEY="your_key"
    python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --smoke
"""

import argparse
import json
import os
import sys
import time
from pathlib import Path

ADDON_ROOT = Path(__file__).resolve().parents[1]
if str(ADDON_ROOT) not in sys.path:
    sys.path.insert(0, str(ADDON_ROOT))

from services import gemini_client

MIME_BY_EXT = {
    ".png": "image/png",
    ".webp": "image/webp",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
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


def run_vision_batch(image_dir):
    folder = Path(image_dir)
    images = sorted(
        p for p in folder.iterdir() if p.suffix.lower() in MIME_BY_EXT
    )
    if not images:
        print(f"No images found in {folder}")
        return 1

    results = []
    for idx, img_path in enumerate(images, start=1):
        mime = MIME_BY_EXT.get(img_path.suffix.lower(), "image/jpeg")
        res = gemini_client.extract_vision_json(
            img_path.read_bytes(),
            mime,
            "Extract odometer_km (number or null), total_amount (number or null), and confidence (high/low).",
        )
        results.append({"file": img_path.name, **res})
        print(
            f"[{idx}/{len(images)}] {img_path.name}: ok={res.get('ok')} latency_ms={res.get('latency_ms')}"
        )
        time.sleep(2.0)

    print(json.dumps(results, ensure_ascii=False, indent=2))
    return 0 if all(r.get("ok") for r in results) else 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true", help="Run 2-turn Gemini tool-call smoke test")
    parser.add_argument("--poc05", action="store_true", help="Run POC-05 multi-turn + fault injection")
    parser.add_argument("--generate-fixtures", type=str, help="Generate 10 synthetic PNG fixtures into directory")
    parser.add_argument("--vision-dir", type=str, help="Directory with 10 sample images for POC-03")
    args = parser.parse_args()

    if args.generate_fixtures:
        sys.exit(generate_poc03_fixtures(args.generate_fixtures))

    if not os.environ.get("AI_API_KEY"):
        print("AI_API_KEY is not set in environment.")
        sys.exit(2)

    if args.smoke:
        sys.exit(run_smoke_test())
    if args.poc05:
        sys.exit(run_poc05_benchmark())
    if args.vision_dir:
        sys.exit(run_vision_batch(args.vision_dir))
    parser.print_help()
