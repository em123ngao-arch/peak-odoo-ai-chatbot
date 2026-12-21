# -*- coding: utf-8 -*-
from datetime import date, datetime

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestPoc04ConcurrencyAndCompat(TransactionCase):
    """PEAK-29: Automated verification of pg_advisory_xact_lock, Quota, and Odoo 20 compat."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Trip = cls.env["fleet.trip"]
        cls.partner = cls.env["res.partner"].create({"name": "POC-04 Test Partner"})
        cls.emp_a = cls.env["hr.employee"].create({"name": "POC-04 Driver A", "tz": "Asia/Saigon"})
        cls.emp_b = cls.env["hr.employee"].create({"name": "POC-04 Driver B", "tz": "Asia/Saigon"})
        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "POC-04 Brand"})
        model = cls.env["fleet.vehicle.model"].create({"name": "POC-04 Model 7C", "brand_id": brand.id})
        cls.vehicle_a = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-040.01",
            "driver_employee_id": cls.emp_a.id,
        })
        cls.vehicle_b = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-040.02",
            "driver_employee_id": cls.emp_b.id,
        })
        cls.service_product = cls.env["product.product"].create({
            "name": "POC-04 Thue xe 7 cho",
            "type": "service",
            "list_price": 3200000.0,
        })
        cls.leave_type = cls.env["hr.work.entry.type"].search(
            [("count_as", "=", "absence"), ("requires_allocation", "=", False)],
            limit=1,
        )
        if not cls.leave_type:
            cls.leave_type = cls.env["hr.work.entry.type"].create({
                "name": "POC-04 Unpaid Leave",
                "code": "PEAK_POC04_TEST_LEAVE",
                "count_as": "absence",
                "requires_allocation": False,
            })

    def _reserve_quota_slot(self, order, vehicle, driver, quota_total=2):
        self.env.cr.execute(
            "SELECT pg_advisory_xact_lock(hashtext(%s))",
            ["peak_test:quota:7_cho:2026-12-30"],
        )
        active_count = self.Trip.search_count([
            ("seat_capacity_snapshot", "=", "7"),
            ("state", "in", ["confirmed", "in_progress"]),
            ("start_datetime", "<", "2026-12-30 06:00:00"),
            ("end_datetime", ">", "2026-12-30 01:00:00"),
        ])
        if active_count >= quota_total:
            raise UserError("Quota 7 cho da het suat.")
        order.action_confirm()
        trip = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": vehicle.id,
            "driver_employee_id": driver.id,
            "seat_capacity_snapshot": "7",
            "start_datetime": "2026-12-30 01:00:00",
            "end_datetime": "2026-12-30 06:00:00",
        })
        trip.action_confirm()
        return trip

    def test_01_pg_advisory_xact_lock_cross_connection_exclusion(self):
        """Two independent PostgreSQL connections contend on the same advisory xact lock."""
        lock_key = "peak_test:poc04_advisory_lock_check"
        reg = self.env.registry
        cr1 = reg.cursor()
        cr2 = reg.cursor()
        try:
            cr1.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [lock_key])
            cr2.execute("SELECT pg_try_advisory_xact_lock(hashtext(%s))", [lock_key])
            locked_while_held = cr2.fetchone()[0]
            self.assertFalse(locked_while_held)

            # Releasing cr1 transaction automatically releases xact lock for cr2.
            cr1.rollback()
            cr2.execute("SELECT pg_try_advisory_xact_lock(hashtext(%s))", [lock_key])
            acquired_after_release = cr2.fetchone()[0]
            self.assertTrue(acquired_after_release)
            cr2.rollback()
        finally:
            cr1.close()
            cr2.close()

    def test_02_quota_last_slot_atomic_reservation_and_rollback(self):
        """Only 1 additional order succeeds when quota=2 and 1 slot is already occupied."""
        existing = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": self.vehicle_a.id,
            "driver_employee_id": self.emp_a.id,
            "seat_capacity_snapshot": "7",
            "start_datetime": "2026-12-30 01:00:00",
            "end_datetime": "2026-12-30 06:00:00",
        })
        existing.action_confirm()

        so_win = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {"product_id": self.service_product.id, "product_uom_qty": 1})],
        })
        so_lose = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "order_line": [(0, 0, {"product_id": self.service_product.id, "product_uom_qty": 1})],
        })

        with self.env.cr.savepoint():
            trip_win = self._reserve_quota_slot(so_win, self.vehicle_b, self.emp_b, quota_total=2)
            self.assertEqual(trip_win.state, "confirmed")
            self.assertEqual(so_win.state, "sale")

        with self.assertRaises(UserError):
            with self.env.cr.savepoint():
                self._reserve_quota_slot(so_lose, self.vehicle_b, self.emp_b, quota_total=2)

        # Failed reservation rolled back cleanly inside savepoint.
        self.assertEqual(so_lose.state, "draft")

    def test_03_hr_leave_vn_tz_sale_and_maintenance_compat(self):
        """Verify hr.leave UTC/VN tz boundary, sale.order confirm, and maintenance schema."""
        leave = self.env["hr.leave"].create({
            "name": "POC-04 Morning Leave",
            "employee_id": self.emp_a.id,
            "work_entry_type_id": self.leave_type.id,
            "request_date_from": date(2026, 12, 31),
            "request_date_to": date(2026, 12, 31),
            "date_from": datetime(2026, 12, 31, 1, 0, 0),
            "date_to": datetime(2026, 12, 31, 10, 0, 0),
        })
        leave.write({"state": "validate"})

        trip_overlap = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": self.vehicle_a.id,
            "driver_employee_id": self.emp_a.id,
            "start_datetime": "2026-12-31 00:30:00",
            "end_datetime": "2026-12-31 02:00:00",
        })
        with self.assertRaises(ValidationError):
            trip_overlap.action_confirm()

        eq = self.env["maintenance.equipment"].create({"name": "POC-04 Test Eq"})
        maint = self.env["maintenance.request"].create({
            "name": "POC-04 Maint Check",
            "equipment_id": eq.id,
            "schedule_date": "2027-01-01 02:00:00",
            "duration": 2.0,
        })
        self.assertEqual(maint.equipment_id, eq)
        self.assertIn("schedule_date", maint._fields)
        self.assertIn("duration", maint._fields)
