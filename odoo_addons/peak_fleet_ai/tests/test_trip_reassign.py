# -*- coding: utf-8 -*-
from datetime import date
from unittest.mock import patch

from psycopg2 import errors as pg_errors

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestTripReassignAndEmail(TransactionCase):
    """Verify PEAK-53 (reassign wizard + FOR UPDATE NOWAIT) & PEAK-54 (customer email + E2E)."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Trip = cls.env["fleet.trip"]
        cls.MaintReq = cls.env["maintenance.request"]

        # Isolate from manual local DB vehicles/drivers inside savepoint rollback.
        cls.env["fleet.vehicle"].search([]).write({"active": False})
        cls.env["hr.employee"].search([
            ("id", "not in", cls.env.user.employee_ids.ids),
        ]).write({"active": False})

        cls.group_driver = cls.env.ref("peak_fleet_ai.group_peak_fleet_driver")
        cls.group_sales = cls.env.ref("peak_fleet_ai.group_peak_fleet_sales")
        cls.group_dispatcher = cls.env.ref("peak_fleet_ai.group_peak_fleet_dispatcher")
        cls.group_manager = cls.env.ref("peak_fleet_ai.group_peak_fleet_manager")
        Users = cls.env["res.users"].with_context(no_reset_password=True)
        cls.user_dispatcher = Users.create({
            "name": "Reassign Dispatcher",
            "login": "peak_reassign_dispatcher",
            "email": "dispatch.peak@example.com",
            "group_ids": [(6, 0, [cls.group_dispatcher.id])],
        })
        cls.user_manager = Users.create({
            "name": "Reassign Manager",
            "login": "peak_reassign_manager",
            "email": "manager.peak@example.com",
            "group_ids": [(6, 0, [cls.group_manager.id])],
        })
        cls.user_sales = Users.create({
            "name": "Reassign Sales User",
            "login": "peak_reassign_sales",
            "group_ids": [(6, 0, [cls.group_sales.id])],
        })
        cls.user_driver = Users.create({
            "name": "Reassign Driver User",
            "login": "peak_reassign_driver",
            "group_ids": [(6, 0, [cls.group_driver.id])],
        })

        cls.partner = cls.env["res.partner"].create({
            "name": "Khach Reassign Test",
            "email": "customer.reassign@example.com",
            "phone": "0909123456",
        })
        cls.partner_no_email = cls.env["res.partner"].create({
            "name": "Khach No Email",
        })

        cls.driver_1 = cls.env["hr.employee"].create({
            "name": "Tai Xe Broken",
            "user_id": cls.user_driver.id,
            "work_phone": "0901111111",
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "B",
            "peak_driver_license_expiry": date(2028, 12, 31),
        })
        cls.driver_2 = cls.env["hr.employee"].create({
            "name": "Tai Xe Thay The",
            "work_phone": "0909888777",
            "tz": "Asia/Saigon",
            "peak_driver_license_class": "D1",
            "peak_driver_license_expiry": date(2028, 12, 31),
        })

        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "Reassign Brand"})
        model_7 = cls.env["fleet.vehicle.model"].create({"name": "Reassign Innova", "brand_id": brand.id})
        model_16 = cls.env["fleet.vehicle.model"].create({"name": "Reassign Transit", "brand_id": brand.id})

        cls.veh_7a = cls.env["fleet.vehicle"].create({
            "model_id": model_7.id,
            "license_plate": "51A-530.01",
            "peak_seat_class": "7",
            "driver_employee_id": cls.driver_1.id,
        })
        cls.veh_7b = cls.env["fleet.vehicle"].create({
            "model_id": model_7.id,
            "license_plate": "51A-530.02",
            "peak_seat_class": "7",
            "driver_employee_id": cls.driver_2.id,
        })
        cls.veh_16 = cls.env["fleet.vehicle"].create({
            "model_id": model_16.id,
            "license_plate": "51B-530.16",
            "peak_seat_class": "16",
            "driver_employee_id": cls.driver_2.id,
        })

        cls.repaired_stage = cls.env["maintenance.stage"].search([("fold", "=", True)], limit=1)
        if not cls.repaired_stage:
            cls.repaired_stage = cls.env["maintenance.stage"].create({
                "name": "Reassign Repaired",
                "fold": True,
            })

    def test_01_wizard_reassign_locks_broken_vehicle_and_logs_chatter(self):
        """Emergency wizard swaps to replacement vehicle, creates maintenance.request, and logs Chatter."""
        trip = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "vehicle_id": self.veh_7a.id,
            "driver_employee_id": self.driver_1.id,
            "start_datetime": "2027-02-10 01:00:00",
            "end_datetime": "2027-02-10 05:00:00",
            "pickup_location": "Quan 1, TP.HCM",
            "dropoff_location": "Vung Tau",
            "seat_capacity_snapshot": "7",
        })
        trip.action_confirm()
        trip.action_start()
        self.assertEqual(trip.state, "in_progress")

        action = trip.action_open_reassign_wizard()
        self.assertEqual(action["res_model"], "fleet.trip.reassign.wizard")
        wiz = self.env["fleet.trip.reassign.wizard"].with_user(self.user_dispatcher).browse(
            action["res_id"]
        )
        self.assertTrue(wiz.has_suggestions)
        self.assertNotIn(self.veh_7a.id, wiz.line_ids.mapped("vehicle_id").ids)
        self.assertEqual(wiz.line_ids[0].vehicle_id, self.veh_7b)

        wiz.breakdown_reason = "Engine overheat near Long Thanh"
        close_action = wiz.line_ids[0].action_confirm_reassign()
        self.assertEqual(close_action["type"], "ir.actions.act_window_close")

        self.assertEqual(trip.vehicle_id, self.veh_7b)
        self.assertEqual(trip.driver_employee_id, self.driver_2)
        self.assertTrue(self.veh_7a.peak_maintenance_locked)

        open_req = self.MaintReq.search([
            ("vehicle_id", "=", self.veh_7a.id),
            ("peak_trip_id", "=", trip.id),
        ])
        self.assertEqual(len(open_req), 1)
        self.assertIn("Engine overheat", open_req.description or "")
        if "employee_id" in open_req._fields:
            self.assertEqual(open_req.employee_id, self.driver_1)

        # Broken vehicle is excluded from future dispatch suggestions.
        future_suggestions = self.Trip.suggest_vehicle_driver({
            "start_datetime": "2027-02-11 01:00:00",
            "end_datetime": "2027-02-11 05:00:00",
            "seat_capacity": "7",
        })
        self.assertNotIn(self.veh_7a.id, [s["vehicle_id"] for s in future_suggestions])

        chatter_text = " ".join(trip.message_ids.mapped("body"))
        self.assertIn("51A-530.01", chatter_text)
        self.assertIn("51A-530.02", chatter_text)
        self.assertIn("Engine overheat", chatter_text)

    def test_02_reassign_for_update_nowait_and_driver_rbac(self):
        """Reassign acquires FOR UPDATE NOWAIT (LockNotAvailable -> UserError) and blocks driver role."""
        trip = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "vehicle_id": self.veh_7a.id,
            "driver_employee_id": self.driver_1.id,
            "start_datetime": "2027-02-12 01:00:00",
            "end_datetime": "2027-02-12 05:00:00",
            "seat_capacity_snapshot": "7",
        })
        trip.action_confirm()

        with self.assertRaises(AccessError):
            trip.with_user(self.user_driver).action_open_reassign_wizard()
        with self.assertRaises(AccessError):
            trip.with_user(self.user_driver).reassign_trip(
                self.veh_7b.id, self.driver_2.id, "Unauthorized try"
            )

        orig_execute = self.env.cr.execute

        def fake_execute(query, params=None, *args, **kwargs):
            if isinstance(query, str) and "FOR UPDATE NOWAIT" in query:
                raise pg_errors.LockNotAvailable("could not obtain lock")
            return orig_execute(query, params, *args, **kwargs)

        with patch.object(self.env.cr, "execute", side_effect=fake_execute):
            with self.assertRaises(UserError):
                trip.reassign_trip(self.veh_7b, self.driver_2, "Lock contention check")

    def test_03_e2e_dispatch_breakdown_reassign_email_and_unlock(self):
        """E2E: Suggest -> Confirm -> Breakdown Reassign -> Email & Chatter -> Close Maint unlocks."""
        trip = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "start_datetime": "2027-02-15 01:00:00",
            "end_datetime": "2027-02-15 05:00:00",
            "pickup_location": "San bay Tan Son Nhat",
            "dropoff_location": "Ho Tram, Vung Tau",
            "seat_capacity_snapshot": "7",
            "state": "waiting_dispatch",
        })

        # Step 1: Suggest & confirm via PEAK-51 wizard
        sug_action = trip.action_open_dispatch_suggest()
        sug_wiz = self.env["fleet.trip.suggest.wizard"].with_user(self.user_dispatcher).browse(
            sug_action["res_id"]
        )
        line_a = sug_wiz.line_ids.filtered(lambda l: l.vehicle_id == self.veh_7a)[:1]
        self.assertTrue(line_a)
        line_a.action_apply_and_confirm()
        self.assertEqual(trip.state, "confirmed")

        # Step 2: Breakdown reassign via PEAK-53 wizard + email notification (PEAK-54)
        mail_count_before = self.env["mail.mail"].sudo().search_count([
            ("model", "=", "fleet.trip"),
            ("res_id", "=", trip.id),
        ])
        re_action = trip.action_open_reassign_wizard()
        re_wiz = self.env["fleet.trip.reassign.wizard"].with_user(self.user_dispatcher).browse(
            re_action["res_id"]
        )
        re_wiz.breakdown_reason = "Bể lốp trước, đổi xe hỗ trợ ngay"
        re_wiz.send_customer_email = True
        re_wiz.line_ids[0].action_confirm_reassign()

        mails = self.env["mail.mail"].sudo().search([
            ("model", "=", "fleet.trip"),
            ("res_id", "=", trip.id),
        ])
        self.assertEqual(len(mails), mail_count_before + 1)
        mail = mails[0]
        self.assertIn(trip.name, mail.subject or "")
        body = mail.body_html or ""
        self.assertIn("51A-530.02", body)
        self.assertIn("Tai Xe Thay The", body)
        self.assertIn("0909888777", body)
        self.assertIn("15/02/2027 08:00 UTC+7", body)
        self.assertIn("Bể lốp trước", body)

        # Step 3: Completing maintenance unlocks broken vehicle again
        req = self.MaintReq.search([("vehicle_id", "=", self.veh_7a.id)], limit=1)
        req.write({"stage_id": self.repaired_stage.id, "close_date": date(2027, 2, 16)})
        self.assertFalse(self.veh_7a.peak_maintenance_locked)
        unlocked = self.Trip.suggest_vehicle_driver({
            "start_datetime": "2027-02-17 01:00:00",
            "end_datetime": "2027-02-17 05:00:00",
            "seat_capacity": "7",
        })
        self.assertIn(self.veh_7a.id, [s["vehicle_id"] for s in unlocked])

        # Step 4: Missing partner email does not crash reassignment
        trip_no_email = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner_no_email.id,
            "vehicle_id": self.veh_7a.id,
            "driver_employee_id": self.driver_1.id,
            "start_datetime": "2027-02-18 01:00:00",
            "end_datetime": "2027-02-18 05:00:00",
            "seat_capacity_snapshot": "7",
        })
        trip_no_email.action_confirm()
        trip_no_email.reassign_trip(self.veh_7b, self.driver_2, "No email partner test")
        self.assertEqual(trip_no_email.vehicle_id, self.veh_7b)

    def test_04_save_breakdown_without_reassign_when_fleet_full(self):
        """Dispatcher can save breakdown report & lock broken vehicle even with 0 replacements."""
        # Lock/occupy the other vehicles so even adjacent slots have 0 replacements
        busy_trip = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "vehicle_id": self.veh_7b.id,
            "driver_employee_id": self.driver_2.id,
            "start_datetime": "2027-02-19 18:00:00",
            "end_datetime": "2027-02-20 12:00:00",
            "seat_capacity_snapshot": "7",
        })
        busy_trip.action_confirm()
        maint_16 = self.MaintReq.create({
            "name": "Busy lock 16S",
            "vehicle_id": self.veh_16.id,
            "maintenance_type": "preventive",
        })

        trip = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "vehicle_id": self.veh_7a.id,
            "driver_employee_id": self.driver_1.id,
            "start_datetime": "2027-02-20 01:00:00",
            "end_datetime": "2027-02-20 05:00:00",
            "seat_capacity_snapshot": "7",
        })
        trip.action_confirm()
        trip.action_start()

        with self.assertRaises(AccessError):
            trip.with_user(self.user_driver).report_breakdown_only("Unauthorized save")

        action = trip.action_open_reassign_wizard()
        wiz = self.env["fleet.trip.reassign.wizard"].with_user(self.user_dispatcher).browse(
            action["res_id"]
        )
        self.assertFalse(wiz.has_suggestions)
        wiz.breakdown_reason = "No replacement available mid-route"
        res = wiz.action_save_breakdown()
        self.assertEqual(res["type"], "ir.actions.act_window_close")

        # Broken vehicle is locked & logged; trip stays in_progress; no customer email sent
        self.assertTrue(self.veh_7a.peak_maintenance_locked)
        self.assertEqual(trip.state, "in_progress")
        self.assertEqual(trip.vehicle_id, self.veh_7a)
        open_reqs = self.MaintReq.search([
            ("vehicle_id", "=", self.veh_7a.id),
            ("peak_trip_id", "=", trip.id),
        ])
        self.assertEqual(len(open_reqs), 1)
        self.assertEqual(
            self.env["mail.mail"].sudo().search_count([
                ("model", "=", "fleet.trip"),
                ("res_id", "=", trip.id),
            ]),
            0,
        )
        self.assertTrue(trip.activity_ids)

        # Once another vehicle frees up, reassigning reuses the existing maintenance request
        maint_16.write({"stage_id": self.repaired_stage.id, "close_date": date(2027, 2, 20)})
        busy_trip.action_cancel()
        trip.reassign_trip(self.veh_7b, self.driver_2, "Swapped once 7b became free")
        self.assertEqual(trip.vehicle_id, self.veh_7b)
        self.assertEqual(
            self.MaintReq.search_count([
                ("vehicle_id", "=", self.veh_7a.id),
                ("peak_trip_id", "=", trip.id),
            ]),
            1,
        )

    def test_05_sales_rbac_and_dispatcher_manager_maintenance_visibility_unlock(self):
        """Sales is blocked from dispatch/reassign RPCs; Dispatcher & Manager can read/close maintenance and sync Quota/AI."""
        from ..services.ai_tools_booking import check_vehicle_availability

        trip = self.Trip.with_user(self.user_dispatcher).create({
            "partner_id": self.partner.id,
            "vehicle_id": self.veh_7a.id,
            "driver_employee_id": self.driver_1.id,
            "start_datetime": "2027-02-22 01:00:00",
            "end_datetime": "2027-02-22 05:00:00",
            "seat_capacity_snapshot": "7",
        })
        trip.action_confirm()

        # Sales has write ACL on fleet.trip, so server-side RBAC must still reject all dispatch/breakdown RPCs
        trip_as_sales = trip.with_user(self.user_sales)
        with self.assertRaises(AccessError):
            trip_as_sales.action_open_dispatch_suggest()
        with self.assertRaises(AccessError):
            trip_as_sales.action_open_reassign_wizard()
        with self.assertRaises(AccessError):
            trip_as_sales.reassign_trip(self.veh_7b.id, self.driver_2.id, "Sales blocked")
        with self.assertRaises(AccessError):
            trip_as_sales.report_breakdown_only("Sales blocked save")

        # Dispatcher creates breakdown request -> owns it & can read/cancel without sudo()
        req = trip.with_user(self.user_dispatcher).report_breakdown_only(
            "Dispatcher visibility check"
        )
        self.assertTrue(req)
        self.assertEqual(req.owner_user_id, self.user_dispatcher)

        disp_reqs = self.MaintReq.with_user(self.user_dispatcher).search([("id", "=", req.id)])
        self.assertEqual(len(disp_reqs), 1)
        mgr_reqs = self.MaintReq.with_user(self.user_manager).search([("id", "=", req.id)])
        self.assertEqual(len(mgr_reqs), 1)

        # While open, Quota (sale_crm_ext) and AI (ai_tools_booking) both see veh_7a locked
        avail_ids, _locked_ids = self.env["sale.order"]._get_available_vehicle_ids(self.env, "7")
        self.assertNotIn(self.veh_7a.id, avail_ids)
        ai_res = check_vehicle_availability(
            self.env(user=self.user_dispatcher),
            seat_type="7",
            start_dt="2027-02-23 08:00:00",
            end_dt="2027-02-23 12:00:00",
        )
        self.assertEqual(ai_res["maintenance_locked_count"], 1)
        self.assertEqual(ai_res["available_count"], 1)  # only veh_7b

        # Dispatcher cancels the maintenance request (state='cancelled', no close_date/fold)
        if hasattr(disp_reqs, "cancel_equipment_request"):
            disp_reqs.cancel_equipment_request()
        else:
            disp_reqs.write({"state": "cancelled"})

        # Both Quota and AI tools immediately recognize veh_7a is unlocked again
        self.assertFalse(self.veh_7a.peak_maintenance_locked)
        avail_ids_after, _locked_after = self.env["sale.order"]._get_available_vehicle_ids(self.env, "7")
        self.assertIn(self.veh_7a.id, avail_ids_after)
        ai_res_after = check_vehicle_availability(
            self.env(user=self.user_dispatcher),
            seat_type="7",
            start_dt="2027-02-23 08:00:00",
            end_dt="2027-02-23 12:00:00",
        )
        self.assertEqual(ai_res_after["maintenance_locked_count"], 0)
        self.assertEqual(ai_res_after["available_count"], 2)

        # Manager can also close a request created by Dispatcher
        req2 = trip.with_user(self.user_dispatcher).report_breakdown_only("Manager close check")
        self.MaintReq.with_user(self.user_manager).browse(req2.id).write({
            "stage_id": self.repaired_stage.id,
            "close_date": date(2027, 2, 22),
        })
        self.assertFalse(self.veh_7a.peak_maintenance_locked)
