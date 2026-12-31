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
LICENSE_MAX_SEATS = {
    "B": 7,
    "C1": 7,
    "C": 7,
    "D1": 16,
    "D2": 29,
    "D": 45,
}
DEFAULT_SUGGEST_LIMIT = 10
DEFAULT_ADJACENT_MAX_HOURS = 6


def _parse_seat_int(value):
    """Parse seat capacity selection/int to integer, or return None."""
    if value in (None, False, ""):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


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
        self._check_driver_license_class()
        self._check_vehicle_maintenance()

    def _find_resource_conflicts(
        self,
        vehicle=False,
        driver=False,
        start_dt=None,
        end_dt=None,
        exclude_trip_id=None,
    ):
        """Return (conflicting_trips, buffer_minutes) overlapping [start_dt, end_dt + buffer]."""
        if not start_dt or not end_dt or (not vehicle and not driver):
            return self.browse(), self._get_turnaround_buffer_minutes()
        buffer_minutes = self._get_turnaround_buffer_minutes()
        buffer_delta = timedelta(minutes=buffer_minutes)
        rec_start = _to_aware_utc(start_dt)
        rec_end_buf = _to_aware_utc(end_dt) + buffer_delta
        rec_start_naive = rec_start.replace(tzinfo=None)
        rec_end_buf_naive = rec_end_buf.replace(tzinfo=None)

        domain = [
            ("state", "in", ACTIVE_SCHEDULING_STATES),
            ("referral_mode", "!=", "outbound_partner"),
            ("start_datetime", "<", rec_end_buf_naive),
            ("end_datetime", ">", rec_start_naive - buffer_delta),
        ]
        if exclude_trip_id:
            domain.append(("id", "!=", exclude_trip_id))
        if vehicle and driver:
            domain.extend([
                "|",
                ("vehicle_id", "=", vehicle.id),
                ("driver_employee_id", "=", driver.id),
            ])
        elif vehicle:
            domain.append(("vehicle_id", "=", vehicle.id))
        else:
            domain.append(("driver_employee_id", "=", driver.id))

        conflicts = self.sudo().search(domain)
        matched = self.browse()
        for other in conflicts:
            other_start = _to_aware_utc(other.start_datetime)
            other_end_buf = _to_aware_utc(other.end_datetime) + buffer_delta
            if other_start < rec_end_buf and other_end_buf > rec_start:
                matched |= other
        return matched, buffer_minutes

    def _check_resource_overlap(self):
        self.ensure_one()
        conflicts, buffer_minutes = self._find_resource_conflicts(
            vehicle=self.vehicle_id,
            driver=self.driver_employee_id,
            start_dt=self.start_datetime,
            end_dt=self.end_datetime,
            exclude_trip_id=self.id,
        )
        buffer_delta = timedelta(minutes=buffer_minutes)
        for other in conflicts:
            other_end_buf = _to_aware_utc(other.end_datetime) + buffer_delta
            resources = []
            if other.vehicle_id == self.vehicle_id:
                resources.append(_("vehicle %s") % (self.vehicle_id.display_name,))
            if other.driver_employee_id == self.driver_employee_id:
                resources.append(_("driver %s") % (self.driver_employee_id.display_name,))
            raise ValidationError(
                _(
                    "Schedule conflict on %(res)s with trip %(trip)s "
                    "(%(start)s - %(end)s UTC+7). "
                    "Please leave at least %(buf)s minutes between trips for vehicle turnaround/rest "
                    "(available from %(avail_from)s UTC+7)."
                )
                % {
                    "res": ", ".join(resources),
                    "trip": other.name,
                    "start": _format_local_dt(other.start_datetime),
                    "end": _format_local_dt(other.end_datetime),
                    "buf": buffer_minutes,
                    "avail_from": _format_local_dt(other_end_buf),
                }
            )

    def _find_driver_leave_conflict(self, driver, start_dt, end_dt):
        """Return first approved hr.leave overlapping [start_dt, end_dt], or None."""
        if "hr.leave" not in self.env or not driver or not start_dt or not end_dt:
            return None
        trip_start = _to_aware_utc(start_dt)
        trip_end = _to_aware_utc(end_dt)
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
                return leave
        return None

    def _check_driver_leave(self):
        self.ensure_one()
        driver = self.driver_employee_id
        leave = self._find_driver_leave_conflict(driver, self.start_datetime, self.end_datetime)
        if leave:
            tz_name = driver.tz or self.env.user.tz or VN_TZ_NAME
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

    def _evaluate_driver_license(self, driver, end_dt, vehicle=False, require_license=False):
        """Check driver license expiry (VN date) and class tier against vehicle seats."""
        if not driver or not end_dt:
            return False, "missing", {}
        tz_name = driver.tz or self.env.user.tz or VN_TZ_NAME
        expiry = getattr(driver, "peak_driver_license_expiry", False)
        if expiry:
            trip_end_local_date = _to_aware_utc(end_dt).astimezone(
                _get_zoneinfo(tz_name)
            ).date()
            if expiry < trip_end_local_date:
                return False, "expired", {
                    "expiry": expiry,
                    "end": trip_end_local_date,
                    "tz": tz_name,
                }
        if vehicle:
            driver_class = getattr(driver, "peak_driver_license_class", False)
            seat_int = _parse_seat_int(getattr(vehicle, "peak_seat_class", False))
            if seat_int:
                if require_license and not driver_class:
                    return False, "missing_license", {"seat_class": seat_int}
                if driver_class:
                    max_seats = LICENSE_MAX_SEATS.get(driver_class, 0)
                    if max_seats < seat_int:
                        return False, "insufficient_class", {
                            "license": driver_class,
                            "seat_class": seat_int,
                        }
        return True, None, {}

    def _check_driver_license_expiry(self):
        """Block dispatch if driver license expires before trip ends (VN date)."""
        self.ensure_one()
        driver = self.driver_employee_id
        valid, reason, meta = self._evaluate_driver_license(driver, self.end_datetime)
        if not valid and reason == "expired":
            raise ValidationError(
                _(
                    "Driver %(driver)s license expired on %(expiry)s "
                    "before trip ends on %(end)s (%(tz)s)."
                )
                % {
                    "driver": driver.display_name,
                    "expiry": meta["expiry"],
                    "end": meta["end"],
                    "tz": meta["tz"],
                }
            )

    def _check_driver_license_class(self):
        """Block dispatch if driver license tier is lower than vehicle seat class."""
        self.ensure_one()
        driver = self.driver_employee_id
        vehicle = self.vehicle_id
        valid, reason, meta = self._evaluate_driver_license(
            driver, self.end_datetime, vehicle=vehicle
        )
        if not valid and reason == "insufficient_class":
            raise ValidationError(
                _(
                    "Driver %(driver)s license class %(license)s is not valid "
                    "for %(seats)s-seat vehicle %(vehicle)s."
                )
                % {
                    "driver": driver.display_name,
                    "license": meta["license"],
                    "seats": meta["seat_class"],
                    "vehicle": vehicle.display_name,
                }
            )

    def _find_vehicle_maintenance_issue(self, vehicle):
        """Return ('request'|'locked'|None, open_request_or_False) for a vehicle."""
        if not vehicle:
            return "missing", False
        if "maintenance.request" in self.env:
            MaintenanceRequest = self.env["maintenance.request"].sudo()
            if "vehicle_id" in MaintenanceRequest._fields:
                open_requests = MaintenanceRequest.search([
                    ("vehicle_id", "=", vehicle.id),
                ]).filtered(
                    lambda req: req._is_open_vehicle_lock()
                    if hasattr(req, "_is_open_vehicle_lock")
                    else (
                        not req.close_date
                        and req.state not in ("done", "cancelled")
                        and not (req.stage_id and req.stage_id.fold)
                    )
                )
                if open_requests:
                    return "request", open_requests[0]
        if getattr(vehicle, "peak_maintenance_locked", False):
            return "locked", False
        return None, False

    def _check_vehicle_maintenance(self):
        """Hook for PEAK-18 (maintenance_ext.py) to block vehicles under repair."""
        self.ensure_one()
        vehicle = self.vehicle_id
        issue, open_req = self._find_vehicle_maintenance_issue(vehicle)
        if issue == "locked":
            raise ValidationError(
                _("Vehicle %s is currently locked for maintenance.") % (vehicle.display_name,)
            )
        if issue == "request":
            raise ValidationError(
                _("Vehicle %(vehicle)s has an open maintenance request: %(req)s.")
                % {
                    "vehicle": vehicle.display_name,
                    "req": open_req.display_name,
                }
            )

    def _acquire_resource_locks(self, extra_vehicles=None, extra_drivers=None):
        """Acquire PostgreSQL row locks in fixed order to avoid deadlocks (POC-04)."""
        vehicle_ids = {rec.vehicle_id.id for rec in self if rec.vehicle_id}
        driver_ids = {rec.driver_employee_id.id for rec in self if rec.driver_employee_id}
        if extra_vehicles:
            vehicle_ids.update(extra_vehicles.ids)
        if extra_drivers:
            driver_ids.update(extra_drivers.ids)
        sorted_vehicle_ids = sorted(vehicle_ids)
        sorted_driver_ids = sorted(driver_ids)
        try:
            with self.env.cr.savepoint():
                if sorted_vehicle_ids:
                    self.env.cr.execute(
                        "SELECT id FROM fleet_vehicle WHERE id IN %s ORDER BY id FOR UPDATE NOWAIT",
                        (tuple(sorted_vehicle_ids),),
                    )
                if sorted_driver_ids:
                    self.env.cr.execute(
                        "SELECT id FROM hr_employee WHERE id IN %s ORDER BY id FOR UPDATE NOWAIT",
                        (tuple(sorted_driver_ids),),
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

    def _parse_suggest_params(self, trip_or_params=None):
        """Normalize trip record or dict params for suggest_vehicle_driver()."""
        source_trip = self.browse()
        if trip_or_params is None:
            if len(self) == 1:
                source_trip = self
            params = {}
        elif isinstance(trip_or_params, models.BaseModel):
            source_trip = trip_or_params[:1]
            params = {}
        elif isinstance(trip_or_params, dict):
            params = dict(trip_or_params)
        else:
            raise ValidationError(_("Unsupported input for suggest_vehicle_driver."))

        raw_start = params.get("start_datetime") or (
            source_trip.start_datetime if source_trip else False
        )
        raw_end = params.get("end_datetime") or (
            source_trip.end_datetime if source_trip else False
        )
        start_dt = (
            fields.Datetime.to_datetime(raw_start)
            if isinstance(raw_start, str)
            else raw_start
        )
        end_dt = (
            fields.Datetime.to_datetime(raw_end)
            if isinstance(raw_end, str)
            else raw_end
        )
        raw_seat = (
            params.get("seat_capacity")
            or params.get("seat_class")
            or params.get("seat_capacity_snapshot")
            or (source_trip.seat_capacity_snapshot if source_trip else False)
        )
        exclude_trip_id = (
            params.get("exclude_trip_id")
            or params.get("trip_id")
            or (source_trip.id if source_trip else False)
        )
        exclude_vehicle_ids = set(params.get("exclude_vehicle_ids") or ())
        limit = max(1, int(params.get("limit") or DEFAULT_SUGGEST_LIMIT))
        search_adjacent = bool(params.get("search_adjacent", True))
        adjacent_max_hours = max(
            1, int(params.get("adjacent_max_hours") or DEFAULT_ADJACENT_MAX_HOURS)
        )
        return {
            "start_dt": start_dt,
            "end_dt": end_dt,
            "req_seat": _parse_seat_int(raw_seat),
            "exclude_trip_id": exclude_trip_id,
            "exclude_vehicle_ids": exclude_vehicle_ids,
            "limit": limit,
            "search_adjacent": search_adjacent,
            "adjacent_max_hours": adjacent_max_hours,
        }

    def _get_candidate_drivers(self, vehicles):
        """Return active employees eligible to drive contract fleet trips."""
        assigned_driver_ids = set(vehicles.mapped("driver_employee_id").ids)
        group_driver = self.env.ref("peak_fleet_ai.group_peak_fleet_driver", raise_if_not_found=False)
        group_sales = self.env.ref("peak_fleet_ai.group_peak_fleet_sales", raise_if_not_found=False)
        group_manager = self.env.ref("peak_fleet_ai.group_peak_fleet_manager", raise_if_not_found=False)
        employees = self.env["hr.employee"].sudo().search([("active", "=", True)], order="id asc")
        candidates = self.env["hr.employee"].browse()
        for emp in employees:
            if getattr(emp, "peak_driver_license_class", False) or emp.id in assigned_driver_ids:
                candidates |= emp
                continue
            user = emp.user_id
            if (
                user
                and group_driver
                and group_driver in user.group_ids
                and (not group_manager or group_manager not in user.group_ids)
                and (not group_sales or group_sales not in user.group_ids)
            ):
                candidates |= emp
        return candidates

    def _collect_suggest_pairs(
        self,
        vehicles,
        drivers,
        start_dt,
        end_dt,
        exclude_trip_id,
        req_seat,
    ):
        """Collect (exact_pairs, upgrade_pairs) available in [start_dt, end_dt]."""
        free_drivers = [
            d for d in drivers
            if self._find_driver_leave_conflict(d, start_dt, end_dt) is None
            and self._evaluate_driver_license(d, end_dt)[0]
            and not self._find_resource_conflicts(
                driver=d,
                start_dt=start_dt,
                end_dt=end_dt,
                exclude_trip_id=exclude_trip_id,
            )[0]
        ]
        if not free_drivers:
            return [], []

        free_vehicles = [
            v for v in vehicles
            if not self._find_resource_conflicts(
                vehicle=v,
                start_dt=start_dt,
                end_dt=end_dt,
                exclude_trip_id=exclude_trip_id,
            )[0]
        ]

        exact_vehicles = []
        upgrade_vehicles = []
        for v in free_vehicles:
            v_seat = _parse_seat_int(getattr(v, "peak_seat_class", False))
            if req_seat is None:
                exact_vehicles.append(v)
            elif v_seat == req_seat:
                exact_vehicles.append(v)
            elif v_seat and v_seat > req_seat:
                upgrade_vehicles.append((v_seat, v.id, v))

        upgrade_vehicles = [item[2] for item in sorted(upgrade_vehicles, key=lambda x: (x[0], x[1]))]

        def _pair_list(vehicle_list, match_type):
            results = []
            for v in vehicle_list:
                compatible = [
                    d for d in free_drivers
                    if self._evaluate_driver_license(
                        d, end_dt, vehicle=v, require_license=True
                    )[0]
                ]
                if not compatible:
                    continue
                compatible.sort(
                    key=lambda d: (
                        0 if v.driver_employee_id == d else 1,
                        LICENSE_MAX_SEATS.get(getattr(d, "peak_driver_license_class", False), 99),
                        d.id,
                    )
                )
                chosen_driver = compatible[0]
                v_seat = _parse_seat_int(getattr(v, "peak_seat_class", False))
                if match_type == "exact":
                    reason = _(
                        "Available %(seats)s-seat vehicle %(vehicle)s + driver %(driver)s."
                    ) % {
                        "seats": v_seat or "?",
                        "vehicle": v.display_name,
                        "driver": chosen_driver.display_name,
                    }
                else:
                    reason = _(
                        "All %(req)s-seat vehicles booked; upgraded to %(seats)s-seat %(vehicle)s."
                    ) % {
                        "req": req_seat,
                        "seats": v_seat,
                        "vehicle": v.display_name,
                    }
                results.append({
                    "vehicle_id": v.id,
                    "driver_employee_id": chosen_driver.id,
                    "match_type": match_type,
                    "reason": reason,
                })
            return results

        return _pair_list(exact_vehicles, "exact"), _pair_list(upgrade_vehicles, "upgrade_seat")

    def suggest_vehicle_driver(self, trip_or_params=None):
        """Return valid (vehicle, driver) pairs honoring BR-01/BR-02 constraints (PEAK-50).

        Returns a list of dicts:
            [{vehicle_id, driver_employee_id, match_type, reason, ...}]
        where match_type is 'exact', 'upgrade_seat', or 'adjacent_time'.
        """
        parsed = self._parse_suggest_params(trip_or_params)
        start_dt = parsed["start_dt"]
        end_dt = parsed["end_dt"]
        if not start_dt or not end_dt or end_dt <= start_dt:
            return []

        all_vehicles = self.env["fleet.vehicle"].sudo().search([("active", "=", True)], order="id asc")
        candidate_drivers = self._get_candidate_drivers(all_vehicles)
        healthy_vehicles = all_vehicles.filtered(
            lambda v: v.id not in parsed["exclude_vehicle_ids"]
            and self._find_vehicle_maintenance_issue(v)[0] is None
        )
        if not healthy_vehicles or not candidate_drivers:
            return []

        req_seat = parsed["req_seat"]
        exclude_trip_id = parsed["exclude_trip_id"]
        limit = parsed["limit"]

        exact_pairs, upgrade_pairs = self._collect_suggest_pairs(
            healthy_vehicles,
            candidate_drivers,
            start_dt,
            end_dt,
            exclude_trip_id,
            req_seat,
        )
        if exact_pairs:
            return exact_pairs[:limit]
        if upgrade_pairs:
            return upgrade_pairs[:limit]

        if not parsed["search_adjacent"]:
            return []

        duration = end_dt - start_dt
        max_h = parsed["adjacent_max_hours"]
        offsets = list(range(1, max_h + 1)) + [-h for h in range(1, max_h + 1)]
        for offset in offsets:
            cand_start = start_dt + timedelta(hours=offset)
            cand_end = cand_start + duration
            adj_exact, adj_upgrade = self._collect_suggest_pairs(
                healthy_vehicles,
                candidate_drivers,
                cand_start,
                cand_end,
                exclude_trip_id,
                req_seat,
            )
            chosen = adj_exact or adj_upgrade
            if chosen:
                slot_label = "%s - %s UTC+7" % (
                    _format_local_dt(cand_start),
                    _format_local_dt(cand_end),
                )
                for item in chosen:
                    item["match_type"] = "adjacent_time"
                    item["suggested_start_datetime"] = cand_start
                    item["suggested_end_datetime"] = cand_end
                    item["reason"] = _(
                        "Requested slot is fully booked; next available time: %(slot)s."
                    ) % {
                        "slot": slot_label,
                    }
                return chosen[:limit]
        return []

    def action_open_dispatch_suggest(self):
        """Open 1-click Vehicle & Driver suggestion wizard for this trip (PEAK-51)."""
        self.ensure_one()
        self.check_access("write")
        if self.state not in ("draft", "waiting_dispatch"):
            raise UserError(_("Suggestions can only be applied on draft or waiting-dispatch trips."))
        if self.referral_mode == "outbound_partner":
            raise UserError(_("Outbound partner trips do not require internal vehicle or driver dispatch."))

        suggestions = self.suggest_vehicle_driver(self)
        line_vals = []
        for item in suggestions:
            line_vals.append((0, 0, {
                "vehicle_id": item["vehicle_id"],
                "driver_employee_id": item["driver_employee_id"],
                "match_type": item["match_type"],
                "reason": item["reason"],
                "suggested_start_datetime": item.get("suggested_start_datetime"),
                "suggested_end_datetime": item.get("suggested_end_datetime"),
            }))

        wizard = self.env["fleet.trip.suggest.wizard"].create({
            "trip_id": self.id,
            "line_ids": line_vals,
        })
        return {
            "name": _("Suggest Vehicle & Driver — %s") % (self.name,),
            "type": "ir.actions.act_window",
            "res_model": "fleet.trip.suggest.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }

    def _get_local_start_display(self):
        """Return start_datetime formatted in Vietnam time (UTC+7) for emails & logs."""
        self.ensure_one()
        if not self.start_datetime:
            return ""
        return "%s UTC+7" % (_format_local_dt(self.start_datetime),)

    def _send_reassignment_email(self, reason="", old_vehicle=False):
        """Send customer reassignment Gmail notification and log result in Chatter (PEAK-54)."""
        self.ensure_one()
        if not self.partner_id or not self.partner_id.email:
            self.message_post(
                body=_(
                    "Skipped customer reassignment email: customer has no email address configured."
                ),
                subtype_xmlid="mail.mt_note",
            )
            return False

        template = self.env.ref(
            "peak_fleet_ai.mail_template_trip_reassign",
            raise_if_not_found=False,
        )
        if not template:
            return False

        has_mail_server = bool(
            self.env["ir.mail_server"].sudo().search([], limit=1)
        )
        old_plate = (
            (old_vehicle.license_plate or old_vehicle.display_name)
            if old_vehicle
            else ""
        )
        mail_id = template.sudo().with_context(
            reassignment_reason=reason or _("Vehicle maintenance support"),
            old_vehicle_plate=old_plate,
        ).send_mail(
            self.id,
            force_send=has_mail_server,
            raise_exception=False,
        )
        self.message_post(
            body=_(
                "Customer reassignment email prepared/sent to %(email)s (mail ID %(mail_id)s)."
            )
            % {
                "email": self.partner_id.email,
                "mail_id": mail_id,
            },
            subtype_xmlid="mail.mt_note",
        )
        return mail_id

    def reassign_trip(
        self,
        new_vehicle,
        new_driver,
        reason,
        new_start_datetime=None,
        new_end_datetime=None,
        send_email=True,
    ):
        """Atomically reassign a confirmed/in-progress trip and lock the broken vehicle (PEAK-53)."""
        self.ensure_one()
        self.check_access("write")
        if self.state not in ("confirmed", "in_progress"):
            raise UserError(
                _("Only confirmed or in-progress trips can be reassigned.")
            )
        if self.referral_mode == "outbound_partner":
            raise UserError(
                _("Outbound partner trips cannot be reassigned internally.")
            )
        if not reason or not str(reason).strip():
            raise ValidationError(
                _("Please enter a breakdown or reassignment reason.")
            )

        new_veh = (
            self.env["fleet.vehicle"].browse(new_vehicle)
            if isinstance(new_vehicle, int)
            else new_vehicle
        )
        new_drv = (
            self.env["hr.employee"].browse(new_driver)
            if isinstance(new_driver, int)
            else new_driver
        )
        if not new_veh or not new_drv:
            raise UserError(_("Both replacement vehicle and driver are required."))

        old_veh = self.vehicle_id
        old_drv = self.driver_employee_id
        if old_veh and new_veh == old_veh:
            raise ValidationError(
                _("Replacement vehicle must differ from the broken vehicle.")
            )

        self._acquire_resource_locks(extra_vehicles=new_veh, extra_drivers=new_drv)

        maint_req = self._open_breakdown_maintenance_request(old_veh, reason)

        old_start_label = _format_local_dt(self.start_datetime)
        write_vals = {
            "vehicle_id": new_veh.id,
            "driver_employee_id": new_drv.id,
        }
        if new_start_datetime and new_end_datetime:
            write_vals["start_datetime"] = new_start_datetime
            write_vals["end_datetime"] = new_end_datetime
        self.write(write_vals)

        new_start_label = _format_local_dt(self.start_datetime)
        time_note = (
            _(" | Schedule updated: %(old_t)s -> %(new_t)s UTC+7")
            % {"old_t": old_start_label, "new_t": new_start_label}
            if old_start_label != new_start_label
            else ""
        )
        maint_note = (
            _(" | Opened maintenance: %s") % (maint_req.name,)
            if maint_req
            else ""
        )
        self.message_post(
            body=_(
                "Emergency vehicle reassignment completed.\n"
                "- Reason: %(reason)s\n"
                "- Vehicle: %(old_v)s -> %(new_v)s\n"
                "- Driver: %(old_d)s -> %(new_d)s%(time_note)s%(maint_note)s"
            )
            % {
                "reason": reason,
                "old_v": old_veh.display_name if old_veh else "N/A",
                "new_v": new_veh.display_name,
                "old_d": old_drv.display_name if old_drv else "N/A",
                "new_d": new_drv.display_name,
                "time_note": time_note,
                "maint_note": maint_note,
            },
            subtype_xmlid="mail.mt_note",
        )

        if send_email:
            self._send_reassignment_email(reason=reason, old_vehicle=old_veh)
        return maint_req

    def _open_breakdown_maintenance_request(self, vehicle, reason):
        """Find existing open breakdown ticket for this vehicle+trip or create one."""
        self.ensure_one()
        if not vehicle or "maintenance.request" not in self.env:
            return False
        MaintReq = self.env["maintenance.request"].sudo()
        existing = MaintReq.search([
            ("vehicle_id", "=", vehicle.id),
            ("peak_trip_id", "=", self.id),
        ]).filtered(
            lambda req: req._is_open_vehicle_lock()
            if hasattr(req, "_is_open_vehicle_lock")
            else (not req.close_date and req.state not in ("done", "cancelled"))
        )
        if existing:
            req = existing[0]
            if reason and reason not in (req.description or ""):
                req.description = ("%s\n%s" % (req.description or "", reason)).strip()
            return req
        create_vals = {
            "name": _("Breakdown: %(veh)s (%(trip)s)") % {
                "veh": vehicle.display_name,
                "trip": self.name,
            },
            "vehicle_id": vehicle.id,
            "peak_trip_id": self.id,
            "maintenance_type": "corrective",
            "description": reason,
        }
        if self.driver_employee_id and "employee_id" in MaintReq._fields:
            create_vals["employee_id"] = self.driver_employee_id.id
        if "owner_user_id" in MaintReq._fields:
            create_vals["owner_user_id"] = self.env.user.id
        req = MaintReq.create(create_vals)
        if "owner_user_id" in MaintReq._fields and req.owner_user_id != self.env.user:
            req.owner_user_id = self.env.user.id
        if self.env.user.partner_id:
            req.message_subscribe(partner_ids=[self.env.user.partner_id.id])
        return req

    def report_breakdown_only(self, reason):
        """Save breakdown report, lock broken vehicle, and notify team when no swap is chosen."""
        self.ensure_one()
        self.check_access("write")
        if self.state not in ("confirmed", "in_progress"):
            raise UserError(
                _("Breakdown report is only available on confirmed or in-progress trips.")
            )
        if self.referral_mode == "outbound_partner":
            raise UserError(
                _("Outbound partner trips cannot report internal vehicle breakdowns.")
            )
        if not reason or not str(reason).strip():
            raise ValidationError(
                _("Please enter a breakdown or reassignment reason.")
            )

        maint_req = self._open_breakdown_maintenance_request(self.vehicle_id, reason)
        veh_label = self.vehicle_id.display_name if self.vehicle_id else "N/A"
        maint_note = (
            _(" | Maintenance opened: %s") % (maint_req.name,)
            if maint_req
            else ""
        )
        self.message_post(
            body=_(
                "Vehicle breakdown reported without immediate replacement.\n"
                "- Broken vehicle: %(veh)s\n"
                "- Reason: %(reason)s%(maint_note)s\n"
                "- Next step: Reassign when a vehicle is free, or switch Source Mode to Outbound Partner."
            )
            % {
                "veh": veh_label,
                "reason": reason,
                "maint_note": maint_note,
            },
            subtype_xmlid="mail.mt_note",
        )
        target_user = (
            self.sale_order_id.user_id
            if self.sale_order_id and self.sale_order_id.user_id
            else self.env.user
        )
        self.activity_schedule(
            "mail.mail_activity_data_todo",
            user_id=target_user.id,
            summary=_("Breakdown pending replacement: %s") % (self.name,),
            note=_(
                "Vehicle %(veh)s reported broken (%(reason)s). "
                "Assign a replacement vehicle or contact an Outbound Partner / customer."
            )
            % {"veh": veh_label, "reason": reason},
        )
        return maint_req

    def action_open_reassign_wizard(self):
        """Open 1-click emergency breakdown / vehicle reassignment wizard (PEAK-53)."""
        self.ensure_one()
        self.check_access("write")
        if self.state not in ("confirmed", "in_progress"):
            raise UserError(
                _("Breakdown reassignment is only available on confirmed or in-progress trips.")
            )
        if self.referral_mode == "outbound_partner":
            raise UserError(
                _("Outbound partner trips cannot be reassigned internally.")
            )

        suggestions = self.suggest_vehicle_driver({
            "start_datetime": self.start_datetime,
            "end_datetime": self.end_datetime,
            "seat_capacity": self.seat_capacity_snapshot,
            "exclude_trip_id": self.id,
            "exclude_vehicle_ids": [self.vehicle_id.id] if self.vehicle_id else [],
        })
        line_vals = [
            (0, 0, {
                "vehicle_id": item["vehicle_id"],
                "driver_employee_id": item["driver_employee_id"],
                "match_type": item["match_type"],
                "reason": item["reason"],
                "suggested_start_datetime": item.get("suggested_start_datetime"),
                "suggested_end_datetime": item.get("suggested_end_datetime"),
            })
            for item in suggestions
        ]
        wizard = self.env["fleet.trip.reassign.wizard"].create({
            "trip_id": self.id,
            "line_ids": line_vals,
        })
        return {
            "name": _("Breakdown & Vehicle Swap — %s") % (self.name,),
            "type": "ir.actions.act_window",
            "res_model": "fleet.trip.reassign.wizard",
            "res_id": wizard.id,
            "view_mode": "form",
            "target": "new",
        }
