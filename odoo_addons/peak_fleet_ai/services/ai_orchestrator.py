# -*- coding: utf-8 -*-
import base64
from datetime import datetime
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
    "4. Khi check_vehicle_availability trả về has_empty_return_option=true (empty_return_matches không rỗng), "
    "LUÔN ƯU TIÊN giới thiệu phương án xe tiện chuyến chiều về trước để tiết kiệm chi phí cho khách và tối ưu chiều rỗng.\n"
    "5. Khi khách chỉ chào hỏi ('alo', 'shop ơi') hoặc hỏi tham khảo chưa đủ thông tin, chỉ tư vấn tự nhiên và KHÔNG tạo Lead/Báo giá.\n"
    "6. Chỉ đề nghị tạo báo giá nháp sau khi khách đã cung cấp đủ Tên, SĐT, điểm đón, tuyến, hạng xe, ngày giờ đi/về và xác nhận đồng ý đặt.\n"
    "7. Nếu khách bức xúc, khiếu nại (Negative), đòi chiết khấu/giá ngoài bảng hoặc hỏi tuyến chưa có giá, "
    "PHẢI gọi ngay tool escalate_to_human để dừng bot và chuyển tiếp nhân viên Sales."
)

DRIVER_SYSTEM_INSTRUCTION = (
    "Bạn là trợ lý AI dành cho Tài xế của Nhà xe PEAK Fleet & Transport AI. "
    "Trả lời ngắn gọn, rõ ràng bằng tiếng Việt, hỗ trợ tài xế báo cáo chuyến đi, "
    "ảnh đồng hồ km (Odometer), hóa đơn chi phí và sự cố dọc đường. "
    "Không tự ý tiết lộ bảng giá nội bộ hoặc dữ liệu của tài xế khác."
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


def _is_session_handover_locked(session):
    """Support both PEAK-15 (bot_paused/state='handoff') and handover_active flags."""
    if session is None:
        return False
    if getattr(session, "handover_active", False):
        return True
    if getattr(session, "bot_paused", False):
        return True
    return getattr(session, "state", None) in ("handoff", "handover", "closed")


def _normalize_history_entry(item):
    """Convert a history dict or fleet.ai.message record into a Gemini contents entry."""
    if isinstance(item, dict):
        if "role" in item and isinstance(item.get("parts"), list):
            return {"role": item["role"], "parts": item["parts"]}
        role = item.get("sender_role") or item.get("role") or "user"
        if role == "system":
            return None
        parts = _parse_json_parts(item.get("model_parts_json"))
        if parts:
            gemini_role = "model" if role in ("model", "assistant", "staff") else "user"
            return {"role": gemini_role, "parts": parts}
        text = (item.get("body") or item.get("content") or item.get("text") or "").strip()
        if not text:
            return None
        gemini_role = "model" if role in ("model", "assistant", "staff") else "user"
        return {"role": gemini_role, "parts": [{"text": text}]}

    # Duck-typed fleet.ai.message record (supports both PEAK-15 sender_role/body and role/content)
    role = getattr(item, "sender_role", None) or getattr(item, "role", None) or "user"
    if role == "system":
        return None
    parts = _parse_json_parts(getattr(item, "model_parts_json", None))
    if parts:
        gemini_role = "model" if role in ("model", "assistant", "staff") else "user"
        return {"role": gemini_role, "parts": parts}
    text = (getattr(item, "body", None) or getattr(item, "content", None) or "").strip()
    if not text:
        return None
    gemini_role = "model" if role in ("model", "assistant", "staff") else "user"
    return {"role": gemini_role, "parts": [{"text": text}]}


def _has_function_call(entry):
    if not isinstance(entry, dict) or entry.get("role") != "model":
        return False
    return any(
        isinstance(p, dict) and "functionCall" in p
        for p in (entry.get("parts") or [])
    )


def _has_function_response(entry):
    if not isinstance(entry, dict) or entry.get("role") != "user":
        return False
    return any(
        isinstance(p, dict) and "functionResponse" in p
        for p in (entry.get("parts") or [])
    )


def _sanitize_gemini_contents(contents):
    """Ensure Gemini REST `contents` strictly obeys turn-order & tool-pair invariants.

    Prevents HTTP 400 on long sessions (>20 messages sliced mid-tool-call) or after
    failed/resumed turns:
    - Drops orphan leading functionResponse / model turns so contents starts with user.
    - Drops orphan functionCall / functionResponse turns and incomplete tool pairs not
      followed by a model turn.
    - Merges consecutive plain same-role turns (e.g. retried user turns after fallback).
    """
    valid = []
    for entry in contents or []:
        if not isinstance(entry, dict):
            continue
        role = entry.get("role")
        parts = entry.get("parts")
        if role not in ("user", "model") or not isinstance(parts, list) or not parts:
            continue
        valid.append({"role": role, "parts": list(parts)})

    # Pass 1: Keep only well-formed (model functionCall -> user functionResponse) pairs.
    paired = []
    idx = 0
    while idx < len(valid):
        curr = valid[idx]
        if _has_function_call(curr):
            if idx + 1 < len(valid) and _has_function_response(valid[idx + 1]):
                paired.append(curr)
                paired.append(valid[idx + 1])
                idx += 2
                continue
            text_only = [
                p for p in curr["parts"]
                if isinstance(p, dict) and "functionCall" not in p
            ]
            if text_only:
                paired.append({"role": "model", "parts": text_only})
            idx += 1
            continue
        if _has_function_response(curr):
            # Orphan functionResponse without preceding functionCall (e.g. sliced at limit=20)
            idx += 1
            continue
        paired.append(curr)
        idx += 1

    # Pass 2: Drop incomplete tool pairs that were interrupted before a model reply
    # (e.g. round 2 failed with HTTP 503 and user retried after resuming bot).
    changed = True
    while changed:
        changed = False
        cleaned = []
        idx = 0
        while idx < len(paired):
            if (
                _has_function_call(paired[idx])
                and idx + 1 < len(paired)
                and _has_function_response(paired[idx + 1])
            ):
                has_following_model = (
                    idx + 2 < len(paired) and paired[idx + 2].get("role") == "model"
                )
                if not has_following_model:
                    changed = True
                    idx += 2
                    continue
                cleaned.append(paired[idx])
                cleaned.append(paired[idx + 1])
                idx += 2
                continue
            cleaned.append(paired[idx])
            idx += 1
        paired = cleaned

    # Pass 3: Contents must start with a plain user turn (not model or functionResponse).
    while paired and (
        paired[0]["role"] != "user" or _has_function_response(paired[0])
    ):
        paired.pop(0)

    # Pass 4: Merge consecutive plain same-role turns without touching tool turns.
    merged = []
    for entry in paired:
        if (
            merged
            and merged[-1]["role"] == entry["role"]
            and not _has_function_call(merged[-1])
            and not _has_function_response(merged[-1])
            and not _has_function_call(entry)
            and not _has_function_response(entry)
        ):
            merged[-1] = {
                "role": entry["role"],
                "parts": list(merged[-1]["parts"]) + list(entry["parts"]),
            }
        else:
            merged.append(entry)
    return merged


def _build_system_instruction(base_instruction):
    """Append current Vietnam date/time context so Gemini never invents past years."""
    now_vn = datetime.now(ai_tools_booking._get_zoneinfo())
    weekday_vi = (
        "Thứ Hai",
        "Thứ Ba",
        "Thứ Tư",
        "Thứ Năm",
        "Thứ Sáu",
        "Thứ Bảy",
        "Chủ Nhật",
    )[now_vn.weekday()]
    date_ctx = (
        f"\nTHỜI GIAN HIỆN TẠI (Giờ Việt Nam UTC+7): "
        f"{weekday_vi}, ngày {now_vn.strftime('%d/%m/%Y %H:%M')} (năm {now_vn.year}). "
        "Khi khách chưa cung cấp ngày giờ đi/về cụ thể, PHẢI hỏi lại khách; "
        "KHÔNG tự bịa ngày quá khứ để gọi check_vehicle_availability."
    )
    return (base_instruction or BOOKING_SYSTEM_INSTRUCTION) + date_ctx


def _build_initial_contents(session=None, history=None, limit=DEFAULT_HISTORY_LIMIT):
    """Assemble Gemini contents list from PEAK-15 fleet.ai.session or raw history list."""
    if session is not None and hasattr(session, "get_gemini_contents") and callable(
        session.get_gemini_contents
    ):
        raw_contents = session.get_gemini_contents(limit=limit) or []
        return [
            entry
            for entry in (_normalize_history_entry(item) for item in raw_contents)
            if entry
        ]

    raw_items = []
    if session is not None and hasattr(session, "chat_message_ids"):
        messages = session.chat_message_ids.sorted("id")
        if limit and len(messages) > limit:
            messages = messages[-limit:]
        raw_items = list(messages)
    elif session is not None and hasattr(session, "message_ids"):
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
    if session is None or not (
        hasattr(session, "chat_message_ids") or hasattr(session, "message_ids")
    ):
        return
    if env is None or "fleet.ai.message" not in env:
        return
    Message = env["fleet.ai.message"]
    fields_map = Message._fields

    allowed_sender_roles = None
    if "sender_role" in fields_map:
        sel = fields_map["sender_role"].selection
        if isinstance(sel, (list, tuple)):
            allowed_sender_roles = {k for k, _label in sel}

    for msg in new_messages:
        role = msg.get("role", "user")
        if allowed_sender_roles is not None and role not in allowed_sender_roles:
            continue
        vals = {}
        if "session_id" in fields_map:
            vals["session_id"] = session.id
        if "sender_role" in fields_map:
            vals["sender_role"] = role
        elif "role" in fields_map:
            vals["role"] = role
        if "body" in fields_map:
            vals["body"] = msg.get("content", "")
        elif "content" in fields_map:
            vals["content"] = msg.get("content", "")
        if "model_parts_json" in fields_map and msg.get("model_parts_json"):
            vals["model_parts_json"] = msg["model_parts_json"]
        if "tool_calls_json" in fields_map and msg.get("tool_calls_json"):
            vals["tool_calls_json"] = msg["tool_calls_json"]
        if "attachment_ids" in fields_map and msg.get("attachment_ids"):
            vals["attachment_ids"] = [(6, 0, msg["attachment_ids"])]
        elif "attachment_id" in fields_map and msg.get("attachment_ids"):
            vals["attachment_id"] = msg["attachment_ids"][0]
        if vals:
            Message.sudo().create(vals)


def _sync_session_booking_links(session, side_effects):
    """Sync draft CRM Lead / Sale Order links onto PEAK-15 fleet.ai.session if available."""
    if session is None or not hasattr(session, "_fields"):
        return
    updates = {}
    if (
        side_effects.get("draft_lead_id")
        and "lead_id" in session._fields
        and not getattr(session, "lead_id", False)
    ):
        updates["lead_id"] = side_effects["draft_lead_id"]
    if (
        side_effects.get("draft_order_id")
        and "sale_order_id" in session._fields
        and not getattr(session, "sale_order_id", False)
    ):
        updates["sale_order_id"] = side_effects["draft_order_id"]
    if updates:
        session.sudo().write(updates)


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
        if tool_result.get("reason"):
            state["escalate_reason"] = tool_result["reason"]
        if tool_result.get("sentiment"):
            state["sentiment"] = tool_result["sentiment"]


def _trigger_fallback_handover(
    env,
    session,
    error_code,
    user_text,
    tool_events,
    new_messages,
    side_effects,
    persist=True,
    persist_intermediate_tools=False,
):
    """Build safe fallback response (no HTTP 500) and notify Sales via Handover."""
    _logger.warning(
        "Booking AI orchestrator fallback triggered: error_code=%s",
        error_code,
    )
    if not side_effects["handover"]:
        try:
            handover_res = ai_tools_booking.escalate_to_human(
                env,
                sentiment="urgent",
                summary=f"AI fallback ({error_code}) khi khách nhắn: {user_text[:200]}",
                reason=f"ai_fallback:{error_code}",
                session=session,
            )
            if isinstance(handover_res, dict) and handover_res.get("ok"):
                side_effects["handover"] = True
                tool_events.append(
                    {
                        "name": "escalate_to_human",
                        "args": {"reason": f"ai_fallback:{error_code}"},
                        "result": handover_res,
                    }
                )
        except Exception as err:
            _logger.warning(
                "Could not run fallback handover escalation: %s",
                err.__class__.__name__,
            )

    new_messages.append(
        {
            "role": "model",
            "content": FALLBACK_USER_MESSAGE,
            "model_parts_json": None,
        }
    )
    if persist:
        _persist_messages_to_session(env, session, new_messages)
    elif persist_intermediate_tools and len(new_messages) > 1:
        _persist_messages_to_session(env, session, new_messages[:-1])
    _sync_session_booking_links(session, side_effects)
    return {
        "ok": False,
        "fallback": True,
        "reply": FALLBACK_USER_MESSAGE,
        "text": FALLBACK_USER_MESSAGE,
        "handover": True,
        "escalate": True,
        "escalate_reason": f"AI fallback ({error_code})",
        "sentiment": "negative",
        "model_parts": [],
        "tool_calls": tool_events,
        "tool_events": tool_events,
        "new_messages": new_messages,
        "draft_lead_id": side_effects["draft_lead_id"],
        "draft_order_id": side_effects["draft_order_id"],
        "error_code": error_code,
    }


def handle_user_message(
    env,
    session=None,
    user_text="",
    history=None,
    attachment_ids=None,
    max_rounds=DEFAULT_MAX_TOOL_ROUNDS,
    persist=True,
    persist_intermediate_tools=False,
    append_user_message=True,
    tools_enabled=True,
    system_instruction=None,
    image_bytes=None,
    mime_type=None,
):
    """Run multi-turn Gemini booking loop, preserving raw model_parts (thoughtSignature)."""
    cleaned_text = (user_text or "").strip()
    if not cleaned_text and not image_bytes:
        return {
            "ok": False,
            "fallback": False,
            "reply": "Quý khách vui lòng nhập nội dung cần tư vấn.",
            "text": "Quý khách vui lòng nhập nội dung cần tư vấn.",
            "handover": False,
            "escalate": False,
            "escalate_reason": None,
            "sentiment": None,
            "model_parts": [],
            "tool_calls": [],
            "tool_events": [],
            "new_messages": [],
            "draft_lead_id": False,
            "draft_order_id": False,
            "error_code": "EMPTY_MESSAGE",
        }

    if _is_session_handover_locked(session):
        return {
            "ok": True,
            "fallback": False,
            "reply": HANDOVER_LOCKED_MESSAGE,
            "text": HANDOVER_LOCKED_MESSAGE,
            "handover": True,
            "escalate": False,
            "escalate_reason": None,
            "sentiment": None,
            "model_parts": [{"text": HANDOVER_LOCKED_MESSAGE}],
            "tool_calls": [],
            "tool_events": [],
            "new_messages": [],
            "draft_lead_id": False,
            "draft_order_id": False,
            "error_code": None,
        }

    contents = _build_initial_contents(session=session, history=history)
    if (
        append_user_message
        or not contents
        or contents[-1].get("role") != "user"
        or _has_function_response(contents[-1])
    ):
        user_parts = []
        if cleaned_text:
            user_parts.append({"text": cleaned_text})
        if image_bytes and mime_type:
            user_parts.append(
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    }
                }
            )
        if not user_parts:
            user_parts.append({"text": "[Image attached]"})
        contents.append({"role": "user", "parts": user_parts})
    elif image_bytes and mime_type:
        last_parts = contents[-1].get("parts") if contents[-1].get("role") == "user" else None
        if isinstance(last_parts, list) and not any(
            isinstance(p, dict) and "inline_data" in p for p in last_parts
        ):
            last_parts.append(
                {
                    "inline_data": {
                        "mime_type": mime_type,
                        "data": base64.b64encode(image_bytes).decode("ascii"),
                    }
                }
            )

    contents = _sanitize_gemini_contents(contents)
    if not contents:
        fallback_parts = [{"text": cleaned_text or "[Image attached]"}]
        contents = [{"role": "user", "parts": fallback_parts}]

    new_messages = []
    if append_user_message:
        new_messages.append(
            {
                "role": "user",
                "content": cleaned_text,
                "model_parts_json": None,
                "attachment_ids": list(attachment_ids or []),
            }
        )
    tool_events = []
    side_effects = {
        "draft_lead_id": False,
        "draft_order_id": False,
        "handover": False,
        "escalate_reason": None,
        "sentiment": None,
    }
    tools_payload = (
        ai_tools_booking.get_booking_tools_payload() if tools_enabled else None
    )
    active_instruction = _build_system_instruction(
        system_instruction or BOOKING_SYSTEM_INSTRUCTION
    )

    for _round in range(max(1, int(max_rounds))):
        try:
            res = gemini_client.generate_chat_with_tools(
                contents=contents,
                tools=tools_payload,
                system_instruction=active_instruction,
                env=env,
            )
        except Exception as err:
            _logger.warning(
                "Unexpected exception calling Gemini client: %s",
                err.__class__.__name__,
            )
            return _trigger_fallback_handover(
                env,
                session,
                "CLIENT_EXCEPTION",
                cleaned_text,
                tool_events,
                new_messages,
                side_effects,
                persist=persist,
                persist_intermediate_tools=persist_intermediate_tools,
            )

        if not isinstance(res, dict) or not res.get("ok"):
            error_code = (
                res.get("error_code") if isinstance(res, dict) else "INVALID_RESPONSE"
            ) or "AI_ERROR"
            return _trigger_fallback_handover(
                env,
                session,
                error_code,
                cleaned_text,
                tool_events,
                new_messages,
                side_effects,
                persist=persist,
                persist_intermediate_tools=persist_intermediate_tools,
            )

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

        if not function_calls or not tools_enabled:
            if persist:
                _persist_messages_to_session(env, session, new_messages)
            elif persist_intermediate_tools and len(new_messages) > 1:
                # PEAK-15 chat_controller.py persists the user turn before calling us and
                # persists the final model/system turn afterwards; save intermediate tool turns here.
                _persist_messages_to_session(env, session, new_messages[:-1])
            _sync_session_booking_links(session, side_effects)
            final_reply = reply_text or FALLBACK_USER_MESSAGE
            return {
                "ok": True,
                "fallback": False,
                "reply": final_reply,
                "text": final_reply,
                "handover": side_effects["handover"],
                "escalate": side_effects["handover"],
                "escalate_reason": side_effects["escalate_reason"],
                "sentiment": side_effects["sentiment"],
                "model_parts": model_parts,
                "tool_calls": tool_events,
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

    return _trigger_fallback_handover(
        env,
        session,
        "MAX_TOOL_ROUNDS",
        cleaned_text,
        tool_events,
        new_messages,
        side_effects,
        persist=persist,
        persist_intermediate_tools=persist_intermediate_tools,
    )


def handle_chat_message(
    session=None,
    user_text="",
    image_bytes=None,
    mime_type=None,
    env=None,
    max_rounds=DEFAULT_MAX_TOOL_ROUNDS,
):
    """PEAK-15 chat_controller.py adapter entrypoint (saves tool turns without duplicating user/final)."""
    resolved_env = env or (session.env if session is not None and hasattr(session, "env") else None)
    channel = (
        getattr(session, "channel", None)
        or getattr(session, "channel_type", None)
        or "customer"
    )
    is_driver_channel = channel == "driver"

    # PEAK-15 process_chat_send persists the user turn before calling orchestrator
    # and persists the final model/system turn afterwards.
    session_already_has_user = bool(
        session is not None
        and hasattr(session, "get_gemini_contents")
        and callable(session.get_gemini_contents)
    )

    return handle_user_message(
        resolved_env,
        session=session,
        user_text=user_text,
        max_rounds=max_rounds,
        persist=False,
        persist_intermediate_tools=session_already_has_user,
        append_user_message=not session_already_has_user,
        tools_enabled=not is_driver_channel,
        system_instruction=(
            DRIVER_SYSTEM_INSTRUCTION if is_driver_channel else BOOKING_SYSTEM_INSTRUCTION
        ),
        image_bytes=image_bytes,
        mime_type=mime_type,
    )
