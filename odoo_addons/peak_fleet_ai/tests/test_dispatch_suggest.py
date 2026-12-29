# -*- coding: utf-8 -*-
from datetime import date, datetime
from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestDispatchSuggest(TransactionCase):
    """Verify PEAK-50 (suggest_vehicle_driver) and PEAK-51 (1-click UI suggest wizard)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Trip = cls.env["fleet.trip"]
        # Isolate from manual demo records in local DB (rolled back after class).
        cls.env["fleet.vehicle"].search([]).write({"active": False})
        cls.env["hr.employee"].search([
            ("id", "not in", cls.env.user.employee_ids.ids),
        ]).write({"active": False})

        cls.partner = cls.env["res.partner"].create({"name": "PEAK Suggest Customer"})
        cls.group_driver = cls.env.ref("peak_fleet_ai.group_peak_fleet_driver")
        cls.group_sales = cls.env.ref("peak_fleet_ai.group_peak_fleet_sales")
        cls.group_dispatcher = cls.env.ref("peak_fleet_ai.group_peak_fleet_dispatcher")

        Users = cls.env["res.users"].with_context(no_reset_password=True)
        cls.user_dispatcher = Users.create({
            "name": "Suggest Dispatcher",
            "login": "peak_suggest_dispatcher",
            "group_ids": [(6, 0, [cls.group_dispatcher.id])],
        })
        cls.user_driver = Users.create({
            "name": "Suggest Driver User",
            "login": "peak_suggest_driver",
            "group_ids": [(6, 0, [cls.group_driver.id])],
        })
        cls.user_sales = Users.create({
            "name": "Suggest Sales User",
            "login": "peak_suggest_sales",
            "group_ids": [(6, 0, [cls.group_sales.id])],
        })

        cls.emp_sales = cls.env["hr.employee"].create({
            "name": "Office Sales Staff",
            "user_id": cls.user_sales.id,
            "tz": "Asia/Saigon",
        })
        cls.driver_b = cls.env["hr.employee"].create({
            "name": "Driver License B",
            "user_id": cls.user_driver.id,
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "B",
            "peak_driver_license_expiry": date(2028, 12, 31),
        })
        cls.driver_d1 = cls.env["hr.employee"].create({
            "name": "Driver License D1",
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "D1",
            "peak_driver_license_expiry": date(2028, 12, 31),
        })
        cls.driver_d = cls.env["hr.employee"].create({
            "name": "Driver License D",
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "D",
            "peak_driver_license_expiry": date(2028, 12, 31),
        })

        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "PEAK Suggest Brand"})
        model_7 = cls.env["fleet.vehicle.model"].create({"name": "Innova 7S", "brand_id": brand.id})
        model_16 = cls.env["fleet.vehicle.model"].create({"name": "Solati 16S", "brand_id": brand.id})
        model_29 = cls.env["fleet.vehicle.model"].create({"name": "County 29S", "brand_id": brand.id})

        cls.veh_7a = cls.env["fleet.vehicle"].create({
            "model_id": model_7.id,
            "license_plate": "51A-700.01",
            "peak_seat_class": "7",
            "driver_employee_id": cls.driver_b.id,
        })
        cls.veh_16 = cls.env["fleet.vehicle"].create({
            "model_id": model_16.id,
            "license_plate": "51B-160.01",
            "peak_seat_class": "16",
            "driver_employee_id": cls.driver_d1.id,
        })
        cls.veh_29 = cls.env["fleet.vehicle"].create({
            "model_id": model_29.id,
            "license_plate": "51B-290.01",
            "peak_seat_class": "29",
            "driver_employee_id": cls.driver_d.id,
        })

        cls.leave_type = cls.env["hr.work.entry.type"].search(
            [("count_as", "=", "absence"), ("requires_allocation", "=", False)],
            limit=1,
        )
        if not cls.leave_type:
            cls.leave_type = cls.env["hr.work.entry.type"].create({
                "name": "PEAK Suggest Leave",
                "code": "PEAK_SUGGEST_LV",
                "count_as": "absence",
                "requires_allocation": False,
            })

    def test_01_exact_match_and_dict_contract(self):
        """Exact 7-seat match returns required keys for both record and dict inputs."""
        trip = self.Trip.create({
            "partner_id": self.partner.id,
            "start_datetime": "2026-12-28 01:00:00",
            "end_datetime": "2026-12-28 05:00:00",
            "seat_capacity_snapshot": "7",
            "state": "waiting_dispatch",
        })
        from_record = trip.suggest_vehicle_driver()
        from_dict = self.Trip.suggest_vehicle_driver({
            "start_datetime": "2026-12-28 01:00:00",
            "end_datetime": "2026-12-28 05:00:00",
            "seat_capacity": "7",
            "trip_id": trip.id,
        })
        self.assertEqual(from_record, from_dict)
        self.assertEqual(len(from_record), 1)
        item = from_record[0]
        self.assertTrue({"vehicle_id", "driver_employee_id", "match_type", "reason"} <= set(item))
        self.assertEqual(item["vehicle_id"], self.veh_7a.id)
        self.assertEqual(item["driver_employee_id"], self.driver_b.id)
        self.assertEqual(item["match_type"], "exact")

    def test_02_filters_overlap_leave_expired_license_and_class(self):
        """Excludes busy/maintenance vehicles, on-leave/expired/under-licensed drivers, and sales."""
        # Leave for driver_b covering 08:00-17:00 VN on 2026-12-29 (01:00-10:00 UTC)
        leave = self.env["hr.leave"].create({
            "name": "Driver B Leave",
            "employee_id": self.driver_b.id,
            "work_entry_type_id": self.leave_type.id,
            "request_date_from": date(2026, 12, 29),
            "request_date_to": date(2026, 12, 29),
            "date_from": datetime(2026, 12, 29, 1, 0, 0),
            "date_to": datetime(2026, 12, 29, 10, 0, 0),
        })
        leave.write({"state": "validate"})

        # Add a second 7-seat vehicle assigned to an expired-license driver
        driver_expired = self.env["hr.employee"].create({
            "name": "Expired License Driver",
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "B",
            "peak_driver_license_expiry": date(2026, 12, 28),
        })
        veh_7_extra = self.env["fleet.vehicle"].create({
            "model_id": self.veh_7a.model_id.id,
            "license_plate": "51A-700.02",
            "peak_seat_class": "7",
            "driver_employee_id": driver_expired.id,
        })

        # veh_7_extra is busy inside 60-min buffer of target window [06:00, 09:00]
        busy = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": veh_7_extra.id,
            "driver_employee_id": self.driver_d.id,
            "start_datetime": "2026-12-29 02:00:00",
            "end_datetime": "2026-12-29 05:30:00",
        })
        busy.action_confirm()

        # Remaining 7-seat veh_7a must NOT pair with driver_b (leave), driver_expired (expired),
        # or emp_sales (non-driver). driver_d is busy on `busy`; only driver_d1 is free & valid!
        veh_7_maint = self.env["fleet.vehicle"].create({
            "model_id": self.veh_7a.model_id.id,
            "license_plate": "51A-700.03",
            "peak_seat_class": "7",
        })
        orig_maint_check = type(self.Trip)._find_vehicle_maintenance_issue

        def fake_maint(trip_self, vehicle):
            if vehicle == veh_7_maint:
                return "locked", False
            return orig_maint_check(trip_self, vehicle)

        # Also verify an assigned driver with missing license class is excluded from classed vehicles
        unlicensed_driver = self.env["hr.employee"].create({
            "name": "Unlicensed Driver",
            "tz": "Asia/Saigon",
        })
        self.env["fleet.vehicle"].create({
            "model_id": self.veh_16.model_id.id,
            "license_plate": "51B-999.04",
            "peak_seat_class": "16",
            "driver_employee_id": unlicensed_driver.id,
        })

        with patch.object(type(self.Trip), "_find_vehicle_maintenance_issue", fake_maint):
            results = self.Trip.suggest_vehicle_driver({
                "start_datetime": "2026-12-29 06:00:00",
                "end_datetime": "2026-12-29 09:00:00",
                "seat_capacity": "7",
            })
        self.assertEqual([r["vehicle_id"] for r in results], [self.veh_7a.id])
        self.assertNotIn(unlicensed_driver.id, [r["driver_employee_id"] for r in results])
        self.assertEqual(results[0]["driver_employee_id"], self.driver_d1.id)
        self.assertNotIn(self.emp_sales.id, [r["driver_employee_id"] for r in results])

        # Verify class B driver cannot be manually confirmed on 16-seat vehicle
        invalid_trip = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": self.veh_16.id,
            "driver_employee_id": driver_expired.id,
            "start_datetime": "2026-12-30 01:00:00",
            "end_datetime": "2026-12-30 05:00:00",
        })
        driver_expired.peak_driver_license_expiry = date(2028, 12, 31)
        with self.assertRaises(ValidationError):
            invalid_trip.action_confirm()

    def test_03_upgrade_seat_when_exact_class_busy(self):
        """Suggests smallest larger seat class (16 before 29) when 7-seat vehicles are unavailable."""
        # Make spare drivers available so both 16 and 29 have eligible drivers
        extra_driver_b = self.env["hr.employee"].create({
            "name": "Extra B Driver",
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "B",
            "peak_driver_license_expiry": date(2028, 12, 31),
        })
        # Busy the only 7-seat vehicle
        confirmed_7 = self.Trip.create({
            "partner_id": self.partner.id,
            "vehicle_id": self.veh_7a.id,
            "driver_employee_id": self.driver_b.id,
            "start_datetime": "2026-12-30 01:00:00",
            "end_datetime": "2026-12-30 05:00:00",
        })
        confirmed_7.action_confirm()

        results = self.Trip.suggest_vehicle_driver({
            "start_datetime": "2026-12-30 01:00:00",
            "end_datetime": "2026-12-30 05:00:00",
            "seat_capacity": "7",
        })
        self.assertGreaterEqual(len(results), 2)
        self.assertEqual(results[0]["vehicle_id"], self.veh_16.id)
        self.assertEqual(results[0]["driver_employee_id"], self.driver_d1.id)
        self.assertEqual(results[0]["match_type"], "upgrade_seat")
        self.assertEqual(results[1]["vehicle_id"], self.veh_29.id)
        # B-only driver must never be paired with 16-seat or 29-seat upgrades
        self.assertNotIn(extra_driver_b.id, [r["driver_employee_id"] for r in results])

    def test_04_adjacent_time_fallback_when_all_vehicles_busy(self):
        """Falls back to nearby available window (+hours honoring 60m buffer) when slot is full."""
        for veh, drv in (
            (self.veh_7a, self.driver_b),
            (self.veh_16, self.driver_d1),
            (self.veh_29, self.driver_d),
        ):
            self.Trip.create({
                "partner_id": self.partner.id,
                "vehicle_id": veh.id,
                "driver_employee_id": drv.id,
                "start_datetime": "2026-12-31 01:00:00",
                "end_datetime": "2026-12-31 03:00:00",
            }).action_confirm()

        # Requested 01:00-03:00 is blocked until 04:00 (03:00 + 60m buffer)
        results = self.Trip.suggest_vehicle_driver({
            "start_datetime": "2026-12-31 01:00:00",
            "end_datetime": "2026-12-31 03:00:00",
            "seat_capacity": "7",
        })
        self.assertTrue(results)
        self.assertEqual(results[0]["match_type"], "adjacent_time")
        self.assertGreaterEqual(
            results[0]["suggested_start_datetime"],
            datetime(2026, 12, 31, 4, 0, 0),
        )

    def test_05_wizard_one_click_apply_and_confirm_rbac(self):
        """Dispatcher uses Gợi ý Xe & Tài xế button, applies 1-click, and confirms; driver blocked."""
        trip = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "start_datetime": "2027-01-02 02:00:00",
            "end_datetime": "2027-01-02 06:00:00",
            "seat_capacity_snapshot": "7",
            "state": "waiting_dispatch",
        })
        action = trip.action_open_dispatch_suggest()
        self.assertEqual(action["res_model"], "fleet.trip.suggest.wizard")
        wizard = self.env["fleet.trip.suggest.wizard"].with_user(self.user_dispatcher).browse(
            action["res_id"]
        )
        self.assertTrue(wizard.has_suggestions)
        self.assertEqual(wizard.line_ids[0].vehicle_id, self.veh_7a)
        self.assertEqual(wizard.line_ids[0].driver_employee_id, self.driver_b)

        # 1-click apply populates trip fields then dispatcher clicks Confirm
        close_act = wizard.line_ids[0].action_apply_suggestion()
        self.assertEqual(close_act["type"], "ir.actions.act_window_close")
        self.assertEqual(trip.vehicle_id, self.veh_7a)
        self.assertEqual(trip.driver_employee_id, self.driver_b)
        trip.action_confirm()
        self.assertEqual(trip.state, "confirmed")

        # Driver cannot open dispatch suggestion wizard on assigned trip
        with self.assertRaises(AccessError):
            trip.with_user(self.user_driver).action_open_dispatch_suggest()

        # 1-click apply & confirm works end-to-end as well
        trip2 = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "start_datetime": "2027-01-03 02:00:00",
            "end_datetime": "2027-01-03 06:00:00",
            "seat_capacity_snapshot": "7",
            "state": "draft",
        })
        action2 = trip2.action_open_dispatch_suggest()
        wiz2 = self.env["fleet.trip.suggest.wizard"].with_user(self.user_dispatcher).browse(
            action2["res_id"]
        )
        wiz2.line_ids[0].action_apply_and_confirm()
        self.assertEqual(trip2.state, "confirmed")
