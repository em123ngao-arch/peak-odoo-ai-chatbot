# -*- coding: utf-8 -*-
import json
from unittest.mock import patch

from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.peak_fleet_ai.services import ai_orchestrator, ai_tools_booking


@tagged("post_install", "-at_install")
class TestAIOrchestratorMock(TransactionCase):
    """Offline mock tests for PEAK-16 booking AI orchestrator and tools."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.Pricing = cls.env["fleet.route.pricing"]
        cls.pricing_vt_7 = cls.Pricing.search(
            [("route_code", "=", "HCM-VUNGTAU"), ("seat_capacity", "=", "7")],
            limit=1,
        )
        if not cls.pricing_vt_7:
            cls.pricing_vt_7 = cls.Pricing.create({
                "route_code": "HCM-VUNGTAU",
                "route_name": "Ho Chi Minh City - Vung Tau",
                "seat_capacity": "7",
                "base_price": 2200000,
                "included_km": 250,
                "included_hours": 12,
                "extra_km_price": 8000,
                "extra_hour_price": 120000,
                "holiday_rate": 1.15,
                "night_rate": 1.1,
                "deposit_percent": 30.0,
                "toll_note": "Tolls billed at actual cost.",
            })

        cls.driver_user = cls.env["res.users"].with_context(no_reset_password=True).create({
            "name": "PEAK16 Test Driver",
            "login": "peak16_test_driver",
            "group_ids": [
                (6, 0, [cls.env.ref("peak_fleet_ai.group_peak_fleet_driver").id])
            ],
        })

    def test_01_get_route_price_matches_db_and_multipliers(self):
        # Standard weekday daytime
        res = ai_tools_booking.get_route_price(self.env, "HCM-VUNGTAU", "7")
        self.assertTrue(res["ok"])
        self.assertTrue(res["found"])
        self.assertEqual(res["pricing_id"], self.pricing_vt_7.id)
        self.assertEqual(res["effective_price"], round(self.pricing_vt_7.base_price))
        self.assertEqual(
            res["deposit_amount"],
            round(self.pricing_vt_7.base_price * self.pricing_vt_7.deposit_percent / 100.0),
        )

        # Alias + Vietnamese diacritics + holiday + night multipliers
        res_holiday = ai_tools_booking.get_route_price(
            self.env,
            "Đi Vũng Tàu",
            "7 chỗ",
            is_holiday_or_weekend=True,
            is_night=True,
        )
        self.assertTrue(res_holiday["ok"])
        self.assertTrue(res_holiday["found"])
        self.assertEqual(res_holiday["route_code"], "HCM-VUNGTAU")
        expected = round(
            self.pricing_vt_7.base_price
            * self.pricing_vt_7.holiday_rate
            * self.pricing_vt_7.night_rate
        )
        self.assertEqual(res_holiday["effective_price"], expected)

    def test_02_get_route_price_unknown_route_and_invalid_seat(self):
        res_unknown = ai_tools_booking.get_route_price(self.env, "HCM-PHUQUOC", "7")
        self.assertTrue(res_unknown["ok"])
        self.assertFalse(res_unknown["found"])
        self.assertTrue(res_unknown["escalate_recommended"])
        self.assertIn("HCM-VUNGTAU", res_unknown["available_routes"])

        res_bad_seat = ai_tools_booking.get_route_price(self.env, "HCM-VUNGTAU", "99")
        self.assertFalse(res_bad_seat["ok"])

    @patch("odoo.addons.peak_fleet_ai.services.gemini_client.generate_chat_with_tools")
    def test_03_orchestrator_preserves_thought_signature_with_db_price(self, mock_gen):
        captured_turn2_contents = []

        def fake_gemini(contents, tools=None, system_instruction=None, env=None):
            if len(captured_turn2_contents) == 0:
                captured_turn2_contents.append("turn1_seen")
                return {
                    "ok": True,
                    "fallback": False,
                    "text": "",
                    "function_calls": [
                        {
                            "name": "get_route_price",
                            "args": {
                                "route_code": "HCM-VT",
                                "seat_type": "7",
                                "is_holiday_or_weekend": True,
                            },
                            "id": "call_price_1",
                        }
                    ],
                    "model_parts": [
                        {
                            "functionCall": {
                                "name": "get_route_price",
                                "args": {
                                    "route_code": "HCM-VT",
                                    "seat_type": "7",
                                    "is_holiday_or_weekend": True,
                                },
                                "id": "call_price_1",
                            },
                            "thoughtSignature": "sig_peak39_exact_token",
                        }
                    ],
                }
            # Snapshot Turn 2 contents to verify thoughtSignature replay + DB price result
            captured_turn2_contents.append(json.loads(json.dumps(contents)))
            return {
                "ok": True,
                "fallback": False,
                "text": "Giá gói xe 7 chỗ HCM - Vũng Tàu cuối tuần là 2.530.000 VND (cọc 30%).",
                "function_calls": [],
                "model_parts": [
                    {
                        "text": "Giá gói xe 7 chỗ HCM - Vũng Tàu cuối tuần là 2.530.000 VND (cọc 30%)."
                    }
                ],
            }

        mock_gen.side_effect = fake_gemini

        result = ai_orchestrator.handle_user_message(
            self.env,
            user_text="Cho mình hỏi giá xe 7 chỗ đi Vũng Tàu cuối tuần này?",
        )

        self.assertTrue(result["ok"])
        self.assertFalse(result["fallback"])
        self.assertEqual(mock_gen.call_count, 2)
        self.assertEqual(len(result["tool_events"]), 1)
        self.assertEqual(result["tool_events"][0]["name"], "get_route_price")
        expected_price = round(self.pricing_vt_7.base_price * self.pricing_vt_7.holiday_rate)
        self.assertEqual(result["tool_events"][0]["result"]["effective_price"], expected_price)

        # Verify Turn 2 replayed exact thoughtSignature and functionResponse id
        turn2_contents = captured_turn2_contents[1]
        self.assertEqual(turn2_contents[1]["role"], "model")
        self.assertEqual(
            turn2_contents[1]["parts"][0]["thoughtSignature"],
            "sig_peak39_exact_token",
        )
        func_resp = turn2_contents[2]["parts"][0]["functionResponse"]
        self.assertEqual(func_resp["id"], "call_price_1")
        self.assertEqual(func_resp["response"]["result"]["effective_price"], expected_price)

    def test_04_driver_denied_pricing_via_ir_access(self):
        driver_env = self.env(user=self.driver_user)
        res = ai_tools_booking.dispatch_booking_tool(
            driver_env,
            "get_route_price",
            {"route_code": "HCM-VUNGTAU", "seat_type": "7"},
        )
        self.assertFalse(res["ok"])
        self.assertEqual(res["error_code"], "ACCESS_DENIED")

    def test_05_dispatch_rejects_unknown_tool_and_bad_args(self):
        res_unknown = ai_tools_booking.dispatch_booking_tool(
            self.env, "drop_all_tables", {}
        )
        self.assertFalse(res_unknown["ok"])
        self.assertEqual(res_unknown["error_code"], "UNKNOWN_TOOL")

        res_bad_args = ai_tools_booking.dispatch_booking_tool(
            self.env, "get_route_price", ["not", "a", "dict"]
        )
        self.assertFalse(res_bad_args["ok"])
        self.assertEqual(res_bad_args["error_code"], "INVALID_TOOL_ARGS")

    @patch("odoo.addons.peak_fleet_ai.services.gemini_client.generate_chat_with_tools")
    def test_05b_handle_chat_message_peak15_adapter_customer_and_driver(self, mock_gen):
        """Verify PEAK-15 chat_controller.py contract (no duplicate user turn, channel split, bot_paused)."""
        seen_contents = []

        class FakePeak15Session:
            def __init__(self, env, channel="customer", bot_paused=False, state="active"):
                self.env = env
                self.channel = channel
                self.bot_paused = bot_paused
                self.state = state

            def get_gemini_contents(self, limit=20):
                return [
                    {
                        "role": "user",
                        "parts": [{"text": "Giá xe 7 chỗ đi Vũng Tàu bao nhiêu?"}],
                    }
                ]

        def fake_gemini(contents, tools=None, system_instruction=None, env=None):
            seen_contents.append((json.loads(json.dumps(contents)), tools is not None))
            if len(seen_contents) == 1:
                return {
                    "ok": True,
                    "fallback": False,
                    "text": "",
                    "function_calls": [
                        {
                            "name": "get_route_price",
                            "args": {"route_code": "HCM-VUNGTAU", "seat_type": "7"},
                            "id": "call_peak15_1",
                        }
                    ],
                    "model_parts": [
                        {
                            "functionCall": {
                                "name": "get_route_price",
                                "args": {"route_code": "HCM-VUNGTAU", "seat_type": "7"},
                                "id": "call_peak15_1",
                            },
                            "thoughtSignature": "sig_peak15_adapter",
                        }
                    ],
                }
            return {
                "ok": True,
                "fallback": False,
                "text": "Giá gói xe 7 chỗ đi Vũng Tàu là 2.200.000 VND.",
                "function_calls": [],
                "model_parts": [{"text": "Giá gói xe 7 chỗ đi Vũng Tàu là 2.200.000 VND."}],
            }

        mock_gen.side_effect = fake_gemini

        # 1. Customer channel uses booking tools and does NOT duplicate saved user message
        cust_session = FakePeak15Session(self.env, channel="customer")
        res_cust = ai_orchestrator.handle_chat_message(
            session=cust_session,
            user_text="Giá xe 7 chỗ đi Vũng Tàu bao nhiêu?",
        )
        self.assertTrue(res_cust["ok"])
        self.assertEqual(res_cust["reply"], "Giá gói xe 7 chỗ đi Vũng Tàu là 2.200.000 VND.")
        self.assertEqual(res_cust["text"], res_cust["reply"])
        self.assertTrue(res_cust["model_parts"])
        self.assertEqual(len(res_cust["tool_calls"]), 1)
        self.assertFalse(res_cust["escalate"])
        # Turn 1 must contain exactly 1 user entry (no duplicate append) and tools enabled
        self.assertEqual(len(seen_contents[0][0]), 1)
        self.assertTrue(seen_contents[0][1])

        # 2. Driver channel runs without customer booking tools
        seen_contents.clear()
        mock_gen.side_effect = lambda contents, tools=None, system_instruction=None, env=None: (
            seen_contents.append((contents, tools is not None))
            or {
                "ok": True,
                "fallback": False,
                "text": "Chào tài xế, anh cần hỗ trợ chuyến nào ạ?",
                "function_calls": [],
                "model_parts": [{"text": "Chào tài xế, anh cần hỗ trợ chuyến nào ạ?"}],
            }
        )
        driver_session = FakePeak15Session(self.env, channel="driver")
        res_drv = ai_orchestrator.handle_chat_message(
            session=driver_session,
            user_text="Lịch chạy hôm nay sao?",
        )
        self.assertTrue(res_drv["ok"])
        self.assertFalse(seen_contents[0][1])

        # 3. Paused session (bot_paused=True) returns locked message without calling Gemini
        mock_gen.reset_mock()
        paused_session = FakePeak15Session(
            self.env, channel="customer", bot_paused=True, state="handoff"
        )
        res_paused = ai_orchestrator.handle_chat_message(
            session=paused_session,
            user_text="Alo còn ai không?",
        )
        self.assertTrue(res_paused["ok"])
        self.assertTrue(res_paused["handover"])
        self.assertEqual(mock_gen.call_count, 0)
