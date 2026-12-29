# -*- coding: utf-8 -*-
from datetime import datetime, timedelta

from odoo import SUPERUSER_ID, api
from odoo.exceptions import AccessError, UserError
from odoo.tests.common import TransactionCase, tagged


@tagged("post_install", "-at_install", "peak_fleet_ai", "peak_17")
class TestSaleDepositQuota(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env["res.partner"].create({
            "name": "PEAK-17 Test Customer",
            "email": "peak17.customer@example.com",
        })
        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "PEAK17 Brand"})
        model_7 = cls.env["fleet.vehicle.model"].create({
            "name": "PEAK17 Innova 7C",
            "brand_id": brand.id,
        })
        model_16 = cls.env["fleet.vehicle.model"].create({
            "name": "PEAK17 Transit 16C",
            "brand_id": brand.id,
        })
        # Count existing vehicles in DB (if any) + create our test fleet cleanly on
        # a dedicated far-future date so demo trips never interfere.
        existing_7 = cls.env["fleet.vehicle"].sudo().search([("peak_seat_class", "=", "7")])
        if existing_7:
            existing_7.write({"peak_seat_class": False})
        existing_16 = cls.env["fleet.vehicle"].sudo().search([("peak_seat_class", "=", "16")])
        if existing_16:
            existing_16.write({"peak_seat_class": False})

        cls.vehicle_7 = cls.env["fleet.vehicle"].create({
            "model_id": model_7.id,
            "license_plate": "51A-170.07",
            "peak_seat_class": "7",
        })
        cls.vehicle_16 = cls.env["fleet.vehicle"].create({
            "model_id": model_16.id,
            "license_plate": "51B-170.16",
            "peak_seat_class": "16",
        })
        cls.service_product = cls.env["product.product"].create({
            "name": "PEAK17 Charter 7-Seat",
            "type": "service",
            "list_price": 2200000.0,
        })
        cls.pricing_vt_7 = cls.env["fleet.route.pricing"].create({
            "route_code": "PEAK17-VT",
            "route_name": "HCM - Vung Tau (Test)",
            "seat_capacity": "7",
            "base_price": 2200000.0,
            "included_km": 250.0,
            "included_hours": 12.0,
            "extra_km_price": 8000.0,
            "extra_hour_price": 120000.0,
            "holiday_rate": 1.15,
            "night_rate": 1.1,
            "deposit_percent": 30.0,
            "toll_note": "BOT actual cost",
        })
        cls.base_start = datetime(2027, 4, 10, 1, 0, 0)
        cls.base_end = datetime(2027, 4, 10, 10, 0, 0)

        Users = cls.env["res.users"].with_context(no_reset_password=True)
        cls.user_sales = Users.create({
            "name": "PEAK17 Sales",
            "login": "peak17_sales_test",
            "group_ids": [(6, 0, [cls.env.ref("peak_fleet_ai.group_peak_fleet_sales").id])],
        })
        cls.user_driver = Users.create({
            "name": "PEAK17 Driver",
            "login": "peak17_driver_test",
            "group_ids": [(6, 0, [cls.env.ref("peak_fleet_ai.group_peak_fleet_driver").id])],
        })
        cls.user_dispatcher = Users.create({
            "name": "PEAK17 Dispatcher",
            "login": "peak17_dispatcher_test",
            "group_ids": [(6, 0, [cls.env.ref("peak_fleet_ai.group_peak_fleet_dispatcher").id])],
        })

    def _create_order(self, start_dt=None, end_dt=None, pricing=None, **extra):
        pricing = pricing or self.pricing_vt_7
        vals = {
            "partner_id": self.partner.id,
            "peak_route_pricing_id": pricing.id,
            "peak_start_datetime": start_dt or self.base_start,
            "peak_end_datetime": end_dt or self.base_end,
            "peak_pickup_location": "District 1, HCMC",
            "peak_dropoff_location": "Vung Tau",
            "peak_trip_type": "round_trip",
            "order_line": [(0, 0, {
                "product_id": self.service_product.id,
                "product_uom_qty": 1,
                "price_unit": pricing.base_price,
            })],
        }
        vals.update(extra)
        return self.env["sale.order"].create(vals)

    def test_01_create_booking_quotation_helper_and_prepayment_percent(self):
        """PEAK-17.1: helper for PEAK-16.3 sets prepayment_percent=0.30, line & BR-15 snapshot."""
        order = self.env["sale.order"].create_booking_quotation(
            partner_id=self.partner.id,
            route_code="PEAK17-VT",
            seat_type="7",
            start_dt=self.base_start,
            end_dt=self.base_end,
            pickup_address="District 1, HCMC",
            dropoff_location="Vung Tau",
            is_holiday_or_weekend=True,
        )
        self.assertEqual(order.state, "draft")
        self.assertAlmostEqual(order.prepayment_percent, 0.30, places=2)
        self.assertEqual(order.peak_base_price_snapshot, 2200000.0)
        # 2,200,000 * 1.15 = 2,530,000 -> 30% deposit = 759,000
        self.assertEqual(order.peak_contract_price_snapshot, 2530000.0)
        self.assertEqual(order.peak_deposit_amount, 759000.0)
        self.assertEqual(len(order.order_line), 1)
        self.assertEqual(order.order_line[0].price_unit, 2530000.0)

        # Mutating master pricing before deposit confirmation must not alter order snapshot.
        self.pricing_vt_7.write({"base_price": 4000000.0})
        order.invalidate_recordset()
        self.assertEqual(order.peak_base_price_snapshot, 2200000.0)
        self.assertEqual(order.peak_contract_price_snapshot, 2530000.0)

        order.action_confirm_deposit()
        self.assertEqual(order.peak_trip_id.base_price_snapshot, 2530000.0)
        self.assertEqual(order.peak_trip_id.route_pricing_id, self.pricing_vt_7)

    def test_02_confirm_deposit_creates_trip_smart_button_and_blocks_duplicate(self):
        """PEAK-17.2: Confirm deposit creates 1 trip, links route_pricing_id, smart button works."""
        order = self._create_order()
        self.assertEqual(order.peak_base_price_snapshot, 2200000.0)
        self.assertEqual(order.peak_deposit_amount, 660000.0)
        self.assertAlmostEqual(order.prepayment_percent, 0.30, places=2)
        self.assertEqual(order.peak_trip_count, 0)

        order.action_confirm_deposit()
        self.assertEqual(order.peak_deposit_state, "deposited")
        self.assertTrue(order.peak_confirmed_deposit_at)
        self.assertTrue(order.peak_trip_id)
        self.assertEqual(order.peak_trip_count, 1)

        action = order.action_view_peak_trip()
        self.assertEqual(action["res_model"], "fleet.trip")
        self.assertEqual(action["res_id"], order.peak_trip_id.id)

        trip = order.peak_trip_id
        self.assertEqual(trip.state, "waiting_dispatch")
        self.assertEqual(trip.sale_order_id, order)
        self.assertEqual(trip.route_pricing_id, self.pricing_vt_7)
        self.assertEqual(trip.route_pricing_ref_id, self.pricing_vt_7.id)
        self.assertEqual(trip.deposit_amount, 660000.0)
        self.assertEqual(trip.base_price_snapshot, 2200000.0)

        # Pressing Confirm Deposit a second time must be blocked.
        with self.assertRaises(UserError):
            order.action_confirm_deposit()

        # BR-15: editing master pricing must not affect confirmed order or trip.
        self.pricing_vt_7.write({"base_price": 3500000.0, "extra_km_price": 15000.0})
        order.invalidate_recordset()
        trip.invalidate_recordset()
        self.assertEqual(order.peak_base_price_snapshot, 2200000.0)
        self.assertEqual(trip.base_price_snapshot, 2200000.0)
        self.assertEqual(trip.extra_km_price_snapshot, 8000.0)

    def test_03_quota_lock_blocks_overlapping_and_turnaround_buffer(self):
        """PEAK-17.3: Blocks overlapping order & <60m turnaround; allows >=60m gap."""
        order_a = self._create_order()
        order_b = self._create_order()

        order_a.action_confirm_deposit()
        with self.assertRaises(UserError):
            order_b.action_confirm_deposit()
        self.assertEqual(order_b.peak_deposit_state, "unpaid")
        self.assertFalse(order_b.peak_trip_id)

        # Starts only 30 min after order_a ends -> blocked by 60-min turnaround.
        order_too_close = self._create_order(
            start_dt=self.base_end + timedelta(minutes=30),
            end_dt=self.base_end + timedelta(hours=4),
        )
        with self.assertRaises(UserError):
            order_too_close.action_confirm_deposit()

        # Starts exactly 60 min after order_a ends -> allowed.
        order_ok = self._create_order(
            start_dt=self.base_end + timedelta(minutes=60),
            end_dt=self.base_end + timedelta(hours=5),
        )
        order_ok.action_confirm_deposit()
        self.assertEqual(order_ok.peak_deposit_state, "deposited")

    def test_04_upgrade_seat_class_and_outbound_partner_release_quota(self):
        """PEAK-17.3 / BR-14: Upgrade deducts from 16-seat pool; outbound partner frees 7-seat slot."""
        order_7 = self._create_order()
        order_7.action_confirm_deposit()

        # 7-seat pool is now full -> upgrade second order to 16-seat pool.
        order_upgrade = self._create_order(peak_seat_class="16")
        order_upgrade.action_confirm_deposit()
        self.assertEqual(order_upgrade.peak_trip_id.seat_capacity_snapshot, "16")

        # 16-seat pool is now also full -> another 16-seat order must be blocked.
        order_16_second = self._create_order(peak_seat_class="16")
        with self.assertRaises(UserError):
            order_16_second.action_confirm_deposit()

        # Outbound partner bypasses internal quota.
        order_out = self._create_order(peak_referral_mode="outbound_partner")
        order_out.action_confirm_deposit()
        self.assertEqual(order_out.peak_trip_id.referral_mode, "outbound_partner")

        # Switching deposited internal order_7 to outbound_partner releases its 7-seat slot.
        order_7.action_switch_to_outbound_partner()
        self.assertEqual(order_7.peak_trip_id.referral_mode, "outbound_partner")

        order_7_next = self._create_order()
        order_7_next.action_confirm_deposit()
        self.assertEqual(order_7_next.peak_deposit_state, "deposited")

    def test_05_cancel_refund_3_tiers_from_sale_and_from_trip(self):
        """PEAK-17.4: 3-tier refund works from both sale.order and fleet.trip and frees quota."""
        order_1 = self._create_order()
        order_1.action_confirm_deposit()

        # >= 7 days before departure -> 100%
        self.assertEqual(
            order_1.compute_refund_amount(self.base_start - timedelta(days=8)),
            660000.0,
        )
        # Between 48h and < 7 days -> 50%
        self.assertEqual(
            order_1.compute_refund_amount(self.base_start - timedelta(days=3)),
            330000.0,
        )
        # < 48h -> 0%
        self.assertEqual(
            order_1.compute_refund_amount(self.base_start - timedelta(hours=24)),
            0.0,
        )

        # Cancel from sale.order at 3 days before departure -> 50% refund & frees quota.
        order_1.action_cancel_deposit(cancel_dt=self.base_start - timedelta(days=3))
        self.assertEqual(order_1.peak_deposit_state, "cancelled")
        self.assertEqual(order_1.state, "cancel")
        self.assertEqual(order_1.peak_refund_amount, 330000.0)
        self.assertEqual(order_1.peak_trip_id.state, "cancelled")
        self.assertEqual(order_1.peak_trip_id.refund_amount, 330000.0)

        # Confirm next order on the released slot, then cancel directly from fleet.trip (<48h -> 0%).
        order_2 = self._create_order()
        order_2.action_confirm_deposit()
        trip_2 = order_2.peak_trip_id
        trip_2.action_cancel(cancel_dt=self.base_start - timedelta(hours=12))
        self.assertEqual(trip_2.state, "cancelled")
        self.assertEqual(trip_2.refund_amount, 0.0)
        self.assertEqual(order_2.peak_deposit_state, "cancelled")
        self.assertEqual(order_2.peak_refund_amount, 0.0)
        self.assertEqual(order_2.state, "cancel")

        # Slot is released again -> order_3 confirms cleanly.
        order_3 = self._create_order()
        order_3.action_confirm_deposit()
        self.assertEqual(order_3.peak_deposit_state, "deposited")

    def test_06_rbac_sales_allowed_driver_and_dispatcher_blocked(self):
        """PEAK-17.2: Server-side RBAC allows Sales and blocks Driver/Dispatcher."""
        order = self._create_order(user_id=self.user_sales.id)

        with self.assertRaises(AccessError):
            order.with_user(self.user_driver).action_confirm_deposit()
        with self.assertRaises(AccessError):
            order.with_user(self.user_dispatcher).action_confirm_deposit()

        order.with_user(self.user_sales).action_confirm_deposit()
        self.assertEqual(order.peak_deposit_state, "deposited")
        self.assertTrue(order.peak_trip_id)

        with self.assertRaises(AccessError):
            order.with_user(self.user_driver).action_cancel_deposit()
        with self.assertRaises(AccessError):
            order.with_user(self.user_dispatcher).action_cancel_deposit()

        order.with_user(self.user_sales).action_cancel_deposit(
            cancel_dt=self.base_start - timedelta(days=10)
        )
        self.assertEqual(order.peak_deposit_state, "cancelled")
        self.assertEqual(order.peak_refund_amount, 660000.0)

    def test_07_cannot_change_route_price_after_deposit(self):
        order = self._create_order()
        order.action_confirm_deposit()
        other_pricing = self.env["fleet.route.pricing"].create({
            "route_code": "PEAK17-DL",
            "route_name": "HCM - Da Lat (Test)",
            "seat_capacity": "7",
            "base_price": 5500000.0,
            "included_km": 600.0,
            "included_hours": 48.0,
            "extra_km_price": 8000.0,
            "extra_hour_price": 120000.0,
            "holiday_rate": 1.2,
            "night_rate": 1.1,
            "deposit_percent": 30.0,
        })
        with self.assertRaises(UserError):
            order.write({"peak_route_pricing_id": other_pricing.id})
        with self.assertRaises(UserError):
            order.write({"peak_is_holiday_or_weekend": True})

    def test_08_crm_lead_quotation_context(self):
        lead = self.env["crm.lead"].create({
            "name": "PEAK17 Lead",
            "partner_id": self.partner.id,
            "peak_route_pricing_id": self.pricing_vt_7.id,
            "peak_seat_class": "7",
            "peak_start_datetime": self.base_start,
            "peak_end_datetime": self.base_end,
            "peak_pickup_location": "District 3",
            "peak_dropoff_location": "Vung Tau",
            "peak_is_holiday_or_weekend": True,
        })
        ctx = lead._prepare_peak_quotation_context()
        self.assertEqual(ctx["default_peak_route_pricing_id"], self.pricing_vt_7.id)
        self.assertEqual(ctx["default_peak_seat_class"], "7")
        self.assertEqual(ctx["default_peak_pickup_location"], "District 3")
        self.assertTrue(ctx["default_peak_is_holiday_or_weekend"])

    def test_09_inherited_qweb_pdf_and_mail_templates(self):
        """PEAK-17.5: Inherited standard Sale Order QWeb PDF & confirm/cancel mail templates."""
        order = self._create_order()
        order.action_confirm_deposit()

        # Verify inherited QWeb report renders cleanly with PEAK trip info.
        html_bytes, _fmt = self.env["ir.actions.report"]._render_qweb_html(
            "sale.report_saleorder", [order.id]
        )
        html_text = html_bytes.decode("utf-8", errors="replace")
        self.assertIn("peak_fleet_booking_info", html_text)
        self.assertIn("PEAK17-VT", html_text)
        self.assertIn(order.peak_trip_id.name, html_text)

        # Verify both email templates exist, define email_from, and reference standard report.
        tpl_confirm = self.env.ref("peak_fleet_ai.mail_template_deposit_confirmed")
        tpl_cancel = self.env.ref("peak_fleet_ai.mail_template_deposit_cancelled")
        std_report = self.env.ref("sale.action_report_saleorder")
        self.assertIn(std_report, tpl_confirm.report_template_ids)
        self.assertIn(std_report, tpl_cancel.report_template_ids)
        self.assertTrue(tpl_confirm.email_from)
        self.assertTrue(tpl_cancel.email_from)

        # Verify rendered email body formats peak_start_datetime in Asia/Saigon (UTC+7):
        # 2027-04-10 01:00:00 UTC -> 10/04/2027 08:00
        rendered_confirm = tpl_confirm._render_field("body_html", [order.id])[order.id]
        self.assertIn("10/04/2027 08:00", rendered_confirm)
        self.assertNotIn("2027-04-10 01:00:00", rendered_confirm)

        # Verify cancellation email also queues cleanly and formats VN timezone.
        order.action_cancel_deposit(cancel_dt=self.base_start - timedelta(days=10))
        self.assertEqual(order.peak_deposit_state, "cancelled")
        rendered_cancel = tpl_cancel._render_field("body_html", [order.id])[order.id]
        self.assertIn("10/04/2027 08:00", rendered_cancel)
        self.assertNotIn("2027-04-10 01:00:00", rendered_cancel)

    def test_10_draft_order_line_sync_on_rate_and_route_change(self):
        """Review #1: Editing holiday/night or route on draft syncs charter order_line price."""
        order = self.env["sale.order"].create_booking_quotation(
            partner_id=self.partner.id,
            route_code="PEAK17-VT",
            seat_type="7",
            start_dt=self.base_start,
            end_dt=self.base_end,
            pickup_address="District 1, HCMC",
        )
        self.assertEqual(order.peak_contract_price_snapshot, 2200000.0)
        self.assertEqual(order.order_line[0].price_unit, 2200000.0)

        # Enable holiday rate (x1.15) -> 2,530,000 on both snapshot and order_line.
        order.write({"peak_is_holiday_or_weekend": True})
        self.assertEqual(order.peak_contract_price_snapshot, 2530000.0)
        self.assertEqual(order.order_line[0].price_unit, 2530000.0)
        self.assertEqual(order.peak_deposit_amount, 759000.0)

        # Enable night rate (x1.1) too -> 2,200,000 * 1.15 * 1.1 = 2,783,000.
        order.write({"peak_is_night": True})
        self.assertEqual(order.peak_contract_price_snapshot, 2783000.0)
        self.assertEqual(order.order_line[0].price_unit, 2783000.0)

        # Switch route to Da Lat (5,500,000 * 1.2 * 1.1 = 7,260,000) -> syncs price & description.
        pricing_dl = self.env["fleet.route.pricing"].create({
            "route_code": "PEAK17-DL-SYNC",
            "route_name": "HCM - Da Lat Sync",
            "seat_capacity": "7",
            "base_price": 5500000.0,
            "included_km": 600.0,
            "included_hours": 48.0,
            "extra_km_price": 8000.0,
            "extra_hour_price": 120000.0,
            "holiday_rate": 1.2,
            "night_rate": 1.1,
            "deposit_percent": 30.0,
        })
        order.write({"peak_route_pricing_id": pricing_dl.id})
        self.assertEqual(order.peak_contract_price_snapshot, 7260000.0)
        self.assertEqual(order.order_line[0].price_unit, 7260000.0)
        self.assertIn("HCM - Da Lat Sync", order.order_line[0].name)

        # Verify PEAK-41 product default_code ('PEAK_CHARTER_SERVICE') is also synced.
        ai_prod = self.env["product.product"].create({
            "name": "AI Charter Service",
            "default_code": "PEAK_CHARTER_SERVICE",
            "type": "service",
            "list_price": 0.0,
        })
        ai_order = self.env["sale.order"].create({
            "partner_id": self.partner.id,
            "peak_route_pricing_id": self.pricing_vt_7.id,
            "peak_start_datetime": self.base_start,
            "peak_end_datetime": self.base_end,
            "order_line": [(0, 0, {
                "product_id": ai_prod.id,
                "name": "AI custom pickup description",
                "product_uom_qty": 1.0,
                "price_unit": 2200000.0,
            })],
        })
        ai_order.write({"peak_is_holiday_or_weekend": True})
        self.assertEqual(ai_order.order_line[0].price_unit, 2530000.0)
        self.assertEqual(ai_order.order_line[0].name, "AI custom pickup description")

    def test_11_cancelled_sale_order_cannot_confirm_deposit(self):
        """Review #3: action_confirm_deposit must reject sale.order in cancel state."""
        order = self._create_order()
        order._action_cancel()
        self.assertEqual(order.state, "cancel")
        with self.assertRaises(UserError):
            order.action_confirm_deposit()
        self.assertEqual(order.peak_deposit_state, "unpaid")
        self.assertFalse(order.peak_trip_id)

    def test_12_deposited_write_guard_and_outbound_switch_guards(self):
        """Review #5: Guard locked fields post-deposit; outbound switch clears assignment & blocks active/done."""
        driver_emp = self.env["hr.employee"].create({
            "name": "PEAK17 Driver Emp",
            "peak_driver_license_class": "B",
            "peak_driver_license_expiry": (self.base_end + timedelta(days=365)).date(),
        })

        order = self._create_order()
        order.action_confirm_deposit()

        # Server-side write guard blocks seat_class, start/end datetime, and deposit_amount after deposit.
        for bad_vals in (
            {"peak_seat_class": "16"},
            {"peak_start_datetime": self.base_start + timedelta(hours=2)},
            {"peak_end_datetime": self.base_end + timedelta(hours=2)},
            {"peak_deposit_amount": 100000.0},
        ):
            with self.assertRaises(UserError):
                order.write(bad_vals)

        # Unrelated field & no-op write on deposited order must still succeed.
        order.write({"note": "Updated note after deposit", "peak_seat_class": order.peak_seat_class})

        # Assign vehicle & driver and confirm trip -> switching to outbound_partner clears them.
        trip = order.peak_trip_id
        trip.write({
            "vehicle_id": self.vehicle_7.id,
            "driver_employee_id": driver_emp.id,
        })
        trip.action_confirm()
        self.assertEqual(trip.state, "confirmed")
        order.action_switch_to_outbound_partner()
        self.assertEqual(trip.referral_mode, "outbound_partner")
        self.assertFalse(trip.vehicle_id)
        self.assertFalse(trip.driver_employee_id)

        # New order in the freed slot -> once trip is in_progress or done, switching to outbound is blocked.
        order_running = self._create_order()
        order_running.action_confirm_deposit()
        trip_running = order_running.peak_trip_id
        trip_running.write({
            "vehicle_id": self.vehicle_7.id,
            "driver_employee_id": driver_emp.id,
        })
        trip_running.action_confirm()
        trip_running.action_start()
        self.assertEqual(trip_running.state, "in_progress")
        with self.assertRaises(UserError):
            order_running.action_switch_to_outbound_partner()

        trip_running.write({"start_odometer": 1000.0, "end_odometer": 1200.0})
        trip_running.action_done()
        self.assertEqual(trip_running.state, "done")
        with self.assertRaises(UserError):
            order_running.action_switch_to_outbound_partner()


@tagged("post_install", "-at_install", "peak_fleet_ai", "peak_17")
class TestSaleDepositConcurrency(TransactionCase):
    """PEAK-17.3: Cross-connection lock exclusion & REPEATABLE READ race on last quota slot."""

    def test_01_quota_advisory_lock_repeatable_read_race(self):
        """Prove two concurrent PostgreSQL REPEATABLE READ transactions cannot exceed quota.

        Note: Odoo 20 holds Registry._lock on the main thread during post-install
        tests, so child threads cannot call Registry(dbname). Interleaving two real
        independent PostgreSQL connections (cr1, cr2) with frozen REPEATABLE READ
        snapshots deterministically reproduces the exact concurrent HTTP race.
        (For OS-level 2-thread verification in odoo shell, see scripts/run_peak17_concurrency.py.)
        """
        reg = self.env.registry
        seat_class = "45"
        start_dt = datetime(2027, 8, 15, 2, 0, 0)
        end_dt = datetime(2027, 8, 15, 10, 0, 0)
        cleanup = {
            "brand_id": None,
            "model_id": None,
            "veh_id": None,
            "partner_id": None,
            "product_id": None,
            "pricing_id": None,
            "filler_trip_ids": [],
            "order_ids": [],
            "trip_ids": [],
        }
        try:
            with reg.cursor() as setup_cr:
                senv = api.Environment(setup_cr, SUPERUSER_ID, {})
                lock_key = senv["sale.order"]._get_quota_lock_key(seat_class)
                existing_45 = senv["fleet.vehicle"].search_count([("peak_seat_class", "=", seat_class)])
                if existing_45 == 0:
                    b = senv["fleet.vehicle.model.brand"].create({"name": "[P17-2T] Brand"})
                    m = senv["fleet.vehicle.model"].create({"name": "[P17-2T] Bus 45", "brand_id": b.id})
                    v = senv["fleet.vehicle"].create({
                        "model_id": m.id,
                        "license_plate": "51B-P17.45",
                        "peak_seat_class": seat_class,
                    })
                    cleanup["brand_id"] = b.id
                    cleanup["model_id"] = m.id
                    cleanup["veh_id"] = v.id
                    total_45 = 1
                else:
                    total_45 = existing_45

                p = senv["res.partner"].create({"name": "[P17-2T] Customer"})
                prod = senv["product.product"].create({
                    "name": "[P17-2T] Bus 45 Service",
                    "type": "service",
                    "list_price": 6000000.0,
                })
                pr = senv["fleet.route.pricing"].create({
                    "route_code": "P17-2T-VT",
                    "route_name": "HCM - VT 45C 2T",
                    "seat_capacity": seat_class,
                    "base_price": 6000000.0,
                    "included_km": 250.0,
                    "included_hours": 12.0,
                    "extra_km_price": 18000.0,
                    "extra_hour_price": 250000.0,
                    "holiday_rate": 1.15,
                    "night_rate": 1.1,
                    "deposit_percent": 30.0,
                })
                cleanup["partner_id"] = p.id
                cleanup["product_id"] = prod.id
                cleanup["pricing_id"] = pr.id

                for _i in range(max(0, total_45 - 1)):
                    ft = senv["fleet.trip"].create({
                        "partner_id": p.id,
                        "seat_capacity_snapshot": seat_class,
                        "start_datetime": start_dt,
                        "end_datetime": end_dt,
                        "referral_mode": "direct",
                        "state": "waiting_dispatch",
                    })
                    cleanup["filler_trip_ids"].append(ft.id)

                base_vals = {
                    "partner_id": p.id,
                    "peak_route_pricing_id": pr.id,
                    "peak_start_datetime": start_dt,
                    "peak_end_datetime": end_dt,
                    "peak_pickup_location": "Quan 1",
                    "peak_dropoff_location": "Vung Tau",
                    "order_line": [(0, 0, {
                        "product_id": prod.id,
                        "product_uom_qty": 1,
                        "price_unit": 6000000.0,
                    })],
                }
                so_a = senv["sale.order"].create(dict(base_vals))
                so_b = senv["sale.order"].create(dict(base_vals))
                cleanup["order_ids"] = [so_a.id, so_b.id]
                setup_cr.commit()

            # Open TWO concurrent PostgreSQL connections and freeze both REPEATABLE READ
            # snapshots BEFORE either order confirms (exact worst-case HTTP race).
            cr1 = reg.cursor()
            cr2 = reg.cursor()
            try:
                cr1.execute("SELECT 1")
                cr2.execute("SELECT 1")

                env1 = api.Environment(cr1, SUPERUSER_ID, {})
                env2 = api.Environment(cr2, SUPERUSER_ID, {})

                order_a = env1["sale.order"].browse(cleanup["order_ids"][0])
                order_b = env2["sale.order"].browse(cleanup["order_ids"][1])

                # Connection 1 confirms deposit and holds advisory xact lock until commit.
                order_a.action_confirm_deposit()
                trip_a_id = order_a.peak_trip_id.id
                cleanup["trip_ids"].append(trip_a_id)

                # While cr1 holds lock, cr2 CANNOT acquire the same seat-class lock.
                cr2.execute("SELECT pg_try_advisory_xact_lock(hashtext(%s))", [lock_key])
                self.assertFalse(cr2.fetchone()[0])

                # Commit cr1 -> releases lock, persists trip_a.
                cr1.commit()

                # Prove cr2's own REPEATABLE READ snapshot STILL cannot see trip_a!
                self.assertEqual(
                    env2["fleet.trip"].search_count([("id", "=", trip_a_id)]),
                    0,
                )

                # Connection 2 now acquires lock & MUST still detect trip_a via fresh post-lock cursor!
                with self.assertRaises(UserError):
                    order_b.action_confirm_deposit()
                cr2.rollback()
            finally:
                cr1.close()
                cr2.close()

            # Verify DB final state: order_a deposited (1 trip), order_b unpaid (0 trips).
            with reg.cursor() as verify_cr:
                venv = api.Environment(verify_cr, SUPERUSER_ID, {})
                oa = venv["sale.order"].browse(cleanup["order_ids"][0])
                ob = venv["sale.order"].browse(cleanup["order_ids"][1])
                self.assertEqual(oa.peak_deposit_state, "deposited")
                self.assertTrue(oa.peak_trip_id)
                self.assertEqual(ob.peak_deposit_state, "unpaid")
                self.assertFalse(ob.peak_trip_id)
                verify_cr.rollback()
        finally:
            with reg.cursor() as clean_cr:
                cenv = api.Environment(clean_cr, SUPERUSER_ID, {})
                all_trips = cleanup["filler_trip_ids"] + cleanup["trip_ids"]
                if all_trips:
                    cenv["fleet.trip"].sudo().browse(all_trips).exists().unlink()
                if cleanup["order_ids"]:
                    for oid in cleanup["order_ids"]:
                        o = cenv["sale.order"].sudo().browse(oid).exists()
                        if o:
                            if o.state in ("sale", "sent"):
                                o._action_cancel()
                            o.write({"state": "draft"})
                            o.unlink()
                if cleanup["pricing_id"]:
                    cenv["fleet.route.pricing"].sudo().browse(cleanup["pricing_id"]).exists().unlink()
                if cleanup["product_id"]:
                    cenv["product.product"].sudo().browse(cleanup["product_id"]).exists().unlink()
                if cleanup["partner_id"]:
                    cenv["res.partner"].sudo().browse(cleanup["partner_id"]).exists().unlink()
                if cleanup["veh_id"]:
                    cenv["fleet.vehicle"].sudo().browse(cleanup["veh_id"]).exists().unlink()
                if cleanup["model_id"]:
                    cenv["fleet.vehicle.model"].sudo().browse(cleanup["model_id"]).exists().unlink()
                if cleanup["brand_id"]:
                    cenv["fleet.vehicle.model.brand"].sudo().browse(cleanup["brand_id"]).exists().unlink()
                clean_cr.commit()

    def test_02_repeatable_read_draft_confirm_and_maintenance_lock(self):
        """Review #4: Detect concurrently confirmed draft trip & newly maintenance-locked vehicle."""
        reg = self.env.registry
        seat_class = "29"
        start_dt = datetime(2027, 9, 20, 2, 0, 0)
        end_dt = datetime(2027, 9, 20, 10, 0, 0)
        cleanup = {
            "brand_id": None,
            "model_id": None,
            "veh_id": None,
            "emp_id": None,
            "partner_id": None,
            "product_id": None,
            "pricing_id": None,
            "filler_trip_ids": [],
            "draft_trip_id": None,
            "order_ids": [],
        }
        try:
            with reg.cursor() as setup_cr:
                senv = api.Environment(setup_cr, SUPERUSER_ID, {})
                existing_29 = senv["fleet.vehicle"].search([("peak_seat_class", "=", seat_class)])
                b = senv["fleet.vehicle.model.brand"].create({"name": "[P17-RR] Brand"})
                m = senv["fleet.vehicle.model"].create({"name": "[P17-RR] Bus 29", "brand_id": b.id})
                v = senv["fleet.vehicle"].create({
                    "model_id": m.id,
                    "license_plate": "51B-P17.29",
                    "peak_seat_class": seat_class,
                })
                emp = senv["hr.employee"].create({
                    "name": "[P17-RR] Driver 29",
                    "peak_driver_license_class": "D2",
                    "peak_driver_license_expiry": (end_dt + timedelta(days=365)).date(),
                })
                p = senv["res.partner"].create({"name": "[P17-RR] Customer"})
                prod = senv["product.product"].create({
                    "name": "[P17-RR] Bus 29 Service",
                    "type": "service",
                    "list_price": 4500000.0,
                })
                pr = senv["fleet.route.pricing"].create({
                    "route_code": "P17-RR-VT",
                    "route_name": "HCM - VT 29C RR",
                    "seat_capacity": seat_class,
                    "base_price": 4500000.0,
                    "included_km": 250.0,
                    "included_hours": 12.0,
                    "extra_km_price": 15000.0,
                    "extra_hour_price": 200000.0,
                    "holiday_rate": 1.15,
                    "night_rate": 1.1,
                    "deposit_percent": 30.0,
                })
                cleanup.update({
                    "brand_id": b.id,
                    "model_id": m.id,
                    "veh_id": v.id,
                    "emp_id": emp.id,
                    "partner_id": p.id,
                    "product_id": prod.id,
                    "pricing_id": pr.id,
                })

                # Occupy any pre-existing 29-seat vehicles so only v remains free.
                for _i in range(len(existing_29)):
                    ft = senv["fleet.trip"].create({
                        "partner_id": p.id,
                        "seat_capacity_snapshot": seat_class,
                        "start_datetime": start_dt,
                        "end_datetime": end_dt,
                        "referral_mode": "direct",
                        "state": "waiting_dispatch",
                    })
                    cleanup["filler_trip_ids"].append(ft.id)

                # Pre-existing committed DRAFT trip (exists in both cr1 & cr2 snapshots!).
                draft_trip = senv["fleet.trip"].create({
                    "partner_id": p.id,
                    "seat_capacity_snapshot": seat_class,
                    "start_datetime": start_dt,
                    "end_datetime": end_dt,
                    "vehicle_id": v.id,
                    "driver_employee_id": emp.id,
                    "referral_mode": "direct",
                    "state": "draft",
                })
                cleanup["draft_trip_id"] = draft_trip.id

                so_1 = senv["sale.order"].create({
                    "partner_id": p.id,
                    "peak_route_pricing_id": pr.id,
                    "peak_start_datetime": start_dt,
                    "peak_end_datetime": end_dt,
                    "peak_pickup_location": "Quan 1",
                    "peak_dropoff_location": "Vung Tau",
                    "order_line": [(0, 0, {
                        "product_id": prod.id,
                        "product_uom_qty": 1,
                        "price_unit": 4500000.0,
                    })],
                })
                so_2 = senv["sale.order"].create({
                    "partner_id": p.id,
                    "peak_route_pricing_id": pr.id,
                    "peak_start_datetime": start_dt,
                    "peak_end_datetime": end_dt,
                    "peak_pickup_location": "Quan 1",
                    "peak_dropoff_location": "Vung Tau",
                    "order_line": [(0, 0, {
                        "product_id": prod.id,
                        "product_uom_qty": 1,
                        "price_unit": 4500000.0,
                    })],
                })
                cleanup["order_ids"] = [so_1.id, so_2.id]
                setup_cr.commit()

            # Case A: cr2 takes REPEATABLE READ snapshot while draft_trip is still 'draft'.
            # cr1 promotes draft_trip -> 'confirmed' and commits. cr2 MUST detect it and block.
            cr1 = reg.cursor()
            cr2 = reg.cursor()
            try:
                cr1.execute("SELECT 1")
                cr2.execute("SELECT 1")
                env1 = api.Environment(cr1, SUPERUSER_ID, {})
                env2 = api.Environment(cr2, SUPERUSER_ID, {})

                # Confirm cr2 sees draft_trip as 'draft' in its frozen snapshot.
                self.assertEqual(env2["fleet.trip"].browse(cleanup["draft_trip_id"]).state, "draft")

                env1["fleet.trip"].browse(cleanup["draft_trip_id"]).action_confirm()
                cr1.commit()

                # cr2 STILL sees 'draft' in its own snapshot, but action_confirm_deposit MUST block!
                self.assertEqual(env2["fleet.trip"].browse(cleanup["draft_trip_id"]).state, "draft")
                with self.assertRaises(UserError):
                    env2["sale.order"].browse(cleanup["order_ids"][0]).action_confirm_deposit()
                cr2.rollback()
            finally:
                cr1.close()
                cr2.close()

            # Reset draft_trip to cancelled so 1 vehicle slot is free again, then test Case B.
            with reg.cursor() as mid_cr:
                menv = api.Environment(mid_cr, SUPERUSER_ID, {})
                menv["fleet.trip"].browse(cleanup["draft_trip_id"]).action_cancel()
                mid_cr.commit()

            # Case B: cr4 takes REPEATABLE READ snapshot while vehicle v is active & available.
            # cr3 archives vehicle v (or locks it out of service) and commits.
            # cr4 STILL sees v.active=True in its stale snapshot, but MUST detect 0 free vehicles via check_env!
            cr3 = reg.cursor()
            cr4 = reg.cursor()
            try:
                cr3.execute("SELECT 1")
                cr4.execute("SELECT 1")
                env3 = api.Environment(cr3, SUPERUSER_ID, {})
                env4 = api.Environment(cr4, SUPERUSER_ID, {})

                self.assertTrue(env4["fleet.vehicle"].browse(cleanup["veh_id"]).active)

                env3["fleet.vehicle"].browse(cleanup["veh_id"]).write({"active": False})
                cr3.commit()

                self.assertTrue(env4["fleet.vehicle"].browse(cleanup["veh_id"]).active)
                with self.assertRaises(UserError):
                    env4["sale.order"].browse(cleanup["order_ids"][1]).action_confirm_deposit()
                cr4.rollback()
            finally:
                cr3.close()
                cr4.close()
        finally:
            with reg.cursor() as clean_cr:
                cenv = api.Environment(clean_cr, SUPERUSER_ID, {})
                all_trips = list(cleanup["filler_trip_ids"])
                if cleanup["draft_trip_id"]:
                    all_trips.append(cleanup["draft_trip_id"])
                if all_trips:
                    cenv["fleet.trip"].sudo().browse(all_trips).exists().unlink()
                for oid in cleanup["order_ids"]:
                    o = cenv["sale.order"].sudo().browse(oid).exists()
                    if o:
                        if o.state in ("sale", "sent"):
                            o._action_cancel()
                        o.write({"state": "draft"})
                        o.unlink()
                if cleanup["pricing_id"]:
                    cenv["fleet.route.pricing"].sudo().browse(cleanup["pricing_id"]).exists().unlink()
                if cleanup["product_id"]:
                    cenv["product.product"].sudo().browse(cleanup["product_id"]).exists().unlink()
                if cleanup["partner_id"]:
                    cenv["res.partner"].sudo().browse(cleanup["partner_id"]).exists().unlink()
                if cleanup["emp_id"]:
                    cenv["hr.employee"].sudo().browse(cleanup["emp_id"]).exists().unlink()
                if cleanup["veh_id"]:
                    cenv["fleet.vehicle"].sudo().with_context(active_test=False).browse(cleanup["veh_id"]).exists().unlink()
                if cleanup["model_id"]:
                    cenv["fleet.vehicle.model"].sudo().browse(cleanup["model_id"]).exists().unlink()
                if cleanup["brand_id"]:
                    cenv["fleet.vehicle.model.brand"].sudo().browse(cleanup["brand_id"]).exists().unlink()
                clean_cr.commit()
