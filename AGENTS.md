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
- **Target Odoo Version:** `20.0` Community *(đã chốt chính thức với Mentor tại Buổi 4 ngày 10/12/2026 thay cho baseline tham khảo `19.0` ở Buổi 3; dùng tag `odoo:20.0`).*
- **Python Version:** `3.12 / 3.13` *(môi trường máy kiểm chứng hiện tại: Python `3.13.7`)*

## 2. Technology Stack & Cost Boundary (0đ)
- **ERP Platform:** Odoo Community (Open Source)
- **Backend Language:** Python (Odoo ORM, Controllers, Services)
- **Database:** PostgreSQL
- **AI Provider / API:** `Google Gemini API` (`gemini-2.5-flash` Free Tier via REST API `generateContent` — hỗ trợ Function Calling, Structured Output JSON và Vision `inline_data`).
- **Email / Notifications:** Gmail SMTP tích hợp qua Odoo Mail (`ir.mail_server` miễn phí)
- **Runtime / Deployment:** Docker / Docker Compose (Docker `29.7.2` đã cài trên máy Leader; image Odoo sẽ dựng & kiểm chứng tại Phase POC S4–S5)
- **Project Tracking:** Atlassian Jira (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2`) · tham chiếu phụ GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`)
- **Zero-Cost Boundary:** Không dùng API hay phần cứng tốn phí (cấm Google Maps API trả phí, SMS/Zalo ZNS trả phí, thiết bị GPS/Camera phần cứng, OpenAI/Claude trả phí nếu không có budget).

## 3. Architecture Rules & Odoo Boundaries
- **Community-Only Apps (`depends`):** Chỉ kế thừa các module miễn phí trong Odoo Community: `fleet`, `hr_fleet`, `maintenance`, `hr`, `hr_holidays`, `hr_expense`, `crm`, `sale_management`, `account`, `mail`.
- **Cấm Enterprise Modules:** Tuyệt đối không phụ thuộc vào `sale_renting` (Rental), `web_gantt` (Gantt), `planning`, `helpdesk`, `hr_payroll`, `hr_appraisal`, `documents`, `sign`, `knowledge`, `studio`. Dùng `calendar` / `kanban` / `pivot` / `graph` có sẵn trong Community.
- **Tuyệt đối không sửa file core của Odoo.** Toàn bộ logic nằm trong `odoo_addons/peak_fleet_ai/`.
- **ORM-First & Controlled Concurrency:** Dùng Odoo ORM cho mọi thao tác dữ liệu nghiệp vụ. Ngoại lệ duy nhất được ghi nhận trong ADR là row-level lock (`SELECT ... FOR UPDATE NOWAIT` trên `fleet.vehicle` / `hr.employee`) khi xác nhận chuyến `fleet.trip` để chống race condition khi 2 điều phối viên gán trùng xe cùng lúc.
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
- Tuân thủ nghiêm phân quyền Odoo (`security/ir.model.access.csv` và `security/fleet_security.xml` `ir.rule`): Tài xế chỉ đọc/thao tác chuyến và phiếu chi của mình; Điều phối viên thấy toàn bộ lịch xe; Sales thấy Lead/Báo giá; Quản lý/Kế toán thấy toàn bộ chi phí, hoa hồng và báo cáo lãi/lỗ.
- Không gửi toàn bộ database hoặc PII không cần thiết (số CMND/CCCD, doanh thu nội bộ, thông tin tài khoản) vào prompt gửi lên Gemini Free Tier.

## 6. Git Workflow (GitHub Flow)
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
- **Khởi tạo môi trường (mục tiêu triển khai Buổi 5):**
  - Copy biến môi trường mẫu: `copy .env.example .env` (sau đó tự điền `AI_API_KEY`, `GMAIL_SMTP_*` cục bộ).
  - Chạy stack Docker Odoo `20.0` + PostgreSQL `16` qua `docker compose up -d` *(file `docker-compose.yml` chuẩn hóa cho cả 4 máy khởi tạo ở đầu Buổi 5; máy Leader đã có sẵn image `odoo:20` & `postgres:16-alpine`).*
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
  - Vai trò Nhóm & Backlog 19 Buổi: [docs/team-and-roles.md](docs/team-and-roles.md), [docs/project-timeline.md](docs/project-timeline.md)
  - Chiến lược Kiểm thử: [docs/testing/test-strategy.md](docs/testing/test-strategy.md)
