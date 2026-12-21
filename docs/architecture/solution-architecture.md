# Kiến trúc Giải pháp & Thiết kế Tích hợp AI (Solution Architecture)

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch` — Architecture)
- **Người đóng góp (Contributors):** Lâm Chí Vĩ (`@lamchivi`), Đỗ Ngọc Phát (`@dongocphat007-ctrl`)
- **Reviewer nội bộ:** Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Ngày cập nhật:** `21/12/2026` *(cập nhật `security/ir.access.csv` của Odoo `20.0`, cơ chế `write()` guard + `groups=` theo field cho `Driver` & `Snapshot Pricing BR-15`)*
- **Trạng thái tài liệu:** `Updated Post-D6 (Synced)`
- **Tham chiếu liên quan:** [SRS & MVP Scope](../requirements/srs.md) · [Nghiên cứu Kỹ thuật & POC](technical-research-and-poc.md) · [Chiến lược Kiểm thử](../testing/test-strategy.md)

---

## 1. Kiến trúc Tổng thể & Ranh giới Tin cậy (Buổi 3 Slide 15)

Hệ thống vận hành theo mô hình **Server-Side Controlled ERP + Untrusted External LLM**: mọi quy tắc nghiệp vụ, tính tiền, kiểm tra trùng lịch và kiểm soát phân quyền (`security/ir.access.csv` trên Odoo `20.0` + `write()` guard & `groups=` theo field) đều chạy hoàn toàn bên trong **Odoo Custom Module (`peak_fleet_ai`)**; Gemini API chỉ là dịch vụ ngoài được coi là **không đáng tin cậy mặc định (Untrusted)** — đầu ra của AI luôn phải qua kiểm tra định dạng và xác nhận từ người dùng trước khi ghi dữ liệu nghiệp vụ quan trọng.

```mermaid
flowchart LR
    subgraph CLIENT["Tầng Giao diện (Odoo Web / OWL)"]
        UI1["Chat Widget (Khách / Tài xế)"]
        UI2["Màn hình Điều phối (Calendar / Kanban / Form)"]
        UI3["Màn hình Quyết toán, Pivot & Copilot"]
    end

    subgraph ODOO["Odoo Community Server — Module peak_fleet_ai (Trusted)"]
        CTRL["Controllers (HTTP/JSON Endpoints)"]
        AISVC["AI Integration Service (Prompt Builder, Schema Validator, Fallback)"]
        TOOLS["Tool Dispatcher (11 Controlled Handlers)"]
        BIZ["Business Logic & Constraints (fleet.trip, Pricing, Refund, Commission, Cron)"]
        SEC["Odoo ORM + Access Rights (ir.access.csv, write() guard & groups=)"]
        DB[("PostgreSQL Database")]
    end

    subgraph EXT["Dịch vụ Ngoài (Untrusted / External)"]
        GEMINI["Google Gemini API (gemini-3.5-flash-lite REST + Vision)"]
        SMTP["Gmail SMTP Server"]
    end

    UI1 <-->|"Tin nhắn / Ảnh"| CTRL
    UI2 <-->|"Thao tác RPC"| BIZ
    UI3 <-->|"Báo cáo / Copilot"| CTRL
    CTRL <--> AISVC
    AISVC <-->|"HTTPS JSON (Timeout 15-20s)"| GEMINI
    AISVC -->|"Validate args & quyền"| TOOLS
    TOOLS -->|"Đọc / Ghi có kiểm soát"| SEC
    BIZ --> SEC
    SEC <--> DB
    BIZ -->|"Gửi xác nhận / Cảnh báo"| SMTP
```

### Trách nhiệm từng Thành phần
1. **Giao diện (`views/`, `static/`):**
   - Khung Chat Widget MVP ngay trong Odoo cho Khách (đặt xe) và Tài xế (gửi ảnh công-tơ-mét, hóa đơn xăng có form nhập tay dự phòng).
   - Giao diện Odoo chuẩn (`Calendar`, `Kanban`, `Form`, `List`, `Pivot`, `Graph`) cho Điều phối viên, Sales và Quản lý.
2. **Controllers & AI Service (`controllers/`, `services/`):**
   - Quản lý vòng đời `fleet.ai.session` / `fleet.ai.message` *(lưu cấu trúc `model_parts_json` nguyên bản để giữ `thought_signature` cho multi-turn/parallel Function Calling theo thiết kế, luôn coi lịch sử là untrusted khi replay)*.
   - Đóng gói prompt, lọc bỏ PII nhạy cảm không cần thiết, gọi Gemini REST API (`requests` + `timeout`), validate schema JSON/Tool arguments và xử lý fallback khi lỗi.
3. **Tool Dispatcher & Business Logic (`models/`):**
   - Thực thi các hàm đọc/ghi dưới quyền user hiện tại (`env.user` / `with_user`, riêng kênh khách ngoài công khai đi qua dịch vụ kiểm soát chặt chỉ đọc bảng giá và lịch trống ẩn danh, chỉ tạo `crm.lead` & `sale.order` nháp).
   - Chạy toàn bộ logic deterministic: tính giá gói + hệ số lễ/đêm và **sao chép cứng Snapshot Pricing (`BR-15`)** theo `route_pricing_id` lúc tạo `sale.order` / `fleet.trip` (không dùng `related=` động), thực thi **lock cấp hạng xe nguyên tử (`BR-14`) kiểm tra `Quota` xe cùng hạng chuẩn (`4/7/16/29/45`) + ghi `(confirmed_deposit_at, trip.id)`** khi Sales xác nhận cọc thủ công, tính hoàn/phạt cọc và trả suất ngay khi hủy/chuyển đối tác, kiểm tra giao thoa lịch + đệm quay đầu, khóa `FOR UPDATE NOWAIT`, tính vượt km và tính hoa hồng bắn cuốc. *(Lưu ý: toàn bộ thư mục `models/`, `services/`, `controllers/` dưới đây là kiến trúc mục tiêu sẽ code từ Sprint 1–3; hiện tại trong `odoo_addons/peak_fleet_ai/` mới có khung `__init__.py` & `__manifest__.py`).*

---

## 2. Cấu trúc Module Dự kiến (`odoo_addons/peak_fleet_ai/`)

```text
odoo_addons/peak_fleet_ai/
├── __init__.py
├── __manifest__.py               # Khai báo depends Community apps & data files
├── security/
│   ├── fleet_security.xml        # 4 nhóm quyền nội bộ (res.groups.privilege / res.groups)
│   └── ir.access.csv             # Ma trận CRUD + domain row-level ir.access Odoo 20.0 (Driver đọc/ghi chuyến, checklist & phiếu chi nháp của mình)
├── data/
│   ├── fleet_sequence_data.xml   # Mã tự tăng cho Chuyến xe (TRIP/...)
│   ├── fleet_pricing_data.xml    # Dữ liệu bảng giá tuyến mẫu (HCM - Vũng Tàu, Đà Lạt...)
│   └── fleet_cron_data.xml       # Scheduled actions nhắc đăng kiểm/bảo dưỡng (Nâng cao)
├── models/
│   ├── fleet_route_pricing.py    # Bảng giá gói, định mức km/giờ, hệ số lễ/đêm & helper snapshot BR-15
│   ├── fleet_trip.py             # Chuyến xe, snapshot đơn giá BR-15, chống trùng, cọc/hủy, bắn cuốc, quyết toán
│   ├── fleet_trip_checklist.py   # Checklist giao/nhận xe trước và sau chuyến
│   ├── fleet_vehicle_ext.py      # Kế thừa fleet.vehicle (số chỗ, định mức xăng, cờ khóa bảo trì)
│   ├── hr_employee_ext.py        # Kế thừa hr.employee (hạng bằng lái, hạn bằng lái)
│   ├── hr_expense_ext.py         # Kế thừa hr.expense (gắn trip_id, is_full_tank, cờ bất thường)
│   ├── maintenance_ext.py        # Kế thừa maintenance.request (thêm vehicle_id, bỏ bắt buộc equipment_id khi gắn xe, khóa/mở khóa xe)
│   ├── sale_crm_ext.py           # Kế thừa crm.lead & sale.order (snapshot giá BR-15, xác nhận cọc thủ công, atomic Quota lock, sinh trip, Gmail)
│   └── fleet_ai_session.py       # Lưu phiên chat, tin nhắn (model_parts_json giữ thought_signature) & log gọi tool
├── services/
│   ├── gemini_client.py          # REST client gọi Gemini 3.5 Flash-Lite (giữ thought_signature) + retry/timeout + mask key
│   └── ai_orchestrator.py        # Khai báo 11 Tools (Khách, Điều phối & Driver Chat), validate JSON & xác nhận
├── controllers/
│   └── chat_controller.py        # HTTP/JSON routes cho Chat Widget & upload ảnh Vision
├── wizard/
│   ├── trip_reassign_wizard.py   # Màn hình xác nhận đổi xe khẩn cấp khi xe hỏng
│   └── driver_receipt_wizard.py  # Màn hình tài xế xác nhận số liệu ảnh (hoặc nhập tay dự phòng)
├── report/
│   └── trip_dispatch_report.xml  # QWeb PDF: Phiếu Xác nhận Đặt xe / Lệnh Điều xe
├── views/                        # XML menus, Form, List, Calendar, Kanban, Pivot/Graph
├── static/src/                   # OWL Chat Widget & CSS
└── tests/                        # Odoo TransactionCase tests (workflows, ir.access + write() guard, AI mocks)
```

---

## 3. Đặc tả Tích hợp AI & Bộ 11 AI Tools (Buổi 3 Slide 16–17)

| STT | Tên Tool | Vai trò sử dụng | Dữ liệu vào (Arguments) | Validation & Kiểm soát Server-side | Cơ chế Xác nhận & Fallback |
| :-: | :--- | :--- | :--- | :--- | :--- |
| 1 | `check_vehicle_availability` | Khách / Sales / Điều phối | `seat_type`, `start_dt`, `end_dt`, `trip_type`, `route_code` | Kiểm tra định dạng ngày hợp lệ (`end > start`), chỉ trả loại xe & số lượng trống (kể cả ưu tiên **xe trống chiều về**), không lộ danh sách khách khác. | **Tự chạy (Read-only)**. Timeout → báo khách chờ nhân viên kiểm tra. |
| 2 | `get_route_price` | Khách / Sales | `route_code`, `seat_type`, `is_holiday_or_weekend`, `is_night` | Chỉ đọc từ `fleet.route.pricing`; AI **cấm tự suy diễn giá** nếu tuyến chưa có trong bảng giá. | **Tự chạy (Read-only)**. Tuyến lạ chưa có giá → gọi `escalate_to_human`. |
| 3 | `create_booking_draft` | Khách (qua Bot) | `customer_name`, `phone`, `pickup_address`, `route_code`, `seat_type`, `start_dt`, `end_dt` | Kiểm tra SĐT hợp lệ, chống trùng `res.partner` / `crm.lead` đang mở; chỉ tạo ở trạng thái **Draft** với cọc mặc định 30%. | **Hỏi khách xác nhận trong chat trước khi tạo**. Không tự chốt chuyến `fleet.trip`. |
| 4 | `suggest_vehicle_driver` | Điều phối viên | `trip_id` (hoặc `seat_type`, `start_dt`, `end_dt`) | Lọc cứng theo luật ORM (không trùng giờ + đệm 60p, không nghỉ phép, đủ bằng lái, không bảo dưỡng, còn đăng kiểm). Hết xe đúng cỡ → kiểm tra xe lớn hơn / giờ lân cận. | **Chỉ gợi ý (Read-only)**. Điều phối viên bấm chọn & confirm gán (có row lock). |
| 5 | `reassign_trip` | Điều phối viên *(Sự cố)* | `trip_id`, `reason` | Khi xe gặp sự cố hỏng giữa đường: tìm cặp Xe + Tài xế thay thế hợp lệ; chuẩn bị lệnh khóa xe cũ sang `maintenance.request`. | **Bắt buộc Điều phối xác nhận 1 chạm** trên Wizard trước khi đổi xe & gửi mail báo khách. |
| 6 | `get_driver_trips` | **Tài xế** *(Driver Chat)* | `date_range` (`today`/`tomorrow`/`week`), `trip_code` *(tùy chọn)* | Thực thi theo `env.user` và `ir.access` (`driver_employee_id.user_id = user.id`); chỉ trả chuyến của chính tài xế đó, giờ đón, SĐT khách, định mức km & tiền mặt cần thu hộ. | **Tự chạy (Read-only)**. Không lộ lịch chạy hay thu nhập tài xế khác. |
| 7 | `report_trip_incident` | **Tài xế** *(Driver Chat)* | `trip_id`, `incident_type` (`breakdown`/`traffic_delay`/`other`), `delay_minutes`, `location_note` | Kiểm tra đúng tài xế đang giữ chuyến; tạo sẵn nội dung cảnh báo khẩn gửi Điều phối (kèm đề xuất chạy `reassign_trip` nếu hỏng xe) và bản nháp tin nhắn báo khách. | **Tài xế bấm Xác nhận 1 chạm** trước khi phát `mail.activity` khẩn & Gmail cảnh báo. Lỗi mạng → hiện số hotline Điều phối. |
| 8 | `update_driver_trip_chat` | **Tài xế** *(Driver Chat)* | `trip_id`, `phase` (`start_checklist`/`finish_trip`), `checklist_ok`, `cash_collected`, `note` | Tổng hợp thông số tài xế nhắn qua chat (kết hợp số km từ Vision nếu có), tính sẵn phụ phí vượt km/giờ theo công thức Python chuẩn. | **Đổ vào Wizard chờ Tài xế bấm Xác nhận 1 chạm** (hoặc chỉnh tay). Không tự chốt đóng chuyến. |
| 9 | `extract_odometer_and_receipt` | Tài xế *(Vision)* | `trip_id`, `image_base64`, `capture_type` (`start_odo`/`end_odo`/`fuel`) | Validate JSON số dương; kiểm tra `new_odo >= prev_odo` và không nhảy vọt bất hợp lý. | **Trả về Wizard điền sẵn**, Tài xế kiểm tra và tự bấm xác nhận (hoặc sửa tay nếu ảnh mờ). |
| 10 | `create_expense_from_receipt` | Tài xế *(sau xác nhận)* | `trip_id`, `confirmed_km`, `liters`, `amount`, `is_full_tank`, `attachment_id` | Chỉ chạy sau bước Tài xế xác nhận (`wizard`); kiểm tra `env.user` đúng là tài xế của chuyến đó (`ir.access`). | **Chạy theo nút bấm xác nhận của Tài xế**; tạo `hr.expense` trạng thái chờ Kế toán duyệt. |
| 11 | `escalate_to_human` | Hệ thống / AI | `session_id`, `sentiment`, `summary`, `reason` | Tạo `mail.activity` khẩn cho Sales/Điều phối, tắt auto-reply bot ở phiên đó và gửi Gmail cảnh báo. | **Tự chạy khi khách `Negative` hoặc API lỗi** để không bỏ lỡ khách. |

---

## 4. Biểu đồ Tuần tự Tương tác AI End-to-End (Buổi 3 Slide 17)

```mermaid
sequenceDiagram
    actor User as Người dùng (Khách / Điều phối / Tài xế)
    participant UI as Chat UI / Odoo Wizard
    participant Svc as AI Orchestrator (Odoo Server)
    participant LLM as Gemini API (REST + Vision)
    participant ORM as Odoo ORM + Access Rules

    User->>UI: Gửi tin nhắn hoặc ảnh hóa đơn/Odometer
    UI->>Svc: POST message + session_id (kèm user_id hiện tại)
    Svc->>ORM: Lưu fleet.ai.message & lấy context tối thiểu (không PII thừa)
    Svc->>LLM: Gửi prompt + lịch sử gần nhất + Tool schemas (timeout 15s)

    alt Lỗi mạng / Timeout / Quota / JSON hỏng
        LLM-->>Svc: Error / Invalid Response
        Svc->>ORM: Ghi log lỗi (ẩn key) + mở fallback nhập tay hoặc Handover
        Svc-->>UI: Thông báo nhẹ + hiện form nhập tay / chuyển nhân viên
    else Gemini yêu cầu gọi Tool
        LLM-->>Svc: functionCall(tool_name, arguments)
        Svc->>Svc: Validate schema, kiểm tra quyền user & quy tắc nghiệp vụ
        alt Tool chỉ đọc (check xe trống, lấy giá, gợi ý xe)
            Svc->>ORM: Truy vấn dữ liệu thật theo quyền user
            ORM-->>Svc: Kết quả hợp lệ
            Svc->>LLM: Trả tool result để sinh câu trả lời
            LLM-->>Svc: Câu trả lời tự nhiên
            Svc-->>UI: Hiển thị cho người dùng
        else Tool ghi dữ liệu (tạo Báo giá nháp / Đổi xe / Tạo phiếu chi)
            Svc-->>UI: Hiện tóm tắt yêu cầu xác nhận 1 chạm (hoặc Wizard)
            User->>UI: Bấm Xác nhận (hoặc chỉnh tay rồi xác nhận)
            UI->>Svc: Confirmed Action
            Svc->>ORM: Ghi dữ liệu qua ORM (kèm FOR UPDATE lock nếu gán xe)
            ORM-->>Svc: Thành công / ValidationError nếu vi phạm luật
            Svc-->>UI: Trả kết quả cuối cùng
        end
    end
```

---

## 5. Bảo mật & Các Đánh đổi Kiến trúc (Security & Trade-offs)

1. **Bảo vệ Dữ liệu & Phân quyền (`security/ir.access.csv` + `write()` guard & `groups=` theo field):**
   - Trên Odoo `20.0`, ACL và domain record rule hợp nhất vào `ir.access` (`security/ir.access.csv`): Tài xế dùng domain `[('driver_employee_id.user_id', '=', user.id)]` trên `fleet.trip` / `fleet.trip.checklist` và `[('employee_id.user_id', '=', user.id)]` trên `hr.expense`.
   - Do `ir.access` giới hạn ở mức bản ghi (chưa khóa từng field), tầng `models/` bổ sung **`write()` guard phía server kết hợp `groups=` trên field/view** để chặn `Driver` tự sửa trường điều phối/đơn giá/trạng thái chốt trên `fleet.trip` hoặc tự duyệt `hr.expense`.
   - API Key Gemini không bao giờ lưu trong code hay log; chỉ đọc từ cấu hình môi trường cục bộ.
2. **Đánh đổi 1 — Chọn Odoo Chat Widget làm kênh chính MVP thay vì Telegram:**
   - *Lý do:* Giảm phụ thuộc webhook/tunnel/mạng khi demo cục bộ và giữ trọn luồng kiểm thử E2E trong 1 môi trường Odoo duy nhất. Lớp `Chat Controller` được thiết kế tách rời để gắn thêm Telegram Webhook ở Chặng Nâng cao mà không phải sửa lõi AI Service.
3. **Đánh đổi 2 — Dùng `requests` REST thay vì `google-genai` SDK:**
   - *Lý do:* `requests` có sẵn trong mọi Docker image Odoo Community, giúp 4 thành viên cài `peak_fleet_ai` ngay không vướng xung đột thư viện Python `pip`.
4. **Đánh đổi 3 — Dùng `SELECT ... FOR UPDATE NOWAIT` tại `action_confirm`:**
   - *Lý do:* Dù `AGENTS.md` ưu tiên dùng thuần ORM, việc chặn race condition giữa 2 điều phối viên bấm gán cùng 1 xe ở 2 request song song cần row-level lock ở PostgreSQL; ngoại lệ này chỉ đóng gói tại duy nhất 1 hàm xác nhận trên `fleet.trip`.
5. **Đánh đổi 4 — Dùng `Calendar` & `Kanban` thay vì `Gantt`, loại trừ Vision soi vết trầy xe ở MVP:**
   - *Lý do:* `Gantt` thuộc bản Enterprise; còn so sánh ảnh trầy xe ngoài trời có tỷ lệ báo giả cao khi khác góc chụp/ánh sáng, nên tập trung Vision vào tác vụ có độ chính xác & giá trị cao hơn là đọc số Odometer và hóa đơn xăng (vẫn giữ nút nhập tay dự phòng).
