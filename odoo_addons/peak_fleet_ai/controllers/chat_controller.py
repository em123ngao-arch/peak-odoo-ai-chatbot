# -*- coding: utf-8 -*-
import base64
import importlib
import json
import logging

from odoo import _, fields, http
from odoo.exceptions import AccessError, ValidationError
from odoo.http import request

from ..services import gemini_client

_logger = logging.getLogger(__name__)

ALLOWED_IMAGE_MIMES = frozenset({
    "image/jpeg",
    "image/png",
    "image/webp",
})
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB

CUSTOMER_SYSTEM_PROMPT = (
    "Ban la tro ly AI dat xe cua nha xe dich vu PEAK (xe 4-45 cho). "
    "Tra loi ngan gon, lich su bang tieng Viet. "
    "Tuyet doi khong tu bia gia tien, so luong xe trong hoac thong tin khach khac "
    "khi chua co ket qua cong cu he thong. Neu khach can bao gia chinh xac, dat coc "
    "hoac khieu nai, hay de xuat chuyen nhan vien ho tro."
)

DRIVER_SYSTEM_PROMPT = (
    "Ban la tro ly AI ho tro tai xe cua nha xe PEAK. "
    "Tra loi ngan gon bang tieng Viet, huong dan check-in/check-out, doc so km/hoa don xang "
    "tu anh tai xe gui, hoac bao su co khan cap de chuyen dieu phoi vien."
)


def _is_valid_image_magic(raw_bytes, mime_type):
    if mime_type == "image/png":
        return raw_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    if mime_type == "image/jpeg":
        return raw_bytes.startswith(b"\xff\xd8\xff")
    if mime_type == "image/webp":
        return len(raw_bytes) >= 12 and raw_bytes[:4] == b"RIFF" and raw_bytes[8:12] == b"WEBP"
    return False


def validate_and_store_image(env, session, image_base64, mime_type=None, filename=None):
    """Validate uploaded image MIME, size, and signature before creating ir.attachment."""
    if not image_base64:
        return None, None, None

    data_str = image_base64.strip()
    detected_mime = (mime_type or "").lower().strip()
    if data_str.startswith("data:") and ";base64," in data_str:
        header, data_str = data_str.split(";base64,", 1)
        if not detected_mime:
            detected_mime = header[5:].lower().strip()

    if detected_mime not in ALLOWED_IMAGE_MIMES:
        raise ValidationError(
            _("Only JPEG, PNG, and WEBP images are allowed (got: %s).") % (detected_mime or "unknown")
        )

    try:
        raw_bytes = base64.b64decode(data_str, validate=True)
    except Exception as exc:
        raise ValidationError(_("Invalid base64 image payload.")) from exc

    if not raw_bytes or len(raw_bytes) > MAX_IMAGE_BYTES:
        raise ValidationError(
            _("Image size must be between 1 byte and 5 MB.")
        )

    if not _is_valid_image_magic(raw_bytes, detected_mime):
        raise ValidationError(
            _("Uploaded file content does not match declared image type (%s).") % detected_mime
        )

    ext = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}[detected_mime]
    safe_name = (filename or f"chat_upload.{ext}").strip()[:120]
    attachment = env["ir.attachment"].sudo().create({
        "name": safe_name,
        "type": "binary",
        "raw": raw_bytes,
        "mimetype": detected_mime,
        "res_model": "fleet.ai.session",
        "res_id": session.id,
    })
    return attachment, raw_bytes, detected_mime


def _parse_int_id(value, field_label="ID"):
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(_("Invalid %s.") % field_label) from exc
    if parsed <= 0:
        raise ValidationError(_("Invalid %s.") % field_label)
    return parsed


def _call_orchestrator_or_gemini(
    env, session, user_text, image_bytes=None, mime_type=None, attachment_ids=None
):
    """Use PEAK-16 ai_orchestrator when available (supports both adapters), else gemini_client."""
    try:
        try:
            orchestrator = importlib.import_module(
                "odoo.addons.peak_fleet_ai.services.ai_orchestrator"
            )
        except ModuleNotFoundError:
            orchestrator = None

        if orchestrator is not None and hasattr(orchestrator, "handle_chat_message"):
            return orchestrator.handle_chat_message(
                session=session,
                user_text=user_text,
                image_bytes=image_bytes,
                mime_type=mime_type,
                env=env,
            )
        if orchestrator is not None and hasattr(orchestrator, "handle_user_message"):
            return orchestrator.handle_user_message(
                env,
                session=session,
                user_text=user_text,
                attachment_ids=attachment_ids,
                persist=False,
                append_user_message=False,
                image_bytes=image_bytes,
                mime_type=mime_type,
            )

        system_prompt = (
            DRIVER_SYSTEM_PROMPT if session.channel == "driver" else CUSTOMER_SYSTEM_PROMPT
        )
        contents = session.get_gemini_contents(limit=20)
        return gemini_client.generate_chat_with_tools(
            contents=contents,
            system_instruction=system_prompt,
            env=env,
        )
    except Exception as exc:
        _logger.exception(
            "PEAK AI unexpected orchestrator error on session=%s: %s",
            session.name,
            exc.__class__.__name__,
        )
        return {
            "ok": False,
            "fallback": True,
            "error_code": "ORCHESTRATOR_ERROR",
        }


def _friendly_error_message(error_code):
    mapping = {
        "MISSING_API_KEY": "Trợ lý AI chưa được cấu hình khóa API trên máy chủ. Đã chuyển phiên sang nhân viên hỗ trợ.",
        "AUTH_ERROR": "Kết nối AI đang gặp lỗi xác thực. Đã chuyển phiên sang nhân viên hỗ trợ.",
        "RATE_LIMIT": "Hệ thống AI đang quá tải tạm thời (giới hạn lượt gọi). Đã chuyển phiên sang nhân viên hỗ trợ.",
        "TIMEOUT": "Hệ thống AI phản hồi quá chậm. Đã chuyển phiên sang nhân viên hỗ trợ.",
        "NETWORK_ERROR": "Không thể kết nối tới dịch vụ AI lúc này. Đã chuyển phiên sang nhân viên hỗ trợ.",
        "ORCHESTRATOR_ERROR": "Trợ lý AI gặp sự cố xử lý nội bộ. Đã chuyển phiên sang nhân viên hỗ trợ.",
    }
    return mapping.get(
        error_code,
        "Trợ lý AI tạm thời gián đoạn. Đã chuyển phiên sang nhân viên hỗ trợ.",
    )


def process_chat_send(env, session_id, text=None, image_base64=None, mime_type=None, filename=None):
    """Shared controller/service logic for sending a chat message (testable via TransactionCase)."""
    parsed_session_id = _parse_int_id(session_id, "session_id")
    session = env["fleet.ai.session"].browse(parsed_session_id).exists()
    if not session:
        raise ValidationError(_("Chat session not found."))
    session.check_access("write")
    if session.state == "closed":
        raise ValidationError(_("This chat session is closed. Please start a new session."))

    clean_text = (text or "").strip()
    if not clean_text and not image_base64:
        raise ValidationError(_("Please enter a message or attach an image."))

    attachment, raw_bytes, detected_mime = validate_and_store_image(
        env, session, image_base64, mime_type=mime_type, filename=filename
    )
    env["fleet.ai.message"].create({
        "session_id": session.id,
        "sender_role": "user",
        "author_user_id": env.user.id,
        "body": clean_text,
        "attachment_id": attachment.id if attachment else False,
    })
    session.write({"last_message_at": fields.Datetime.now()})

    if session.bot_paused or session.state == "handoff":
        return {
            "ok": True,
            "bot_paused": True,
            "session": session.to_widget_dict(),
            "messages": [m.to_widget_dict() for m in session.chat_message_ids],
        }

    attachment_ids = [attachment.id] if attachment else None
    result = _call_orchestrator_or_gemini(
        env,
        session,
        clean_text,
        image_bytes=raw_bytes,
        mime_type=detected_mime,
        attachment_ids=attachment_ids,
    )
    if not isinstance(result, dict):
        result = {"ok": False, "fallback": True, "error_code": "INVALID_ORCHESTRATOR_RESPONSE"}

    if result.get("ok"):
        reply_text = (result.get("reply") or result.get("text") or "").strip()
        model_parts = result.get("model_parts")
        tool_calls = result.get("tool_calls") or result.get("function_calls")
        env["fleet.ai.message"].sudo().create({
            "session_id": session.id,
            "sender_role": "model",
            "author_user_id": False,
            "body": reply_text or "Tôi đã nhận được tin nhắn của bạn.",
            "model_parts_json": json.dumps(model_parts, ensure_ascii=False) if model_parts else False,
            "tool_calls_json": json.dumps(tool_calls, ensure_ascii=False) if tool_calls else False,
        })
        update_vals = {"last_message_at": fields.Datetime.now()}
        if result.get("draft_lead_id") and not session.lead_id:
            update_vals["lead_id"] = result["draft_lead_id"]
        if result.get("draft_order_id") and not session.sale_order_id:
            update_vals["sale_order_id"] = result["draft_order_id"]
        session.sudo().write(update_vals)
        if result.get("escalate") and session.state != "handoff":
            session.action_escalate_to_human(
                reason=result.get("escalate_reason") or "AI escalated conversation to staff.",
                sentiment=result.get("sentiment"),
            )
    else:
        error_code = result.get("error_code") or "UNKNOWN_ERROR"
        _logger.warning(
            "PEAK AI chat fallback on session=%s error_code=%s",
            session.name,
            error_code,
        )
        friendly = _friendly_error_message(error_code)
        env["fleet.ai.message"].sudo().create({
            "session_id": session.id,
            "sender_role": "system",
            "author_user_id": False,
            "body": friendly,
            "error_code": error_code,
        })
        if session.state != "handoff":
            session.action_escalate_to_human(
                reason=f"AI fallback ({error_code})",
            )

    return {
        "ok": True,
        "bot_paused": bool(session.bot_paused),
        "session": session.to_widget_dict(),
        "messages": [m.to_widget_dict() for m in session.chat_message_ids],
    }


class PeakAiChatController(http.Controller):
    """JSON-RPC endpoints for the PEAK OWL 2-channel AI Chat Widget (PEAK-15)."""

    def _allowed_channels(self, env):
        user = env.user
        if (
            env.su
            or user.has_group("peak_fleet_ai.group_peak_fleet_dispatcher")
            or user.has_group("peak_fleet_ai.group_peak_fleet_manager")
        ):
            return ["customer", "driver"], True
        if user.has_group("peak_fleet_ai.group_peak_fleet_sales"):
            return ["customer"], True
        if user.has_group("peak_fleet_ai.group_peak_fleet_driver"):
            return ["driver"], False
        return [], False

    @http.route("/peak_fleet_ai/chat/bootstrap", type="jsonrpc", auth="user")
    def chat_bootstrap(self, channel=None):
        env = request.env
        allowed, is_staff = self._allowed_channels(env)
        if not allowed:
            raise AccessError(_("You do not have access to PEAK AI Chat."))
        active_channel = channel if channel in allowed else allowed[0]
        domain = [("channel", "=", active_channel)]
        sessions = env["fleet.ai.session"].search(domain, limit=50)

        trips = []
        if active_channel == "driver":
            trip_recs = env["fleet.trip"].search(
                [("state", "in", ["draft", "waiting_dispatch", "confirmed", "in_progress"])],
                limit=30,
            )
            trips = [{"id": t.id, "name": t.display_name} for t in trip_recs]

        return {
            "user_name": env.user.name,
            "is_staff": is_staff,
            "allowed_channels": allowed,
            "active_channel": active_channel,
            "sessions": [s.to_widget_dict() for s in sessions],
            "trips": trips,
        }

    @http.route("/peak_fleet_ai/chat/sessions", type="jsonrpc", auth="user")
    def list_sessions(self, channel=None):
        env = request.env
        allowed, _is_staff = self._allowed_channels(env)
        if not allowed:
            raise AccessError(_("You do not have access to PEAK AI Chat."))
        domain = []
        if channel:
            if channel not in allowed:
                raise AccessError(_("You do not have access to the '%s' channel.") % channel)
            domain.append(("channel", "=", channel))
        else:
            domain.append(("channel", "in", allowed))
        sessions = env["fleet.ai.session"].search(domain, limit=50)
        return {"sessions": [s.to_widget_dict() for s in sessions]}

    @http.route("/peak_fleet_ai/chat/session/create", type="jsonrpc", auth="user")
    def create_session(self, channel=None, trip_id=None):
        env = request.env
        allowed, _is_staff = self._allowed_channels(env)
        if not allowed:
            raise AccessError(_("You do not have access to PEAK AI Chat."))
        target_channel = channel if channel in allowed else allowed[0]
        vals = {
            "channel": target_channel,
            "user_id": env.user.id,
        }
        if trip_id and target_channel == "driver":
            trip = env["fleet.trip"].browse(_parse_int_id(trip_id, "trip_id")).exists()
            if trip:
                trip.check_access("read")
                vals["trip_id"] = trip.id
        session = env["fleet.ai.session"].create(vals)
        env["fleet.ai.message"].sudo().create({
            "session_id": session.id,
            "sender_role": "system",
            "body": (
                "Xin chào! Bạn đang ở kênh Khách hàng. Hãy cho tôi biết tuyến đi, ngày giờ và số chỗ cần thuê."
                if target_channel == "customer"
                else "Xin chào! Bạn đang ở kênh Tài xế. Bạn có thể hỏi lịch chuyến, gửi ảnh đồng hồ km / hóa đơn xăng hoặc bấm Chuyển nhân viên khi gặp sự cố."
            ),
        })
        return {
            "session": session.to_widget_dict(),
            "messages": [m.to_widget_dict() for m in session.chat_message_ids],
        }

    @http.route("/peak_fleet_ai/chat/session/messages", type="jsonrpc", auth="user")
    def get_messages(self, session_id):
        env = request.env
        session = env["fleet.ai.session"].browse(_parse_int_id(session_id, "session_id")).exists()
        if not session:
            raise ValidationError(_("Chat session not found."))
        session.check_access("read")
        return {
            "session": session.to_widget_dict(),
            "messages": [m.to_widget_dict() for m in session.chat_message_ids],
        }

    @http.route("/peak_fleet_ai/chat/send", type="jsonrpc", auth="user")
    def send_message(self, session_id, text=None, image_base64=None, mime_type=None, filename=None):
        return process_chat_send(
            request.env,
            session_id=session_id,
            text=text,
            image_base64=image_base64,
            mime_type=mime_type,
            filename=filename,
        )

    @http.route(
        ["/peak_fleet_ai/chat/handoff", "/peak_fleet_ai/chat/handover"],
        type="jsonrpc",
        auth="user",
    )
    def handoff_session(self, session_id, reason=None, sentiment=None):
        env = request.env
        session = env["fleet.ai.session"].browse(_parse_int_id(session_id, "session_id")).exists()
        if not session:
            raise ValidationError(_("Chat session not found."))
        session.check_access("write")
        session.action_escalate_to_human(
            reason=reason or _("User requested staff assistance from Chat Widget."),
            sentiment=sentiment,
        )
        return {
            "ok": True,
            "session": session.to_widget_dict(),
            "messages": [m.to_widget_dict() for m in session.chat_message_ids],
        }

    @http.route("/peak_fleet_ai/chat/staff_reply", type="jsonrpc", auth="user")
    def staff_reply(self, session_id, text):
        env = request.env
        session = env["fleet.ai.session"].browse(_parse_int_id(session_id, "session_id")).exists()
        if not session:
            raise ValidationError(_("Chat session not found."))
        session.action_post_staff_reply(text)
        return {
            "ok": True,
            "session": session.to_widget_dict(),
            "messages": [m.to_widget_dict() for m in session.chat_message_ids],
        }

    @http.route("/peak_fleet_ai/chat/resume_bot", type="jsonrpc", auth="user")
    def resume_bot(self, session_id):
        env = request.env
        session = env["fleet.ai.session"].browse(_parse_int_id(session_id, "session_id")).exists()
        if not session:
            raise ValidationError(_("Chat session not found."))
        session.action_resume_bot()
        return {
            "ok": True,
            "session": session.to_widget_dict(),
            "messages": [m.to_widget_dict() for m in session.chat_message_ids],
        }

    @http.route("/peak_fleet_ai/chat/close", type="jsonrpc", auth="user")
    def close_session(self, session_id):
        env = request.env
        session = env["fleet.ai.session"].browse(_parse_int_id(session_id, "session_id")).exists()
        if not session:
            raise ValidationError(_("Chat session not found."))
        session.action_close_session()
        return {
            "ok": True,
            "session": session.to_widget_dict(),
            "messages": [m.to_widget_dict() for m in session.chat_message_ids],
        }
