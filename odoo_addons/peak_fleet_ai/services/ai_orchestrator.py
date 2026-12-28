# -*- coding: utf-8 -*-
import json
import logging

from . import ai_tools_booking, gemini_client

_logger = logging.getLogger(__name__)

DEFAULT_MAX_TOOL_ROUNDS = 4
DEFAULT_HISTORY_LIMIT = 20

FALLBACK_USER_MESSAGE = (
    "Hiện tại trợ lý AI đang tạm gián đoạn kết nối. "
    "Tin nhắn của quý khách đã được lưu lại và chuyển sang nhân viên Sales hỗ trợ ngay."
)

HANDOVER_LOCKED_MESSAGE = (
    "Phiên trò chuyện này đã được chuyển tiếp cho nhân viên Sales. "
    "Vui lòng chờ nhân viên liên hệ hỗ trợ trực tiếp."
)

BOOKING_SYSTEM_INSTRUCTION = (
    "Bạn là trợ lý tư vấn đặt xe hợp đồng 24/7 của Nhà xe PEAK Fleet & Transport AI "
    "(xe 4, 7, 16, 29, 45 chỗ). Luôn trả lời ngắn gọn, lịch sự, rõ ràng bằng tiếng Việt.\n"
    "QUY TẮC BẮT BUỘC:\n"
    "1. KHÔNG BAO GIỜ tự bịa giá hoặc khẳng định còn xe nếu chưa gọi tool lấy dữ liệu thật từ Odoo.\n"
    "2. Khi báo giá, luôn nêu rõ giá gói, định mức km/giờ, đơn giá vượt km/giờ, ghi chú BOT và mức cọc 30% đúng theo kết quả tool get_route_price.\n"
    "3. Nếu tuyến đường không có trong bảng giá (found=false), tuyệt đối không tự ước lượng giá; báo khách cần nhân viên Sales báo giá riêng.\n"
    "4. Khi khách chỉ chào hỏi ('alo', 'shop ơi') hoặc hỏi tham khảo chưa đủ thông tin, chỉ tư vấn tự nhiên và KHÔNG tạo Lead/Báo giá.\n"
    "5. Chỉ đề nghị tạo báo giá nháp sau khi khách đã cung cấp đủ Tên, SĐT, điểm đón, tuyến, hạng xe, ngày giờ đi/về và xác nhận đồng ý đặt.\n"
    "6. Nếu khách bức xúc, khiếu nại hoặc yêu cầu ngoại lệ ngoài quy định, ưu tiên chuyển tiếp ngay cho nhân viên Sales."
)


def _parse_json_parts(raw_json):
    """Safely parse untrusted model_parts_json stored in session history."""
    if not raw_json:
        return None
    if isinstance(raw_json, list):
        return raw_json
    if not isinstance(raw_json, str):
        return None
    try:
        parsed = json.loads(raw_json)
    except (ValueError, TypeError):
        return None
    if isinstance(parsed, list) and all(isinstance(p, dict) for p in parsed):
        return parsed
    return None


def _normalize_history_entry(item):
    """Convert a history dict or fleet.ai.message record into a Gemini contents entry."""
    if isinstance(item, dict):
        if "role" in item and isinstance(item.get("parts"), list):
            return {"role": item["role"], "parts": item["parts"]}
        role = item.get("role") or "user"
        parts = _parse_json_parts(item.get("model_parts_json"))
        if parts:
            gemini_role = "model" if role == "model" else "user"
            return {"role": gemini_role, "parts": parts}
        text = (item.get("content") or item.get("text") or "").strip()
        if not text:
            return None
        gemini_role = "model" if role in ("model", "assistant") else "user"
        return {"role": gemini_role, "parts": [{"text": text}]}

    # Duck-typed fleet.ai.message record (PEAK-15)
    role = getattr(item, "role", "user") or "user"
    parts = _parse_json_parts(getattr(item, "model_parts_json", None))
    if parts:
        gemini_role = "model" if role == "model" else "user"
        return {"role": gemini_role, "parts": parts}
    text = (getattr(item, "content", "") or "").strip()
    if not text:
        return None
    gemini_role = "model" if role in ("model", "assistant") else "user"
    return {"role": gemini_role, "parts": [{"text": text}]}


def _build_initial_contents(session=None, history=None, limit=DEFAULT_HISTORY_LIMIT):
    """Assemble Gemini contents list from either fleet.ai.session or raw history list."""
    raw_items = []
    if session is not None and hasattr(session, "message_ids"):
        messages = session.message_ids.sorted("id")
        if limit and len(messages) > limit:
            messages = messages[-limit:]
        raw_items = list(messages)
    elif history:
        raw_items = list(history[-limit:]) if limit else list(history)

    contents = []
    for item in raw_items:
        entry = _normalize_history_entry(item)
        if entry:
            contents.append(entry)
    return contents


def _persist_messages_to_session(env, session, new_messages):
    """Persist new chat/tool turns onto fleet.ai.session if PEAK-15 model is installed."""
    if session is None or not hasattr(session, "message_ids"):
        return
    if "fleet.ai.message" not in env:
        return
    Message = env["fleet.ai.message"]
    fields_map = Message._fields
    for msg in new_messages:
        vals = {}
        if "session_id" in fields_map:
            vals["session_id"] = session.id
        if "role" in fields_map:
            vals["role"] = msg.get("role", "user")
        if "content" in fields_map:
            vals["content"] = msg.get("content", "")
        if "model_parts_json" in fields_map and msg.get("model_parts_json"):
            vals["model_parts_json"] = msg["model_parts_json"]
        if "attachment_ids" in fields_map and msg.get("attachment_ids"):
            vals["attachment_ids"] = [(6, 0, msg["attachment_ids"])]
        if vals:
            Message.create(vals)


def _extract_tool_side_effects(tool_name, tool_result, state):
    """Track booking/handover outputs returned by executed tools."""
    if not isinstance(tool_result, dict):
        return
    if tool_name == "create_booking_draft" and tool_result.get("ok"):
        if tool_result.get("lead_id"):
            state["draft_lead_id"] = tool_result["lead_id"]
        if tool_result.get("order_id"):
            state["draft_order_id"] = tool_result["order_id"]
    if tool_name == "escalate_to_human" and tool_result.get("ok"):
        state["handover"] = True


def handle_user_message(
    env,
    session=None,
    user_text="",
    history=None,
    attachment_ids=None,
    max_rounds=DEFAULT_MAX_TOOL_ROUNDS,
):
    """Run multi-turn Gemini booking loop, preserving raw model_parts (thoughtSignature)."""
    cleaned_text = (user_text or "").strip()
    if not cleaned_text:
        return {
            "ok": False,
            "fallback": False,
            "reply": "Quý khách vui lòng nhập nội dung cần tư vấn.",
            "handover": False,
            "tool_events": [],
            "new_messages": [],
            "draft_lead_id": False,
            "draft_order_id": False,
            "error_code": "EMPTY_MESSAGE",
        }

    if session is not None and getattr(session, "handover_active", False):
        return {
            "ok": True,
            "fallback": False,
            "reply": HANDOVER_LOCKED_MESSAGE,
            "handover": True,
            "tool_events": [],
            "new_messages": [],
            "draft_lead_id": False,
            "draft_order_id": False,
            "error_code": None,
        }

    contents = _build_initial_contents(session=session, history=history)
    contents.append({"role": "user", "parts": [{"text": cleaned_text}]})

    new_messages = [
        {
            "role": "user",
            "content": cleaned_text,
            "model_parts_json": None,
            "attachment_ids": list(attachment_ids or []),
        }
    ]
    tool_events = []
    side_effects = {
        "draft_lead_id": False,
        "draft_order_id": False,
        "handover": False,
    }
    tools_payload = ai_tools_booking.get_booking_tools_payload()

    for _round in range(max(1, int(max_rounds))):
        res = gemini_client.generate_chat_with_tools(
            contents=contents,
            tools=tools_payload,
            system_instruction=BOOKING_SYSTEM_INSTRUCTION,
            env=env,
        )

        if not res.get("ok"):
            error_code = res.get("error_code") or "AI_ERROR"
            _logger.warning(
                "Booking AI orchestrator fallback triggered: error_code=%s",
                error_code,
            )
            new_messages.append(
                {
                    "role": "model",
                    "content": FALLBACK_USER_MESSAGE,
                    "model_parts_json": None,
                }
            )
            _persist_messages_to_session(env, session, new_messages)
            return {
                "ok": False,
                "fallback": True,
                "reply": FALLBACK_USER_MESSAGE,
                "handover": True,
                "tool_events": tool_events,
                "new_messages": new_messages,
                "draft_lead_id": side_effects["draft_lead_id"],
                "draft_order_id": side_effects["draft_order_id"],
                "error_code": error_code,
            }

        model_parts = res.get("model_parts") or []
        model_parts_json = json.dumps(model_parts, ensure_ascii=False)
        reply_text = (res.get("text") or "").strip()
        function_calls = res.get("function_calls") or []

        contents.append({"role": "model", "parts": model_parts})
        new_messages.append(
            {
                "role": "model",
                "content": reply_text,
                "model_parts_json": model_parts_json,
            }
        )

        if not function_calls:
            _persist_messages_to_session(env, session, new_messages)
            return {
                "ok": True,
                "fallback": False,
                "reply": reply_text or FALLBACK_USER_MESSAGE,
                "handover": side_effects["handover"],
                "tool_events": tool_events,
                "new_messages": new_messages,
                "draft_lead_id": side_effects["draft_lead_id"],
                "draft_order_id": side_effects["draft_order_id"],
                "error_code": None,
            }

        response_parts = []
        for fc in function_calls:
            fc_name = fc.get("name") if isinstance(fc, dict) else None
            fc_args = fc.get("args") if isinstance(fc, dict) else None
            tool_result = ai_tools_booking.dispatch_booking_tool(
                env, fc_name, fc_args, session=session
            )
            tool_events.append(
                {
                    "name": fc_name,
                    "args": fc_args,
                    "result": tool_result,
                }
            )
            _extract_tool_side_effects(fc_name, tool_result, side_effects)

            func_resp_body = {
                "name": fc_name or "unknown_tool",
                "response": {"result": tool_result},
            }
            if isinstance(fc, dict) and fc.get("id"):
                func_resp_body["id"] = fc["id"]
            response_parts.append({"functionResponse": func_resp_body})

        contents.append({"role": "user", "parts": response_parts})
        new_messages.append(
            {
                "role": "tool",
                "content": json.dumps(tool_events[-len(response_parts) :], ensure_ascii=False),
                "model_parts_json": json.dumps(response_parts, ensure_ascii=False),
            }
        )

    _logger.warning("Booking AI orchestrator reached max_rounds=%s without final text", max_rounds)
    new_messages.append(
        {
            "role": "model",
            "content": FALLBACK_USER_MESSAGE,
            "model_parts_json": None,
        }
    )
    _persist_messages_to_session(env, session, new_messages)
    return {
        "ok": False,
        "fallback": True,
        "reply": FALLBACK_USER_MESSAGE,
        "handover": True,
        "tool_events": tool_events,
        "new_messages": new_messages,
        "draft_lead_id": side_effects["draft_lead_id"],
        "draft_order_id": side_effects["draft_order_id"],
        "error_code": "MAX_TOOL_ROUNDS",
    }
