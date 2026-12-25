# -*- coding: utf-8 -*-
"""
PEAK-17 2-Thread Concurrency Verification for action_confirm_deposit() (BR-14).

Run inside Odoo shell:
    Get-Content odoo_addons/peak_fleet_ai/scripts/run_peak17_concurrency.py -Raw | `
      docker exec -i peak-odoo-web odoo shell -d odoo_peak --no-http --log-level=error
"""
from datetime import datetime, timedelta
import threading
import time

from odoo import SUPERUSER_ID, api
from odoo.exceptions import UserError
from odoo.modules.registry import Registry


TAG = "[PEAK-17-CONC]"


def main(env):
    Vehicle = env["fleet.vehicle"]
    Pricing = env["fleet.route.pricing"]
    Order = env["sale.order"]
    Partner = env["res.partner"]
    Product = env["product.product"]

    # Create isolated fixtures with seat_capacity='29' (count existing first).
    seat_class = "29"
    existing_29 = Vehicle.search_count([("peak_seat_class", "=", seat_class)])
    if existing_29 == 0:
        brand = env["fleet.vehicle.model.brand"].create({"name": f"{TAG} Brand"})
        model = env["fleet.vehicle.model"].create({"name": f"{TAG} County 29", "brand_id": brand.id})
        veh = Vehicle.create({
            "model_id": model.id,
            "license_plate": "51B-P17.29",
            "peak_seat_class": seat_class,
        })
        created_veh = veh.id
    else:
        created_veh = None

    total_quota = Vehicle.search_count([("peak_seat_class", "=", seat_class)])
    partner = Partner.create({"name": f"{TAG} Khach Test"})
    product = Product.create({"name": f"{TAG} Dich vu 29C", "type": "service", "list_price": 4500000.0})
    pricing = Pricing.search([("seat_capacity", "=", seat_class)], limit=1)
    start_dt = (datetime.now() + timedelta(days=40)).replace(hour=2, minute=0, second=0, microsecond=0)
    end_dt = start_dt + timedelta(hours=8)

    # Occupy all slots except the last 1 slot.
    filler_trip_ids = []
    for i in range(max(0, total_quota - 1)):
        t = env["fleet.trip"].create({
            "partner_id": partner.id,
            "seat_capacity_snapshot": seat_class,
            "start_datetime": start_dt,
            "end_datetime": end_dt,
            "referral_mode": "direct",
            "state": "waiting_dispatch",
        })
        filler_trip_ids.append(t.id)

    order_vals = {
        "partner_id": partner.id,
        "peak_route_pricing_id": pricing.id,
        "peak_start_datetime": start_dt,
        "peak_end_datetime": end_dt,
        "peak_pickup_location": "Quan 1",
        "peak_dropoff_location": "Vung Tau",
        "order_line": [(0, 0, {"product_id": product.id, "product_uom_qty": 1, "price_unit": pricing.base_price})],
    }
    so_a = Order.create(dict(order_vals))
    so_b = Order.create(dict(order_vals))
    env.cr.commit()

    reg = Registry(env.cr.dbname)
    barrier = threading.Barrier(2)
    results = {}
    created_trip_ids = []
    lock = threading.Lock()

    def worker(label, order_id):
        barrier.wait(timeout=10)
        t0 = time.perf_counter()
        with reg.cursor() as cr:
            e = api.Environment(cr, SUPERUSER_ID, {})
            order = e["sale.order"].browse(order_id)
            try:
                order.action_confirm_deposit()
                trip_id = order.peak_trip_id.id
                cr.commit()
                with lock:
                    created_trip_ids.append(trip_id)
                results[label] = {
                    "ok": True,
                    "trip_id": trip_id,
                    "ms": round((time.perf_counter() - t0) * 1000, 1),
                }
            except UserError as exc:
                cr.rollback()
                results[label] = {
                    "ok": False,
                    "error": str(exc),
                    "ms": round((time.perf_counter() - t0) * 1000, 1),
                }

    th1 = threading.Thread(target=worker, args=("so_a", so_a.id))
    th2 = threading.Thread(target=worker, args=("so_b", so_b.id))
    th1.start()
    th2.start()
    th1.join(timeout=20)
    th2.join(timeout=20)

    ok_count = sum(1 for r in results.values() if r.get("ok"))
    print("RESULTS:", results)
    assert ok_count == 1, f"Expected exactly 1 order to pass, got {ok_count}: {results}"
    print(f"[PASS] PEAK-17 2-thread Quota lock (total_quota={total_quota}): exactly 1 succeeded, 1 blocked.")

    # Cleanup all temporary test records cleanly.
    with reg.cursor() as cr:
        e = api.Environment(cr, SUPERUSER_ID, {})
        all_trips = filler_trip_ids + created_trip_ids
        if all_trips:
            e["fleet.trip"].sudo().browse(all_trips).exists().unlink()
        for oid in (so_a.id, so_b.id):
            o = e["sale.order"].sudo().browse(oid).exists()
            if o:
                if o.state in ("sale", "sent"):
                    o._action_cancel()
                o.write({"state": "draft"})
                o.unlink()
        e["product.product"].sudo().browse(product.id).exists().unlink()
        e["res.partner"].sudo().browse(partner.id).exists().unlink()
        if created_veh:
            v = e["fleet.vehicle"].sudo().browse(created_veh).exists()
            if v:
                model_id = v.model_id.id
                brand_id = v.model_id.brand_id.id
                v.unlink()
                e["fleet.vehicle.model"].sudo().browse(model_id).exists().unlink()
                e["fleet.vehicle.model.brand"].sudo().browse(brand_id).exists().unlink()
        cr.commit()
    print("[CLEANUP] Done.")


main(env)
