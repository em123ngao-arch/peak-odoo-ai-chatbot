# -*- coding: utf-8 -*-
"""
PEAK-29 / POC-04 Verification Script (Odoo 20.0 + PostgreSQL 16).

Run inside Odoo shell:
    Get-Content odoo_addons/peak_fleet_ai/scripts/run_poc_04.py -Raw | `
      docker compose exec -T odoo odoo shell -d odoo_peak --no-http
Or:
    docker compose exec -T odoo odoo shell -d odoo_peak --no-http -c /etc/odoo/odoo.conf
    >>> exec(open('/mnt/extra-addons/peak_fleet_ai/scripts/run_poc_04.py').read())
"""

from datetime import date, datetime
import threading
import time

from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError, ValidationError
from odoo.modules.registry import Registry


TAG = "[POC-04]"
QUOTA_LOCK_KEY = "peak_poc04:quota:7:2026-12-29"


def _create_poc_fixtures(env):
    partner = env["res.partner"].create({"name": f"{TAG} Khach Hang Test"})
    emp_1 = env["hr.employee"].create({
        "name": f"{TAG} Tai Xe 1",
        "tz": "Asia/Saigon",
    })
    emp_2 = env["hr.employee"].create({
        "name": f"{TAG} Tai Xe 2",
        "tz": "Asia/Saigon",
    })
    brand = env["fleet.vehicle.model.brand"].create({"name": f"{TAG} Brand"})
    model = env["fleet.vehicle.model"].create({
        "name": f"{TAG} Innova 7C",
        "brand_id": brand.id,
    })
    vehicle_1 = env["fleet.vehicle"].create({
        "model_id": model.id,
        "license_plate": "51A-POC04.1",
        "driver_employee_id": emp_1.id,
    })
    vehicle_2 = env["fleet.vehicle"].create({
        "model_id": model.id,
        "license_plate": "51A-POC04.2",
        "driver_employee_id": emp_2.id,
    })
    service_product = env["product.product"].create({
        "name": f"{TAG} Dich vu thue xe 7 cho",
        "type": "service",
        "list_price": 3200000.0,
    })
    leave_type = env["hr.work.entry.type"].search(
        [("count_as", "=", "absence"), ("requires_allocation", "=", False)],
        limit=1,
    )
    created_leave_type = False
    if not leave_type:
        leave_type = env["hr.work.entry.type"].create({
            "name": f"{TAG} Nghi Phep",
            "code": "PEAK_POC04_LEAVE",
            "count_as": "absence",
            "requires_allocation": False,
        })
        created_leave_type = True

    return {
        "partner_id": partner.id,
        "emp_1_id": emp_1.id,
        "emp_2_id": emp_2.id,
        "brand_id": brand.id,
        "model_id": model.id,
        "vehicle_1_id": vehicle_1.id,
        "vehicle_2_id": vehicle_2.id,
        "product_id": service_product.id,
        "leave_type_id": leave_type.id,
        "created_leave_type": created_leave_type,
        "trip_ids": [],
        "order_ids": [],
        "leave_ids": [],
        "equipment_ids": [],
        "maint_ids": [],
    }


def _cleanup_fixtures(env, fx):
    env.cr.rollback()
    if fx.get("maint_ids"):
        env["maintenance.request"].sudo().browse(fx["maint_ids"]).exists().unlink()
    if fx.get("equipment_ids"):
        env["maintenance.equipment"].sudo().browse(fx["equipment_ids"]).exists().unlink()
    if fx.get("leave_ids"):
        leaves = env["hr.leave"].sudo().browse(fx["leave_ids"]).exists()
        if leaves:
            leaves.write({"state": "confirm"})
            leaves.unlink()
    if fx.get("trip_ids"):
        trips = env["fleet.trip"].sudo().browse(fx["trip_ids"]).exists()
        if trips:
            trips.write({"state": "draft"})
            trips.unlink()
    if fx.get("order_ids"):
        orders = env["sale.order"].sudo().browse(fx["order_ids"]).exists()
        for order in orders:
            if order.state in ("sale", "sent"):
                order.sudo()._action_cancel()
            elif order.state == "cancel":
                pass
        orders.sudo().write({"state": "draft"})
        orders.sudo().unlink()
    v_ids = [x for x in (fx.get("vehicle_1_id"), fx.get("vehicle_2_id")) if x]
    if v_ids:
        env["fleet.vehicle.assignation.log"].sudo().search(
            [("vehicle_id", "in", v_ids)]
        ).unlink()
        env["fleet.vehicle.odometer"].sudo().search(
            [("vehicle_id", "in", v_ids)]
        ).unlink()
    for model_name, key in [
        ("fleet.vehicle", "vehicle_1_id"),
        ("fleet.vehicle", "vehicle_2_id"),
        ("fleet.vehicle.model", "model_id"),
        ("fleet.vehicle.model.brand", "brand_id"),
        ("hr.employee", "emp_1_id"),
        ("hr.employee", "emp_2_id"),
        ("product.product", "product_id"),
        ("res.partner", "partner_id"),
    ]:
        rec_id = fx.get(key)
        if rec_id:
            env[model_name].sudo().browse(rec_id).exists().unlink()
    if fx.get("created_leave_type") and fx.get("leave_type_id"):
        env["hr.work.entry.type"].sudo().browse(fx["leave_type_id"]).exists().unlink()
    env.cr.commit()


def test_poc04a_for_update_nowait_2_threads(env, fx):
    """Test 1: 2 threads simultaneously call action_confirm() on same vehicle/driver."""
    Trip = env["fleet.trip"]
    t1_trip = Trip.create({
        "partner_id": fx["partner_id"],
        "vehicle_id": fx["vehicle_1_id"],
        "driver_employee_id": fx["emp_1_id"],
        "start_datetime": "2026-12-28 01:00:00",
        "end_datetime": "2026-12-28 05:00:00",
    })
    t2_trip = Trip.create({
        "partner_id": fx["partner_id"],
        "vehicle_id": fx["vehicle_1_id"],
        "driver_employee_id": fx["emp_1_id"],
        "start_datetime": "2026-12-28 07:00:00",
        "end_datetime": "2026-12-28 10:00:00",
    })
    fx["trip_ids"].extend([t1_trip.id, t2_trip.id])
    env.cr.commit()

    dbname = env.cr.dbname
    reg = Registry(dbname)
    lock_acquired = threading.Event()
    t2_finished = threading.Event()
    results = {}

    def worker_1():
        with reg.cursor() as cr1:
            e1 = api.Environment(cr1, SUPERUSER_ID, {})
            trip1 = e1["fleet.trip"].browse(t1_trip.id)
            trip1.action_confirm()
            lock_acquired.set()
            t2_finished.wait(timeout=10)
            cr1.commit()
            results["t1"] = {"ok": True, "state": trip1.state}

    def worker_2():
        lock_acquired.wait(timeout=10)
        t0 = time.perf_counter()
        with reg.cursor() as cr2:
            e2 = api.Environment(cr2, SUPERUSER_ID, {})
            trip2 = e2["fleet.trip"].browse(t2_trip.id)
            try:
                trip2.action_confirm()
                cr2.commit()
                results["t2"] = {"ok": True, "state": trip2.state}
            except UserError as exc:
                cr2.rollback()
                elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
                results["t2"] = {
                    "ok": False,
                    "error_type": type(exc).__name__,
                    "message": str(exc),
                    "latency_ms": elapsed_ms,
                }
            finally:
                t2_finished.set()

    th1 = threading.Thread(target=worker_1)
    th2 = threading.Thread(target=worker_2)
    th1.start()
    th2.start()
    th1.join(timeout=15)
    th2.join(timeout=15)

    env.cr.rollback()
    env.invalidate_all()
    state_1 = Trip.browse(t1_trip.id).state
    state_2 = Trip.browse(t2_trip.id).state
    assert results.get("t1", {}).get("ok") and state_1 == "confirmed", (results, state_1, state_2)
    assert not results.get("t2", {}).get("ok") and state_2 == "draft", (results, state_1, state_2)
    print("[PASS] POC-04A 2-Thread FOR UPDATE NOWAIT:", results, f"DB states=({state_1}, {state_2})")
    return results


def _confirm_quota_deposit(reg, order_id, vehicle_id, emp_id, partner_id, quota_total):
    """BR-14 prototype: serialize deposit confirmation per vehicle class + window.

    Odoo 20 cursors run in REPEATABLE READ isolation level. Acquiring
    pg_advisory_xact_lock on a dedicated lock_cr BEFORE opening the business
    cursor guarantees biz_cr starts its MVCC snapshot strictly AFTER any prior
    lock holder has committed.
    """
    with reg.cursor() as lock_cr:
        lock_cr.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", [QUOTA_LOCK_KEY])
        with reg.cursor() as cr:
            e = api.Environment(cr, SUPERUSER_ID, {})
            active_count = e["fleet.trip"].search_count([
                ("id", "!=", 0),
                ("seat_capacity_snapshot", "=", "7"),
                ("state", "in", ["confirmed", "in_progress"]),
                ("start_datetime", "<", "2026-12-29 06:00:00"),
                ("end_datetime", ">", "2026-12-29 01:00:00"),
            ])
            remaining = quota_total - active_count
            if remaining <= 0:
                cr.rollback()
                lock_cr.rollback()
                raise UserError(
                    f"Het Quota hang 7 cho (active={active_count}/{quota_total}); rollback don."
                )

            order = e["sale.order"].browse(order_id)
            order.action_confirm()
            trip = e["fleet.trip"].create({
                "partner_id": partner_id,
                "vehicle_id": vehicle_id,
                "driver_employee_id": emp_id,
                "seat_capacity_snapshot": "7",
                "start_datetime": "2026-12-29 01:00:00",
                "end_datetime": "2026-12-29 06:00:00",
                "notes": f"Confirmed from {order.name}",
            })
            trip.action_confirm()
            trip_id = trip.id
            so_state = order.state
            cr.commit()
        lock_cr.rollback()
    return trip_id, so_state, remaining


def test_poc04b_quota_advisory_lock_2_threads(env, fx):
    """Test 2: 2 Sales orders compete for the last remaining quota slot (2/2 max)."""
    Trip = env["fleet.trip"]
    Order = env["sale.order"]

    existing_trip = Trip.create({
        "partner_id": fx["partner_id"],
        "vehicle_id": fx["vehicle_1_id"],
        "driver_employee_id": fx["emp_1_id"],
        "seat_capacity_snapshot": "7",
        "start_datetime": "2026-12-29 01:00:00",
        "end_datetime": "2026-12-29 06:00:00",
    })
    existing_trip.action_confirm()
    fx["trip_ids"].append(existing_trip.id)

    so_a = Order.create({
        "partner_id": fx["partner_id"],
        "order_line": [(0, 0, {"product_id": fx["product_id"], "product_uom_qty": 1})],
    })
    so_b = Order.create({
        "partner_id": fx["partner_id"],
        "order_line": [(0, 0, {"product_id": fx["product_id"], "product_uom_qty": 1})],
    })
    fx["order_ids"].extend([so_a.id, so_b.id])
    env.cr.commit()

    dbname = env.cr.dbname
    reg = Registry(dbname)
    barrier = threading.Barrier(2)
    outcomes = {}
    new_trip_ids = []
    lock_list = threading.Lock()

    def run_sales(label, order_id, vehicle_id, emp_id):
        barrier.wait(timeout=10)
        t0 = time.perf_counter()
        try:
            trip_id, so_state, rem_before = _confirm_quota_deposit(
                reg,
                order_id,
                vehicle_id,
                emp_id,
                fx["partner_id"],
                quota_total=2,
            )
            with lock_list:
                new_trip_ids.append(trip_id)
            outcomes[label] = {
                "ok": True,
                "order_state": so_state,
                "trip_id": trip_id,
                "remaining_before": rem_before,
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }
        except UserError as exc:
            outcomes[label] = {
                "ok": False,
                "error": str(exc),
                "latency_ms": round((time.perf_counter() - t0) * 1000, 2),
            }

    th_a = threading.Thread(target=run_sales, args=("SO_A", so_a.id, fx["vehicle_2_id"], fx["emp_2_id"]))
    th_b = threading.Thread(target=run_sales, args=("SO_B", so_b.id, fx["vehicle_2_id"], fx["emp_2_id"]))
    th_a.start()
    th_b.start()
    th_a.join(timeout=15)
    th_b.join(timeout=15)
    fx["trip_ids"].extend(new_trip_ids)

    env.cr.rollback()
    env.invalidate_all()
    confirmed_trips = Trip.search_count([
        ("seat_capacity_snapshot", "=", "7"),
        ("state", "=", "confirmed"),
        ("start_datetime", "=", "2026-12-29 01:00:00"),
    ])
    winners = [k for k, v in outcomes.items() if v["ok"]]
    losers = [k for k, v in outcomes.items() if not v["ok"]]
    assert len(winners) == 1 and len(losers) == 1, outcomes
    assert confirmed_trips == 2, f"Expected 2 confirmed trips, got {confirmed_trips}"
    print(
        "[PASS] POC-04B 2-Thread pg_advisory_xact_lock Quota (2 slots, 1 used, 2 competing):",
        outcomes,
        f"confirmed_trips={confirmed_trips}",
    )
    return outcomes


def test_poc04c_hr_leave_and_maintenance_compat(env, fx):
    """Test 3: hr.leave VN timezone (Asia/Saigon) + maintenance.request compatibility."""
    leave = env["hr.leave"].create({
        "name": f"{TAG} Nghi phep sang chieu VN",
        "employee_id": fx["emp_1_id"],
        "work_entry_type_id": fx["leave_type_id"],
        "request_date_from": date(2026, 12, 30),
        "request_date_to": date(2026, 12, 30),
        "date_from": datetime(2026, 12, 30, 1, 0, 0),   # 08:00 VN
        "date_to": datetime(2026, 12, 30, 10, 0, 0),    # 17:00 VN
    })
    leave.write({"state": "validate"})
    fx["leave_ids"].append(leave.id)

    trip_blocked = env["fleet.trip"].create({
        "partner_id": fx["partner_id"],
        "vehicle_id": fx["vehicle_1_id"],
        "driver_employee_id": fx["emp_1_id"],
        "start_datetime": "2026-12-30 00:30:00",  # 07:30-09:30 VN overlaps 08:00 VN
        "end_datetime": "2026-12-30 02:30:00",
    })
    fx["trip_ids"].append(trip_blocked.id)
    blocked = False
    try:
        trip_blocked.action_confirm()
    except ValidationError:
        blocked = True
    assert blocked, "Expected ValidationError when overlapping hr.leave in VN timezone"

    eq = env["maintenance.equipment"].create({"name": f"{TAG} Equipment Xe 7 cho"})
    fx["equipment_ids"].append(eq.id)
    maint = env["maintenance.request"].create({
        "name": f"{TAG} Bao duong dinh ky",
        "equipment_id": eq.id,
        "schedule_date": "2026-12-31 02:00:00",
        "duration": 4.0,
    })
    fx["maint_ids"].append(maint.id)
    has_vehicle_field = "vehicle_id" in env["maintenance.request"]._fields
    env.cr.commit()
    print(
        "[PASS] POC-04C Compatibility:",
        {
            "hr_leave_vn_timezone_blocked": blocked,
            "maintenance_request_id": maint.id,
            "maintenance_has_vehicle_id_on_main": has_vehicle_field,
        },
    )
    return {
        "hr_leave_vn_timezone_blocked": blocked,
        "maintenance_request_id": maint.id,
        "maintenance_has_vehicle_id_on_main": has_vehicle_field,
    }


def run(env):
    fx = _create_poc_fixtures(env)
    try:
        r1 = test_poc04a_for_update_nowait_2_threads(env, fx)
        r2 = test_poc04b_quota_advisory_lock_2_threads(env, fx)
        r3 = test_poc04c_hr_leave_and_maintenance_compat(env, fx)
        return {"poc04a": r1, "poc04b": r2, "poc04c": r3}
    finally:
        _cleanup_fixtures(env, fx)


if "env" in globals():
    run(env)
