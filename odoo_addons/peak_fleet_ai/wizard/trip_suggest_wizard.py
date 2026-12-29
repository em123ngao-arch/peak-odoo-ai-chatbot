# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import UserError


class FleetTripSuggestWizard(models.TransientModel):
    """Popup wizard displaying valid Vehicle + Driver suggestions for a trip (PEAK-51)."""

    _name = "fleet.trip.suggest.wizard"
    _description = "Suggest Vehicle and Driver Wizard"

    trip_id = fields.Many2one(
        "fleet.trip",
        string="Trip",
        required=True,
        readonly=True,
        ondelete="cascade",
    )
    requested_seat_class = fields.Selection(
        related="trip_id.seat_capacity_snapshot",
        string="Requested Seat Class",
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
    line_ids = fields.One2many(
        "fleet.trip.suggest.line",
        "wizard_id",
        string="Suggested Pairs",
    )
    has_suggestions = fields.Boolean(compute="_compute_has_suggestions")
    has_adjacent = fields.Boolean(compute="_compute_has_suggestions")

    @api.depends("line_ids", "line_ids.match_type")
    def _compute_has_suggestions(self):
        for rec in self:
            rec.has_suggestions = bool(rec.line_ids)
            rec.has_adjacent = any(
                line.match_type == "adjacent_time" for line in rec.line_ids
            )


class FleetTripSuggestLine(models.TransientModel):
    """Single candidate (vehicle, driver) row inside FleetTripSuggestWizard."""

    _name = "fleet.trip.suggest.line"
    _description = "Suggested Vehicle and Driver Line"

    wizard_id = fields.Many2one(
        "fleet.trip.suggest.wizard",
        required=True,
        ondelete="cascade",
    )
    vehicle_id = fields.Many2one(
        "fleet.vehicle",
        string="Vehicle",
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
        string="Driver",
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

    def _apply_to_trip(self):
        self.ensure_one()
        trip = self.wizard_id.trip_id
        if not trip or trip.state not in ("draft", "waiting_dispatch"):
            raise UserError(_("Trip is no longer in draft or waiting-dispatch state."))
        vals = {
            "vehicle_id": self.vehicle_id.id,
            "driver_employee_id": self.driver_employee_id.id,
        }
        if (
            self.match_type == "adjacent_time"
            and self.suggested_start_datetime
            and self.suggested_end_datetime
        ):
            vals["start_datetime"] = self.suggested_start_datetime
            vals["end_datetime"] = self.suggested_end_datetime
        trip.write(vals)
        return trip

    def action_apply_suggestion(self):
        """Fill selected vehicle & driver onto the trip and return to form."""
        self._apply_to_trip()
        return {"type": "ir.actions.act_window_close"}

    def action_apply_and_confirm(self):
        """Fill selected vehicle & driver and confirm atomically (FOR UPDATE NOWAIT)."""
        trip = self._apply_to_trip()
        trip.action_confirm()
        return {"type": "ir.actions.act_window_close"}
