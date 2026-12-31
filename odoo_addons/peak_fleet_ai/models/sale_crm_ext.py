# -*- coding: utf-8 -*-
from datetime import timedelta, timezone
import logging

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)

SEAT_CAPACITIES = [(str(size), f"{size} seats") for size in (4, 7, 16, 29, 45)]
QUOTA_ACTIVE_STATES = ("waiting_dispatch", "confirmed", "in_progress")
DEFAULT_DEPOSIT_PERCENT = 30.0
REFUND_FULL_HOURS = 7 * 24
REFUND_HALF_HOURS = 48


def _to_aware_utc(dt):
    """Normalize an Odoo datetime value to timezone-aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _calculate_tier_refund(deposit_amount, start_dt, cancel_dt=None):
    """Deterministic 3-tier refund calculation (FR-04 / BR-04).

    - >= 7 days (168h) before departure: 100% of deposit
    - >= 48h and < 7 days before departure: 50% of deposit
    - < 48h before departure: 0% of deposit
    """
    if not start_dt or not deposit_amount or deposit_amount <= 0:
        return 0.0
    now_utc = _to_aware_utc(cancel_dt or fields.Datetime.now())
    start_utc = _to_aware_utc(start_dt)
    hours_before = (start_utc - now_utc).total_seconds() / 3600.0
    if hours_before >= REFUND_FULL_HOURS:
        return round(deposit_amount, 2)
    if hours_before >= REFUND_HALF_HOURS:
        return round(deposit_amount * 0.5, 2)
    return 0.0


class CrmLeadPeakExt(models.Model):
    """Extend crm.lead with charter trip request fields (PEAK-17)."""

    _inherit = "crm.lead"

    peak_route_pricing_id = fields.Many2one(
        "fleet.route.pricing",
        string="Route Price",
        ondelete="set null",
    )
    peak_seat_class = fields.Selection(
        SEAT_CAPACITIES,
        string="Vehicle Seat Class",
    )
    peak_start_datetime = fields.Datetime(string="Trip Start Datetime")
    peak_end_datetime = fields.Datetime(string="Trip End Datetime")
    peak_pickup_location = fields.Char(string="Pickup Location")
    peak_dropoff_location = fields.Char(string="Drop-off Location")
    peak_trip_type = fields.Selection(
        [
            ("one_way", "One Way"),
            ("round_trip", "Round Trip"),
        ],
        string="Trip Type",
        default="round_trip",
    )
    peak_is_holiday_or_weekend = fields.Boolean(
        string="Holiday / Weekend Rate",
        default=False,
    )
    peak_is_night = fields.Boolean(
        string="Night Rate",
        default=False,
    )

    @api.onchange("peak_route_pricing_id")
    def _onchange_peak_route_pricing_id(self):
        for lead in self:
            if lead.peak_route_pricing_id:
                lead.peak_seat_class = lead.peak_route_pricing_id.seat_capacity

    @api.constrains("peak_start_datetime", "peak_end_datetime")
    def _check_peak_trip_dates(self):
        for lead in self:
            if (
                lead.peak_start_datetime
                and lead.peak_end_datetime
                and lead.peak_end_datetime <= lead.peak_start_datetime
            ):
                raise ValidationError(_("Trip end datetime must be after start datetime."))

    def _prepare_peak_quotation_context(self):
        self.ensure_one()
        ctx = {}
        if self.peak_route_pricing_id:
            ctx["default_peak_route_pricing_id"] = self.peak_route_pricing_id.id
        if self.peak_seat_class:
            ctx["default_peak_seat_class"] = self.peak_seat_class
        if self.peak_start_datetime:
            ctx["default_peak_start_datetime"] = self.peak_start_datetime
        if self.peak_end_datetime:
            ctx["default_peak_end_datetime"] = self.peak_end_datetime
        if self.peak_pickup_location:
            ctx["default_peak_pickup_location"] = self.peak_pickup_location
        if self.peak_dropoff_location:
            ctx["default_peak_dropoff_location"] = self.peak_dropoff_location
        if self.peak_trip_type:
            ctx["default_peak_trip_type"] = self.peak_trip_type
        if self.peak_is_holiday_or_weekend:
            ctx["default_peak_is_holiday_or_weekend"] = True
        if self.peak_is_night:
            ctx["default_peak_is_night"] = True
        return ctx

    def action_new_quotation(self):
        action = super().action_new_quotation()
        if isinstance(action, dict):
            ctx = dict(action.get("context") or {})
            ctx.update(self._prepare_peak_quotation_context())
            action["context"] = ctx
        return action


class SaleOrderPeakExt(models.Model):
    """Extend sale.order with deposit confirmation, BR-14 quota lock & BR-15 snapshot."""

    _inherit = "sale.order"

    peak_route_pricing_id = fields.Many2one(
        "fleet.route.pricing",
        string="Route Price",
        ondelete="set null",
        copy=False,
    )
    peak_seat_class = fields.Selection(
        SEAT_CAPACITIES,
        string="Vehicle Seat Class",
        index=True,
    )
    peak_start_datetime = fields.Datetime(string="Trip Start Datetime", index=True)
    peak_end_datetime = fields.Datetime(string="Trip End Datetime", index=True)
    peak_pickup_location = fields.Char(string="Pickup Location")
    peak_dropoff_location = fields.Char(string="Drop-off Location")
    peak_trip_type = fields.Selection(
        [
            ("one_way", "One Way"),
            ("round_trip", "Round Trip"),
        ],
        string="Trip Type",
        default="round_trip",
    )
    peak_is_holiday_or_weekend = fields.Boolean(
        string="Holiday / Weekend Rate",
        default=False,
    )
    peak_is_night = fields.Boolean(
        string="Night Rate",
        default=False,
    )
    peak_referral_mode = fields.Selection(
        [
            ("direct", "Direct"),
            ("inbound_referral", "Inbound Referral"),
            ("outbound_partner", "Outbound Partner"),
        ],
        string="Source Mode",
        required=True,
        default="direct",
        tracking=True,
    )
    peak_referrer_id = fields.Many2one(
        "res.partner",
        string="Referrer / Partner Fleet",
        ondelete="set null",
    )
    peak_outbound_cost = fields.Monetary(
        string="Outbound Partner Cost",
        currency_field="currency_id",
        default=0.0,
    )

    # BR-15: Immutable snapshot pricing copied from fleet.route.pricing
    peak_route_pricing_ref_id = fields.Integer(
        string="Source Pricing ID",
        readonly=True,
        copy=False,
    )
    peak_pricing_snapshot_at = fields.Datetime(
        string="Pricing Snapshot At",
        readonly=True,
        copy=False,
    )
    peak_route_code_snapshot = fields.Char(string="Route Code (Snapshot)", copy=True)
    peak_route_name_snapshot = fields.Char(string="Route Name (Snapshot)", copy=True)
    peak_seat_capacity_snapshot = fields.Selection(
        SEAT_CAPACITIES,
        string="Seat Class (Snapshot)",
    )
    peak_base_price_snapshot = fields.Monetary(
        string="Base Price (Snapshot)",
        currency_field="currency_id",
        default=0.0,
    )
    peak_contract_price_snapshot = fields.Monetary(
        string="Contract Price (Snapshot)",
        currency_field="currency_id",
        default=0.0,
        help="Package price after holiday/weekend and night multipliers (BR-15).",
    )
    peak_included_km_snapshot = fields.Float(string="Included km (Snapshot)", default=0.0)
    peak_included_hours_snapshot = fields.Float(string="Included Hours (Snapshot)", default=0.0)
    peak_extra_km_price_snapshot = fields.Monetary(
        string="Extra km Price (Snapshot)",
        currency_field="currency_id",
        default=0.0,
    )
    peak_extra_hour_price_snapshot = fields.Monetary(
        string="Extra Hour Price (Snapshot)",
        currency_field="currency_id",
        default=0.0,
    )
    peak_holiday_rate_snapshot = fields.Float(string="Holiday Rate (Snapshot)", default=1.0)
    peak_night_rate_snapshot = fields.Float(string="Night Rate (Snapshot)", default=1.0)
    peak_deposit_percent_snapshot = fields.Float(
        string="Deposit % (Snapshot)",
        default=DEFAULT_DEPOSIT_PERCENT,
    )
    peak_toll_note_snapshot = fields.Text(string="Toll Note (Snapshot)")

    # Deposit confirmation, cancellation/refund & linked trip
    peak_trip_id = fields.Many2one(
        "fleet.trip",
        string="Linked Fleet Trip",
        readonly=True,
        copy=False,
        ondelete="set null",
    )
    peak_trip_count = fields.Integer(
        string="Trip Count",
        compute="_compute_peak_trip_count",
    )
    peak_deposit_state = fields.Selection(
        [
            ("unpaid", "Unpaid"),
            ("deposited", "Deposited"),
            ("cancelled", "Cancelled"),
        ],
        string="Deposit Status",
        default="unpaid",
        readonly=True,
        copy=False,
        tracking=True,
    )
    peak_deposit_amount = fields.Monetary(
        string="Deposit Amount",
        currency_field="currency_id",
        default=0.0,
        copy=False,
    )
    peak_confirmed_deposit_at = fields.Datetime(
        string="Deposit Confirmed At",
        readonly=True,
        copy=False,
    )
    peak_refund_amount = fields.Monetary(
        string="Refund Amount",
        currency_field="currency_id",
        default=0.0,
        readonly=True,
        copy=False,
    )
    peak_cancel_reason = fields.Char(string="Cancellation Reason", copy=False)

    @api.depends("peak_trip_id")
    def _compute_peak_trip_count(self):
        for order in self:
            order.peak_trip_count = 1 if order.peak_trip_id else 0

    @api.model
    def _compute_contract_price(
        self,
        base_price,
        holiday_rate=1.0,
        night_rate=1.0,
        is_holiday_or_weekend=False,
        is_night=False,
    ):
        price = float(base_price or 0.0)
        if is_holiday_or_weekend and holiday_rate:
            price *= float(holiday_rate)
        if is_night and night_rate:
            price *= float(night_rate)
        return round(price, 2)

    @api.model
    def _get_or_create_charter_service_product(self):
        Product = self.env["product.product"].sudo()
        product = Product.search(
            [("default_code", "=", "PEAK-CHARTER-SVC"), ("type", "=", "service")],
            limit=1,
        )
        if not product:
            product = Product.create({
                "name": "PEAK Charter Transport Service",
                "default_code": "PEAK-CHARTER-SVC",
                "type": "service",
                "list_price": 0.0,
            })
        return product

    @api.model
    def create_booking_quotation(
        self,
        partner_id,
        route_pricing_id=None,
        route_code=None,
        seat_capacity=None,
        seat_type=None,
        start_datetime=None,
        start_dt=None,
        end_datetime=None,
        end_dt=None,
        pickup_location=None,
        pickup_address=None,
        dropoff_location=None,
        trip_type="round_trip",
        opportunity_id=None,
        is_holiday_or_weekend=False,
        is_night=False,
        referral_mode="direct",
        note=None,
    ):
        """Create a draft sale.order with BR-15 snapshot & 30% prepayment (PEAK-17.1 / PEAK-16.3)."""
        Pricing = self.env["fleet.route.pricing"]
        pricing = False
        if route_pricing_id:
            if isinstance(route_pricing_id, models.BaseModel):
                pricing = route_pricing_id
            else:
                pricing = Pricing.browse(int(route_pricing_id))
        else:
            seat = seat_capacity or seat_type
            if route_code and seat:
                pricing = Pricing.search(
                    [("route_code", "=", route_code), ("seat_capacity", "=", str(seat))],
                    limit=1,
                )
        if not pricing or not pricing.exists():
            raise ValidationError(
                _("No matching route pricing found for route=%s, seat=%s.")
                % (route_code or route_pricing_id, seat_capacity or seat_type)
            )

        partner_rec_id = partner_id.id if isinstance(partner_id, models.BaseModel) else int(partner_id)
        start_val = start_datetime or start_dt
        end_val = end_datetime or end_dt
        pickup_val = pickup_location or pickup_address
        if start_val and end_val and fields.Datetime.to_datetime(end_val) <= fields.Datetime.to_datetime(start_val):
            raise ValidationError(_("Trip end datetime must be after start datetime."))

        contract_price = self._compute_contract_price(
            pricing.base_price,
            holiday_rate=pricing.holiday_rate,
            night_rate=pricing.night_rate,
            is_holiday_or_weekend=is_holiday_or_weekend,
            is_night=is_night,
        )
        service_product = self._get_or_create_charter_service_product()
        line_name = f"{pricing.route_name} ({pricing.seat_capacity} seats)"
        order_vals = {
            "partner_id": partner_rec_id,
            "peak_route_pricing_id": pricing.id,
            "peak_seat_class": pricing.seat_capacity,
            "peak_start_datetime": start_val,
            "peak_end_datetime": end_val,
            "peak_pickup_location": pickup_val,
            "peak_dropoff_location": dropoff_location or pricing.route_name,
            "peak_trip_type": trip_type or "round_trip",
            "peak_is_holiday_or_weekend": bool(is_holiday_or_weekend),
            "peak_is_night": bool(is_night),
            "peak_referral_mode": referral_mode or "direct",
            "prepayment_percent": round((pricing.deposit_percent or DEFAULT_DEPOSIT_PERCENT) / 100.0, 4),
            "order_line": [(0, 0, {
                "product_id": service_product.id,
                "name": line_name,
                "product_uom_qty": 1.0,
                "price_unit": contract_price,
            })],
        }
        if opportunity_id:
            order_vals["opportunity_id"] = (
                opportunity_id.id if isinstance(opportunity_id, models.BaseModel) else int(opportunity_id)
            )
        if note:
            order_vals["note"] = note
        return self.create(order_vals)

    @api.model_create_multi
    def create(self, vals_list):
        Pricing = self.env["fleet.route.pricing"]
        for vals in vals_list:
            if vals.get("peak_route_pricing_id"):
                pricing = Pricing.browse(vals["peak_route_pricing_id"])
                if pricing.exists():
                    snapshot_vals = self._prepare_peak_snapshot_vals(
                        pricing,
                        is_holiday_or_weekend=bool(vals.get("peak_is_holiday_or_weekend")),
                        is_night=bool(vals.get("peak_is_night")),
                    )
                    explicit_seat = vals.get("peak_seat_class")
                    vals.update(snapshot_vals)
                    if explicit_seat:
                        vals["peak_seat_class"] = explicit_seat
                    if not vals.get("order_line"):
                        service_product = self._get_or_create_charter_service_product()
                        vals["order_line"] = [(0, 0, {
                            "product_id": service_product.id,
                            "name": f"{pricing.route_name} ({pricing.seat_capacity} seats)",
                            "product_uom_qty": 1.0,
                            "price_unit": snapshot_vals["peak_contract_price_snapshot"],
                        })]
        return super().create(vals_list)

    def _find_charter_order_line(self):
        """Return the single charter service order_line synced with PEAK pricing snapshot."""
        self.ensure_one()
        product_lines = self.order_line.filtered(lambda line: not line.display_type)
        charter_lines = product_lines.filtered(
            lambda line: line.product_id.default_code
            in ("PEAK-CHARTER-SVC", "PEAK_CHARTER_SERVICE")
        )
        if len(charter_lines) == 1:
            return charter_lines
        if (
            not charter_lines
            and len(product_lines) == 1
            and product_lines.product_id.type == "service"
        ):
            return product_lines
        return self.env["sale.order.line"]

    def _sync_charter_order_line(self, contract_price, line_name=None, update_name=False):
        """Keep draft/sent charter order_line price_unit aligned with snapshot price."""
        self.ensure_one()
        if (
            self.state not in ("draft", "sent")
            or self.peak_deposit_state != "unpaid"
            or contract_price <= 0
        ):
            return
        line = self._find_charter_order_line()
        if line:
            line_vals = {}
            if round(line.price_unit or 0.0, 2) != round(contract_price, 2):
                line_vals["price_unit"] = contract_price
            if update_name and line_name and line.name != line_name:
                line_vals["name"] = line_name
            if line_vals:
                line.write(line_vals)
        elif not self.order_line.filtered(lambda l: not l.display_type):
            service_product = self._get_or_create_charter_service_product()
            self.env["sale.order.line"].create({
                "order_id": self.id,
                "product_id": service_product.id,
                "name": line_name or service_product.name,
                "product_uom_qty": 1.0,
                "price_unit": contract_price,
            })

    def _check_deposited_locked_fields(self, vals):
        """Block server-side mutations of core booking/deposit fields once deposited."""
        locked_fields = {
            "peak_route_pricing_id",
            "peak_is_holiday_or_weekend",
            "peak_is_night",
            "peak_seat_class",
            "peak_start_datetime",
            "peak_end_datetime",
            "peak_deposit_amount",
        }
        present = locked_fields & set(vals)
        if not present:
            return
        deposited_orders = self.filtered(lambda o: o.peak_deposit_state == "deposited")
        if not deposited_orders:
            return
        for order in deposited_orders:
            changed = []
            for fname in present:
                new_val = vals[fname]
                if fname == "peak_route_pricing_id":
                    if order.peak_route_pricing_id.id != (new_val or False):
                        changed.append(fname)
                elif fname in ("peak_is_holiday_or_weekend", "peak_is_night"):
                    if bool(order[fname]) != bool(new_val):
                        changed.append(fname)
                elif fname == "peak_seat_class":
                    if (order.peak_seat_class or False) != (new_val or False):
                        changed.append(fname)
                elif fname in ("peak_start_datetime", "peak_end_datetime"):
                    if order[fname] != fields.Datetime.to_datetime(new_val):
                        changed.append(fname)
                elif fname == "peak_deposit_amount":
                    if round(order.peak_deposit_amount or 0.0, 2) != round(
                        float(new_val or 0.0), 2
                    ):
                        changed.append(fname)
            if changed:
                raise UserError(
                    _(
                        "Booking details (%s) cannot be modified after the deposit has been confirmed."
                    )
                    % (", ".join(sorted(changed)),)
                )

    def write(self, vals):
        self._check_deposited_locked_fields(vals)

        pricing_keys = {"peak_route_pricing_id", "peak_is_holiday_or_weekend", "peak_is_night"}
        if not (pricing_keys & set(vals)):
            return super().write(vals)

        res = True
        sync_order_line = "order_line" not in vals
        for order in self:
            order_vals = dict(vals)
            new_pricing_id = (
                order_vals["peak_route_pricing_id"]
                if "peak_route_pricing_id" in order_vals
                else order.peak_route_pricing_id.id
            )
            is_holiday = (
                bool(order_vals["peak_is_holiday_or_weekend"])
                if "peak_is_holiday_or_weekend" in order_vals
                else order.peak_is_holiday_or_weekend
            )
            is_night = (
                bool(order_vals["peak_is_night"])
                if "peak_is_night" in order_vals
                else order.peak_is_night
            )
            line_name = None
            route_changed = False
            if "peak_route_pricing_id" in order_vals:
                if new_pricing_id:
                    pricing = self.env["fleet.route.pricing"].browse(new_pricing_id)
                    if pricing.exists():
                        route_changed = order.peak_route_pricing_id.id != pricing.id
                        explicit_seat = order_vals.get("peak_seat_class")
                        order_vals.update(
                            order._prepare_peak_snapshot_vals(
                                pricing,
                                is_holiday_or_weekend=is_holiday,
                                is_night=is_night,
                            )
                        )
                        if explicit_seat:
                            order_vals["peak_seat_class"] = explicit_seat
                        line_name = f"{pricing.route_name} ({pricing.seat_capacity} seats)"
                else:
                    order_vals.update(order._empty_peak_snapshot_vals())
            elif order.peak_base_price_snapshot > 0:
                contract_price = order._compute_contract_price(
                    order.peak_base_price_snapshot,
                    holiday_rate=order.peak_holiday_rate_snapshot,
                    night_rate=order.peak_night_rate_snapshot,
                    is_holiday_or_weekend=is_holiday,
                    is_night=is_night,
                )
                deposit_pct = order.peak_deposit_percent_snapshot or DEFAULT_DEPOSIT_PERCENT
                order_vals["peak_contract_price_snapshot"] = contract_price
                order_vals["peak_deposit_amount"] = round(contract_price * (deposit_pct / 100.0), 2)
                order_vals["prepayment_percent"] = round(deposit_pct / 100.0, 4)

            res = super(SaleOrderPeakExt, order).write(order_vals) and res
            if (
                sync_order_line
                and "peak_contract_price_snapshot" in order_vals
                and order_vals["peak_contract_price_snapshot"] > 0
            ):
                order._sync_charter_order_line(
                    order_vals["peak_contract_price_snapshot"],
                    line_name=line_name,
                    update_name=route_changed,
                )
        return res

    @api.onchange("peak_route_pricing_id", "peak_is_holiday_or_weekend", "peak_is_night")
    def _onchange_peak_route_pricing_id(self):
        for order in self:
            if order.peak_route_pricing_id:
                snapshot = order._prepare_peak_snapshot_vals(
                    order.peak_route_pricing_id,
                    is_holiday_or_weekend=order.peak_is_holiday_or_weekend,
                    is_night=order.peak_is_night,
                )
                order.update(snapshot)
                if order.state in ("draft", "sent") and order.peak_deposit_state == "unpaid":
                    line = order._find_charter_order_line()
                    if line:
                        line.price_unit = snapshot["peak_contract_price_snapshot"]
            else:
                order.update(order._empty_peak_snapshot_vals())

    @api.constrains("peak_start_datetime", "peak_end_datetime")
    def _check_peak_trip_dates(self):
        for order in self:
            if (
                order.peak_start_datetime
                and order.peak_end_datetime
                and order.peak_end_datetime <= order.peak_start_datetime
            ):
                raise ValidationError(_("Trip end datetime must be after start datetime."))

    def _prepare_peak_snapshot_vals(
        self, pricing, is_holiday_or_weekend=False, is_night=False
    ):
        """Map fleet.route.pricing snapshot values onto sale.order fields (BR-15)."""
        raw = dict(pricing.get_trip_snapshot_vals())
        source_id = raw.pop("route_pricing_id", False)
        deposit_percent = raw.get("deposit_percent_snapshot", DEFAULT_DEPOSIT_PERCENT)
        base_price = raw.get("base_price_snapshot", 0.0)
        holiday_rate = raw.get("holiday_rate_snapshot", 1.0)
        night_rate = raw.get("night_rate_snapshot", 1.0)
        contract_price = self._compute_contract_price(
            base_price,
            holiday_rate=holiday_rate,
            night_rate=night_rate,
            is_holiday_or_weekend=is_holiday_or_weekend,
            is_night=is_night,
        )
        return {
            "peak_route_pricing_id": source_id,
            "peak_route_pricing_ref_id": source_id or 0,
            "peak_pricing_snapshot_at": fields.Datetime.now(),
            "peak_seat_class": raw.get("seat_capacity_snapshot"),
            "peak_route_code_snapshot": raw.get("route_code_snapshot"),
            "peak_route_name_snapshot": raw.get("route_name_snapshot"),
            "peak_seat_capacity_snapshot": raw.get("seat_capacity_snapshot"),
            "peak_base_price_snapshot": base_price,
            "peak_contract_price_snapshot": contract_price,
            "peak_included_km_snapshot": raw.get("included_km_snapshot", 0.0),
            "peak_included_hours_snapshot": raw.get("included_hours_snapshot", 0.0),
            "peak_extra_km_price_snapshot": raw.get("extra_km_price_snapshot", 0.0),
            "peak_extra_hour_price_snapshot": raw.get("extra_hour_price_snapshot", 0.0),
            "peak_holiday_rate_snapshot": holiday_rate,
            "peak_night_rate_snapshot": night_rate,
            "peak_deposit_percent_snapshot": deposit_percent,
            "peak_toll_note_snapshot": raw.get("toll_note_snapshot"),
            "peak_deposit_amount": round(contract_price * (deposit_percent / 100.0), 2),
            "prepayment_percent": round(deposit_percent / 100.0, 4),
        }

    def _empty_peak_snapshot_vals(self):
        return {
            "peak_route_pricing_ref_id": 0,
            "peak_pricing_snapshot_at": False,
            "peak_route_code_snapshot": False,
            "peak_route_name_snapshot": False,
            "peak_seat_capacity_snapshot": False,
            "peak_base_price_snapshot": 0.0,
            "peak_contract_price_snapshot": 0.0,
            "peak_included_km_snapshot": 0.0,
            "peak_included_hours_snapshot": 0.0,
            "peak_extra_km_price_snapshot": 0.0,
            "peak_extra_hour_price_snapshot": 0.0,
            "peak_holiday_rate_snapshot": 1.0,
            "peak_night_rate_snapshot": 1.0,
            "peak_deposit_percent_snapshot": DEFAULT_DEPOSIT_PERCENT,
            "peak_toll_note_snapshot": False,
            "peak_deposit_amount": 0.0,
            "prepayment_percent": round(DEFAULT_DEPOSIT_PERCENT / 100.0, 4),
        }

    def _check_sales_or_manager_access(self):
        """Server-side RBAC guard for Sales/Manager deposit operations (PEAK-17.2)."""
        if self.env.su:
            return
        user = self.env.user
        if not (
            user.has_group("peak_fleet_ai.group_peak_fleet_sales")
            or user.has_group("peak_fleet_ai.group_peak_fleet_manager")
        ):
            raise AccessError(
                _("Only PEAK Fleet Sales or Manager users can perform deposit confirmation or cancellation.")
            )

    def _prepare_trip_vals_from_order(self, confirmed_at):
        """Copy BR-15 immutable snapshot pricing from sale.order to new fleet.trip."""
        self.ensure_one()
        deposit_amount = self._compute_effective_deposit_amount()
        # BR-14.2: prioritize upgraded peak_seat_class over original pricing seat class.
        effective_seat_class = self.peak_seat_class or self.peak_seat_capacity_snapshot
        effective_base = self.peak_contract_price_snapshot or self.peak_base_price_snapshot
        return {
            "sale_order_id": self.id,
            "partner_id": self.partner_id.id,
            "route_pricing_id": self.peak_route_pricing_id.id or False,
            "route_pricing_ref_id": self.peak_route_pricing_ref_id or self.peak_route_pricing_id.id or 0,
            "pricing_snapshot_at": self.peak_pricing_snapshot_at or confirmed_at,
            "start_datetime": self.peak_start_datetime,
            "end_datetime": self.peak_end_datetime,
            "pickup_location": self.peak_pickup_location,
            "dropoff_location": self.peak_dropoff_location,
            "trip_type": self.peak_trip_type or "round_trip",
            "referral_mode": self.peak_referral_mode or "direct",
            "referrer_id": self.peak_referrer_id.id or False,
            "outbound_cost": self.peak_outbound_cost or 0.0,
            "state": "waiting_dispatch",
            "confirmed_deposit_at": confirmed_at,
            "deposit_amount": deposit_amount,
            "route_code_snapshot": self.peak_route_code_snapshot,
            "route_name_snapshot": self.peak_route_name_snapshot,
            "seat_capacity_snapshot": effective_seat_class,
            "currency_id": self.currency_id.id,
            "base_price_snapshot": effective_base,
            "included_km_snapshot": self.peak_included_km_snapshot,
            "included_hours_snapshot": self.peak_included_hours_snapshot,
            "extra_km_price_snapshot": self.peak_extra_km_price_snapshot,
            "extra_hour_price_snapshot": self.peak_extra_hour_price_snapshot,
            "holiday_rate_snapshot": self.peak_holiday_rate_snapshot or 1.0,
            "night_rate_snapshot": self.peak_night_rate_snapshot or 1.0,
            "deposit_percent_snapshot": self.peak_deposit_percent_snapshot or DEFAULT_DEPOSIT_PERCENT,
            "toll_note_snapshot": self.peak_toll_note_snapshot,
        }

    def _compute_effective_deposit_amount(self):
        self.ensure_one()
        if self.peak_deposit_amount > 0:
            return self.peak_deposit_amount
        base = self.peak_contract_price_snapshot or self.peak_base_price_snapshot or self.amount_total
        pct = self.peak_deposit_percent_snapshot or DEFAULT_DEPOSIT_PERCENT
        return round(base * (pct / 100.0), 2)

    @api.model
    def _get_quota_lock_key(self, seat_class):
        return f"peak_quota:{seat_class}"

    def _get_available_vehicle_ids(self, env, seat_class):
        """Return (available_ids, locked_ids) for active vehicles in seat_class (BR-14.3)."""
        Vehicle = env["fleet.vehicle"].sudo()
        all_class = Vehicle.search([("peak_seat_class", "=", seat_class)])
        if not all_class:
            return set(), set()

        locked_ids = set()
        if "peak_maintenance_locked" in Vehicle._fields:
            locked_ids.update(all_class.filtered("peak_maintenance_locked").ids)

        if "maintenance.request" in env:
            Maint = env["maintenance.request"].sudo()
            if "vehicle_id" in Maint._fields:
                if hasattr(Maint, "_get_open_locked_vehicle_ids"):
                    locked_ids.update(Maint._get_open_locked_vehicle_ids(all_class.ids))
                else:
                    open_reqs = Maint.search([
                        ("vehicle_id", "in", all_class.ids),
                        ("close_date", "=", False),
                        ("state", "not in", ("done", "cancelled")),
                    ]).filtered(
                        lambda req: req._is_open_vehicle_lock()
                        if hasattr(req, "_is_open_vehicle_lock")
                        else not (req.stage_id and req.stage_id.fold)
                    )
                    if open_reqs:
                        locked_ids.update(open_reqs.mapped("vehicle_id").ids)

        avail_ids = set(all_class.ids) - locked_ids
        return avail_ids, locked_ids

    def _count_available_vehicles(self, env, seat_class):
        """Count active vehicles in seat_class excluding maintenance-locked vehicles (BR-14.3)."""
        avail_ids, _locked_ids = self._get_available_vehicle_ids(env, seat_class)
        return len(avail_ids)

    def _get_active_quota_trip_ids(self, env, seat_class, start_dt, end_dt, buffer_minutes):
        Trip = env["fleet.trip"].sudo()
        buffer_delta = timedelta(minutes=buffer_minutes)
        rec_start = _to_aware_utc(start_dt)
        rec_end_buf = _to_aware_utc(end_dt) + buffer_delta
        rec_start_naive = (rec_start - buffer_delta).replace(tzinfo=None)
        rec_end_buf_naive = rec_end_buf.replace(tzinfo=None)

        candidates = Trip.search([
            ("seat_capacity_snapshot", "=", seat_class),
            ("state", "in", QUOTA_ACTIVE_STATES),
            ("referral_mode", "!=", "outbound_partner"),
            ("start_datetime", "<", rec_end_buf_naive),
            ("end_datetime", ">", rec_start_naive),
        ])
        active_ids = set()
        for trip in candidates:
            t_start = _to_aware_utc(trip.start_datetime)
            t_end_buf = _to_aware_utc(trip.end_datetime) + buffer_delta
            if t_start < rec_end_buf and t_end_buf > rec_start:
                active_ids.add(trip.id)
        return active_ids

    def _get_available_quota(self, seat_class, start_dt, end_dt):
        """Return (remaining, active_count, total_vehicles) for seat_class in window.

        Odoo 20 cursors use REPEATABLE READ. After acquiring pg_advisory_xact_lock
        on self.env.cr, a separate short-lived cursor opened AFTER the lock sees
        commits made by any prior lock holder (both new/promoted trips and newly
        maintenance-locked or archived vehicles) while still respecting uncommitted
        changes made inside self.env (e.g. same-tx cancellations or TransactionCase).
        """
        buffer_minutes = self.env["fleet.trip"].sudo()._get_turnaround_buffer_minutes()
        cur_avail_veh_ids, cur_locked_veh_ids = self._get_available_vehicle_ids(
            self.env, seat_class
        )
        current_active_ids = self._get_active_quota_trip_ids(
            self.env, seat_class, start_dt, end_dt, buffer_minutes
        )

        with self.env.registry.cursor() as check_cr:
            check_env = api.Environment(check_cr, self.env.uid, {})
            comm_avail_veh_ids, comm_locked_veh_ids = self._get_available_vehicle_ids(
                check_env, seat_class
            )
            comm_invalid_veh_ids = set()
            if cur_avail_veh_ids:
                cur_in_comm = (
                    check_env["fleet.vehicle"]
                    .sudo()
                    .with_context(active_test=False)
                    .browse(list(cur_avail_veh_ids))
                    .exists()
                )
                comm_invalid_veh_ids = set(
                    cur_in_comm.filtered(
                        lambda v: not v.active or v.peak_seat_class != seat_class
                    ).ids
                )
            committed_active_ids = self._get_active_quota_trip_ids(
                check_env, seat_class, start_dt, end_dt, buffer_minutes
            )

        # Combine vehicle pool: drop vehicles locked/archived by other committed txs,
        # and include newly committed vehicles not yet visible in self.env's snapshot.
        extra_comm_veh_ids = comm_avail_veh_ids - cur_avail_veh_ids - cur_locked_veh_ids
        if extra_comm_veh_ids:
            existing_in_cur = set(
                self.env["fleet.vehicle"]
                .sudo()
                .with_context(active_test=False)
                .browse(list(extra_comm_veh_ids))
                .exists()
                .ids
            )
            extra_comm_veh_ids -= existing_in_cur
        effective_veh_ids = (
            cur_avail_veh_ids - comm_locked_veh_ids - comm_invalid_veh_ids
        ) | extra_comm_veh_ids
        total_vehicles = len(effective_veh_ids)

        # Only exclude committed trips that THIS transaction explicitly modified/released
        # (prevents missing an existing draft trip that another tx concurrently confirmed).
        extra_committed_ids = committed_active_ids - current_active_ids
        if extra_committed_ids:
            modified_in_current_tx = self.env.cr.precommit.data.get(
                "peak_quota_modified_trip_ids", set()
            )
            extra_committed_ids -= modified_in_current_tx

        active_count = len(current_active_ids | extra_committed_ids)
        remaining = total_vehicles - active_count
        return remaining, active_count, total_vehicles

    def _acquire_quota_lock(self, seat_class):
        """Serialize deposit confirmation per vehicle seat class (BR-14)."""
        lock_key = self._get_quota_lock_key(seat_class)
        self.env.cr.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [lock_key])

    def action_confirm_deposit(self):
        """Confirm manual deposit, lock seat-class quota (BR-14), and create fleet.trip."""
        self._check_sales_or_manager_access()
        for order in self:
            if order.state == "cancel":
                raise UserError(_("Cannot confirm deposit on a cancelled order."))
            if order.peak_deposit_state != "unpaid":
                raise UserError(_("Deposit can only be confirmed for unpaid orders."))
            seat_class = order.peak_seat_class or order.peak_seat_capacity_snapshot
            if not seat_class:
                raise UserError(_("Please select a vehicle seat class before confirming deposit."))
            if not order.peak_start_datetime or not order.peak_end_datetime:
                raise UserError(
                    _("Please set trip start and end datetimes before confirming deposit.")
                )
            if order.peak_end_datetime <= order.peak_start_datetime:
                raise ValidationError(_("Trip end datetime must be after start datetime."))

            is_outbound = order.peak_referral_mode == "outbound_partner"
            if not is_outbound:
                order._acquire_quota_lock(seat_class)
                remaining, active_count, total_vehicles = order._get_available_quota(
                    seat_class, order.peak_start_datetime, order.peak_end_datetime
                )
                if remaining <= 0:
                    raise UserError(
                        _(
                            "No remaining quota for %(seat)s-seat vehicles "
                            "(%(active)s/%(total)s slots occupied). "
                            "Please upgrade to a larger class or switch Source Mode to Outbound Partner."
                        )
                        % {
                            "seat": seat_class,
                            "active": active_count,
                            "total": total_vehicles,
                        }
                    )

            if order.state in ("draft", "sent"):
                order.action_confirm()

            confirmed_at = fields.Datetime.now()
            deposit_amount = order._compute_effective_deposit_amount()
            trip_vals = order._prepare_trip_vals_from_order(confirmed_at)
            trip = self.env["fleet.trip"].create(trip_vals)

            deposit_pct = order.peak_deposit_percent_snapshot or DEFAULT_DEPOSIT_PERCENT
            order.write({
                "peak_trip_id": trip.id,
                "peak_deposit_state": "deposited",
                "peak_deposit_amount": deposit_amount,
                "peak_confirmed_deposit_at": confirmed_at,
                "peak_refund_amount": 0.0,
                "prepayment_percent": round(deposit_pct / 100.0, 4),
            })

            msg = _(
                "Deposit confirmed (%(amount).0f %(cur)s). "
                "Created trip %(trip)s (seat class: %(seat)s, mode: %(mode)s) waiting for dispatch."
            ) % {
                "amount": deposit_amount,
                "cur": order.currency_id.name or "",
                "trip": trip.name,
                "seat": trip.seat_capacity_snapshot or seat_class,
                "mode": trip.referral_mode,
            }
            order.message_post(body=msg)
            trip.message_post(body=msg)
            order._send_deposit_confirmation_email()
        return True

    def action_switch_to_outbound_partner(self):
        """Switch a deposited internal booking to outbound_partner and release quota immediately."""
        self._check_sales_or_manager_access()
        for order in self:
            if order.peak_deposit_state != "deposited":
                raise UserError(_("Only deposited bookings can be switched to an outbound partner."))
            if order.peak_referral_mode == "outbound_partner":
                continue
            trip = order.peak_trip_id
            if trip and trip.state in ("in_progress", "done"):
                raise UserError(
                    _("Cannot switch to Outbound Partner because trip %s is already %s.")
                    % (trip.name, trip.state)
                )
            order.write({"peak_referral_mode": "outbound_partner"})
            if trip and trip.state != "cancelled":
                trip_vals = {
                    "referral_mode": "outbound_partner",
                    "referrer_id": order.peak_referrer_id.id or False,
                    "outbound_cost": order.peak_outbound_cost or 0.0,
                }
                if trip.vehicle_id:
                    trip_vals["vehicle_id"] = False
                if trip.driver_employee_id:
                    trip_vals["driver_employee_id"] = False
                trip.write(trip_vals)
                trip.message_post(
                    body=_(
                        "Switched to Outbound Partner from %s. "
                        "Internal vehicle/driver assignment cleared and quota slot released."
                    )
                    % (order.name,)
                )
            order.message_post(
                body=_("Switched booking to Outbound Partner. Internal fleet quota slot released.")
            )
        return True

    def _send_peak_email_template(self, xmlid):
        self.ensure_one()
        template = self.env.ref(xmlid, raise_if_not_found=False)
        if not template or not self.partner_id.email:
            return False
        try:
            template.send_mail(self.id, force_send=False)
            return True
        except Exception as err:
            _logger.warning(
                "Could not queue email template %s for order %s: %s",
                xmlid,
                self.name,
                err,
            )
            return False

    def _send_deposit_confirmation_email(self):
        """Send deposit confirmation email with inherited standard PDF."""
        return self._send_peak_email_template("peak_fleet_ai.mail_template_deposit_confirmed")

    def _send_deposit_cancellation_email(self):
        """Send booking cancellation & refund breakdown email."""
        return self._send_peak_email_template("peak_fleet_ai.mail_template_deposit_cancelled")

    def compute_refund_amount(self, cancel_dt=None):
        """Deterministic 3-tier refund calculation (FR-04 / BR-04)."""
        self.ensure_one()
        return _calculate_tier_refund(
            self.peak_deposit_amount,
            self.peak_start_datetime,
            cancel_dt=cancel_dt,
        )

    def _perform_deposit_cancellation(self, cancel_dt=None, cancel_trip=True):
        """Shared internal cancellation logic for both sale.order and fleet.trip entrypoints."""
        self.ensure_one()
        refund_amount = self.compute_refund_amount(cancel_dt=cancel_dt)
        if cancel_trip and self.peak_trip_id and self.peak_trip_id.state != "cancelled":
            if self.peak_trip_id.state == "done":
                raise UserError(_("Completed trips cannot be cancelled."))
            self.peak_trip_id.with_context(_peak_from_sale_cancel=True).action_cancel()
            self.peak_trip_id.write({"refund_amount": refund_amount})

        self.write({
            "peak_deposit_state": "cancelled",
            "peak_refund_amount": refund_amount,
        })
        if self.state in ("draft", "sent", "sale"):
            self._action_cancel()

        msg = _(
            "Booking cancelled. Refund amount: %(refund).0f %(cur)s "
            "(deposit: %(deposit).0f %(cur)s). Quota slot released."
        ) % {
            "refund": refund_amount,
            "deposit": self.peak_deposit_amount,
            "cur": self.currency_id.name or "",
        }
        self.message_post(body=msg)
        if self.peak_trip_id:
            self.peak_trip_id.message_post(body=msg)
        self._send_deposit_cancellation_email()
        return refund_amount

    def action_cancel_deposit(self, cancel_dt=None):
        """Cancel deposited booking, calculate 3-tier refund, and free quota immediately."""
        self._check_sales_or_manager_access()
        for order in self:
            if order.peak_deposit_state != "deposited":
                raise UserError(_("Only deposited bookings can be cancelled for refund."))
            order._perform_deposit_cancellation(cancel_dt=cancel_dt, cancel_trip=True)
        return True

    def action_view_peak_trip(self):
        """Smart button action to open the linked fleet.trip record (PEAK-17.2)."""
        self.ensure_one()
        if not self.peak_trip_id:
            return False
        return {
            "type": "ir.actions.act_window",
            "name": _("Fleet Trip"),
            "res_model": "fleet.trip",
            "res_id": self.peak_trip_id.id,
            "view_mode": "form",
            "target": "current",
        }

    def action_print_booking_confirmation(self):
        """Print inherited standard Odoo Sale Order PDF with PEAK trip block (PEAK-17.5)."""
        self.ensure_one()
        return self.env.ref("sale.action_report_saleorder").report_action(self)


class FleetTripSaleCancelExt(models.Model):
    """Sync 3-tier refund & sale.order cancellation when cancelled from fleet.trip (PEAK-17.4)."""

    _inherit = "fleet.trip"

    _QUOTA_TRACKED_FIELDS = frozenset({
        "state",
        "referral_mode",
        "start_datetime",
        "end_datetime",
        "seat_capacity_snapshot",
    })

    def _mark_quota_modified_in_tx(self):
        if self.ids:
            self.env.cr.precommit.data.setdefault(
                "peak_quota_modified_trip_ids", set()
            ).update(self.ids)

    def write(self, vals):
        res = super().write(vals)
        if self._QUOTA_TRACKED_FIELDS & set(vals):
            self._mark_quota_modified_in_tx()
        return res

    def unlink(self):
        self._mark_quota_modified_in_tx()
        return super().unlink()

    def compute_refund_amount(self, cancel_dt=None):
        self.ensure_one()
        return _calculate_tier_refund(
            self.deposit_amount,
            self.start_datetime,
            cancel_dt=cancel_dt,
        )

    def action_cancel(self, cancel_dt=None):
        if self.env.context.get("_peak_from_sale_cancel"):
            return super().action_cancel()

        res = super().action_cancel()
        for trip in self:
            order = trip.sale_order_id.sudo() if trip.sale_order_id else False
            if order and order.peak_deposit_state == "deposited":
                refund_amount = order._perform_deposit_cancellation(
                    cancel_dt=cancel_dt,
                    cancel_trip=False,
                )
                trip.sudo().write({"refund_amount": refund_amount})
            elif trip.deposit_amount > 0 and trip.start_datetime:
                refund_amount = trip.compute_refund_amount(cancel_dt=cancel_dt)
                trip.write({"refund_amount": refund_amount})
        return res
