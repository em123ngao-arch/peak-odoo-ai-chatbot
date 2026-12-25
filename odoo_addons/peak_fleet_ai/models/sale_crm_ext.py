# -*- coding: utf-8 -*-
from datetime import timedelta, timezone
import logging

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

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

    @api.model_create_multi
    def create(self, vals_list):
        Pricing = self.env["fleet.route.pricing"]
        for vals in vals_list:
            if vals.get("peak_route_pricing_id"):
                pricing = Pricing.browse(vals["peak_route_pricing_id"])
                if pricing.exists():
                    vals.update(self._prepare_peak_snapshot_vals(pricing))
        return super().create(vals_list)

    def write(self, vals):
        if "peak_route_pricing_id" not in vals:
            return super().write(vals)
        changed = self.filtered(
            lambda o: o.peak_route_pricing_id.id != (vals["peak_route_pricing_id"] or False)
        )
        if any(order.peak_deposit_state == "deposited" for order in changed):
            raise UserError(
                _("Route price cannot be changed after the deposit has been confirmed.")
            )
        unchanged = self - changed
        result = True
        if unchanged:
            result = super(SaleOrderPeakExt, unchanged).write(vals)
        if changed:
            values = dict(vals)
            if values.get("peak_route_pricing_id"):
                pricing = self.env["fleet.route.pricing"].browse(values["peak_route_pricing_id"])
                if pricing.exists():
                    values.update(self._prepare_peak_snapshot_vals(pricing))
            else:
                values.update(self._empty_peak_snapshot_vals())
            result = super(SaleOrderPeakExt, changed).write(values) and result
        return result

    @api.onchange("peak_route_pricing_id")
    def _onchange_peak_route_pricing_id(self):
        for order in self:
            if order.peak_route_pricing_id:
                order.update(order._prepare_peak_snapshot_vals(order.peak_route_pricing_id))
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

    def _prepare_peak_snapshot_vals(self, pricing):
        """Map fleet.route.pricing snapshot values onto sale.order fields (BR-15)."""
        raw = dict(pricing.get_trip_snapshot_vals())
        source_id = raw.pop("route_pricing_id", False)
        deposit_percent = raw.get("deposit_percent_snapshot", DEFAULT_DEPOSIT_PERCENT)
        base_price = raw.get("base_price_snapshot", 0.0)
        return {
            "peak_route_pricing_id": source_id,
            "peak_route_pricing_ref_id": source_id or 0,
            "peak_pricing_snapshot_at": fields.Datetime.now(),
            "peak_seat_class": raw.get("seat_capacity_snapshot"),
            "peak_route_code_snapshot": raw.get("route_code_snapshot"),
            "peak_route_name_snapshot": raw.get("route_name_snapshot"),
            "peak_seat_capacity_snapshot": raw.get("seat_capacity_snapshot"),
            "peak_base_price_snapshot": base_price,
            "peak_included_km_snapshot": raw.get("included_km_snapshot", 0.0),
            "peak_included_hours_snapshot": raw.get("included_hours_snapshot", 0.0),
            "peak_extra_km_price_snapshot": raw.get("extra_km_price_snapshot", 0.0),
            "peak_extra_hour_price_snapshot": raw.get("extra_hour_price_snapshot", 0.0),
            "peak_holiday_rate_snapshot": raw.get("holiday_rate_snapshot", 1.0),
            "peak_night_rate_snapshot": raw.get("night_rate_snapshot", 1.0),
            "peak_deposit_percent_snapshot": deposit_percent,
            "peak_toll_note_snapshot": raw.get("toll_note_snapshot"),
            "peak_deposit_amount": round(base_price * (deposit_percent / 100.0), 2),
        }

    def _empty_peak_snapshot_vals(self):
        return {
            "peak_route_pricing_ref_id": 0,
            "peak_pricing_snapshot_at": False,
            "peak_route_code_snapshot": False,
            "peak_route_name_snapshot": False,
            "peak_seat_capacity_snapshot": False,
            "peak_base_price_snapshot": 0.0,
            "peak_included_km_snapshot": 0.0,
            "peak_included_hours_snapshot": 0.0,
            "peak_extra_km_price_snapshot": 0.0,
            "peak_extra_hour_price_snapshot": 0.0,
            "peak_holiday_rate_snapshot": 1.0,
            "peak_night_rate_snapshot": 1.0,
            "peak_deposit_percent_snapshot": DEFAULT_DEPOSIT_PERCENT,
            "peak_toll_note_snapshot": False,
            "peak_deposit_amount": 0.0,
        }

    def _prepare_trip_vals_from_order(self, confirmed_at):
        """Copy BR-15 immutable snapshot pricing from sale.order to new fleet.trip."""
        self.ensure_one()
        deposit_amount = self._compute_effective_deposit_amount()
        return {
            "sale_order_id": self.id,
            "partner_id": self.partner_id.id,
            "start_datetime": self.peak_start_datetime,
            "end_datetime": self.peak_end_datetime,
            "pickup_location": self.peak_pickup_location,
            "dropoff_location": self.peak_dropoff_location,
            "trip_type": self.peak_trip_type or "round_trip",
            "referral_mode": "direct",
            "state": "waiting_dispatch",
            "confirmed_deposit_at": confirmed_at,
            "deposit_amount": deposit_amount,
            "route_pricing_ref_id": self.peak_route_pricing_ref_id or 0,
            "pricing_snapshot_at": self.peak_pricing_snapshot_at or confirmed_at,
            "route_code_snapshot": self.peak_route_code_snapshot,
            "route_name_snapshot": self.peak_route_name_snapshot,
            "seat_capacity_snapshot": self.peak_seat_capacity_snapshot or self.peak_seat_class,
            "currency_id": self.currency_id.id,
            "base_price_snapshot": self.peak_base_price_snapshot,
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
        base = self.peak_base_price_snapshot or self.amount_total
        pct = self.peak_deposit_percent_snapshot or DEFAULT_DEPOSIT_PERCENT
        return round(base * (pct / 100.0), 2)

    @api.model
    def _get_quota_lock_key(self, seat_class):
        return f"peak_quota:{seat_class}"

    def _count_active_quota_trips(self, env, seat_class, start_dt, end_dt, buffer_minutes):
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
        active_count = 0
        for trip in candidates:
            t_start = _to_aware_utc(trip.start_datetime)
            t_end_buf = _to_aware_utc(trip.end_datetime) + buffer_delta
            if t_start < rec_end_buf and t_end_buf > rec_start:
                active_count += 1
        return active_count

    def _get_available_quota(self, seat_class, start_dt, end_dt):
        """Return (remaining, active_count, total_vehicles) for seat_class in window.

        Odoo 20 cursors use REPEATABLE READ. After acquiring pg_advisory_xact_lock
        on self.env.cr, a separate short-lived cursor sees commits made by a prior
        lock holder even if self.env.cr's MVCC snapshot started earlier.
        """
        Vehicle = self.env["fleet.vehicle"].sudo()
        buffer_minutes = self.env["fleet.trip"].sudo()._get_turnaround_buffer_minutes()

        domain_veh = [("peak_seat_class", "=", seat_class)]
        if "peak_maintenance_locked" in Vehicle._fields:
            domain_veh.append(("peak_maintenance_locked", "=", False))
        total_vehicles = Vehicle.search_count(domain_veh)

        # Count trips visible in current transaction (covers single-tx tests).
        active_current = self._count_active_quota_trips(
            self.env, seat_class, start_dt, end_dt, buffer_minutes
        )

        # Also count committed trips in a fresh snapshot opened AFTER the lock.
        active_committed = 0
        with self.env.registry.cursor() as check_cr:
            check_env = api.Environment(check_cr, self.env.uid, {})
            active_committed = self._count_active_quota_trips(
                check_env, seat_class, start_dt, end_dt, buffer_minutes
            )

        active_count = max(active_current, active_committed)
        remaining = total_vehicles - active_count
        return remaining, active_count, total_vehicles

    def _acquire_quota_lock(self, seat_class):
        """Serialize deposit confirmation per vehicle seat class (BR-14)."""
        lock_key = self._get_quota_lock_key(seat_class)
        self.env.cr.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [lock_key])

    def action_confirm_deposit(self):
        """Confirm manual deposit, lock seat-class quota (BR-14), and create fleet.trip."""
        for order in self:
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

            order._acquire_quota_lock(seat_class)
            remaining, active_count, total_vehicles = order._get_available_quota(
                seat_class, order.peak_start_datetime, order.peak_end_datetime
            )
            if remaining <= 0:
                raise UserError(
                    _(
                        "No remaining quota for %(seat)s-seat vehicles "
                        "(%(active)s/%(total)s slots occupied). "
                        "Please upgrade to a larger class or outsource to a partner fleet."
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

            order.write({
                "peak_trip_id": trip.id,
                "peak_deposit_state": "deposited",
                "peak_deposit_amount": deposit_amount,
                "peak_confirmed_deposit_at": confirmed_at,
                "peak_refund_amount": 0.0,
            })

            order.message_post(
                body=_(
                    "Deposit confirmed (%(amount).0f %(cur)s). "
                    "Created trip %(trip)s waiting for dispatch."
                )
                % {
                    "amount": deposit_amount,
                    "cur": order.currency_id.name or "",
                    "trip": trip.name,
                }
            )
            order._send_deposit_confirmation_email()
        return True

    def _send_deposit_confirmation_email(self):
        """Send deposit confirmation email with PDF attachment if template & mail exist."""
        self.ensure_one()
        template = self.env.ref(
            "peak_fleet_ai.mail_template_deposit_confirmed",
            raise_if_not_found=False,
        )
        if not template or not self.partner_id.email:
            return False
        try:
            template.send_mail(self.id, force_send=False)
            return True
        except Exception as err:
            _logger.warning(
                "Could not queue deposit confirmation email for order %s: %s",
                self.name,
                err,
            )
            return False

    def compute_refund_amount(self, cancel_dt=None):
        """Deterministic 3-tier refund calculation (FR-04).

        - >= 7 days (168h) before departure: 100% of deposit
        - >= 48h and < 7 days before departure: 50% of deposit
        - < 48h before departure: 0% of deposit
        """
        self.ensure_one()
        if not self.peak_start_datetime or self.peak_deposit_amount <= 0:
            return 0.0
        now_utc = _to_aware_utc(cancel_dt or fields.Datetime.now())
        start_utc = _to_aware_utc(self.peak_start_datetime)
        hours_before = (start_utc - now_utc).total_seconds() / 3600.0
        if hours_before >= REFUND_FULL_HOURS:
            return round(self.peak_deposit_amount, 2)
        if hours_before >= REFUND_HALF_HOURS:
            return round(self.peak_deposit_amount * 0.5, 2)
        return 0.0

    def action_cancel_deposit(self, cancel_dt=None):
        """Cancel deposited booking, calculate 3-tier refund, and free quota immediately."""
        for order in self:
            if order.peak_deposit_state != "deposited":
                raise UserError(_("Only deposited bookings can be cancelled for refund."))
            refund_amount = order.compute_refund_amount(cancel_dt=cancel_dt)
            if order.peak_trip_id and order.peak_trip_id.state != "cancelled":
                if order.peak_trip_id.state == "done":
                    raise UserError(_("Completed trips cannot be cancelled."))
                order.peak_trip_id.write({
                    "state": "cancelled",
                    "refund_amount": refund_amount,
                })
            order.write({
                "peak_deposit_state": "cancelled",
                "peak_refund_amount": refund_amount,
            })
            order.message_post(
                body=_(
                    "Booking cancelled. Refund amount: %(refund).0f %(cur)s "
                    "(deposit: %(deposit).0f %(cur)s). Quota slot released."
                )
                % {
                    "refund": refund_amount,
                    "deposit": order.peak_deposit_amount,
                    "cur": order.currency_id.name or "",
                }
            )
        return True

    def action_print_booking_confirmation(self):
        self.ensure_one()
        return self.env.ref("peak_fleet_ai.action_report_trip_dispatch").report_action(self)
