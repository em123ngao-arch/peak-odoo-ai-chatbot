# -*- coding: utf-8 -*-
from odoo import fields, models

DRIVER_LICENSE_SELECTION = [
    (code, f"Class {code}") for code in ("B", "C1", "C", "D1", "D2", "D")
]


class HrEmployee(models.Model):
    _inherit = "hr.employee"

    peak_driver_license_class = fields.Selection(
        DRIVER_LICENSE_SELECTION,
        string="Driver license class",
    )
    peak_driver_license_expiry = fields.Date(string="Driver license expiry")


class HrEmployeePublic(models.Model):
    _inherit = "hr.employee.public"

    peak_driver_license_class = fields.Selection(
        DRIVER_LICENSE_SELECTION,
        string="Driver license class",
        readonly=True,
    )
    peak_driver_license_expiry = fields.Date(
        string="Driver license expiry",
        readonly=True,
    )
