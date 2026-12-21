# -*- coding: utf-8 -*-
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class FleetRoutePricing(models.Model):
    _name = "fleet.route.pricing"
    _description = "Route pricing"
    _order = "route_code, seat_capacity"
    _rec_name = "display_name"

    route_code = fields.Char(required=True, index=True)
    route_name = fields.Char(required=True)
    seat_capacity = fields.Selection(
        [(str(size), f"{size} seats") for size in (4, 7, 16, 29, 45)],
        required=True,
        index=True,
    )
    display_name = fields.Char(compute="_compute_display_name", store=True)
    base_price = fields.Monetary(required=True, currency_field="currency_id")
    included_km = fields.Float(required=True, default=100.0)
    included_hours = fields.Float(required=True, default=10.0)
    extra_km_price = fields.Monetary(required=True, currency_field="currency_id")
    extra_hour_price = fields.Monetary(required=True, currency_field="currency_id")
    holiday_rate = fields.Float(required=True, default=1.0)
    night_rate = fields.Float(required=True, default=1.0)
    deposit_percent = fields.Float(required=True, default=30.0)
    toll_note = fields.Text()
    active = fields.Boolean(default=True)
    currency_id = fields.Many2one(
        "res.currency", required=True, default=lambda self: self.env.company.currency_id
    )

    _route_seat_unique = models.Constraint(
        "UNIQUE(route_code, seat_capacity)",
        "A route can have only one price record per vehicle class.",
    )

    @api.depends("route_code", "route_name", "seat_capacity")
    def _compute_display_name(self):
        for record in self:
            record.display_name = "%s — %s (%s seats)" % (
                record.route_code or "",
                record.route_name or "",
                record.seat_capacity or "",
            )

    @api.constrains(
        "base_price",
        "included_km",
        "included_hours",
        "extra_km_price",
        "extra_hour_price",
        "holiday_rate",
        "night_rate",
        "deposit_percent",
    )
    def _check_positive_pricing(self):
        for record in self:
            if record.base_price <= 0:
                raise ValidationError(_("Package price must be greater than zero."))
            if record.included_km <= 0 or record.included_hours <= 0:
                raise ValidationError(_("Included distance and hours must be greater than zero."))
            if record.extra_km_price <= 0 or record.extra_hour_price <= 0:
                raise ValidationError(_("Extra distance and hour prices must be greater than zero."))
            if record.holiday_rate <= 0 or record.night_rate <= 0:
                raise ValidationError(_("Holiday and night rates must be greater than zero."))
            if not 0 <= record.deposit_percent <= 100:
                raise ValidationError(_("Deposit percentage must be between 0 and 100."))

    def get_trip_snapshot_vals(self):
        """Return immutable pricing values for a new fleet.trip (BR-15).

        PEAK-12 can apply this mapping when creating a trip so later edits to
        the master price do not change the agreed quote.
        """
        self.ensure_one()
        return {
            "route_pricing_id": self.id,
            "route_code_snapshot": self.route_code,
            "route_name_snapshot": self.route_name,
            "seat_capacity_snapshot": self.seat_capacity,
            "base_price_snapshot": self.base_price,
            "included_km_snapshot": self.included_km,
            "included_hours_snapshot": self.included_hours,
            "extra_km_price_snapshot": self.extra_km_price,
            "extra_hour_price_snapshot": self.extra_hour_price,
            "holiday_rate_snapshot": self.holiday_rate,
            "night_rate_snapshot": self.night_rate,
            "deposit_percent_snapshot": self.deposit_percent,
            "toll_note_snapshot": self.toll_note,
            "currency_id": self.currency_id.id,
        }
