# -*- coding: utf-8 -*-
import base64
import json
import uuid

from odoo import _, api, fields, models
from odoo.exceptions import AccessError, ValidationError


ALLOWED_STAFF_GROUPS = (
    "peak_fleet_ai.group_peak_fleet_sales",
    "peak_fleet_ai.group_peak_fleet_dispatcher",
    "peak_fleet_ai.group_peak_fleet_manager",
)
DRIVER_ALLOWED_SESSION_WRITE_FIELDS = frozenset({
    "last_message_at",
    "trip_id",
})
DRIVER_ESCALATE_ALLOWED_FIELDS = frozenset({
    "state",
    "bot_paused",
    "handoff_reason",
    "sentiment",
    "assigned_user_id",
})


class FleetAiSession(models.Model):
    """Conversation session for Customer & Driver AI Chat Widget (PEAK-15)."""

    _name = "fleet.ai.session"
    _description = "PEAK AI Chat Session"
    _inherit = ["mail.thread", "mail.activity.mixin"]
    _order = "last_message_at desc, id desc"

    name = fields.Char(
        string="Session Code",
        required=True,
        copy=False,
        readonly=True,
        default="New",
    )
    channel = fields.Selection(
        [
            ("customer", "Customer"),
            ("driver", "Driver"),
        ],
        string="Channel",
        required=True,
        default="customer",
        index=True,
        tracking=True,
    )
    user_id = fields.Many2one(
        "res.users",
        string="Owner User",
        default=lambda self: self.env.user,
        index=True,
        ondelete="set null",
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Customer",
        ondelete="set null",
    )
    driver_employee_id = fields.Many2one(
        "hr.employee",
        string="Driver Employee",
        ondelete="set null",
    )
    session_token = fields.Char(
        string="Session Token",
        required=True,
        copy=False,
        readonly=True,
        index=True,
        default=lambda self: uuid.uuid4().hex,
    )
    trip_id = fields.Many2one(
        "fleet.trip",
        string="Related Trip",
        ondelete="set null",
    )
    lead_id = fields.Many2one(
        "crm.lead",
        string="Related Lead",
        ondelete="set null",
    )
    sale_order_id = fields.Many2one(
        "sale.order",
        string="Related Quotation",
        ondelete="set null",
    )
    state = fields.Selection(
        [
            ("active", "AI Active"),
            ("handoff", "Waiting for Staff"),
            ("closed", "Closed"),
        ],
        string="Status",
        required=True,
        default="active",
        index=True,
        tracking=True,
    )
    bot_paused = fields.Boolean(
        string="Bot Paused",
        default=False,
        tracking=True,
    )
    sentiment = fields.Selection(
        [
            ("neutral", "Neutral"),
            ("positive", "Positive"),
            ("negative", "Negative"),
        ],
        string="Sentiment",
        default="neutral",
    )
    handoff_reason = fields.Text(string="Handoff Reason")
    assigned_user_id = fields.Many2one(
        "res.users",
        string="Assigned Staff",
        ondelete="set null",
        tracking=True,
    )
    chat_message_ids = fields.One2many(
        "fleet.ai.message",
        "session_id",
        string="Chat Messages",
    )
    chat_message_count = fields.Integer(
        string="Message Count",
        compute="_compute_chat_message_count",
    )
    last_message_at = fields.Datetime(
        string="Last Message At",
        default=fields.Datetime.now,
        index=True,
    )

    @api.depends("chat_message_ids")
    def _compute_chat_message_count(self):
        for rec in self:
            rec.chat_message_count = len(rec.chat_message_ids)

    @api.model_create_multi
    def create(self, vals_list):
        seq = self.env["ir.sequence"]
        for vals in vals_list:
            if not vals.get("name") or vals["name"] == "New":
                vals["name"] = (
                    seq.next_by_code("fleet.ai.session") or f"AI-{uuid.uuid4().hex[:8].upper()}"
                )
            if not vals.get("session_token"):
                vals["session_token"] = uuid.uuid4().hex
            if vals.get("channel") == "driver" and not vals.get("driver_employee_id"):
                owner_id = vals.get("user_id") or self.env.user.id
                emp = self.env["hr.employee"].sudo().search(
                    [("user_id", "=", owner_id)], limit=1
                )
                if emp:
                    vals["driver_employee_id"] = emp.id
            if vals.get("channel") == "customer" and not vals.get("partner_id"):
                owner = self.env["res.users"].sudo().browse(
                    vals.get("user_id") or self.env.user.id
                )
                if owner.partner_id:
                    vals["partner_id"] = owner.partner_id.id
        return super().create(vals_list)

    def _is_staff_user(self):
        if self.env.su:
            return True
        user = self.env.user
        return any(user.has_group(xmlid) for xmlid in ALLOWED_STAFF_GROUPS)

    def _is_driver_only(self):
        if self.env.su:
            return False
        return (
            self.env.user.has_group("peak_fleet_ai.group_peak_fleet_driver")
            and not self._is_staff_user()
        )

    def write(self, vals):
        if self._is_driver_only():
            if (
                self.env.context.get("_peak_driver_escalate")
                and set(vals) <= DRIVER_ESCALATE_ALLOWED_FIELDS
                and vals.get("state") == "handoff"
                and vals.get("bot_paused") is True
            ):
                return super().write(vals)
            disallowed = set(vals) - DRIVER_ALLOWED_SESSION_WRITE_FIELDS
            if disallowed:
                raise AccessError(
                    _("Drivers are not allowed to modify restricted chat session fields: %s")
                    % (", ".join(sorted(disallowed)),)
                )
            if vals.get("trip_id"):
                trip = self.env["fleet.trip"].browse(int(vals["trip_id"])).exists()
                if trip:
                    trip.check_access("read")
        return super().write(vals)

    def _find_handoff_assignee(self):
        self.ensure_one()
        if self.assigned_user_id:
            return self.assigned_user_id
        preferred_xmlid = (
            "peak_fleet_ai.group_peak_fleet_sales"
            if self.channel == "customer"
            else "peak_fleet_ai.group_peak_fleet_dispatcher"
        )
        for xmlid in (preferred_xmlid, "peak_fleet_ai.group_peak_fleet_manager"):
            group = self.env.ref(xmlid, raise_if_not_found=False)
            if group and group.user_ids:
                active_users = group.user_ids.filtered(lambda u: u.active and not u.share)
                if active_users:
                    return active_users[0]
        return self.env.ref("base.user_admin")

    def action_escalate_to_human(self, reason=None, sentiment=None):
        """Pause AI auto-reply and schedule an urgent mail.activity for staff."""
        for rec in self:
            rec.check_access("write")
            vals = {
                "state": "handoff",
                "bot_paused": True,
                "handoff_reason": reason or rec.handoff_reason or _("Requested human assistance."),
            }
            if sentiment in ("neutral", "positive", "negative"):
                vals["sentiment"] = sentiment
            assignee = rec._find_handoff_assignee()
            if assignee and not rec.assigned_user_id:
                vals["assigned_user_id"] = assignee.id
            rec.with_context(_peak_driver_escalate=True).write(vals)

            rec.sudo().activity_schedule(
                "mail.mail_activity_data_todo",
                user_id=assignee.id,
                summary=_("AI Chat Handoff: %s") % rec.name,
                note=vals["handoff_reason"],
            )
            self.env["fleet.ai.message"].sudo().create({
                "session_id": rec.id,
                "sender_role": "system",
                "body": _(
                    "AI assistant has been paused. Your conversation was escalated to %(staff)s. Reason: %(reason)s"
                )
                % {
                    "staff": assignee.name,
                    "reason": vals["handoff_reason"],
                },
            })
        return True

    def action_resume_bot(self):
        if not self._is_staff_user():
            raise AccessError(_("Only Sales, Dispatcher, or Manager can resume the AI bot."))
        for rec in self:
            rec.write({
                "state": "active",
                "bot_paused": False,
            })
            self.env["fleet.ai.message"].sudo().create({
                "session_id": rec.id,
                "sender_role": "system",
                "body": _("AI assistant has been resumed by %s.") % self.env.user.name,
            })
        return True

    def action_close_session(self):
        if not self._is_staff_user():
            raise AccessError(_("Only Sales, Dispatcher, or Manager can close chat sessions."))
        self.write({
            "state": "closed",
            "bot_paused": True,
        })
        return True

    def action_post_staff_reply(self, body):
        """Post a human staff reply into the session (used by Sales/Dispatcher/Manager)."""
        self.ensure_one()
        if not self._is_staff_user():
            raise AccessError(_("Drivers are not allowed to post staff replies."))
        clean_body = (body or "").strip()
        if not clean_body:
            raise ValidationError(_("Reply message cannot be empty."))
        self.check_access("write")
        msg = self.env["fleet.ai.message"].create({
            "session_id": self.id,
            "sender_role": "staff",
            "author_user_id": self.env.user.id,
            "body": clean_body,
        })
        self.write({
            "last_message_at": fields.Datetime.now(),
            "assigned_user_id": self.assigned_user_id.id or self.env.user.id,
        })
        self.message_post(body=_("Staff reply: %s") % clean_body)
        return msg

    def get_gemini_contents(self, limit=20):
        """Build Gemini REST `contents` list preserving thoughtSignature, staff & tool turns."""
        self.ensure_one()
        recent = self.chat_message_ids.filtered(
            lambda m: m.sender_role in ("user", "model", "staff", "tool")
        ).sorted(lambda m: (m.create_date or fields.Datetime.now(), m.id))
        if limit and len(recent) > limit:
            recent = recent[-limit:]

        contents = []
        last_user_idx = -1
        for idx, msg in enumerate(recent):
            if msg.sender_role == "user":
                last_user_idx = idx

        for idx, msg in enumerate(recent):
            if msg.sender_role == "model":
                parts = None
                if msg.model_parts_json:
                    try:
                        parsed = json.loads(msg.model_parts_json)
                        if isinstance(parsed, list) and parsed:
                            parts = parsed
                    except (ValueError, TypeError):
                        parts = None
                if not parts:
                    parts = [{"text": msg.body or ""}]
                contents.append({"role": "model", "parts": parts})
            elif msg.sender_role == "staff":
                staff_text = (msg.body or "").strip()
                if staff_text:
                    contents.append({
                        "role": "model",
                        "parts": [{"text": f"[Nhân viên hỗ trợ]: {staff_text}"}],
                    })
            elif msg.sender_role == "tool":
                parts = None
                if msg.model_parts_json:
                    try:
                        parsed = json.loads(msg.model_parts_json)
                        if isinstance(parsed, list) and parsed:
                            parts = parsed
                    except (ValueError, TypeError):
                        parts = None
                if not parts:
                    parts = [{"text": msg.body or "{}"}]
                contents.append({"role": "user", "parts": parts})
            else:
                parts = []
                if msg.body:
                    parts.append({"text": msg.body})
                if (
                    idx == last_user_idx
                    and msg.attachment_id
                    and msg.attachment_id.raw
                    and (msg.attachment_id.mimetype or "").startswith("image/")
                ):
                    raw_b64 = base64.b64encode(msg.attachment_id.raw).decode("ascii")
                    parts.append({
                        "inline_data": {
                            "mime_type": msg.attachment_id.mimetype,
                            "data": raw_b64,
                        }
                    })
                if not parts:
                    parts.append({"text": "[Image attached]"})
                contents.append({"role": "user", "parts": parts})
        return contents

    def action_open_chat_widget(self):
        self.ensure_one()
        return {
            "type": "ir.actions.client",
            "tag": "peak_fleet_ai.chat_widget",
            "name": _("AI Chat"),
            "params": {
                "session_id": self.id,
                "channel": self.channel,
            },
        }

    def to_widget_dict(self):
        self.ensure_one()
        return {
            "id": self.id,
            "name": self.name,
            "channel": self.channel,
            "state": self.state,
            "bot_paused": bool(self.bot_paused),
            "sentiment": self.sentiment or "neutral",
            "handoff_reason": self.handoff_reason or "",
            "user_name": self.user_id.name or "",
            "assigned_user_name": self.assigned_user_id.name or "",
            "trip_id": self.trip_id.id or False,
            "trip_name": self.trip_id.display_name or "",
            "lead_id": self.lead_id.id or False,
            "sale_order_id": self.sale_order_id.id or False,
            "message_count": self.chat_message_count,
            "last_message_at": fields.Datetime.to_string(self.last_message_at) if self.last_message_at else "",
        }


class FleetAiMessage(models.Model):
    """Single message record inside an AI chat session (preserves model_parts_json)."""

    _name = "fleet.ai.message"
    _description = "PEAK AI Chat Message"
    _order = "id asc"

    session_id = fields.Many2one(
        "fleet.ai.session",
        string="Session",
        required=True,
        ondelete="cascade",
        index=True,
    )
    sender_role = fields.Selection(
        [
            ("user", "User"),
            ("model", "AI Assistant"),
            ("tool", "Tool Result"),
            ("staff", "Staff"),
            ("system", "System"),
        ],
        string="Sender Role",
        required=True,
        default="user",
    )
    author_user_id = fields.Many2one(
        "res.users",
        string="Author",
        default=lambda self: self.env.user,
        ondelete="set null",
    )
    body = fields.Text(string="Message")
    attachment_id = fields.Many2one(
        "ir.attachment",
        string="Image Attachment",
        ondelete="set null",
    )
    model_parts_json = fields.Text(
        string="Raw Model Parts JSON",
        help="Preserves raw Gemini content.parts (including thoughtSignature) for multi-turn replay.",
    )
    tool_calls_json = fields.Text(
        string="Tool Calls JSON",
        help="Optional audit log of tool calls executed by PEAK-16/19.",
    )
    error_code = fields.Char(string="Error Code")

    def to_widget_dict(self):
        self.ensure_one()
        att = self.attachment_id
        att_url = f"/web/content/{att.id}?download=false" if att else False
        if att and (att.mimetype or "").startswith("image/"):
            att_url = f"/web/image/{att.id}"
        return {
            "id": self.id,
            "session_id": self.session_id.id,
            "sender_role": self.sender_role,
            "author_name": (
                "PEAK AI"
                if self.sender_role == "model"
                else (
                    "System"
                    if self.sender_role == "system"
                    else (
                        "Tool Result"
                        if self.sender_role == "tool"
                        else (self.author_user_id.name or "")
                    )
                )
            ),
            "body": self.body or "",
            "attachment_id": att.id if att else False,
            "attachment_name": att.name if att else "",
            "attachment_url": att_url,
            "error_code": self.error_code or "",
            "created_at": fields.Datetime.to_string(self.create_date) if self.create_date else "",
        }
