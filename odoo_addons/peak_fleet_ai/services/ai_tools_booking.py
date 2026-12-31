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


def _format_utc_naive_to_vn_str(dt_naive):
    """Format a naive UTC datetime from Odoo into VN local string (dd/mm/YYYY HH:MM)."""
    aware_utc = dt_naive.replace(tzinfo=timezone.utc)
    return aware_utc.astimezone(_get_zoneinfo(VN_TZ_NAME)).strftime("%d/%m/%Y %H:%M")


def _find_empty_return_matches(
    env,
    seat_class,
    req_start_utc,
    route_code=None,
    window_hours=6,
):
    """Find anonymized one-way trips with empty_return_available=True near req_start_utc."""
    Trip = env["fleet.trip"].sudo()
    window = timedelta(hours=window_hours)
    candidates = Trip.search([
        ("trip_type", "=", "one_way"),
        ("empty_return_available", "=", True),
        ("state", "in", ("confirmed", "in_progress")),
        ("referral_mode", "!=", "outbound_partner"),
        ("end_datetime", ">=", req_start_utc - window),
        ("end_datetime", "<=", req_start_utc + window),
    ], order="end_datetime asc")

    norm_query = _strip_accents(route_code)
    alias_target = ROUTE_CODE_ALIASES.get(norm_query, "")
    matches = []
    for trip in candidates:
        trip_seat = trip.seat_capacity_snapshot or (
            trip.vehicle_id.peak_seat_class if trip.vehicle_id else False
        )
        if trip_seat != seat_class:
            continue

        haystack = " ".join([
            _strip_accents(trip.route_code_snapshot),
            _strip_accents(trip.route_name_snapshot),
            _strip_accents(trip.pickup_location),
            _strip_accents(trip.dropoff_location),
        ])
        route_matched = False
        if norm_query:
            tokens = [t for t in re.split(r"[\s\-/,]+", norm_query) if len(t) >= 2]
            if (
                norm_query in haystack
                or (alias_target and alias_target in haystack)
                or any(tok in haystack for tok in tokens if tok not in ("HCM", "SG", "DI", "VE"))
            ):
                route_matched = True

        matches.append((
            not route_matched,
            trip.end_datetime,
            {
                "trip_code": trip.name,
                "seat_class": trip_seat,
                "available_from_vn": _format_utc_naive_to_vn_str(trip.end_datetime),
                "return_from_area": trip.dropoff_location or "",
                "return_to_area": trip.pickup_location or "",
                "route_matched": route_matched,
                "priority_note": "Xe tiện chuyến chiều về rỗng — ưu tiên giới thiệu cho khách.",
            },
        ))

    matches.sort(key=lambda item: (item[0], item[1]))
    return [item[2] for item in matches]


def _get_turnaround_buffer_minutes(env):
    return env["fleet.trip"].sudo()._get_turnaround_buffer_minutes()


def _get_maintenance_blocked_vehicle_ids(env, vehicles):
    """Return set of vehicle IDs currently blocked due to maintenance."""
    blocked = set()
    if not vehicles:
        return blocked
    if "peak_maintenance_locked" in vehicles._fields:
        blocked.update(vehicles.filtered("peak_maintenance_locked").ids)
    if "maintenance.request" in env:
        Maintenance = env["maintenance.request"].sudo()
        if "vehicle_id" in Maintenance._fields:
            if hasattr(Maintenance, "_get_open_locked_vehicle_ids"):
                blocked.update(Maintenance._get_open_locked_vehicle_ids(vehicles.ids))
            else:
                open_reqs = Maintenance.search([
                    ("vehicle_id", "in", vehicles.ids),
                    ("close_date", "=", False),
                    ("state", "not in", ("done", "cancelled")),
                ]).filtered(
                    lambda req: req._is_open_vehicle_lock()
                    if hasattr(req, "_is_open_vehicle_lock")
                    else not (req.stage_id and req.stage_id.fold)
                )
                blocked.update(open_reqs.mapped("vehicle_id").ids)
    return blocked


def check_vehicle_availability(
    env,
    seat_type,
    start_dt,
    end_dt,
    trip_type="round_trip",
    route_code=None,
):
    """Check real available vehicle quota for seat_type in [start_dt, end_dt + buffer].

    Returns anonymized counts only (no customer PII or internal trip records).
    """
    seat_class = normalize_seat_class(seat_type)
    if not seat_class:
        return {
            "ok": False,
            "error": (
                "Invalid seat_type. Supported vehicle classes: "
                + ", ".join(VALID_SEAT_CLASSES)
            ),
        }

    try:
        req_start_utc = parse_local_dt_to_utc_naive(start_dt)
        req_end_utc = parse_local_dt_to_utc_naive(end_dt)
    except ValueError as err:
        return {"ok": False, "error": str(err)}

    if req_end_utc <= req_start_utc:
        return {
            "ok": False,
            "error": "end_dt must be strictly after start_dt.",
        }

    Vehicle = env["fleet.vehicle"].sudo()
    all_class_vehicles = Vehicle.search([
        ("active", "=", True),
        ("peak_seat_class", "=", seat_class),
    ])
    blocked_ids = _get_maintenance_blocked_vehicle_ids(env, all_class_vehicles)
    operational_vehicles = all_class_vehicles.filtered(lambda v: v.id not in blocked_ids)
    total_vehicles = len(operational_vehicles)

    buffer_minutes = _get_turnaround_buffer_minutes(env)
    buffer_delta = timedelta(minutes=buffer_minutes)
    req_end_buf = req_end_utc + buffer_delta

    Trip = env["fleet.trip"].sudo()
    candidates = Trip.search([
        ("state", "in", QUOTA_ACTIVE_STATES),
        ("referral_mode", "!=", "outbound_partner"),
        ("start_datetime", "<", req_end_buf),
        ("end_datetime", ">", req_start_utc - buffer_delta),
    ])

    # Keep active trips assigned to maintenance-locked vehicles inside occupied_slots
    # so the remaining healthy pool covers displaced bookings (anti-overbook, aligned with PR #26).
    occupied_slots = 0
    for trip in candidates:
        trip_seat = trip.seat_capacity_snapshot or (
            trip.vehicle_id.peak_seat_class if trip.vehicle_id else False
        )
        if trip_seat != seat_class:
            continue
        other_start = trip.start_datetime
        other_end_buf = trip.end_datetime + buffer_delta
        if other_start < req_end_buf and other_end_buf > req_start_utc:
            occupied_slots += 1

    available_count = max(0, total_vehicles - occupied_slots)
    normalized_trip_type = trip_type if trip_type in ("one_way", "round_trip") else "round_trip"
    empty_return_matches = []
    if normalized_trip_type == "one_way":
        empty_return_matches = _find_empty_return_matches(
            env,
            seat_class=seat_class,
            req_start_utc=req_start_utc,
            route_code=route_code,
        )

    return {
        "ok": True,
        "seat_class": seat_class,
        "trip_type": normalized_trip_type,
        "route_code": (route_code or "").strip(),
        "total_vehicles": total_vehicles,
        "maintenance_locked_count": len(blocked_ids),
        "occupied_slots": occupied_slots,
        "available_count": available_count,
        "available": available_count > 0 or bool(empty_return_matches),
        "turnaround_buffer_minutes": buffer_minutes,
        "empty_return_matches": empty_return_matches,
        "has_empty_return_option": bool(empty_return_matches),
    }


def _ensure_booking_write_access(env):
    """Block Driver-only users from invoking customer booking creation."""
    if env.su or env.context.get("peak_public_booking_channel"):
        return
    user = env.user
    if user.has_group("peak_fleet_ai.group_peak_fleet_driver") and not (
        user.has_group("peak_fleet_ai.group_peak_fleet_sales")
        or user.has_group("peak_fleet_ai.group_peak_fleet_dispatcher")
        or user.has_group("peak_fleet_ai.group_peak_fleet_manager")
    ):
        raise AccessError("Drivers are not allowed to create customer booking drafts.")


def _get_or_create_charter_service_product(env):
    """Return reusable service product for charter quotation lines (aligned with PEAK-17)."""
    SaleOrder = env["sale.order"]
    if hasattr(SaleOrder, "_get_or_create_charter_service_product"):
        return SaleOrder._get_or_create_charter_service_product()
    Product = env["product.product"].sudo()
    product = Product.search(
        [("default_code", "in", ("PEAK-CHARTER-SVC", "PEAK_CHARTER_SERVICE")), ("type", "=", "service")],
        limit=1,
    )
    if product:
        return product
    return Product.create({
        "name": "PEAK Charter Transport Service",
        "default_code": "PEAK-CHARTER-SVC",
        "type": "service",
        "sale_ok": True,
        "purchase_ok": False,
        "list_price": 0.0,
    })


def _find_or_create_partner_by_phone(env, customer_name, norm_phone):
    """Find existing res.partner by normalized phone (Odoo 20 uses 'phone' only)."""
    Partner = env["res.partner"].sudo()
    suffix = norm_phone[-8:]
    candidates = Partner.search([("active", "=", True), ("phone", "ilike", suffix)])
    for partner in candidates:
        if normalize_phone(partner.phone) == norm_phone:
            return partner, False
    partner = Partner.create({
        "name": customer_name,
        "phone": norm_phone,
    })
    return partner, True


def _find_or_create_open_lead(env, partner, customer_name, norm_phone, lead_vals):
    """Reuse an existing open opportunity for the same phone/partner to avoid duplicates."""
    Lead = env["crm.lead"].sudo()
    suffix = norm_phone[-8:]
    domain = [
        ("active", "=", True),
        ("type", "=", "opportunity"),
        "|",
        ("partner_id", "=", partner.id),
        ("phone", "ilike", suffix),
    ]
    candidates = Lead.search(domain, order="id desc")
    existing = Lead.browse()
    for lead in candidates:
        if lead.stage_id and lead.stage_id.is_won:
            continue
        if lead.partner_id == partner or normalize_phone(lead.phone) == norm_phone:
            existing = lead
            break

    if existing:
        update_vals = {
            "expected_revenue": lead_vals["expected_revenue"],
            "description": (existing.description or "") + "\n" + lead_vals["description"],
        }
        for key, val in lead_vals.items():
            if key.startswith("peak_") and key in Lead._fields:
                update_vals[key] = val
        existing.write(update_vals)
        return existing, False

    create_vals = {
        k: v for k, v in lead_vals.items() if k in Lead._fields
    }
    return Lead.create(create_vals), True


def create_booking_draft(
    env,
    customer_name,
    phone,
    pickup_address,
    route_code,
    seat_type,
    start_dt,
    end_dt,
    dropoff_address="",
    trip_type="round_trip",
    is_holiday_or_weekend=False,
    is_night=False,
    confirmed_by_customer=False,
    notes="",
    session=None,
):
    """Create/merge crm.lead and draft sale.order (30% deposit) strictly from DB pricing."""
    _ensure_booking_write_access(env)

    if confirmed_by_customer is not True:
        return {
            "ok": False,
            "needs_confirmation": True,
            "error": (
                "Customer confirmation is required before creating a Lead and Draft Quotation. "
                "Please summarize the trip details and ask the customer to confirm first."
            ),
        }

    cleaned_name = (customer_name or "").strip()
    norm_phone = normalize_phone(phone)
    cleaned_pickup = (pickup_address or "").strip()
    cleaned_dropoff = (dropoff_address or "").strip()

    missing = []
    if not cleaned_name:
        missing.append("customer_name")
    if not norm_phone:
        missing.append("phone (9-11 Vietnamese digits)")
    if not cleaned_pickup:
        missing.append("pickup_address")
    if not route_code or not str(route_code).strip():
        missing.append("route_code")
    if missing:
        return {
            "ok": False,
            "needs_info": True,
            "missing_fields": missing,
            "error": "Missing or invalid required booking fields: " + ", ".join(missing),
        }

    try:
        start_utc = parse_local_dt_to_utc_naive(start_dt)
        end_utc = parse_local_dt_to_utc_naive(end_dt)
    except ValueError as err:
        return {"ok": False, "error": str(err)}

    if end_utc <= start_utc:
        return {"ok": False, "error": "end_dt must be strictly after start_dt."}

    # Server-side DB pricing only (ignores any price injection from LLM - TC-10)
    price_info = get_route_price(
        env,
        route_code=route_code,
        seat_type=seat_type,
        is_holiday_or_weekend=is_holiday_or_weekend,
        is_night=is_night,
    )
    if not price_info.get("ok"):
        return price_info
    if not price_info.get("found"):
        return {
            "ok": False,
            "escalate_recommended": True,
            "error": (
                "Cannot create booking draft because route pricing does not exist in Odoo. "
                "Please escalate to Sales."
            ),
            "available_routes": price_info.get("available_routes", []),
        }

    effective_price = price_info["effective_price"]
    if effective_price <= 0:
        return {"ok": False, "error": "Invalid non-positive pricing record in database."}

    deposit_percent = price_info["deposit_percent"]
    deposit_amount = price_info["deposit_amount"]
    seat_class = price_info["seat_class"]
    normalized_trip_type = trip_type if trip_type in ("one_way", "round_trip") else "round_trip"

    partner, partner_created = _find_or_create_partner_by_phone(
        env, cleaned_name, norm_phone
    )

    summary_lines = [
        f"Tuyến: {price_info['route_name']} ({price_info['route_code']})",
        f"Hạng xe: {seat_class} chỗ | Loại chuyến: {normalized_trip_type}",
        f"Thời gian (VN): {start_dt} -> {end_dt}",
        f"Điểm đón: {cleaned_pickup}",
    ]
    if cleaned_dropoff:
        summary_lines.append(f"Điểm trả: {cleaned_dropoff}")
    summary_lines.append(
        f"Giá gói: {effective_price:,.0f} {price_info['currency']} "
        f"(Định mức {price_info['included_km']:g} km / {price_info['included_hours']:g} giờ, "
        f"cọc {deposit_percent:g}% = {deposit_amount:,.0f} {price_info['currency']})"
    )
    if price_info.get("toll_note"):
        summary_lines.append(f"BOT/Cầu đường: {price_info['toll_note']}")
    if notes:
        summary_lines.append(f"Ghi chú khách: {str(notes).strip()}")
    description_text = "\n".join(summary_lines)

    lead_vals = {
        "name": f"[AI Booking] {cleaned_name} - {price_info['route_code']} ({seat_class} chỗ)",
        "type": "opportunity",
        "partner_id": partner.id,
        "contact_name": cleaned_name,
        "phone": norm_phone,
        "expected_revenue": effective_price,
        "description": description_text,
        # PEAK-17 optional fields (auto-filtered if PEAK-17 is not merged yet)
        "peak_route_pricing_id": price_info["pricing_id"],
        "peak_seat_class": seat_class,
        "peak_start_datetime": start_utc,
        "peak_end_datetime": end_utc,
        "peak_pickup_location": cleaned_pickup,
        "peak_dropoff_location": cleaned_dropoff or price_info["route_name"],
        "peak_trip_type": normalized_trip_type,
        "peak_is_holiday_or_weekend": bool(is_holiday_or_weekend),
        "peak_is_night": bool(is_night),
    }
    lead, lead_created = _find_or_create_open_lead(
        env, partner, cleaned_name, norm_phone, lead_vals
    )

    SaleOrder = env["sale.order"].sudo()
    service_product = _get_or_create_charter_service_product(env)
    line_desc = (
        f"Thuê xe {seat_class} chỗ - {price_info['route_name']} ({price_info['route_code']}) | "
        f"Đón: {cleaned_pickup} | {start_dt} -> {end_dt}"
    )

    order_vals = {
        "partner_id": partner.id,
        "note": description_text,
        "order_line": [
            (
                0,
                0,
                {
                    "product_id": service_product.id,
                    "name": line_desc,
                    "product_uom_qty": 1.0,
                    "price_unit": effective_price,
                },
            )
        ],
    }
    if "opportunity_id" in SaleOrder._fields:
        order_vals["opportunity_id"] = lead.id
    if "prepayment_percent" in SaleOrder._fields:
        order_vals["prepayment_percent"] = round(deposit_percent / 100.0, 4)

    # Compatible with PEAK-17 SaleOrderPeakExt (auto-populates BR-15 snapshot on create)
    peak_order_fields = {
        "peak_route_pricing_id": price_info["pricing_id"],
        "peak_seat_class": seat_class,
        "peak_start_datetime": start_utc,
        "peak_end_datetime": end_utc,
        "peak_pickup_location": cleaned_pickup,
        "peak_dropoff_location": cleaned_dropoff or price_info["route_name"],
        "peak_trip_type": normalized_trip_type,
        "peak_is_holiday_or_weekend": bool(is_holiday_or_weekend),
        "peak_is_night": bool(is_night),
    }
    for field_name, val in peak_order_fields.items():
        if field_name in SaleOrder._fields:
            order_vals[field_name] = val

    order = SaleOrder.create(order_vals)
    if (
        "peak_deposit_amount" in SaleOrder._fields
        and order.peak_deposit_amount != deposit_amount
    ):
        order.write({"peak_deposit_amount": deposit_amount})

    if session is not None and hasattr(session, "_fields"):
        session_updates = {}
        if "partner_id" in session._fields:
            session_updates["partner_id"] = partner.id
        if "lead_id" in session._fields:
            session_updates["lead_id"] = lead.id
        if "sale_order_id" in session._fields:
            session_updates["sale_order_id"] = order.id
        if session_updates:
            session.sudo().write(session_updates)

    return {
        "ok": True,
        "partner_id": partner.id,
        "partner_created": partner_created,
        "lead_id": lead.id,
        "lead_created": lead_created,
        "order_id": order.id,
        "order_name": order.name,
        "order_state": order.state,
        "route_code": price_info["route_code"],
        "route_name": price_info["route_name"],
        "seat_class": seat_class,
        "effective_price": effective_price,
        "deposit_percent": deposit_percent,
        "deposit_amount": deposit_amount,
        "currency": price_info["currency"],
    }


def _pick_handover_sales_user(env):
    """Pick an active Sales user (fallback Manager -> Admin) to receive Handover alerts."""
    for xml_id in (
        "peak_fleet_ai.group_peak_fleet_sales",
        "peak_fleet_ai.group_peak_fleet_manager",
    ):
        group = env.ref(xml_id, raise_if_not_found=False)
        if group:
            users = group.sudo().user_ids.filtered(lambda u: u.active and not u.share)
            if users:
                return users[0]
    admin = env.ref("base.user_admin", raise_if_not_found=False)
    return admin.sudo() if admin else env.user.sudo()


def _lock_session_for_handover(
    session,
    lead=None,
    reason=None,
    sentiment=None,
    assigned_user=None,
):
    """Mark a real PEAK-15 fleet.ai.session record or duck-typed session object as handed over."""
    if session is None:
        return False
    if hasattr(session, "_fields"):
        vals = {}
        fields_map = session._fields
        if "handover_active" in fields_map:
            vals["handover_active"] = True
        if "bot_paused" in fields_map:
            vals["bot_paused"] = True
        if "state" in fields_map:
            sel = fields_map["state"].selection
            allowed_states = {k for k, _lbl in sel} if isinstance(sel, (list, tuple)) else set()
            if "handoff" in allowed_states:
                vals["state"] = "handoff"
            elif "handover" in allowed_states:
                vals["state"] = "handover"
        if reason and "handoff_reason" in fields_map and not getattr(session, "handoff_reason", False):
            vals["handoff_reason"] = reason
        if sentiment and "sentiment" in fields_map:
            sel = fields_map["sentiment"].selection
            allowed_sent = {k for k, _lbl in sel} if isinstance(sel, (list, tuple)) else set()
            mapped_sent = "negative" if sentiment == "urgent" and "urgent" not in allowed_sent else sentiment
            if mapped_sent in allowed_sent:
                vals["sentiment"] = mapped_sent
        if (
            assigned_user
            and "assigned_user_id" in fields_map
            and not getattr(session, "assigned_user_id", False)
        ):
            vals["assigned_user_id"] = assigned_user.id
        if lead and "lead_id" in fields_map and not session.lead_id:
            vals["lead_id"] = lead.id
        if vals:
            session.sudo().write(vals)
        return True

    if hasattr(session, "handover_active"):
        setattr(session, "handover_active", True)
    if hasattr(session, "bot_paused"):
        setattr(session, "bot_paused", True)
    if hasattr(session, "handoff_reason") and reason and not getattr(session, "handoff_reason", False):
        setattr(session, "handoff_reason", reason)
    if hasattr(session, "sentiment") and sentiment:
        setattr(session, "sentiment", sentiment)
    if hasattr(session, "assigned_user_id") and assigned_user and not getattr(session, "assigned_user_id", False):
        setattr(session, "assigned_user_id", assigned_user.id)
    if hasattr(session, "state"):
        setattr(session, "state", "handoff" if hasattr(session, "bot_paused") else "handover")
    return True


def escalate_to_human(
    env,
    sentiment="negative",
    summary="",
    reason="",
    session=None,
    customer_name="",
    phone="",
):
    """Stop AI auto-reply on session, create Sales mail.activity and queue Handover email."""
    cleaned_sentiment = (sentiment or "negative").strip().lower()
    cleaned_reason = (reason or "Customer requested human support").strip()
    cleaned_summary = (summary or cleaned_reason).strip()
    cleaned_name = (customer_name or "").strip()
    norm_phone = normalize_phone(phone)

    sales_user = _pick_handover_sales_user(env)
    Lead = env["crm.lead"].sudo()
    lead = Lead.browse()

    if session is not None and getattr(session, "lead_id", False):
        lead = session.lead_id.sudo()

    handover_note = (
        f"[AI Handover]\n"
        f"Cảm xúc khách: {cleaned_sentiment}\n"
        f"Lý do chuyển tiếp: {cleaned_reason}\n"
        f"Tóm tắt: {cleaned_summary}"
    )

    if lead:
        lead.write({
            "user_id": lead.user_id.id or sales_user.id,
            "description": ((lead.description or "") + "\n\n" + handover_note).strip(),
        })
    else:
        partner_id = False
        if norm_phone:
            partner, _created = _find_or_create_partner_by_phone(
                env, cleaned_name or f"Khách {norm_phone}", norm_phone
            )
            partner_id = partner.id
        lead_title = f"[Handover] {cleaned_name or norm_phone or 'Khách hàng'} - {cleaned_reason[:60]}"
        lead = Lead.create({
            "name": lead_title,
            "type": "opportunity",
            "partner_id": partner_id,
            "contact_name": cleaned_name or False,
            "phone": norm_phone or False,
            "user_id": sales_user.id,
            "description": handover_note,
        })

    _lock_session_for_handover(
        session,
        lead=lead,
        reason=cleaned_reason,
        sentiment=cleaned_sentiment,
        assigned_user=sales_user,
    )

    activity = lead.activity_schedule(
        "mail.mail_activity_data_todo",
        user_id=sales_user.id,
        summary=f"[Handover - {cleaned_sentiment.upper()}] {cleaned_reason[:80]}",
        note=handover_note,
    )

    email_queued = False
    template = env.ref("peak_fleet_ai.mail_template_ai_handover", raise_if_not_found=False)
    recipient_email = (lead.user_id.email or sales_user.email or "").strip()
    if template and recipient_email:
        try:
            send_kwargs = {"force_send": False}
            if not lead.user_id.email:
                send_kwargs["email_values"] = {"email_to": recipient_email}
            template.sudo().send_mail(lead.id, **send_kwargs)
            email_queued = True
        except Exception as err:
            _logger.warning(
                "Could not queue handover alert email for lead %s: %s",
                lead.id,
                err.__class__.__name__,
            )

    return {
        "ok": True,
        "handover": True,
        "lead_id": lead.id,
        "activity_id": activity.id,
        "assigned_user_id": sales_user.id,
        "email_queued": email_queued,
        "sentiment": cleaned_sentiment,
        "reason": cleaned_reason,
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
    {
        "name": "check_vehicle_availability",
        "description": (
            "Check real-time available vehicle count for a seat class (4/7/16/29/45) "
            "during [start_dt, end_dt] in Odoo, accounting for active trips, "
            "60-minute turnaround buffer, and vehicles under maintenance."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "seat_type": {
                    "type": "STRING",
                    "enum": list(VALID_SEAT_CLASSES),
                    "description": "Requested vehicle seat class: 4, 7, 16, 29, or 45.",
                },
                "start_dt": {
                    "type": "STRING",
                    "description": "Trip start datetime in VN time (ISO e.g. '2027-01-02 06:00').",
                },
                "end_dt": {
                    "type": "STRING",
                    "description": "Trip end datetime in VN time (ISO e.g. '2027-01-03 18:00').",
                },
                "trip_type": {
                    "type": "STRING",
                    "enum": ["one_way", "round_trip"],
                    "description": "Whether the trip is one_way or round_trip.",
                },
                "route_code": {
                    "type": "STRING",
                    "description": "Optional route code or destination name.",
                },
            },
            "required": ["seat_type", "start_dt", "end_dt"],
        },
    },
    {
        "name": "create_booking_draft",
        "description": (
            "Create or merge a CRM Lead and a DRAFT Sales Quotation (30% deposit) in Odoo "
            "using official database pricing. ONLY call this after collecting customer_name, "
            "phone, pickup_address, route_code, seat_type, start_dt, end_dt AND receiving "
            "explicit booking confirmation from the customer (confirmed_by_customer=true). "
            "Never call this on greetings like 'alo'."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "customer_name": {
                    "type": "STRING",
                    "description": "Full name of the customer.",
                },
                "phone": {
                    "type": "STRING",
                    "description": "Vietnamese phone number (9-11 digits).",
                },
                "pickup_address": {
                    "type": "STRING",
                    "description": "Pickup street address or landmark.",
                },
                "dropoff_address": {
                    "type": "STRING",
                    "description": "Optional drop-off address or destination landmark.",
                },
                "route_code": {
                    "type": "STRING",
                    "description": "Route code or destination name matching fleet.route.pricing.",
                },
                "seat_type": {
                    "type": "STRING",
                    "enum": list(VALID_SEAT_CLASSES),
                    "description": "Vehicle seat class: 4, 7, 16, 29, or 45.",
                },
                "start_dt": {
                    "type": "STRING",
                    "description": "Trip start datetime in VN time (ISO e.g. '2027-01-02 06:00').",
                },
                "end_dt": {
                    "type": "STRING",
                    "description": "Trip end datetime in VN time (ISO e.g. '2027-01-03 18:00').",
                },
                "trip_type": {
                    "type": "STRING",
                    "enum": ["one_way", "round_trip"],
                    "description": "One-way or round-trip charter.",
                },
                "is_holiday_or_weekend": {
                    "type": "BOOLEAN",
                    "description": "True if trip falls on weekend or holiday.",
                },
                "is_night": {
                    "type": "BOOLEAN",
                    "description": "True if night surcharge applies.",
                },
                "confirmed_by_customer": {
                    "type": "BOOLEAN",
                    "description": "Must be true ONLY when customer explicitly confirmed booking.",
                },
                "notes": {
                    "type": "STRING",
                    "description": "Optional special notes from customer.",
                },
            },
            "required": [
                "customer_name",
                "phone",
                "pickup_address",
                "route_code",
                "seat_type",
                "start_dt",
                "end_dt",
                "confirmed_by_customer",
            ],
        },
    },
    {
        "name": "escalate_to_human",
        "description": (
            "Immediately pause AI auto-replies for this chat session and escalate to a human "
            "Sales agent (creating an urgent Odoo mail.activity and email alert). Call this when "
            "the customer is angry/complaining (Negative sentiment), demands off-table custom pricing, "
            "or requests a route not found in fleet.route.pricing."
        ),
        "parameters": {
            "type": "OBJECT",
            "properties": {
                "sentiment": {
                    "type": "STRING",
                    "enum": ["negative", "neutral", "urgent"],
                    "description": "Detected customer sentiment.",
                },
                "summary": {
                    "type": "STRING",
                    "description": "Brief summary of the customer's issue or request.",
                },
                "reason": {
                    "type": "STRING",
                    "description": "Reason for human handover (e.g. complaint, unknown_route, custom_discount).",
                },
                "customer_name": {
                    "type": "STRING",
                    "description": "Optional customer name if provided.",
                },
                "phone": {
                    "type": "STRING",
                    "description": "Optional customer phone if provided.",
                },
            },
            "required": ["sentiment", "summary", "reason"],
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
    "check_vehicle_availability": lambda env, args, session=None: check_vehicle_availability(
        env,
        seat_type=args.get("seat_type"),
        start_dt=args.get("start_dt"),
        end_dt=args.get("end_dt"),
        trip_type=args.get("trip_type") or "round_trip",
        route_code=args.get("route_code"),
    ),
    "create_booking_draft": lambda env, args, session=None: create_booking_draft(
        env,
        customer_name=args.get("customer_name"),
        phone=args.get("phone"),
        pickup_address=args.get("pickup_address"),
        dropoff_address=args.get("dropoff_address") or "",
        route_code=args.get("route_code"),
        seat_type=args.get("seat_type"),
        start_dt=args.get("start_dt"),
        end_dt=args.get("end_dt"),
        trip_type=args.get("trip_type") or "round_trip",
        is_holiday_or_weekend=bool(args.get("is_holiday_or_weekend", False)),
        is_night=bool(args.get("is_night", False)),
        confirmed_by_customer=args.get("confirmed_by_customer") is True,
        notes=args.get("notes") or "",
        session=session,
    ),
    "escalate_to_human": lambda env, args, session=None: escalate_to_human(
        env,
        sentiment=args.get("sentiment") or "negative",
        summary=args.get("summary") or "",
        reason=args.get("reason") or "Customer needs human assistance",
        session=session,
        customer_name=args.get("customer_name") or "",
        phone=args.get("phone") or "",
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
