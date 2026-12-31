# -*- coding: utf-8 -*-
from odoo import _, api, fields, models
from odoo.exceptions import ValidationError


class MaintenanceRequest(models.Model):
    """Link maintenance requests directly to fleet vehicles to lock/unlock dispatch (PEAK-52)."""

    _inherit = "maintenance.request"

    vehicle_id = fields.Many2one(
        "fleet.vehicle",
        string="Vehicle",
        ondelete="restrict",
        index=True,
        tracking=True,
        check_company=True,
        help="Vehicle locked from trip dispatch while this maintenance request remains open.",
    )
    peak_trip_id = fields.Many2one(
        "fleet.trip",
        string="Originating Trip",
        ondelete="set null",
        index=True,
        readonly=True,
    )
    is_vehicle_locked = fields.Boolean(
        string="Locks Vehicle Dispatch",
        compute="_compute_is_vehicle_locked",
    )

    def _is_open_vehicle_lock(self):
        self.ensure_one()
        return bool(
            self.vehicle_id
            and not self.close_date
            and self.state not in ("done", "cancelled")
            and not (self.stage_id and self.stage_id.fold)
        )

    @api.depends("employee_id", "vehicle_id")
    def _compute_owner(self):
        if hasattr(super(), "_compute_owner"):
            super()._compute_owner()
        for req in self:
            if req.vehicle_id and not req.equipment_id and not req.owner_user_id:
                req.owner_user_id = (
                    req.create_uid.id
                    or req.employee_id.user_id.id
                    or self.env.user.id
                )

    @api.model
    def _get_open_locked_vehicle_ids(self, vehicle_ids):
        """Return IDs of vehicles with at least one open maintenance lock."""
        if not vehicle_ids or "vehicle_id" not in self._fields:
            return set()
        open_reqs = self.sudo().search([
            ("vehicle_id", "in", list(vehicle_ids)),
            ("close_date", "=", False),
            ("state", "not in", ("done", "cancelled")),
        ])
        return {
            req.vehicle_id.id for req in open_reqs if req._is_open_vehicle_lock()
        }

    @api.depends("vehicle_id", "close_date", "state", "stage_id", "stage_id.fold")
    def _compute_is_vehicle_locked(self):
        for req in self:
            req.is_vehicle_locked = req._is_open_vehicle_lock()

    @api.constrains("name", "equipment_id", "vehicle_id")
    def _check_equipment_or_vehicle(self):
        for req in self:
            if not req.equipment_id and not req.vehicle_id:
                raise ValidationError(
                    _("Please specify either an Equipment item or a Vehicle.")
                )


class FleetVehicle(models.Model):
    """Expose live maintenance lock status on fleet.vehicle."""

    _inherit = "fleet.vehicle"

    peak_maintenance_request_ids = fields.One2many(
        "maintenance.request",
        "vehicle_id",
        string="Maintenance Requests",
    )
    peak_maintenance_locked = fields.Boolean(
        string="Locked for Maintenance",
        compute="_compute_peak_maintenance_locked",
        help="True while the vehicle has an open maintenance request.",
    )

    @api.depends(
        "peak_maintenance_request_ids",
        "peak_maintenance_request_ids.vehicle_id",
        "peak_maintenance_request_ids.close_date",
        "peak_maintenance_request_ids.state",
        "peak_maintenance_request_ids.stage_id",
        "peak_maintenance_request_ids.stage_id.fold",
    )
    def _compute_peak_maintenance_locked(self):
        if not self.ids:
            for vehicle in self:
                vehicle.peak_maintenance_locked = False
            return
        locked_vehicle_ids = self.env["maintenance.request"]._get_open_locked_vehicle_ids(
            self.ids
        )
        for vehicle in self:
            vehicle.peak_maintenance_locked = vehicle.id in locked_vehicle_ids
