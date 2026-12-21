from odoo import api, fields, models
from odoo.exceptions import ValidationError


class FleetTripChecklist(models.Model):
    """Pre-trip and post-trip vehicle inspection checklist."""

    _name = "fleet.trip.checklist"
    _description = "Trip Vehicle Checklist"
    _order = "checked_at desc, id desc"

    name = fields.Char(string="Reference", required=True, default="New")
    trip_id = fields.Many2one(
        "fleet.trip",
        string="Trip",
        ondelete="cascade",
        index=True,
    )
    phase = fields.Selection(
        [
            ("pre_trip", "Pre-Trip (Check-in)"),
            ("post_trip", "Post-Trip (Check-out)"),
        ],
        string="Phase",
        required=True,
        default="pre_trip",
    )
    vehicle_id = fields.Many2one(
        "fleet.vehicle",
        string="Vehicle",
        required=True,
        ondelete="restrict",
    )
    driver_employee_id = fields.Many2one(
        "hr.employee",
        string="Driver",
        required=True,
        ondelete="restrict",
    )
    odometer_km = fields.Float(string="Odometer (km)", required=True, default=0.0)
    fuel_level_note = fields.Char(string="Fuel Level Note")
    tires_ok = fields.Boolean(string="Tires OK", default=True)
    lights_ok = fields.Boolean(string="Lights & Signals OK", default=True)
    ac_ok = fields.Boolean(string="A/C OK", default=True)
    cleanliness_ok = fields.Boolean(string="Cabin Clean OK", default=True)
    notes = fields.Text(string="Inspection Notes")
    attachment_ids = fields.Many2many(
        "ir.attachment",
        "peak_checklist_attachment_rel",
        "checklist_id",
        "attachment_id",
        string="Proof Photos",
    )
    checked_at = fields.Datetime(
        string="Checked At",
        required=True,
        default=fields.Datetime.now,
    )
    state = fields.Selection(
        [
            ("draft", "Draft"),
            ("confirmed", "Confirmed"),
        ],
        string="Status",
        required=True,
        default="draft",
    )

    @api.onchange("trip_id")
    def _onchange_trip_id(self):
        if self.trip_id:
            if self.trip_id.vehicle_id:
                self.vehicle_id = self.trip_id.vehicle_id
            if self.trip_id.driver_employee_id:
                self.driver_employee_id = self.trip_id.driver_employee_id

    @api.constrains("odometer_km")
    def _check_odometer_non_negative(self):
        for rec in self:
            if rec.odometer_km < 0:
                raise ValidationError("Odometer (km) cannot be negative.")

    def action_confirm(self):
        """Validate odometer and mark checklist as confirmed."""
        for rec in self:
            if rec.odometer_km < 0:
                raise ValidationError("Odometer (km) cannot be negative.")
            rec.state = "confirmed"
        return True
