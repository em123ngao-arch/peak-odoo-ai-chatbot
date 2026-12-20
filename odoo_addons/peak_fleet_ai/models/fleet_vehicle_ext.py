# -*- coding: utf-8 -*-
from odoo import fields, models


class FleetVehicle(models.Model):
    _inherit = "fleet.vehicle"

    peak_seat_class = fields.Selection(
        [(str(size), f"{size} seats") for size in (4, 7, 16, 29, 45)],
        string="PEAK vehicle class",
        help="Standard vehicle class used for route pricing and dispatch.",
    )
    peak_fuel_l_per_100km = fields.Float(string="Fuel consumption (L/100 km)")
    peak_maintenance_interval_km = fields.Integer(string="Maintenance interval (km)")
