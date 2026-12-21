# AGENTS.md — Nhóm PEAK (`PEAK Fleet & Transport AI`)

## 1. Project Overview
- **Team Name:** PEAK
- **Team Members & Ownership:**
  - **Nguyễn Duy Bảo** (`em123ngao-arch`) — Team Leader & Delivery, Architecture
  - **Đỗ Ngọc Phát** (`dongocphat007-ctrl`) — Business & Product
  - **Lâm Chí Vĩ** (`lamchivi`) — Odoo Module, Deployment & Release
  - **Nguyễn Duy Quân** (`nguyenduyquan0609-cyber`) — Quality & Verification
- **Project Name:** `PEAK Fleet & Transport AI` *(Hệ thống Quản lý Điều hành Nhà xe Dịch vụ & Đội xe Tích hợp AI Agent)*
- **Technical Module Name:** `peak_fleet_ai` *(đặt tại `odoo_addons/peak_fleet_ai/`)*
- **Business Domain:** Quản lý vận hành Nhà xe dịch vụ / Xe hợp đồng du lịch (4–45 chỗ): Tiếp nhận đặt xe (Chatbot 24/7), Báo giá gói & Đặt cọc, Điều phối chuyến chống trùng & Xử lý sự cố đổi xe, Quản lý "bắn cuốc" hoa hồng & Xe tiện chuyến chiều về, **Chatbot Tài xế** (hỏi lịch chạy, gửi ảnh Odometer/hóa đơn xăng bằng Vision, báo sự cố/kẹt xe giữa đường, chốt tiền thu hộ), Quyết toán lãi/lỗ chuyến & Cảnh báo bảo dưỡng/đăng kiểm.
- **Product Type:** Installable Odoo Community Custom Module + Integrated AI Agent
- **Odoo Edition:** Community (100% mã nguồn mở miễn phí, không dùng module Enterprise)
- **Target Odoo Version:** `20.0` Community *(Odoo `20.0-20261203`, Docker tag `odoo:20`). Mentor cho phép nhóm tự kiểm chứng khả thi giữa `20.0` và `19.0`; nhóm đã chạy pass `POC-01` & `POC-02` trên skeleton `peak_fleet_ai` ngày `16/12/2026` ([poc-01-02-evidence.md](docs/architecture/poc-01-02-evidence.md)), tiếp tục kiểm chứng `POC-04`, `hr_holidays`, `sale_management` & `maintenance` ở Sprint 1 trước khi chốt bản cuối (fallback `19.0` nếu phát sinh blocker).*
- **Python Version:** `3.12 / 3.13` *(môi trường máy kiểm chứng hiện tại: Python `3.13.7`)*

## 2. Technology Stack & Cost Boundary (0đ)
- **ERP Platform:** Odoo Community (Open Source)
- **Backend Language:** Python (Odoo ORM, Controllers, Services)
- **Database:** PostgreSQL
- **AI Provider / API:** `Google Gemini API` (`gemini-3.5-flash-lite` Free Tier via REST API `generateContent` — hỗ trợ Function Calling có `thought_signature`, Structured Output JSON và Vision `inline_data`).
- **Email / Notifications:** Gmail SMTP tích hợp qua Odoo Mail (`ir.mail_server` miễn phí)
- **Runtime / Deployment:** Docker / Docker Compose (`docker-compose.yml` & khung `odoo_addons/peak_fleet_ai/` đã dựng và chạy kiểm chứng `POC-01`, `POC-02` trên Docker `29.7.2` ngày `16/12/2026`)
- **Project Tracking:** Atlassian Jira (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2`) · tham chiếu phụ GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`)
- **Zero-Cost Boundary:** Không dùng API hay phần cứng tốn phí (cấm Google Maps API trả phí, SMS/Zalo ZNS trả phí, thiết bị GPS/Camera phần cứng, OpenAI/Claude trả phí nếu không có budget).

## 3. Architecture Rules & Odoo Boundaries
- **Community-Only Apps (`depends`):** Chỉ kế thừa các module miễn phí trong Odoo Community: `fleet`, `hr_fleet`, `maintenance`, `hr`, `hr_holidays`, `hr_expense`, `crm`, `sale_management`, `account`, `mail`.
- **Cấm Enterprise Modules:** Tuyệt đối không phụ thuộc vào `sale_renting` (Rental), `web_gantt` (Gantt), `planning`, `helpdesk`, `hr_payroll`, `hr_appraisal`, `documents`, `sign`, `knowledge`, `studio`. Dùng `calendar` / `kanban` / `pivot` / `graph` có sẵn trong Community.
- **Tuyệt đối không sửa file core của Odoo.** Toàn bộ logic nằm trong `odoo_addons/peak_fleet_ai/`.
- **ORM-First & Controlled Concurrency:** Dùng Odoo ORM cho mọi thao tác dữ liệu nghiệp vụ. Ngoại lệ duy nhất được ghi nhận trong ADR là row-level lock (`SELECT ... FOR UPDATE` cấp hạng xe để kiểm tra `Quota` khi Sales xác nhận cọc theo `BR-14` và `FOR UPDATE NOWAIT` khi gán/xác nhận chuyến `fleet.trip`) để chống race condition. *(Hiện mới ở mức thiết kế tài liệu, cài đặt code ở Sprint 1–2).*
- **Tách biệt tầng xử lý:**
  - Giao diện / Chat UI (`static/`, `views/`, `controllers/`) tách khỏi tầng nghiệp vụ Odoo (`models/`) và tầng AI Integration (`services/`).
  - LLM (Gemini) là **untrusted external service**: chỉ đề xuất câu trả lời hoặc tool call; toàn bộ validation tham số, kiểm tra quyền user (`with_user` / record rules) và tính toán tiền/giá/ràng buộc lịch phải do code Python phía Odoo thực hiện.
  - Mọi thao tác ghi quan trọng từ AI (`create_booking_draft`, `reassign_trip`, `create_expense_from_receipt`) bắt buộc qua bước xác nhận của người dùng (hoặc tạo ở trạng thái nháp chờ duyệt).
- **Không tự ý thêm Python dependency bên ngoài** khi chưa thống nhất cả nhóm (ưu tiên dùng `requests` có sẵn trong Odoo để gọi Gemini REST API).

## 4. Coding Convention
- Tuân thủ Python PEP 8 và Odoo 20.0 coding guidelines (tên model dạng `fleet.trip`, `fleet.route.pricing`, `fleet.ai.session`; tên file XML/CSV chuẩn Odoo).
- Viết hàm ngắn, đơn nhiệm; tách riêng logic deterministic (ràng buộc lịch, tính vượt km, tính hoa hồng, hoàn/phạt cọc) khỏi prompt/AI parsing.
- Bắt buộc xử lý ngoại lệ rõ ràng (`timeout`, `HTTP error`, JSON sai schema, ảnh mờ) và ghi log (`_logger`) đủ thông tin chẩn đoán nhưng **không log secret hoặc dữ liệu cá nhân nhạy cảm**.
- Không copy-paste code AI sinh ra nếu chưa đọc hiểu, kiểm chứng field/method trên source hoặc instance Odoo thực tế và tự giải thích được logic.

## 5. Security Rules
- **Tuyệt đối không** hardcode API key, mật khẩu, App Password Gmail hoặc token vào source code, XML, hay tài liệu Markdown.
- **Tuyệt đối không** commit `.env`, `*.pem`, `*.key`, dữ liệu khách hàng thật hay log chứa secret lên Git. Chỉ khai báo tên biến mẫu trong `.env.example`.
- Tuân thủ nghiêm phân quyền Odoo `20.0` (`security/fleet_security.xml` nhóm quyền `res.groups.privilege` / `res.groups`, `security/ir.access.csv` hợp nhất `ACL` + domain `ir.access`, kèm **`write()` guard phía server + `groups=` trên field/view**): Tài xế có quyền **Đọc và Ghi (`Read/Write`) trong phạm vi của chính mình** (cập nhật Odometer/tiền thu hộ trên chuyến được gán, điền `fleet.trip.checklist`, tạo/sửa `hr.expense` nháp kể cả nhập tay khi ảnh mờ) nhưng **cấm** xem/sửa chuyến người khác, mở/sửa bảng giá, sửa trường điều phối/trạng thái chốt trên `fleet.trip` hay tự duyệt chi; Điều phối viên thấy toàn bộ lịch xe; Sales thấy Lead/Báo giá; Quản lý/Kế toán thấy toàn bộ chi phí, hoa hồng và báo cáo lãi/lỗ.
- Không gửi toàn bộ database hoặc PII không cần thiết (số CMND/CCCD, doanh thu nội bộ, thông tin tài khoản) vào prompt gửi lên Gemini Free Tier.

## 6. Git Workflow (GitHub Flow) & Quy trình Development Chuẩn
- Thực hiện đầy đủ **8 bước chuẩn** tại [docs/development-workflow.md](docs/development-workflow.md) cho cả `4/4` thành viên (từ lúc nhận ticket Jira đến kiểm chứng Docker, PR review và đóng ticket).
- **Không** code, commit hay push trực tiếp lên nhánh `main`.
- Mọi thay đổi phải làm trên nhánh riêng đặt tên chuẩn: `<type>/<issue-id>_<short-name>` (ví dụ: `feat/PEAK-05_fleet-trip-model`, `fix/PEAK-12_lock-double-booking`, `docs/PEAK-04_pre-dev-docs`).
- Commit message theo chuẩn: `<type>: <mô tả ngắn gọn>` (`feat`, `fix`, `docs`, `chore`, `test`, `refactor`).
- Mỗi thành viên phải có commit rõ ràng trên Git gắn với mảng công việc mình phụ trách.
- Trước khi mở Pull Request: tự rà soát `git status`, `git diff` (không lọt secret/file rác) và chạy kiểm chứng thực tế. Chỉ merge vào `main` sau khi có ít nhất **1 thành viên khác review và approve**.

## 7. AI Development Rules
- Luôn đọc `AGENTS.md` và tài liệu liên quan trong `docs/` trước khi bắt đầu task.
- Với task phức tạp hoặc sửa `> 2` file phi cơ học, đụng schema DB, API contract, phân quyền, nghiệp vụ cốt lõi: **lập Plan ngắn và chờ xác nhận** trước khi sửa.
- Không bịa tên model, field hay method Odoo chưa kiểm chứng từ tài liệu chính thức hoặc instance Odoo đang chạy. Nếu một giả định chưa chạy kiểm chứng thực tế, ghi rõ trạng thái `Pending Verification`.
- Khi debug lỗi: truy tìm **Root Cause** từ log/traceback thực tế; nếu sửa lặp 2 lần vẫn lỗi, dừng lại phân tích lại từ đầu.
- **Cấm tuyệt đối** báo test/cài đặt đạt khi chưa chạy kiểm chứng trên bản code mới nhất.

## 8. Setup, Commands & Verification
- **Khởi tạo môi trường (đã dựng & test ở Buổi 5–6):**
  - Copy biến môi trường mẫu: `copy .env.example .env` (sau đó tự điền `AI_API_KEY`, `GMAIL_SMTP_*` cục bộ).
  - Chạy stack Docker Odoo `20.0` (`odoo:20`) + PostgreSQL `16` qua `docker compose up -d` *(file `docker-compose.yml` đã dựng và kiểm chứng `POC-01`, `POC-02` thành công ngày `16/12/2026`).*
- **Kiểm chứng module Odoo (khi đã dựng khung `peak_fleet_ai`):**
  - Cài sạch: `odoo -d <db> -i peak_fleet_ai --stop-after-init`
  - Nâng cấp sạch: `odoo -d <db> -u peak_fleet_ai --stop-after-init`
  - Chạy unit/workflow tests: `odoo -d <db> --test-enable -u peak_fleet_ai --stop-after-init`
- **Tài liệu lõi Pre-Dev (`docs/`):**
  - Tổng quan & Bảng Document Owners: [README.md](README.md)
  - Project Brief & Khảo sát đề tài: [docs/requirements/topic-discovery.md](docs/requirements/topic-discovery.md)
  - Phân tích Nghiệp vụ & Swimlane: [docs/requirements/business-analysis.md](docs/requirements/business-analysis.md)
  - Kịch bản Minh họa Luồng Chính End-to-End: [docs/requirements/luong-hoat-dong-chinh.md](docs/requirements/luong-hoat-dong-chinh.md)
  - Đặc tả Yêu cầu (SRS & MVP Scope): [docs/requirements/srs.md](docs/requirements/srs.md)
  - Nghiên cứu Odoo, AI & Kế hoạch POC: [docs/architecture/technical-research-and-poc.md](docs/architecture/technical-research-and-poc.md)
  - Kiến trúc Giải pháp & Thiết kế Tích hợp AI: [docs/architecture/solution-architecture.md](docs/architecture/solution-architecture.md)
  - Vai trò Nhóm, Quy trình Dev & Backlog 19 Buổi: [docs/team-and-roles.md](docs/team-and-roles.md), [docs/development-workflow.md](docs/development-workflow.md), [docs/project-timeline.md](docs/project-timeline.md)
  - Chiến lược Kiểm thử: [docs/testing/test-strategy.md](docs/testing/test-strategy.md)
