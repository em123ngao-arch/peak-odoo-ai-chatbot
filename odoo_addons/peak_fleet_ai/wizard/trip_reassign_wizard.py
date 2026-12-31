# -*- coding: utf-8 -*-
from odoo import _, api, fields, models


class FleetTripReassignWizard(models.TransientModel):
    """Emergency breakdown / 1-click vehicle reassignment wizard (PEAK-53)."""

    _name = "fleet.trip.reassign.wizard"
    _description = "Emergency Trip Reassign Wizard"

    trip_id = fields.Many2one(
        "fleet.trip",
        string="Trip",
        required=True,
        readonly=True,
        ondelete="cascade",
    )
    broken_vehicle_id = fields.Many2one(
        related="trip_id.vehicle_id",
        string="Current / Broken Vehicle",
        readonly=True,
    )
    old_driver_id = fields.Many2one(
        related="trip_id.driver_employee_id",
        string="Current Driver",
        readonly=True,
    )
    requested_seat_class = fields.Selection(
        related="trip_id.seat_capacity_snapshot",
        string="Requested Seats",
        readonly=True,
    )
    start_datetime = fields.Datetime(
        related="trip_id.start_datetime",
        string="Start Datetime",
        readonly=True,
    )
    end_datetime = fields.Datetime(
        related="trip_id.end_datetime",
        string="End Datetime",
        readonly=True,
    )
    breakdown_reason = fields.Text(
        string="Breakdown Reason",
        help="Reason recorded on the maintenance request, Chatter log, and customer email.",
    )
    send_customer_email = fields.Boolean(
        string="Send Email Notification to Customer",
        default=True,
    )
    line_ids = fields.One2many(
        "fleet.trip.reassign.line",
        "wizard_id",
        string="Replacement Options",
    )
    has_suggestions = fields.Boolean(compute="_compute_flags")
    has_adjacent = fields.Boolean(compute="_compute_flags")

    @api.depends("line_ids", "line_ids.match_type")
    def _compute_flags(self):
        for rec in self:
            rec.has_suggestions = bool(rec.line_ids)
            rec.has_adjacent = any(
                line.match_type == "adjacent_time" for line in rec.line_ids
            )

    def action_save_breakdown(self):
        """Save breakdown report, lock broken vehicle, and keep trip open for manual handling."""
        self.ensure_one()
        self.trip_id.report_breakdown_only(self.breakdown_reason)
        return {"type": "ir.actions.act_window_close"}


class FleetTripReassignLine(models.TransientModel):
    """Single replacement (vehicle, driver) option inside FleetTripReassignWizard."""

    _name = "fleet.trip.reassign.line"
    _description = "Trip Reassignment Replacement Option"

    wizard_id = fields.Many2one(
        "fleet.trip.reassign.wizard",
        required=True,
        ondelete="cascade",
    )
    vehicle_id = fields.Many2one(
        "fleet.vehicle",
        string="Replacement Vehicle",
        required=True,
        readonly=True,
    )
    seat_class = fields.Selection(
        related="vehicle_id.peak_seat_class",
        string="Seats",
        readonly=True,
    )
    driver_employee_id = fields.Many2one(
        "hr.employee",
        string="Replacement Driver",
        required=True,
        readonly=True,
    )
    driver_license_class = fields.Selection(
        related="driver_employee_id.peak_driver_license_class",
        string="License",
        readonly=True,
    )
    match_type = fields.Selection(
        [
            ("exact", "Exact Match"),
            ("upgrade_seat", "Seat Upgrade"),
            ("adjacent_time", "Nearby Slot"),
        ],
        string="Match",
        required=True,
        readonly=True,
    )
    reason = fields.Text(string="Note", readonly=True)
    suggested_start_datetime = fields.Datetime(string="New Start", readonly=True)
    suggested_end_datetime = fields.Datetime(string="New End", readonly=True)

    def action_confirm_reassign(self):
        """Reassign trip atomically, lock broken vehicle, and notify customer."""
        self.ensure_one()
        wiz = self.wizard_id
        new_start = (
            self.suggested_start_datetime
            if self.match_type == "adjacent_time" and self.suggested_start_datetime
            else None
        )
        new_end = (
            self.suggested_end_datetime
            if self.match_type == "adjacent_time" and self.suggested_end_datetime
            else None
        )
        wiz.trip_id.reassign_trip(
            new_vehicle=self.vehicle_id,
            new_driver=self.driver_employee_id,
            reason=wiz.breakdown_reason,
            new_start_datetime=new_start,
            new_end_datetime=new_end,
            send_email=wiz.send_customer_email,
        )
        return {"type": "ir.actions.act_window_close"}
