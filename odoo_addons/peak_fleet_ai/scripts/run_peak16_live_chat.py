# -*- coding: utf-8 -*-
"""Live end-to-end verification script for PEAK-16 Wave 1 (Gemini + real Odoo DB).

Run inside Docker Odoo shell (zero mock data):
    Get-Content odoo_addons/peak_fleet_ai/scripts/run_peak16_live_chat.py -Raw |
        docker compose exec -T odoo odoo shell -d odoo_peak --no-http

By default rolls back test records at the end so DB stays clean.
Set PEAK_LIVE_COMMIT=1 in container env to keep created Lead & Draft Quotation for UI demo.
"""
import os
import sys

from odoo.addons.peak_fleet_ai.services import ai_orchestrator


def run_live_wave1_demo(env):
    lead_model = env["crm.lead"]
    order_model = env["sale.order"]

    initial_leads = lead_model.search_count([])
    initial_orders = order_model.search_count([])
    history = []

    turns = [
        ("Turn 1 (Greeting - must create 0 Leads)", "Alo shop ơi"),
        (
            "Turn 2 (Check availability + real DB price)",
            (
                "Cho mình kiểm tra xe 7 chỗ có còn trống từ 06:00 ngày 02/01/2027 "
                "đến 18:00 ngày 03/01/2027 không, và báo giá gói tuyến HCM - Vũng Tàu "
                "(cuối tuần) giúp mình nhé?"
            ),
        ),
        (
            "Turn 3 (Confirm booking -> real crm.lead + draft sale.order)",
            (
                "Ok giá hợp lý, mình xác nhận đặt chuyến 7 chỗ đi Vũng Tàu đó nhé. "
                "Tên: Anh Minh Live Test, SĐT: 0909888777, "
                "đón tại 123 Nguyễn Huệ Quận 1 TP.HCM, trả tại Bãi Sau Vũng Tàu."
            ),
        ),
    ]

    final_lead_id = False
    final_order_id = False

    for label, prompt in turns:
        print(f"\n=== {label} ===")
        print("USER:", prompt)
        res = ai_orchestrator.handle_user_message(
            env, user_text=prompt, history=history
        )
        history.extend(res["new_messages"])
        called_tools = [ev["name"] for ev in res["tool_events"]]
        print("OK:", res["ok"], "| FALLBACK:", res["fallback"], "| TOOLS:", called_tools)
        print("BOT:", res["reply"])
        if res.get("draft_lead_id"):
            final_lead_id = res["draft_lead_id"]
        if res.get("draft_order_id"):
            final_order_id = res["draft_order_id"]

        if label.startswith("Turn 1"):
            after_turn1_leads = lead_model.search_count([])
            assert after_turn1_leads == initial_leads, (
                f"Turn 1 greeting created unexpected lead! {initial_leads} -> {after_turn1_leads}"
            )
            print("[PASS] Turn 1 created 0 Leads.")

    after_leads = lead_model.search_count([])
    after_orders = order_model.search_count([])
    print("\n=== WAVE 1 LIVE SUMMARY ===")
    print(f"Leads: {initial_leads} -> {after_leads} (draft_lead_id={final_lead_id})")
    print(f"Orders: {initial_orders} -> {after_orders} (draft_order_id={final_order_id})")

    if not final_order_id:
        print("[FAIL] Expected draft sale.order to be created on Turn 3.")
        env.cr.rollback()
        sys.exit(1)

    order = order_model.browse(final_order_id)
    lead = lead_model.browse(final_lead_id)
    print(
        f"[PASS] Created Lead #{lead.id} ({lead.name}) & Draft Order {order.name} "
        f"(state={order.state}, amount_total={order.amount_total:,.0f}, "
        f"prepayment_percent={getattr(order, 'prepayment_percent', 0.0)})"
    )

    if os.environ.get("PEAK_LIVE_COMMIT") == "1":
        env.cr.commit()
        print("[INFO] PEAK_LIVE_COMMIT=1 -> committed records to DB.")
    else:
        env.cr.rollback()
        print("[INFO] Rolled back live test records cleanly.")


if "env" in globals():
    run_live_wave1_demo(env)  # noqa: F821
