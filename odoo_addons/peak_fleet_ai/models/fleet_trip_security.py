# -*- coding: utf-8 -*-
from odoo import _, models
from odoo.exceptions import AccessError

DRIVER_ALLOWED_WRITE_FIELDS = frozenset({
    "start_odometer",
    "end_odometer",
    "cash_collected",
    "notes",
    "message_main_attachment_id",
})


class FleetTripSecurity(models.Model):
    """Enforce field-level write guards for Drivers on fleet.trip (PEAK-13)."""

    _inherit = "fleet.trip"

    def _is_driver_only(self):
        if self.env.su:
            return False
        user = self.env.user
        if not user.has_group("peak_fleet_ai.group_peak_fleet_driver"):
            return False
        return not (
            user.has_group("peak_fleet_ai.group_peak_fleet_dispatcher")
            or user.has_group("peak_fleet_ai.group_peak_fleet_manager")
            or user.has_group("peak_fleet_ai.group_peak_fleet_sales")
        )

    def write(self, vals):
        if self._is_driver_only():
            if (
                self.env.context.get("_peak_driver_action_start")
                and set(vals) == {"state"}
                and vals.get("state") == "in_progress"
            ):
                return super().write(vals)
            disallowed = set(vals) - DRIVER_ALLOWED_WRITE_FIELDS
            if disallowed:
                raise AccessError(
                    _("Drivers are not allowed to modify restricted trip fields: %s")
                    % (", ".join(sorted(disallowed)),)
                )
        return super().write(vals)

    def action_confirm(self):
        if self._is_driver_only():
            raise AccessError(_("Drivers are not allowed to confirm trips."))
        return super().action_confirm()

    def action_start(self):
        if self._is_driver_only():
            self.check_access("write")
            return super(
                FleetTripSecurity,
                self.with_context(_peak_driver_action_start=True),
            ).action_start()
        return super().action_start()

    def action_done(self):
        if self._is_driver_only():
            raise AccessError(_("Drivers are not allowed to close or settle trips."))
        return super().action_done()

    def _require_dispatch_or_manager(self, message):
        if self.env.su:
            return
        user = self.env.user
        if not (
            user.has_group("peak_fleet_ai.group_peak_fleet_dispatcher")
            or user.has_group("peak_fleet_ai.group_peak_fleet_manager")
        ):
            raise AccessError(message)

    def action_open_dispatch_suggest(self):
        self._require_dispatch_or_manager(
            _("Only Dispatchers or Managers can open dispatch suggestions.")
        )
        return super().action_open_dispatch_suggest()

    def action_open_reassign_wizard(self):
        self._require_dispatch_or_manager(
            _("Only Dispatchers or Managers can reassign vehicles.")
        )
        return super().action_open_reassign_wizard()

    def reassign_trip(self, *args, **kwargs):
        self._require_dispatch_or_manager(
            _("Only Dispatchers or Managers can reassign vehicles.")
        )
        return super().reassign_trip(*args, **kwargs)

    def report_breakdown_only(self, *args, **kwargs):
        self._require_dispatch_or_manager(
            _("Only Dispatchers or Managers can report breakdown locks.")
        )
        return super().report_breakdown_only(*args, **kwargs)

    def action_cancel(self):
        if self._is_driver_only():
            raise AccessError(_("Drivers are not allowed to cancel trips."))
        return super().action_cancel()
