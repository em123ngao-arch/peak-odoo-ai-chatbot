# -*- coding: utf-8 -*-
import base64
import json
from unittest.mock import patch

from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase

from odoo.addons.peak_fleet_ai.controllers.chat_controller import (
    MAX_IMAGE_BYTES,
    PeakAiChatController,
    process_chat_send,
    validate_and_store_image,
)

# Minimal valid 1x1 PNG bytes for attachment verification.
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+ip1sAAAAASUVORK5CYII="
)


@tagged("post_install", "-at_install")
class TestAiSessionAndChat(TransactionCase):
    """PEAK-15: Verify AI chat sessions, thoughtSignature replay, image checks, handoff & RBAC."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.group_driver = cls.env.ref("peak_fleet_ai.group_peak_fleet_driver")
        cls.group_sales = cls.env.ref("peak_fleet_ai.group_peak_fleet_sales")
        cls.group_dispatcher = cls.env.ref("peak_fleet_ai.group_peak_fleet_dispatcher")
        cls.group_manager = cls.env.ref("peak_fleet_ai.group_peak_fleet_manager")

        Users = cls.env["res.users"].with_context(no_reset_password=True)
        cls.user_driver_a = Users.create({
            "name": "Chat Driver A",
            "login": "peak_chat_driver_a",
            "group_ids": [(6, 0, [cls.group_driver.id])],
        })
        cls.user_driver_b = Users.create({
            "name": "Chat Driver B",
            "login": "peak_chat_driver_b",
            "group_ids": [(6, 0, [cls.group_driver.id])],
        })
        cls.user_sales = Users.create({
            "name": "Chat Sales",
            "login": "peak_chat_sales",
            "group_ids": [(6, 0, [cls.group_sales.id])],
        })
        cls.user_dispatcher = Users.create({
            "name": "Chat Dispatcher",
            "login": "peak_chat_dispatcher",
            "group_ids": [(6, 0, [cls.group_dispatcher.id])],
        })
        cls.user_manager = Users.create({
            "name": "Chat Manager",
            "login": "peak_chat_manager",
            "group_ids": [(6, 0, [cls.group_manager.id])],
        })

        cls.emp_a = cls.env["hr.employee"].create({
            "name": "Chat Driver A",
            "user_id": cls.user_driver_a.id,
        })

    def test_01_session_creation_and_thought_signature_persistence(self):
        """model_parts_json keeps raw thoughtSignature when rebuilding Gemini contents."""
        session = self.env["fleet.ai.session"].with_user(self.user_sales).create({
            "channel": "customer",
        })
        self.assertTrue(session.name.startswith("AI/"))
        self.assertTrue(session.session_token)

        raw_parts = [
            {
                "functionCall": {
                    "id": "call_1",
                    "name": "get_route_price",
                    "args": {"route_code": "HCM-VT", "seat_type": "7"},
                },
                "thoughtSignature": "sig_abc_123",
            }
        ]
        tool_call_reply = {
            "ok": True,
            "fallback": False,
            "text": "",
            "function_calls": [raw_parts[0]["functionCall"]],
            "model_parts": raw_parts,
        }
        final_reply = {
            "ok": True,
            "fallback": False,
            "text": "Xe 7 cho tuyen HCM-VT gia 3.500.000 VND.",
            "function_calls": [],
            "model_parts": [{"text": "Xe 7 cho tuyen HCM-VT gia 3.500.000 VND."}],
        }
        with patch(
            "odoo.addons.peak_fleet_ai.services.gemini_client.generate_chat_with_tools",
            side_effect=[tool_call_reply, final_reply],
        ) as mock_call:
            res = process_chat_send(
                self.env(user=self.user_sales),
                session.id,
                text="Cho hoi gia xe 7 cho di Vung Tau",
            )
            self.assertTrue(res["ok"])
            self.assertEqual(mock_call.call_count, 2)

        model_msgs = session.chat_message_ids.sorted("id").filtered(
            lambda m: m.sender_role == "model"
        )
        self.assertEqual(len(model_msgs), 2)
        self.assertEqual(json.loads(model_msgs[0].model_parts_json), raw_parts)
        self.assertIn("3.500.000", model_msgs[1].body)

        contents = session.get_gemini_contents()
        self.assertEqual(contents[1]["role"], "model")
        self.assertEqual(contents[1]["parts"][0]["thoughtSignature"], "sig_abc_123")
        self.assertEqual(contents[-1]["role"], "model")

    def test_02_image_attachment_validation_and_storage(self):
        """Valid PNG is stored as ir.attachment; fake MIME / corrupt / oversized are rejected."""
        session = self.env["fleet.ai.session"].with_user(self.user_driver_a).create({
            "channel": "driver",
        })
        self.assertEqual(session.driver_employee_id, self.emp_a)

        png_b64 = "data:image/png;base64," + base64.b64encode(TINY_PNG).decode("ascii")
        att, raw_bytes, mime = validate_and_store_image(
            self.env(user=self.user_driver_a),
            session,
            png_b64,
            mime_type="image/png",
            filename="odo.png",
        )
        self.assertEqual(mime, "image/png")
        self.assertEqual(raw_bytes, TINY_PNG)
        self.assertEqual(att.res_model, "fleet.ai.session")
        self.assertEqual(att.res_id, session.id)

        # Reject unsupported MIME
        with self.assertRaises(ValidationError):
            validate_and_store_image(
                self.env(user=self.user_driver_a),
                session,
                base64.b64encode(b"MZfake").decode("ascii"),
                mime_type="application/octet-stream",
            )

        # Reject spoofed PNG header
        with self.assertRaises(ValidationError):
            validate_and_store_image(
                self.env(user=self.user_driver_a),
                session,
                base64.b64encode(b"NOT_A_PNG_FILE").decode("ascii"),
                mime_type="image/png",
            )

        # Reject oversized payload
        oversized = base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * MAX_IMAGE_BYTES).decode("ascii")
        with self.assertRaises(ValidationError):
            validate_and_store_image(
                self.env(user=self.user_driver_a),
                session,
                oversized,
                mime_type="image/png",
            )

    def test_03_handoff_pauses_bot_and_creates_activity(self):
        """Escalating pauses bot auto-reply and schedules mail.activity for staff."""
        session = self.env["fleet.ai.session"].with_user(self.user_driver_a).create({
            "channel": "driver",
        })
        session.with_user(self.user_driver_a).action_escalate_to_human(
            reason="Xe bi thung lop o Long Thanh",
            sentiment="negative",
        )
        self.assertEqual(session.state, "handoff")
        self.assertTrue(session.bot_paused)
        self.assertEqual(session.sentiment, "negative")
        self.assertTrue(session.sudo().activity_ids)

        with patch(
            "odoo.addons.peak_fleet_ai.services.gemini_client.generate_chat_with_tools"
        ) as mock_call:
            res = process_chat_send(
                self.env(user=self.user_driver_a),
                session.id,
                text="Co ai tiep nhan chua a?",
            )
            self.assertTrue(res["bot_paused"])
            mock_call.assert_not_called()

        # Staff (Dispatcher) replies & resumes AI bot cleanly.
        session.with_user(self.user_dispatcher).action_post_staff_reply("Dieu phoi dang gui xe thay the.")
        self.assertIn(
            "Dieu phoi dang gui xe thay the.",
            session.chat_message_ids.filtered(lambda m: m.sender_role == "staff").mapped("body"),
        )
        session.with_user(self.user_dispatcher).action_resume_bot()
        self.assertEqual(session.state, "active")
        self.assertFalse(session.bot_paused)

    def test_04_gemini_error_fallback_no_secret_leak(self):
        """API timeout / auth / 429 fallback triggers handoff cleanly without exposing secrets."""
        session = self.env["fleet.ai.session"].with_user(self.user_sales).create({
            "channel": "customer",
        })
        with patch(
            "odoo.addons.peak_fleet_ai.services.gemini_client.generate_chat_with_tools",
            return_value={
                "ok": False,
                "fallback": True,
                "error_code": "TIMEOUT",
            },
        ):
            res = process_chat_send(
                self.env(user=self.user_sales),
                session.id,
                text="Can dat xe ngay bay gio",
            )
        self.assertTrue(res["ok"])
        self.assertEqual(session.state, "handoff")
        self.assertTrue(session.bot_paused)
        err_msgs = session.chat_message_ids.filtered(lambda m: m.error_code == "TIMEOUT")
        self.assertEqual(len(err_msgs), 1)
        self.assertNotIn("AIza", err_msgs.body)

    def test_05_account_isolation_driver_vs_sales_vs_manager(self):
        """Drivers only access own driver sessions; cannot access others, customer channel, or staff actions."""
        sess_a = self.env["fleet.ai.session"].with_user(self.user_driver_a).create({
            "channel": "driver",
        })
        sess_cust = self.env["fleet.ai.session"].with_user(self.user_sales).create({
            "channel": "customer",
        })
        self.env["fleet.ai.message"].with_user(self.user_driver_a).create({
            "session_id": sess_a.id,
            "sender_role": "user",
            "body": "Lich hom nay cua toi?",
        })

        # Driver B cannot read/write Driver A's session or customer session.
        with self.assertRaises(AccessError):
            sess_a.with_user(self.user_driver_b).read(["name"])
        with self.assertRaises(AccessError):
            sess_cust.with_user(self.user_driver_a).read(["name"])

        # Driver A cannot create a customer session.
        with self.assertRaises(AccessError):
            self.env["fleet.ai.session"].with_user(self.user_driver_a).create({
                "channel": "customer",
            })

        # Driver A cannot invoke staff-only actions.
        with self.assertRaises(AccessError):
            sess_a.with_user(self.user_driver_a).action_post_staff_reply("Fake staff")
        with self.assertRaises(AccessError):
            sess_a.with_user(self.user_driver_a).action_resume_bot()
        with self.assertRaises(AccessError):
            sess_a.with_user(self.user_driver_a).action_close_session()
        with self.assertRaises(AccessError):
            sess_a.with_user(self.user_driver_a).unlink()

        # Manager has full CRUD and can close sessions.
        sess_cust.with_user(self.user_manager).action_close_session()
        self.assertEqual(sess_cust.state, "closed")
        sess_a.with_user(self.user_manager).unlink()

    def test_06_allowed_channels_sales_driver_dispatcher_manager(self):
        """Sales sees only customer channel; Driver only driver; Dispatcher & Manager see both."""
        ctrl = PeakAiChatController()
        self.assertEqual(
            ctrl._allowed_channels(self.env(user=self.user_sales)),
            (["customer"], True),
        )
        self.assertEqual(
            ctrl._allowed_channels(self.env(user=self.user_driver_a)),
            (["driver"], False),
        )
        self.assertEqual(
            ctrl._allowed_channels(self.env(user=self.user_dispatcher)),
            (["customer", "driver"], True),
        )
        self.assertEqual(
            ctrl._allowed_channels(self.env(user=self.user_manager)),
            (["customer", "driver"], True),
        )

    def test_07_driver_session_write_guard_and_send_write_check(self):
        """Drivers cannot overwrite bot_paused, state, assigned_user_id, lead_id, sale_order_id, or token."""
        sess = self.env["fleet.ai.session"].with_user(self.user_driver_a).create({
            "channel": "driver",
        })
        sess.with_user(self.user_driver_a).action_escalate_to_human(reason="Can dieu phoi")
        self.assertEqual(sess.state, "handoff")
        self.assertTrue(sess.bot_paused)

        for restricted in (
            {"bot_paused": False},
            {"state": "active"},
            {"assigned_user_id": self.user_driver_a.id},
            {"lead_id": False},
            {"sale_order_id": False},
            {"user_id": self.user_sales.id},
            {"channel": "customer"},
            {"session_token": "tampered"},
        ):
            with self.assertRaises(AccessError):
                sess.with_user(self.user_driver_a).write(restricted)

        # Direct send on another driver's session is rejected by write access check.
        with self.assertRaises(AccessError):
            process_chat_send(
                self.env(user=self.user_driver_b),
                sess.id,
                text="Unauthorized message",
            )

    def test_08_staff_and_tool_history_replay_and_orchestrator_exception(self):
        """Staff/tool turns replay cleanly in get_gemini_contents(), invalid IDs & orchestrator errors fall back cleanly."""
        sess = self.env["fleet.ai.session"].with_user(self.user_sales).create({
            "channel": "customer",
        })
        tool_parts = [{"functionResponse": {"name": "get_route_price", "response": {"price": 3500000}}}]
        self.env["fleet.ai.message"].sudo().create({
            "session_id": sess.id,
            "sender_role": "tool",
            "body": json.dumps(tool_parts),
            "model_parts_json": json.dumps(tool_parts),
        })
        sess.with_user(self.user_sales).action_escalate_to_human(reason="Test staff context")
        sess.with_user(self.user_sales).action_post_staff_reply("Gia uu dai 3.400.000 VND nhe.")
        sess.with_user(self.user_sales).action_resume_bot()

        contents = sess.get_gemini_contents()
        self.assertTrue(
            any(
                c["role"] == "user"
                and isinstance(c["parts"][0], dict)
                and "functionResponse" in c["parts"][0]
                for c in contents
            )
        )
        self.assertTrue(
            any(
                c["role"] == "model"
                and "[Nhân viên hỗ trợ]: Gia uu dai 3.400.000 VND nhe." in c["parts"][0].get("text", "")
                for c in contents
            )
        )

        # Invalid session_id raises clean ValidationError instead of ValueError.
        with self.assertRaises(ValidationError):
            process_chat_send(self.env(user=self.user_sales), "not-an-int", text="Hello")

        # Unexpected exception inside AI call triggers clean fallback handoff
        # (CLIENT_EXCEPTION from PEAK-16 orchestrator or ORCHESTRATOR_ERROR from controller guard).
        with patch(
            "odoo.addons.peak_fleet_ai.services.gemini_client.generate_chat_with_tools",
            side_effect=RuntimeError("boom"),
        ):
            res = process_chat_send(
                self.env(user=self.user_sales),
                sess.id,
                text="Trigger unexpected error",
            )
        self.assertTrue(res["ok"])
        self.assertEqual(sess.state, "handoff")
        err_msgs = sess.chat_message_ids.filtered(
            lambda m: m.error_code in ("CLIENT_EXCEPTION", "ORCHESTRATOR_ERROR")
        )
        self.assertEqual(len(err_msgs), 1)
