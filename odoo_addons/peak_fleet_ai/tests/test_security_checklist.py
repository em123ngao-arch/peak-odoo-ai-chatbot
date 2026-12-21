from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged("post_install", "-at_install")
class TestPeakSecurityAndChecklist(TransactionCase):
    """Verify RBAC isolation and fleet.trip.checklist constraints for PEAK-13."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_driver = cls.env.ref("peak_fleet_ai.group_peak_fleet_driver")
        cls.group_sales = cls.env.ref("peak_fleet_ai.group_peak_fleet_sales")
        cls.group_dispatcher = cls.env.ref("peak_fleet_ai.group_peak_fleet_dispatcher")
        cls.group_manager = cls.env.ref("peak_fleet_ai.group_peak_fleet_manager")

        Users = cls.env["res.users"].with_context(no_reset_password=True)
        cls.user_driver_a = Users.create({
            "name": "Driver A",
            "login": "peak_driver_a_test",
            "group_ids": [(6, 0, [cls.group_driver.id])],
        })
        cls.user_driver_b = Users.create({
            "name": "Driver B",
            "login": "peak_driver_b_test",
            "group_ids": [(6, 0, [cls.group_driver.id])],
        })
        cls.user_sales = Users.create({
            "name": "Sales User",
            "login": "peak_sales_test",
            "group_ids": [(6, 0, [cls.group_sales.id])],
        })
        cls.user_dispatcher = Users.create({
            "name": "Dispatcher User",
            "login": "peak_dispatcher_test",
            "group_ids": [(6, 0, [cls.group_dispatcher.id])],
        })
        cls.user_manager = Users.create({
            "name": "Manager User",
            "login": "peak_manager_test",
            "group_ids": [(6, 0, [cls.group_manager.id, cls.env.ref("hr.group_hr_user").id])],
        })

        cls.emp_a = cls.env["hr.employee"].create({
            "name": "Driver A",
            "user_id": cls.user_driver_a.id,
        })
        cls.emp_b = cls.env["hr.employee"].create({
            "name": "Driver B",
            "user_id": cls.user_driver_b.id,
        })

        brand = cls.env["fleet.vehicle.model.brand"].create({"name": "PEAK Brand"})
        model = cls.env["fleet.vehicle.model"].create({
            "name": "PEAK Innova",
            "brand_id": brand.id,
        })
        cls.vehicle_a = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-999.01",
            "driver_employee_id": cls.emp_a.id,
        })
        cls.vehicle_b = cls.env["fleet.vehicle"].create({
            "model_id": model.id,
            "license_plate": "51A-999.02",
            "driver_employee_id": cls.emp_b.id,
        })

        cls.expense_product = cls.env["product.product"].search(
            [("can_be_expensed", "=", True)], limit=1
        )
        if not cls.expense_product:
            cls.expense_product = cls.env["product.product"].create({
                "name": "Fuel Test",
                "can_be_expensed": True,
                "type": "service",
            })

    def test_01_driver_checklist_isolation(self):
        """Driver A can manage own checklist, cannot read/write/unlink Driver B's."""
        checklist_a = self.env["fleet.trip.checklist"].with_user(self.user_driver_a).create({
            "name": "CHK-A-01",
            "phase": "pre_trip",
            "vehicle_id": self.vehicle_a.id,
            "driver_employee_id": self.emp_a.id,
            "odometer_km": 42000.0,
        })
        checklist_a.with_user(self.user_driver_a).write({
            "odometer_km": 42010.0,
            "notes": "Checked tires",
        })
        self.assertEqual(checklist_a.odometer_km, 42010.0)
        checklist_a.with_user(self.user_driver_a).action_confirm()
        self.assertEqual(checklist_a.state, "confirmed")

        checklist_b = self.env["fleet.trip.checklist"].sudo().create({
            "name": "CHK-B-01",
            "phase": "pre_trip",
            "vehicle_id": self.vehicle_b.id,
            "driver_employee_id": self.emp_b.id,
            "odometer_km": 15000.0,
        })

        visible_to_a = self.env["fleet.trip.checklist"].with_user(self.user_driver_a).search([
            ("id", "in", [checklist_a.id, checklist_b.id])
        ])
        self.assertEqual(visible_to_a, checklist_a)

        with self.assertRaises(AccessError):
            checklist_b.with_user(self.user_driver_a).read(["name"])

        with self.assertRaises(AccessError):
            checklist_b.with_user(self.user_driver_a).write({"notes": "Tamper"})

        with self.assertRaises(AccessError):
            checklist_a.with_user(self.user_driver_a).unlink()

    def test_02_driver_cannot_create_for_other_driver_or_negative_odo(self):
        """Driver A cannot create a checklist assigned to Driver B or with negative km."""
        with self.assertRaises(AccessError):
            self.env["fleet.trip.checklist"].with_user(self.user_driver_a).create({
                "name": "CHK-FAKE",
                "vehicle_id": self.vehicle_b.id,
                "driver_employee_id": self.emp_b.id,
                "odometer_km": 100.0,
            })

        with self.assertRaises(ValidationError):
            self.env["fleet.trip.checklist"].sudo().create({
                "name": "CHK-NEG",
                "vehicle_id": self.vehicle_a.id,
                "driver_employee_id": self.emp_a.id,
                "odometer_km": -5.0,
            })

    def test_03_sales_readonly_dispatcher_and_manager_access(self):
        """Sales is read-only; Dispatcher and Manager have full CRUD on checklist."""
        checklist = self.env["fleet.trip.checklist"].with_user(self.user_dispatcher).create({
            "name": "CHK-MGR-01",
            "vehicle_id": self.vehicle_a.id,
            "driver_employee_id": self.emp_a.id,
            "odometer_km": 1000.0,
        })
        self.assertEqual(
            checklist.with_user(self.user_sales).read(["name"])[0]["name"],
            "CHK-MGR-01",
        )
        with self.assertRaises(AccessError):
            checklist.with_user(self.user_sales).write({"notes": "Unauthorized"})
        with self.assertRaises(AccessError):
            self.env["fleet.trip.checklist"].with_user(self.user_sales).create({
                "name": "CHK-SALES-DENIED",
                "vehicle_id": self.vehicle_a.id,
                "driver_employee_id": self.emp_a.id,
                "odometer_km": 1000.0,
            })

        checklist.with_user(self.user_manager).write({"notes": "Reviewed by Manager"})
        self.assertEqual(checklist.notes, "Reviewed by Manager")

    def test_04_driver_expense_isolation(self):
        """Driver A can read/write own draft expense (manual fallback), not Driver B's or approve."""
        exp_a = self.env["hr.expense"].with_user(self.user_driver_a).create({
            "name": "Fuel Driver A",
            "employee_id": self.emp_a.id,
            "product_id": self.expense_product.id,
            "total_amount": 500000.0,
        })
        exp_a.with_user(self.user_driver_a).write({
            "name": "Fuel Driver A (Manual)",
            "total_amount": 550000.0,
        })
        self.assertEqual(exp_a.total_amount, 550000.0)

        exp_b = self.env["hr.expense"].sudo().create({
            "name": "Fuel Driver B",
            "employee_id": self.emp_b.id,
            "product_id": self.expense_product.id,
            "total_amount": 300000.0,
        })

        with self.assertRaises(AccessError):
            exp_b.with_user(self.user_driver_a).read(["name"])

        with self.assertRaises(AccessError):
            exp_b.with_user(self.user_driver_a).write({"total_amount": 1.0})

        with self.assertRaises((AccessError, UserError)):
            exp_a.with_user(self.user_driver_a).action_approve()

        # Approval creates accounting moves and requires a configured expense
        # account; keep this RBAC test focused on the manager's write access.
        exp_a.with_user(self.user_manager).write({"name": "Manager reviewed expense"})
        self.assertEqual(exp_a.name, "Manager reviewed expense")

    def test_05_driver_vehicle_isolation(self):
        """Driver A can read own assigned vehicle only and cannot modify it."""
        self.assertEqual(
            self.vehicle_a.with_user(self.user_driver_a).read(["license_plate"])[0]["license_plate"],
            "51A-999.01",
        )
        with self.assertRaises(AccessError):
            self.vehicle_b.with_user(self.user_driver_a).read(["license_plate"])
        with self.assertRaises(AccessError):
            self.vehicle_a.with_user(self.user_driver_a).write({"license_plate": "51A-000.00"})
