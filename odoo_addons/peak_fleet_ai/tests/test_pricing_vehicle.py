from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestRoutePricing(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.pricing_model = cls.env["fleet.route.pricing"]
        cls.pricing_values = {
            "route_code": "TEST-11",
            "route_name": "Test route",
            "seat_capacity": "7",
            "base_price": 1000000,
            "included_km": 100,
            "included_hours": 10,
            "extra_km_price": 10000,
            "extra_hour_price": 50000,
            "holiday_rate": 1.2,
            "night_rate": 1.1,
            "deposit_percent": 30,
        }

    def test_negative_base_price_is_rejected(self):
        with self.assertRaises(ValidationError):
            self.pricing_model.create({**self.pricing_values, "base_price": -1})

    def test_trip_snapshot_contains_quoted_values(self):
        pricing = self.pricing_model.create(self.pricing_values)
        snapshot = pricing.get_trip_snapshot_vals()
        self.assertEqual(snapshot["route_pricing_id"], pricing.id)
        self.assertEqual(snapshot["route_code_snapshot"], "TEST-11")
        self.assertEqual(snapshot["route_name_snapshot"], "Test route")
        self.assertEqual(snapshot["seat_capacity_snapshot"], "7")
        self.assertEqual(snapshot["base_price_snapshot"], 1000000)
        self.assertEqual(snapshot["included_km_snapshot"], 100)
        self.assertEqual(snapshot["deposit_percent_snapshot"], 30)
        self.assertEqual(snapshot["currency_id"], pricing.currency_id.id)

    def test_driver_cannot_access_route_pricing(self):
        driver = self.env["res.users"].with_context(no_reset_password=True).create({
            "name": "Pricing Driver",
            "login": "peak_pricing_driver_test",
            "group_ids": [(6, 0, [self.env.ref("peak_fleet_ai.group_peak_fleet_driver").id])],
        })
        pricing = self.pricing_model.create(self.pricing_values)
        with self.assertRaises(AccessError):
            self.pricing_model.with_user(driver).search([("id", "=", pricing.id)])
