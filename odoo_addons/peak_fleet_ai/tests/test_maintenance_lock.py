# -*- coding: utf-8 -*-
from datetime import date

from odoo.exceptions import ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestMaintenanceLock(TransactionCase):
    """Verify PEAK-52 maintenance.request vehicle locking/unlocking and equipment compat (TC-06)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Trip = cls.env["fleet.trip"]
        cls.MaintReq = cls.env["maintenance.request"]
        cls.partner = cls.env["res.partner"].create({"name": "Maint Lock Customer"})
        cls.driver = cls.env["hr.employee"].create({
            "name": "Maint Lock Driver",
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "B",
            "peak_driver_license_expiry": date(2028, 12, 31),
        })
        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "Maint Brand"})
        model = cls.env["fleet.vehicle.model"].create({"name": "Maint Innova", "brand_id": brand.id})
        cls.vehicle = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-520.01",
            "peak_seat_class": "7",
            "driver_employee_id": cls.driver.id,
        })
        cls.repaired_stage = cls.env["maintenance.stage"].search([("fold", "=", True)], limit=1)
        if not cls.repaired_stage:
            cls.repaired_stage = cls.env["maintenance.stage"].create({
                "name": "Test Repaired",
                "fold": True,
                "done": True,
            })

    def test_01_open_vehicle_maintenance_locks_dispatch_and_suggest(self):
        """Opening a vehicle-linked maintenance.request (no equipment_id) locks dispatch & suggest."""
        req = self.MaintReq.create({
            "name": "Brake check 51A-520.01",
            "vehicle_id": self.vehicle.id,
            "maintenance_type": "corrective",
        })
        self.assertFalse(req.equipment_id)
        self.assertTrue(req.is_vehicle_locked)
        self.assertTrue(self.vehicle.peak_maintenance_locked)

        trip = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": self.vehicle.id,
            "driver_employee_id": self.driver.id,
            "start_datetime": "2027-02-01 01:00:00",
            "end_datetime": "2027-02-01 05:00:00",
            "seat_capacity_snapshot": "7",
        })
        with self.assertRaises(ValidationError):
            trip.action_confirm()

        suggestions = self.Trip.suggest_vehicle_driver(trip)
        self.assertNotIn(self.vehicle.id, [s["vehicle_id"] for s in suggestions])

    def test_02_closing_or_cancelling_maintenance_unlocks_vehicle(self):
        """Closing via folded stage / close_date / cancel immediately unlocks vehicle for trips."""
        req = self.MaintReq.create({
            "name": "Oil change 51A-520.01",
            "vehicle_id": self.vehicle.id,
        })
        self.assertTrue(self.vehicle.peak_maintenance_locked)

        req.write({"stage_id": self.repaired_stage.id, "close_date": date(2027, 2, 1)})
        self.assertFalse(req.is_vehicle_locked)
        self.assertFalse(self.vehicle.peak_maintenance_locked)

        trip = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": self.vehicle.id,
            "driver_employee_id": self.driver.id,
            "start_datetime": "2027-02-02 01:00:00",
            "end_datetime": "2027-02-02 05:00:00",
            "seat_capacity_snapshot": "7",
        })
        trip.action_confirm()
        self.assertEqual(trip.state, "confirmed")

        # Cancel flow also unlocks cleanly without requiring stage move.
        req2 = self.MaintReq.create({
            "name": "False alarm 51A-520.01",
            "vehicle_id": self.vehicle.id,
        })
        self.assertTrue(self.vehicle.peak_maintenance_locked)
        req2.cancel_equipment_request()
        self.assertFalse(self.vehicle.peak_maintenance_locked)

    def test_03_standard_equipment_flow_and_validation(self):
        """Standard equipment_id maintenance continues working; empty equipment+vehicle rejected."""
        eq = self.env["maintenance.equipment"].create({"name": "Shop Air Compressor"})
        req = self.MaintReq.create({
            "name": "Compressor filter check",
            "equipment_id": eq.id,
        })
        self.assertEqual(req.equipment_id, eq)
        self.assertFalse(req.vehicle_id)
        self.assertFalse(req.is_vehicle_locked)

        with self.assertRaises(ValidationError):
            self.MaintReq.create({"name": "Missing both targets"})
