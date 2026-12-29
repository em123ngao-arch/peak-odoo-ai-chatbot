/** @odoo-module **/

import { Component, onPatched, onWillStart, proxy, signal, t, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { rpc } from "@web/core/network/rpc";
import { useService } from "@web/core/utils/hooks";

const MAX_FILE_SIZE = 5 * 1024 * 1024;
const ALLOWED_MIMES = new Set(["image/jpeg", "image/png", "image/webp"]);

export class PeakChatWidget extends Component {
    static template = "peak_fleet_ai.ChatWidget";

    props = useProps({
        action: t.any().optional(),
        actionId: t.any().optional(),
        updateActionState: t.any().optional(),
        className: t.any().optional(),
    });

    fileInputRef = signal.ref();
    messagesEndRef = signal.ref();

    setup() {
        this.notification = useService("notification");
        this.state = proxy({
            loading: true,
            sending: false,
            userName: "",
            isStaff: false,
            allowedChannels: [],
            activeChannel: "customer",
            sessions: [],
            trips: [],
            selectedTripId: "",
            activeSession: null,
            messages: [],
            draftText: "",
            pendingImage: null, // { base64, mimeType, filename, previewUrl }
            errorBanner: "",
        });
        this._shouldScroll = false;

        onWillStart(async () => {
            const params = this.props.action?.params || {};
            await this.bootstrap(params.channel || null, params.session_id || null);
        });

        onPatched(() => {
            if (this._shouldScroll) {
                this._shouldScroll = false;
                const el = this.messagesEndRef();
                if (el) {
                    el.scrollIntoView({ behavior: "smooth", block: "end" });
                }
            }
        });
    }

    async bootstrap(channel = null, sessionId = null) {
        this.state.loading = true;
        this.state.errorBanner = "";
        try {
            const data = await rpc("/peak_fleet_ai/chat/bootstrap", { channel });
            this.state.userName = data.user_name || "";
            this.state.isStaff = Boolean(data.is_staff);
            this.state.allowedChannels = data.allowed_channels || [];
            this.state.activeChannel = data.active_channel || this.state.allowedChannels[0] || "driver";
            this.state.sessions = data.sessions || [];
            this.state.trips = data.trips || [];

            if (sessionId) {
                await this.selectSession(sessionId);
            } else if (this.state.sessions.length > 0) {
                await this.selectSession(this.state.sessions[0].id);
            } else {
                this.state.activeSession = null;
                this.state.messages = [];
            }
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Cannot load AI Chat.";
        } finally {
            this.state.loading = false;
        }
    }

    async switchChannel(channel) {
        if (channel === this.state.activeChannel || !this.state.allowedChannels.includes(channel)) {
            return;
        }
        this.clearPendingImage();
        await this.bootstrap(channel, null);
    }

    async createSession() {
        this.state.errorBanner = "";
        try {
            const tripId =
                this.state.activeChannel === "driver" && this.state.selectedTripId
                    ? parseInt(this.state.selectedTripId, 10)
                    : null;
            const res = await rpc("/peak_fleet_ai/chat/session/create", {
                channel: this.state.activeChannel,
                trip_id: tripId,
            });
            this.state.activeSession = res.session;
            this.state.messages = res.messages || [];
            this.state.sessions = [
                res.session,
                ...this.state.sessions.filter((s) => s.id !== res.session.id),
            ];
            this._shouldScroll = true;
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Cannot create session.";
        }
    }

    async selectSession(sessionId) {
        this.state.errorBanner = "";
        try {
            const res = await rpc("/peak_fleet_ai/chat/session/messages", {
                session_id: sessionId,
            });
            this.state.activeSession = res.session;
            this.state.messages = res.messages || [];
            this._shouldScroll = true;
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Cannot open session.";
        }
    }

    triggerFilePicker() {
        const input = this.fileInputRef();
        if (input) {
            input.value = "";
            input.click();
        }
    }

    onFileChange(ev) {
        const file = ev.target.files?.[0];
        if (!file) {
            return;
        }
        if (!ALLOWED_MIMES.has(file.type)) {
            this.notification.add("Chỉ hỗ trợ ảnh JPEG, PNG hoặc WEBP.", { type: "warning" });
            return;
        }
        if (file.size > MAX_FILE_SIZE) {
            this.notification.add("Dung lượng ảnh tối đa là 5 MB.", { type: "warning" });
            return;
        }
        const reader = new FileReader();
        reader.onload = () => {
            this.state.pendingImage = {
                base64: reader.result,
                mimeType: file.type,
                filename: file.name,
                previewUrl: reader.result,
            };
        };
        reader.readAsDataURL(file);
    }

    clearPendingImage() {
        this.state.pendingImage = null;
    }

    onDraftInput(ev) {
        this.state.draftText = ev.target.value;
    }

    onKeyDown(ev) {
        if (ev.key === "Enter" && !ev.shiftKey) {
            ev.preventDefault();
            if (this.state.isStaff && this.state.activeSession?.state === "handoff") {
                this.sendStaffReply();
            } else {
                this.sendMessage();
            }
        }
    }

    _syncSessionInList(session) {
        if (!session) {
            return;
        }
        const rest = this.state.sessions.filter((s) => s.id !== session.id);
        this.state.sessions = [session, ...rest];
    }

    async sendMessage() {
        if (this.state.sending) {
            return;
        }
        const text = (this.state.draftText || "").trim();
        const img = this.state.pendingImage;
        if (!text && !img) {
            return;
        }
        if (!this.state.activeSession) {
            await this.createSession();
            if (!this.state.activeSession) {
                return;
            }
        }
        this.state.sending = true;
        this.state.errorBanner = "";
        try {
            const res = await rpc("/peak_fleet_ai/chat/send", {
                session_id: this.state.activeSession.id,
                text,
                image_base64: img ? img.base64 : null,
                mime_type: img ? img.mimeType : null,
                filename: img ? img.filename : null,
            });
            this.state.activeSession = res.session;
            this.state.messages = res.messages || [];
            this._syncSessionInList(res.session);
            this.state.draftText = "";
            this.clearPendingImage();
            this._shouldScroll = true;
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Failed to send message.";
        } finally {
            this.state.sending = false;
        }
    }

    async sendStaffReply() {
        if (!this.state.activeSession || !this.state.isStaff) {
            return;
        }
        const text = (this.state.draftText || "").trim();
        if (!text) {
            return;
        }
        this.state.sending = true;
        this.state.errorBanner = "";
        try {
            const res = await rpc("/peak_fleet_ai/chat/staff_reply", {
                session_id: this.state.activeSession.id,
                text,
            });
            this.state.activeSession = res.session;
            this.state.messages = res.messages || [];
            this._syncSessionInList(res.session);
            this.state.draftText = "";
            this._shouldScroll = true;
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Failed to send staff reply.";
        } finally {
            this.state.sending = false;
        }
    }

    async escalateToHuman() {
        if (!this.state.activeSession || this.state.activeSession.state === "handoff") {
            return;
        }
        try {
            const res = await rpc("/peak_fleet_ai/chat/handoff", {
                session_id: this.state.activeSession.id,
                reason: "Người dùng yêu cầu nhân viên hỗ trợ từ Chat Widget.",
            });
            this.state.activeSession = res.session;
            this.state.messages = res.messages || [];
            this._syncSessionInList(res.session);
            this._shouldScroll = true;
            this.notification.add("Đã chuyển hội thoại cho nhân viên hỗ trợ.", { type: "info" });
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Cannot escalate session.";
        }
    }

    async resumeBot() {
        if (!this.state.activeSession || !this.state.isStaff) {
            return;
        }
        try {
            const res = await rpc("/peak_fleet_ai/chat/resume_bot", {
                session_id: this.state.activeSession.id,
            });
            this.state.activeSession = res.session;
            this.state.messages = res.messages || [];
            this._syncSessionInList(res.session);
            this._shouldScroll = true;
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Cannot resume AI bot.";
        }
    }

    async closeSession() {
        if (!this.state.activeSession || !this.state.isStaff) {
            return;
        }
        try {
            const res = await rpc("/peak_fleet_ai/chat/close", {
                session_id: this.state.activeSession.id,
            });
            this.state.activeSession = res.session;
            this.state.messages = res.messages || [];
            this._syncSessionInList(res.session);
        } catch (err) {
            this.state.errorBanner = err?.data?.message || err?.message || "Cannot close session.";
        }
    }

    getStateLabel(state) {
        if (state === "handoff") {
            return "Chờ nhân viên";
        }
        if (state === "closed") {
            return "Đã đóng";
        }
        return "AI đang trực";
    }
}

registry.category("actions").add("peak_fleet_ai.chat_widget", PeakChatWidget);
