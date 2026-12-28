# -*- coding: utf-8 -*-
from datetime import datetime, timedelta, timezone
import logging
import re
import unicodedata
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)

VALID_SEAT_CLASSES = ("4", "7", "16", "29", "45")
QUOTA_ACTIVE_STATES = ("waiting_dispatch", "confirmed", "in_progress")
VN_TZ_NAME = "Asia/Saigon"

ROUTE_CODE_ALIASES = {
    "HCM-VT": "HCM-VUNGTAU",
    "SG-VT": "HCM-VUNGTAU",
    "VUNG TAU": "HCM-VUNGTAU",
    "VUNGTAU": "HCM-VUNGTAU",
    "HCM-DL": "HCM-DALAT",
    "SG-DL": "HCM-DALAT",
    "DA LAT": "HCM-DALAT",
    "DALAT": "HCM-DALAT",
    "HCM-CT": "HCM-CANTHO",
    "SG-CT": "HCM-CANTHO",
    "CAN THO": "HCM-CANTHO",
    "CANTHO": "HCM-CANTHO",
}


def _strip_accents(text):
    """Normalize Vietnamese text to uppercase ASCII for tolerant matching."""
    if not text:
        return ""
    replaced = str(text).replace("đ", "d").replace("Đ", "D")
    normalized = unicodedata.normalize("NFKD", replaced)
    ascii_only = "".join(ch for ch in normalized if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", ascii_only).strip().upper()


def _get_zoneinfo(tz_name=VN_TZ_NAME):
    for candidate in (tz_name, VN_TZ_NAME):
        if not candidate:
            continue
        try:
            return ZoneInfo(candidate)
        except ZoneInfoNotFoundError:
            continue
    return timezone(timedelta(hours=7))


def normalize_seat_class(seat_type):
    """Normalize seat class values like 7, '7', '7 chỗ', '7 seats' -> '7'."""
    if seat_type is None or isinstance(seat_type, bool):
        return None
    raw = str(seat_type).strip()
    if raw in VALID_SEAT_CLASSES:
        return raw
    match = re.search(r"\b(4|7|16|29|45)\b", raw)
    if match:
        return match.group(1)
    return None


def normalize_phone(phone):
    """Normalize Vietnamese phone number to 9-11 digits starting with 0."""
    if not phone:
        return ""
    digits = re.sub(r"\D+", "", str(phone))
    if digits.startswith("84") and len(digits) in (11, 12):
        digits = "0" + digits[2:]
    if 9 <= len(digits) <= 11:
        return digits
    return ""


def parse_local_dt_to_utc_naive(dt_value, tz_name=VN_TZ_NAME):
    """Parse an ISO datetime string (assumed VN local if naive) into naive UTC datetime."""
    if isinstance(dt_value, datetime):
        dt = dt_value
    elif isinstance(dt_value, str) and dt_value.strip():
        text = dt_value.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        dt = None
        try:
            dt = datetime.fromisoformat(text)
        except ValueError:
            for fmt in (
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d %H:%M",
                "%d/%m/%Y %H:%M:%S",
                "%d/%m/%Y %H:%M",
            ):
                try:
                    dt = datetime.strptime(text, fmt)
                    break
                except ValueError:
                    continue
        if dt is None:
            raise ValueError(f"Invalid datetime format: {dt_value}")
    else:
        raise ValueError("Datetime value is required.")

    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=_get_zoneinfo(tz_name))
    return dt.astimezone(timezone.utc).replace(tzinfo=None)


def _pricing_model(env):
    model = env["fleet.route.pricing"]
    if env.context.get("peak_public_booking_channel"):
        return model.sudo()
    return model


def _find_route_pricing(env, route_code, seat_class):
    """Find an active fleet.route.pricing record by exact code, alias, or name."""
    Pricing = _pricing_model(env)
    active_for_seat = Pricing.search(
        [("active", "=", True), ("seat_capacity", "=", seat_class)]
    )
    if not active_for_seat:
        return Pricing.browse()

    norm_query = _strip_accents(route_code)
    if not norm_query:
        return Pricing.browse()

    # 1. Exact route_code match (case-insensitive)
    for rec in active_for_seat:
        if _strip_accents(rec.route_code) == norm_query:
            return rec

    # 2. Alias match (e.g. HCM-VT -> HCM-VUNGTAU, Vũng Tàu -> HCM-VUNGTAU)
    alias_target = ROUTE_CODE_ALIASES.get(norm_query)
    if alias_target:
        for rec in active_for_seat:
            if _strip_accents(rec.route_code) == alias_target:
                return rec

    # 3. Substring match on normalized route_code or route_name
    for rec in active_for_seat:
        norm_code = _strip_accents(rec.route_code)
        norm_name = _strip_accents(rec.route_name)
        if norm_query in norm_code or norm_query in norm_name:
            return rec

    # 4. Token-based fallback for phrases like "di Vung Tau" / "di Da Lat"
    for alias_key, alias_code in ROUTE_CODE_ALIASES.items():
        if alias_key in norm_query:
            for rec in active_for_seat:
                if _strip_accents(rec.route_code) == alias_code:
                    return rec

    return Pricing.browse()


def get_route_price(
    env,
    route_code,
    seat_type,
    is_holiday_or_weekend=False,
    is_night=False,
):
    """Read package price strictly from fleet.route.pricing (Python math only)."""
    seat_class = normalize_seat_class(seat_type)
    if not seat_class:
        return {
            "ok": False,
            "error": (
                "Invalid seat_type. Supported vehicle classes: "
                + ", ".join(VALID_SEAT_CLASSES)
            ),
        }

    if not route_code or not str(route_code).strip():
        return {
            "ok": False,
            "error": "route_code is required to look up route pricing.",
        }

    pricing = _find_route_pricing(env, route_code, seat_class)
    if not pricing:
        Pricing = _pricing_model(env)
        available = sorted(
            set(Pricing.search([("active", "=", True)]).mapped("route_code"))
        )
        return {
            "ok": True,
            "found": False,
            "escalate_recommended": True,
            "route_code": str(route_code).strip(),
            "seat_class": seat_class,
            "available_routes": available,
            "message": (
                "Route not found in master pricing table. "
                "Do not invent a price; recommend escalating to Sales."
            ),
        }

    holiday_mult = pricing.holiday_rate if bool(is_holiday_or_weekend) else 1.0
    night_mult = pricing.night_rate if bool(is_night) else 1.0
    effective_price = round(pricing.base_price * holiday_mult * night_mult)
    deposit_amount = round(effective_price * (pricing.deposit_percent / 100.0))

    return {
        "ok": True,
        "found": True,
        "pricing_id": pricing.id,
        "route_code": pricing.route_code,
        "route_name": pricing.route_name,
        "seat_class": pricing.seat_capacity,
        "currency": pricing.currency_id.name or "VND",
        "base_price": pricing.base_price,
        "holiday_rate_applied": holiday_mult,
        "night_rate_applied": night_mult,
        "effective_price": effective_price,
        "deposit_percent": pricing.deposit_percent,
        "deposit_amount": deposit_amount,
        "included_km": pricing.included_km,
        "included_hours": pricing.included_hours,
        "extra_km_price": pricing.extra_km_price,
        "extra_hour_price": pricing.extra_hour_price,
        "toll_note": pricing.toll_note or "",
    }


BOOKING_TOOL_DECLARATIONS = [
    {
        "name": "get_route_price",
        "description": (
            "Look up official charter vehicle package price, included km/hours, "
            "overage rates, holiday/night multipliers, and 30% deposit from Odoo "
            "fleet.route.pricing. Always call this before quoting any price."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "route_code": {
                    "type": "STRING",
                    "description": (
                        "Route code or destination name, e.g. 'HCM-VUNGTAU', "
                        "'HCM-DALAT', 'HCM-CANTHO', or 'Vung Tau'."
                    ),
                },
                "seat_type": {
                    "type": "STRING",
                    "enum": list(VALID_SEAT_CLASSES),
                    "description": "Vehicle seat class: 4, 7, 16, 29, or 45.",
                },
                "is_holiday_or_weekend": {
                    "type": "BOOLEAN",
                    "description": "True if trip falls on weekend or public holiday.",
                },
                "is_night": {
                    "type": "BOOLEAN",
                    "description": "True if trip includes night driving surcharge.",
                },
            },
            "required": ["route_code", "seat_type"],
        },
    },
]

TOOL_HANDLERS = {
    "get_route_price": lambda env, args, session=None: get_route_price(
        env,
        route_code=args.get("route_code"),
        seat_type=args.get("seat_type"),
        is_holiday_or_weekend=bool(args.get("is_holiday_or_weekend", False)),
        is_night=bool(args.get("is_night", False)),
    ),
}


def get_booking_tools_payload():
    """Return Gemini REST tools payload for booking conversations."""
    return [{"function_declarations": BOOKING_TOOL_DECLARATIONS}]


def dispatch_booking_tool(env, tool_name, args, session=None):
    """Validate tool name and arguments, then execute the whitelisted ORM handler."""
    if not isinstance(tool_name, str) or tool_name not in TOOL_HANDLERS:
        return {
            "ok": False,
            "error_code": "UNKNOWN_TOOL",
            "error": f"Unsupported tool: {tool_name}",
        }
    if args is None:
        args = {}
    if not isinstance(args, dict):
        return {
            "ok": False,
            "error_code": "INVALID_TOOL_ARGS",
            "error": "Tool arguments must be a JSON object.",
        }

    try:
        return TOOL_HANDLERS[tool_name](env, args, session=session)
    except AccessError:
        _logger.warning(
            "Booking AI tool '%s' denied by Odoo access rules for user id=%s",
            tool_name,
            env.uid,
        )
        return {
            "ok": False,
            "error_code": "ACCESS_DENIED",
            "error": "You do not have permission to perform this action.",
        }
    except (ValidationError, UserError, ValueError, TypeError) as err:
        return {
            "ok": False,
            "error_code": "VALIDATION_ERROR",
            "error": str(err),
        }
    except Exception as err:
        _logger.exception("Unexpected error in booking AI tool '%s'", tool_name)
        return {
            "ok": False,
            "error_code": "TOOL_EXECUTION_ERROR",
            "error": f"Internal error while executing {tool_name}: {err.__class__.__name__}",
        }
