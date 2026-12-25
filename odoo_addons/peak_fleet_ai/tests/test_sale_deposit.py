# -*- coding: utf-8 -*-
from datetime import datetime, timedelta

from odoo.exceptions import UserError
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
        model = cls.env["fleet.vehicle.model"].create({
            "name": "PEAK17 Innova 7C",
            "brand_id": brand.id,
        })
        # Only 1 vehicle of 7-seat class for strict quota testing.
        cls.vehicle_7 = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-170.07",
            "peak_seat_class": "7",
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
        cls.base_start = datetime(2027, 2, 10, 1, 0, 0)
        cls.base_end = datetime(2027, 2, 10, 10, 0, 0)

    def _create_order(self, start_dt=None, end_dt=None, pricing=None):
        pricing = pricing or self.pricing_vt_7
        return self.env["sale.order"].create({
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
        })

    def test_01_confirm_deposit_creates_trip_and_snapshot_br15(self):
        order = self._create_order()
        self.assertEqual(order.peak_base_price_snapshot, 2200000.0)
        self.assertEqual(order.peak_deposit_amount, 660000.0)

        order.action_confirm_deposit()
        self.assertEqual(order.peak_deposit_state, "deposited")
        self.assertTrue(order.peak_confirmed_deposit_at)
        self.assertTrue(order.peak_trip_id)

        trip = order.peak_trip_id
        self.assertEqual(trip.state, "waiting_dispatch")
        self.assertEqual(trip.sale_order_id, order)
        self.assertEqual(trip.deposit_amount, 660000.0)
        self.assertEqual(trip.base_price_snapshot, 2200000.0)
        self.assertEqual(trip.route_pricing_ref_id, self.pricing_vt_7.id)

        # BR-15: editing master pricing must not affect confirmed order or trip.
        self.pricing_vt_7.write({"base_price": 3500000.0, "extra_km_price": 15000.0})
        order.invalidate_recordset()
        trip.invalidate_recordset()
        self.assertEqual(order.peak_base_price_snapshot, 2200000.0)
        self.assertEqual(trip.base_price_snapshot, 2200000.0)
        self.assertEqual(trip.extra_km_price_snapshot, 8000.0)

    def test_02_quota_lock_blocks_second_overlapping_order_br14(self):
        order_a = self._create_order()
        order_b = self._create_order()

        order_a.action_confirm_deposit()
        with self.assertRaises(UserError):
            order_b.action_confirm_deposit()
        self.assertEqual(order_b.peak_deposit_state, "unpaid")
        self.assertFalse(order_b.peak_trip_id)

    def test_03_turnaround_buffer_60_minutes(self):
        order_a = self._create_order()
        order_a.action_confirm_deposit()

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

    def test_04_cancel_refund_3_tiers_and_release_quota(self):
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

        # Cancel order_1 at 3 days before departure -> 50% refund & frees quota.
        order_1.action_cancel_deposit(cancel_dt=self.base_start - timedelta(days=3))
        self.assertEqual(order_1.peak_deposit_state, "cancelled")
        self.assertEqual(order_1.peak_refund_amount, 330000.0)
        self.assertEqual(order_1.peak_trip_id.state, "cancelled")

        # Next order can now confirm the released slot.
        order_2 = self._create_order()
        order_2.action_confirm_deposit()
        self.assertEqual(order_2.peak_deposit_state, "deposited")

    def test_05_cannot_change_route_price_after_deposit(self):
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

    def test_06_crm_lead_quotation_context(self):
        lead = self.env["crm.lead"].create({
            "name": "PEAK17 Lead",
            "partner_id": self.partner.id,
            "peak_route_pricing_id": self.pricing_vt_7.id,
            "peak_seat_class": "7",
            "peak_start_datetime": self.base_start,
            "peak_end_datetime": self.base_end,
            "peak_pickup_location": "District 3",
            "peak_dropoff_location": "Vung Tau",
        })
        ctx = lead._prepare_peak_quotation_context()
        self.assertEqual(ctx["default_peak_route_pricing_id"], self.pricing_vt_7.id)
        self.assertEqual(ctx["default_peak_seat_class"], "7")
        self.assertEqual(ctx["default_peak_pickup_location"], "District 3")
