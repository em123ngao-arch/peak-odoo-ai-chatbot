# -*- coding: utf-8 -*-
from datetime import timedelta, timezone
import logging
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from psycopg2 import errors as pg_errors

from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)

DEFAULT_TURNAROUND_BUFFER_MINUTES = 60
BUFFER_PARAM_KEY = "peak_fleet_ai.turnaround_buffer_minutes"
VN_TZ_NAME = "Asia/Saigon"
ACTIVE_SCHEDULING_STATES = ("confirmed", "in_progress")
SEAT_CAPACITIES = [(str(size), f"{size} seats") for size in (4, 7, 16, 29, 45)]


def _get_zoneinfo(tz_name):
    """Return a timezone object for tz_name, falling back to UTC+7."""
    for candidate in (tz_name, VN_TZ_NAME):
        if not candidate:
            continue
        try:
            return ZoneInfo(candidate)
        except ZoneInfoNotFoundError:
            continue
    return timezone(timedelta(hours=7))


def _to_aware_utc(dt):
    """Normalize a naive/aware datetime from Odoo fields to aware UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _format_local_dt(dt, tz_name=VN_TZ_NAME):
    """Format an Odoo UTC datetime in local VN time for error messages."""
    local_dt = _to_aware_utc(dt).astimezone(_get_zoneinfo(tz_name))
    return local_dt.strftime("%d/%m/%Y %H:%M")


class FleetTrip(models.Model):
    """Core contract trip model with Snapshot Pricing and anti-overlap locks."""

    _name = "fleet.trip"
    _description = "PEAK Fleet Trip"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "start_datetime desc, id desc"

    name = fields.Char(
        string="Trip Code",
        required=True,
        copy=False,
        readonly=True,
        default="New",
        tracking=True,
    )
    sale_order_id = fields.Many2one(
        "sale.order",
        string="Sales Order",
        ondelete="set null",
        index=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        index=True,
        tracking=True,
    )
    vehicle_id = fields.Many2one(
        "fleet.vehicle",
        string="Vehicle",
        ondelete="restrict",
        index=True,
        tracking=True,
    )
    driver_employee_id = fields.Many2one(
        "hr.employee",
        string="Driver",
        ondelete="restrict",
        index=True,
        tracking=True,
    )
    start_datetime = fields.Datetime(
        string="Start Datetime",
        required=True,
        index=True,
        tracking=True,
    )
    end_datetime = fields.Datetime(
        string="End Datetime",
        required=True,
        index=True,
        tracking=True,
    )
    pickup_location = fields.Char(string="Pickup Location")
    dropoff_location = fields.Char(string="Drop-off Location")
    trip_type = fields.Selection(
        [
            ("one_way", "One Way"),
            ("round_trip", "Round Trip"),
        ],
        string="Trip Type",
        required=True,
        default="round_trip",
    )
    empty_return_available = fields.Boolean(
        string="Empty Return Available",
        default=False,
        help="Mark a one-way trip whose return leg can be offered as a shared ride.",
    )
    referral_mode = fields.Selection(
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
    referrer_id = fields.Many2one(
        "res.partner",
        string="Referrer / Partner Fleet",
        ondelete="set null",
    )
    commission_rate = fields.Float(string="Commission Rate (%)", default=0.0)
    outbound_cost = fields.Monetary(
        string="Outbound Partner Cost",
        currency_field="currency_id",
        default=0.0,
    )
    confirmed_deposit_at = fields.Datetime(
        string="Deposit Confirmed At",
        readonly=True,
        copy=False,
    )
    deposit_amount = fields.Monetary(
        string="Deposit Amount",
        currency_field="currency_id",
        default=0.0,
    )
    refund_amount = fields.Monetary(
        string="Refund Amount",
        currency_field="currency_id",
        default=0.0,
    )
    cash_collected = fields.Monetary(
        string="Cash Collected by Driver",
        currency_field="currency_id",
        default=0.0,
    )
    cash_reconciled = fields.Boolean(string="Cash Reconciled", default=False)
    start_odometer = fields.Float(string="Start Odometer (km)", default=0.0)
    end_odometer = fields.Float(string="End Odometer (km)", default=0.0)
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("waiting_dispatch", "Waiting Dispatch"),
            ("confirmed", "Confirmed"),
            ("in_progress", "In Progress"),
            ("done", "Done"),
            ("cancelled", "Cancelled"),
        ],
        string="Status",
        required=True,
        default="draft",
        index=True,
        tracking=True,
    )
    notes = fields.Text(string="Notes")

    # BR-15 Snapshot Pricing — link source pricing record + copy immutable snapshot fields.
    route_pricing_id = fields.Many2one(
        "fleet.route.pricing",
        string="Route Price",
        ondelete="set null",
        copy=False,
    )
    route_pricing_ref_id = fields.Integer(
        string="Source Pricing ID",
        readonly=True,
        copy=False,
        help="Tracks source fleet.route.pricing record ID (legacy & test compatibility).",
    )
    pricing_snapshot_at = fields.Datetime(
        string="Pricing Snapshot At",
        readonly=True,
        copy=False,
    )
    route_code_snapshot = fields.Char(string="Route Code (Snapshot)", copy=True)
    route_name_snapshot = fields.Char(string="Route Name (Snapshot)", copy=True)
    seat_capacity_snapshot = fields.Selection(
        SEAT_CAPACITIES,
        string="Seat Class (Snapshot)",
    )
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        required=True,
        default=lambda self: self.env.company.currency_id,
    )
    base_price_snapshot = fields.Monetary(
        string="Base Price (Snapshot)",
        currency_field="currency_id",
        default=0.0,
    )
    included_km_snapshot = fields.Float(string="Included km (Snapshot)", default=0.0)
    included_hours_snapshot = fields.Float(string="Included Hours (Snapshot)", default=0.0)
    extra_km_price_snapshot = fields.Monetary(
        string="Extra km Price (Snapshot)",
        currency_field="currency_id",
        default=0.0,
    )
    extra_hour_price_snapshot = fields.Monetary(
        string="Extra Hour Price (Snapshot)",
        currency_field="currency_id",
        default=0.0,
    )
    holiday_rate_snapshot = fields.Float(string="Holiday Rate (Snapshot)", default=1.0)
    night_rate_snapshot = fields.Float(string="Night Rate (Snapshot)", default=1.0)
    deposit_percent_snapshot = fields.Float(string="Deposit % (Snapshot)", default=30.0)
    toll_note_snapshot = fields.Text(string="Toll Note (Snapshot)")

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        Pricing = self.env["fleet.route.pricing"]
        for vals in vals_list:
            if not vals.get("name") or vals.get("name") == "New":
                vals["name"] = seq.next_by_code("fleet.trip") or "New"
            # Only auto-snapshot from master pricing when caller did not pass
            # an already-frozen BR-15 snapshot (e.g. from sale.order).
            if vals.get("route_pricing_id") and not vals.get("pricing_snapshot_at"):
                pricing = Pricing.browse(vals["route_pricing_id"])
                if pricing.exists():
                    snapshot = self._prepare_snapshot_vals(pricing)
                    for key, value in snapshot.items():
                        vals.setdefault(key, value)
        return super().create(vals_list)

    def write(self, vals):
        if "route_pricing_id" not in vals or "pricing_snapshot_at" in vals:
            return super().write(vals)
        changed = self.filtered(
            lambda trip: trip.route_pricing_id.id != (vals["route_pricing_id"] or False)
        )
        if any(trip.state not in ("draft", "waiting_dispatch") for trip in changed):
            raise UserError(_("Route price can only be changed before the trip is confirmed."))
        unchanged = self - changed
        result = True
        if unchanged:
            result = super(FleetTrip, unchanged).write(vals)
        if changed:
            values = dict(vals)
            if values.get("route_pricing_id"):
                pricing = self.env["fleet.route.pricing"].browse(values["route_pricing_id"])
                if pricing.exists():
                    values.update(self._prepare_snapshot_vals(pricing))
            else:
                values.update(self._empty_pricing_snapshot_vals())
            result = super(FleetTrip, changed).write(values) and result
        return result

    def _empty_pricing_snapshot_vals(self):
        return {
            "route_pricing_ref_id": 0,
            "pricing_snapshot_at": False,
            "route_code_snapshot": False,
            "route_name_snapshot": False,
            "seat_capacity_snapshot": False,
            "base_price_snapshot": 0.0,
            "included_km_snapshot": 0.0,
            "included_hours_snapshot": 0.0,
            "extra_km_price_snapshot": 0.0,
            "extra_hour_price_snapshot": 0.0,
            "holiday_rate_snapshot": 1.0,
            "night_rate_snapshot": 1.0,
            "deposit_percent_snapshot": 30.0,
            "toll_note_snapshot": False,
            "currency_id": self.env.company.currency_id.id,
        }

    @api.onchange("route_pricing_id")
    def _onchange_route_pricing_id(self):
        for trip in self:
            if trip.route_pricing_id:
                trip.update(trip._prepare_snapshot_vals(trip.route_pricing_id))
            else:
                trip.update(trip._empty_pricing_snapshot_vals())

    @api.model
    def _get_turnaround_buffer_minutes(self):
        try:
            minutes = self.env["ir.config_parameter"].sudo().get_int(
                BUFFER_PARAM_KEY, DEFAULT_TURNAROUND_BUFFER_MINUTES
            )
        except (TypeError, ValueError):
            _logger.warning(
                "Invalid %s value; falling back to %s minutes.",
                BUFFER_PARAM_KEY,
                DEFAULT_TURNAROUND_BUFFER_MINUTES,
            )
            return DEFAULT_TURNAROUND_BUFFER_MINUTES
        return max(0, minutes)

    def _prepare_snapshot_vals(self, pricing_record):
        """Extract immutable BR-15 snapshot fields from a PEAK-11 pricing record."""
        vals = dict(pricing_record.get_trip_snapshot_vals())
        source_id = vals.pop("route_pricing_id", False)
        if source_id:
            vals["route_pricing_ref_id"] = source_id
            if (
                "route_pricing_id" in self._fields
                and isinstance(pricing_record, models.BaseModel)
            ):
                vals["route_pricing_id"] = source_id
        vals["pricing_snapshot_at"] = fields.Datetime.now()
        return vals

    def apply_pricing_snapshot(self, pricing_record):
        """Copy pricing values from fleet.route.pricing onto this trip (BR-15)."""
        vals = self._prepare_snapshot_vals(pricing_record)
        self.write(vals)
        return True

    def _needs_internal_scheduling(self):
        self.ensure_one()
        return (
            self.state in ACTIVE_SCHEDULING_STATES
            and self.referral_mode != "outbound_partner"
        )

    @api.constrains("start_datetime", "end_datetime")
    def _check_trip_dates(self):
        for rec in self:
            if rec.start_datetime and rec.end_datetime and rec.end_datetime <= rec.start_datetime:
                raise ValidationError(_("End datetime must be after start datetime."))

    @api.constrains("start_odometer", "end_odometer", "state")
    def _check_odometer_values(self):
        for rec in self:
            if rec.start_odometer < 0 or rec.end_odometer < 0:
                raise ValidationError(_("Odometer values cannot be negative."))
            if (rec.end_odometer > 0 or rec.state == "done") and rec.end_odometer < rec.start_odometer:
                raise ValidationError(_("End odometer cannot be lower than start odometer."))

    @api.constrains(
        "vehicle_id",
        "driver_employee_id",
        "start_datetime",
        "end_datetime",
        "referral_mode",
        "state",
    )
    def _check_trip_scheduling(self):
        for rec in self:
            if not rec._needs_internal_scheduling():
                continue
            rec._validate_trip_scheduling()

    def _validate_trip_scheduling(self):
        """Enforce BR-01/BR-02 overlap, leave (VN timezone), license, and maintenance."""
        self.ensure_one()
        if self.end_datetime <= self.start_datetime:
            raise ValidationError(_("End datetime must be after start datetime."))
        if self.referral_mode == "outbound_partner":
            return
        if not self.vehicle_id or not self.driver_employee_id:
            raise ValidationError(
                _("Vehicle and driver are required for internal scheduled trips.")
            )
        self._check_resource_overlap()
        self._check_driver_leave()
        self._check_driver_license_expiry()
        self._check_vehicle_maintenance()

    def _check_resource_overlap(self):
        self.ensure_one()
        buffer_delta = timedelta(minutes=self._get_turnaround_buffer_minutes())
        rec_start = _to_aware_utc(self.start_datetime)
        rec_end_buf = _to_aware_utc(self.end_datetime) + buffer_delta
        rec_start_naive = rec_start.replace(tzinfo=None)
        rec_end_buf_naive = rec_end_buf.replace(tzinfo=None)

        domain = [
            ("id", "!=", self.id),
            ("state", "in", ACTIVE_SCHEDULING_STATES),
            ("referral_mode", "!=", "outbound_partner"),
            ("start_datetime", "<", rec_end_buf_naive),
            ("end_datetime", ">", rec_start_naive - buffer_delta),
            "|",
            ("vehicle_id", "=", self.vehicle_id.id),
            ("driver_employee_id", "=", self.driver_employee_id.id),
        ]
        conflicts = self.search(domain)
        for other in conflicts:
            other_start = _to_aware_utc(other.start_datetime)
            other_end_buf = _to_aware_utc(other.end_datetime) + buffer_delta
            if other_start < rec_end_buf and other_end_buf > rec_start:
                resources = []
                if other.vehicle_id == self.vehicle_id:
                    resources.append(_("vehicle %s") % (self.vehicle_id.display_name,))
                if other.driver_employee_id == self.driver_employee_id:
                    resources.append(_("driver %s") % (self.driver_employee_id.display_name,))
                raise ValidationError(
                    _(
                        "Schedule conflict on %(res)s with trip %(trip)s "
                        "(%(start)s - %(end)s UTC+7, including %(buf)s min turnaround buffer)."
                    )
                    % {
                        "res": ", ".join(resources),
                        "trip": other.name,
                        "start": _format_local_dt(other.start_datetime),
                        "end": _format_local_dt(other.end_datetime),
                        "buf": self._get_turnaround_buffer_minutes(),
                    }
                )

    def _check_driver_leave(self):
        self.ensure_one()
        if "hr.leave" not in self.env:
            return
        driver = self.driver_employee_id
        tz_name = driver.tz or self.env.user.tz or VN_TZ_NAME
        trip_start = _to_aware_utc(self.start_datetime)
        trip_end = _to_aware_utc(self.end_datetime)

        leaves = self.env["hr.leave"].sudo().search([
            ("employee_id", "=", driver.id),
            ("state", "=", "validate"),
        ])
        for leave in leaves:
            if not leave.date_from or not leave.date_to:
                continue
            leave_start = _to_aware_utc(leave.date_from)
            leave_end = _to_aware_utc(leave.date_to)
            if leave_start < trip_end and leave_end > trip_start:
                raise ValidationError(
                    _(
                        "Driver %(driver)s has approved leave from %(start)s to %(end)s (%(tz)s)."
                    )
                    % {
                        "driver": driver.display_name,
                        "start": _format_local_dt(leave.date_from, tz_name),
                        "end": _format_local_dt(leave.date_to, tz_name),
                        "tz": tz_name,
                    }
                )

    def _check_driver_license_expiry(self):
        """Block dispatch if driver license expires before trip ends (VN date)."""
        self.ensure_one()
        driver = self.driver_employee_id
        expiry = getattr(driver, "peak_driver_license_expiry", False)
        if not expiry:
            return
        tz_name = driver.tz or self.env.user.tz or VN_TZ_NAME
        trip_end_local_date = _to_aware_utc(self.end_datetime).astimezone(
            _get_zoneinfo(tz_name)
        ).date()
        if expiry < trip_end_local_date:
            raise ValidationError(
                _(
                    "Driver %(driver)s license expired on %(expiry)s "
                    "before trip ends on %(end)s (%(tz)s)."
                )
                % {
                    "driver": driver.display_name,
                    "expiry": expiry,
                    "end": trip_end_local_date,
                    "tz": tz_name,
                }
            )

    def _check_vehicle_maintenance(self):
        """Hook for PEAK-18 (maintenance_ext.py) to block vehicles under repair."""
        self.ensure_one()
        vehicle = self.vehicle_id
        if getattr(vehicle, "peak_maintenance_locked", False):
            raise ValidationError(
                _("Vehicle %s is currently locked for maintenance.") % (vehicle.display_name,)
            )
        if "maintenance.request" not in self.env:
            return
        MaintenanceRequest = self.env["maintenance.request"].sudo()
        if "vehicle_id" not in MaintenanceRequest._fields:
            return
        open_requests = MaintenanceRequest.search([
            ("vehicle_id", "=", vehicle.id),
        ]).filtered(
            lambda req: not req.close_date
            and not (req.stage_id and req.stage_id.fold)
        )
        if open_requests:
            raise ValidationError(
                _("Vehicle %(vehicle)s has an open maintenance request: %(req)s.")
                % {
                    "vehicle": vehicle.display_name,
                    "req": open_requests[0].display_name,
                }
            )

    def _acquire_resource_locks(self):
        """Acquire PostgreSQL row locks in fixed order to avoid deadlocks (POC-04)."""
        vehicle_ids = sorted({rec.vehicle_id.id for rec in self if rec.vehicle_id})
        driver_ids = sorted({rec.driver_employee_id.id for rec in self if rec.driver_employee_id})
        try:
            with self.env.cr.savepoint():
                if vehicle_ids:
                    self.env.cr.execute(
                        "SELECT id FROM fleet_vehicle WHERE id IN %s ORDER BY id FOR UPDATE NOWAIT",
                        (tuple(vehicle_ids),),
                    )
                if driver_ids:
                    self.env.cr.execute(
                        "SELECT id FROM hr_employee WHERE id IN %s ORDER BY id FOR UPDATE NOWAIT",
                        (tuple(driver_ids),),
                    )
        except Exception as err:
            if isinstance(err, pg_errors.LockNotAvailable) or getattr(err, "pgcode", None) == "55P03":
                raise UserError(
                    _(
                        "The selected vehicle or driver is currently being confirmed "
                        "by another dispatcher. Please refresh and try again."
                    )
                ) from err
            raise

    def action_confirm(self):
        """Confirm trip atomically with FOR UPDATE NOWAIT lock and scheduling checks."""
        for rec in self:
            if rec.state not in ("draft", "waiting_dispatch"):
                raise UserError(
                    _("Only draft or waiting-dispatch trips can be confirmed.")
                )
            if rec.referral_mode != "outbound_partner" and (
                not rec.vehicle_id or not rec.driver_employee_id
            ):
                raise UserError(
                    _("Please assign both a vehicle and a driver before confirming.")
                )

        internal_trips = self.filtered(lambda r: r.referral_mode != "outbound_partner")
        if internal_trips:
            internal_trips._acquire_resource_locks()

        for rec in self:
            if rec.referral_mode != "outbound_partner":
                rec._validate_trip_scheduling()
            rec.state = "confirmed"
        return True

    def action_start(self):
        for rec in self:
            if rec.state != "confirmed":
                raise UserError(_("Only confirmed trips can be started."))
            rec.state = "in_progress"
        return True

    def action_done(self):
        for rec in self:
            if rec.state != "in_progress":
                raise UserError(_("Only in-progress trips can be marked as done."))
            rec.state = "done"
        return True

    def action_cancel(self):
        for rec in self:
            if rec.state == "done":
                raise UserError(_("Completed trips cannot be cancelled."))
            rec.state = "cancelled"
        return True
