# -*- coding: utf-8 -*-
from datetime import date, datetime
from unittest.mock import patch

from psycopg2 import errors as pg_errors

from odoo.exceptions import UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


class _DummyPricing:
    """Minimal stand-in matching PEAK-11 FleetRoutePricing.get_trip_snapshot_vals()."""

    def __init__(self, currency_id):
        self.id = 42
        self.base_price = 3500000.0
        self.included_km = 280.0
        self.included_hours = 48.0
        self.extra_km_price = 12000.0
        self.extra_hour_price = 80000.0
        self.holiday_rate = 1.1
        self.night_rate = 1.0
        self.deposit_percent = 30.0
        self.toll_note = "Excluding BOT"
        self.currency_id = currency_id

    def get_trip_snapshot_vals(self):
        return {
            "route_pricing_id": self.id,
            "route_code_snapshot": "HCM-VT-2D1N",
            "route_name_snapshot": "HCM - Vung Tau 2N1D",
            "seat_capacity_snapshot": "7",
            "base_price_snapshot": self.base_price,
            "included_km_snapshot": self.included_km,
            "included_hours_snapshot": self.included_hours,
            "extra_km_price_snapshot": self.extra_km_price,
            "extra_hour_price_snapshot": self.extra_hour_price,
            "holiday_rate_snapshot": self.holiday_rate,
            "night_rate_snapshot": self.night_rate,
            "deposit_percent_snapshot": self.deposit_percent,
            "toll_note_snapshot": self.toll_note,
            "currency_id": self.currency_id,
        }


@tagged("post_install", "-at_install")
class TestFleetTrip(TransactionCase):
    """Verify PEAK-12 fleet.trip snapshot, scheduling locks, and edge cases."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Trip = cls.env["fleet.trip"]
        cls.partner = cls.env["res.partner"].create({"name": "Khach Minh Test"})
        cls.emp_a = cls.env["hr.employee"].create({"name": "Trip Driver A", "tz": "Asia/Saigon"})
        cls.emp_b = cls.env["hr.employee"].create({"name": "Trip Driver B", "tz": "Asia/Saigon"})
        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "PEAK Trip Brand"})
        model = cls.env["fleet.vehicle.model"].create({"name": "PEAK Trip Innova", "brand_id": brand.id})
        cls.vehicle_a = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-123.01",
            "driver_employee_id": cls.emp_a.id,
        })
        cls.vehicle_b = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-123.02",
            "driver_employee_id": cls.emp_b.id,
        })
        cls.leave_type = cls.env["hr.work.entry.type"].search(
            [("count_as", "=", "absence"), ("requires_allocation", "=", False)],
            limit=1,
        )
        if not cls.leave_type:
            cls.leave_type = cls.env["hr.work.entry.type"].create({
                "name": "PEAK Test Unpaid Leave",
                "code": "PEAK_TEST_LEAVE",
                "count_as": "absence",
                "requires_allocation": False,
            })

    def _create_trip(self, **overrides):
        vals = {
            "partner_id": self.partner.id,
            "vehicle_id": self.vehicle_a.id,
            "driver_employee_id": self.emp_a.id,
            "start_datetime": "2026-12-21 08:00:00",
            "end_datetime": "2026-12-21 12:00:00",
        }
        vals.update(overrides)
        return self.Trip.create(vals)

    def test_01_sequence_and_date_validation(self):
        trip = self._create_trip()
        self.assertTrue(trip.name.startswith("TRIP/"))
        self.assertEqual(trip.state, "draft")

        with self.assertRaises(ValidationError):
            self._create_trip(
                start_datetime="2026-12-21 12:00:00",
                end_datetime="2026-12-21 10:00:00",
            )

    def test_02_pricing_snapshot_immutable(self):
        trip = self._create_trip()
        pricing = _DummyPricing(self.env.company.currency_id.id)
        trip.apply_pricing_snapshot(pricing)

        self.assertEqual(trip.route_pricing_ref_id, 42)
        self.assertEqual(trip.base_price_snapshot, 3500000.0)
        self.assertEqual(trip.included_km_snapshot, 280.0)
        self.assertTrue(trip.pricing_snapshot_at)

        # Mutate source pricing after snapshot; trip must keep original values.
        pricing.base_price = 4900000.0
        pricing.extra_km_price = 20000.0
        self.assertEqual(trip.base_price_snapshot, 3500000.0)
        self.assertEqual(trip.extra_km_price_snapshot, 12000.0)

    def test_03_overlap_turnaround_buffer_and_overnight(self):
        trip_a = self._create_trip(
            start_datetime="2026-12-21 08:00:00",
            end_datetime="2026-12-21 12:00:00",
        )
        trip_a.action_confirm()
        self.assertEqual(trip_a.state, "confirmed")

        # 30 minutes gap (< 60m default turnaround buffer) must fail.
        trip_too_close = self._create_trip(
            vehicle_id=self.vehicle_a.id,
            driver_employee_id=self.emp_b.id,
            start_datetime="2026-12-21 12:30:00",
            end_datetime="2026-12-21 15:00:00",
        )
        with self.assertRaises(ValidationError):
            trip_too_close.action_confirm()

        # Exactly 60 minutes gap must succeed.
        trip_ok = self._create_trip(
            vehicle_id=self.vehicle_a.id,
            driver_employee_id=self.emp_b.id,
            start_datetime="2026-12-21 13:00:00",
            end_datetime="2026-12-21 16:00:00",
        )
        trip_ok.action_confirm()
        self.assertEqual(trip_ok.state, "confirmed")

        # Overnight trip: 22:00 VN (15:00 UTC) -> 04:00 VN next day (21:00 UTC).
        trip_night = self._create_trip(
            vehicle_id=self.vehicle_b.id,
            driver_employee_id=self.emp_a.id,
            start_datetime="2026-12-22 15:00:00",
            end_datetime="2026-12-22 21:00:00",
        )
        trip_night.action_confirm()

        trip_night_conflict = self._create_trip(
            vehicle_id=self.vehicle_b.id,
            driver_employee_id=self.emp_b.id,
            start_datetime="2026-12-22 20:00:00",
            end_datetime="2026-12-22 23:00:00",
        )
        with self.assertRaises(ValidationError):
            trip_night_conflict.action_confirm()

    def test_04_cancel_and_outbound_release_slot(self):
        trip_a = self._create_trip(
            start_datetime="2026-12-23 01:00:00",
            end_datetime="2026-12-23 05:00:00",
        )
        trip_a.action_confirm()
        trip_a.action_cancel()

        trip_b = self._create_trip(
            start_datetime="2026-12-23 01:30:00",
            end_datetime="2026-12-23 04:30:00",
        )
        trip_b.action_confirm()
        self.assertEqual(trip_b.state, "confirmed")

        trip_outbound = self._create_trip(
            vehicle_id=False,
            driver_employee_id=False,
            referral_mode="outbound_partner",
            start_datetime="2026-12-23 02:00:00",
            end_datetime="2026-12-23 06:00:00",
        )
        trip_outbound.action_confirm()
        self.assertEqual(trip_outbound.state, "confirmed")

    def test_05_driver_leave_vn_timezone(self):
        # Leave 08:00-17:00 VN on 2026-12-24 (01:00-10:00 UTC).
        leave = self.env["hr.leave"].create({
            "name": "Morning to Afternoon Leave",
            "employee_id": self.emp_a.id,
            "work_entry_type_id": self.leave_type.id,
            "request_date_from": date(2026, 12, 24),
            "request_date_to": date(2026, 12, 24),
            "date_from": datetime(2026, 12, 24, 1, 0, 0),
            "date_to": datetime(2026, 12, 24, 10, 0, 0),
        })
        leave.write({"state": "validate"})

        # Overlapping: 07:00-09:00 VN (00:00-02:00 UTC).
        trip_overlap = self._create_trip(
            start_datetime="2026-12-24 00:00:00",
            end_datetime="2026-12-24 02:00:00",
        )
        with self.assertRaises(ValidationError):
            trip_overlap.action_confirm()

        # Non-overlapping overnight trip finishing at 04:00 VN (21:00 UTC on Dec 23).
        trip_before_leave = self._create_trip(
            start_datetime="2026-12-23 15:00:00",
            end_datetime="2026-12-23 21:00:00",
        )
        trip_before_leave.action_confirm()
        self.assertEqual(trip_before_leave.state, "confirmed")

    def test_06_maintenance_hook_and_lock_not_available(self):
        trip = self._create_trip(
            start_datetime="2026-12-25 01:00:00",
            end_datetime="2026-12-25 05:00:00",
        )

        # Hook ready for PEAK-18 maintenance_ext.py.
        with patch.object(
            type(trip),
            "_check_vehicle_maintenance",
            side_effect=ValidationError("Vehicle under maintenance"),
        ):
            with self.assertRaises(ValidationError):
                trip.action_confirm()

        # Simulate PostgreSQL LockNotAvailable (55P03) from FOR UPDATE NOWAIT.
        orig_execute = self.env.cr.execute

        def fake_execute(query, params=None, *args, **kwargs):
            if isinstance(query, str) and "FOR UPDATE NOWAIT" in query:
                raise pg_errors.LockNotAvailable("could not obtain lock")
            return orig_execute(query, params, *args, **kwargs)

        with patch.object(self.env.cr, "execute", side_effect=fake_execute):
            with self.assertRaises(UserError):
                trip.action_confirm()

    def test_07_driver_license_expiry_and_odometer(self):
        trip = self._create_trip(
            start_datetime="2026-12-26 15:00:00",
            end_datetime="2026-12-26 21:00:00",  # 2026-12-27 04:00 VN
        )
        # Mock PEAK-11 hr.employee.peak_driver_license_expiry field check.
        real_getattr = getattr

        def fake_getattr(obj, name, default=None):
            if obj == self.emp_a and name == "peak_driver_license_expiry":
                return date(2026, 12, 26)
            return real_getattr(obj, name, default)

        with patch("odoo.addons.peak_fleet_ai.models.fleet_trip.getattr", side_effect=fake_getattr, create=True):
            with self.assertRaises(ValidationError):
                trip.action_confirm()

        with self.assertRaises(ValidationError):
            trip.write({"start_odometer": 5000.0, "end_odometer": 4900.0})
