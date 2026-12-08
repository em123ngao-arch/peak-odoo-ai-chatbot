# AGENTS.md — Nhóm PEAK

## 1. Project Overview
- **Team Name:** PEAK
- **Team Lead:** Nguyễn Duy Bảo (`em123ngao-arch`)
- **Members:**
  - Nguyễn Duy Bảo (`em123ngao-arch`)
  - Đỗ Ngọc Phát (`dongocphat007-ctrl`)
  - Lâm Chí Vĩ (`lamchivi`)
  - Nguyễn Duy Quân (`nguyenduyquan0609-cyber`)
- **Project Name:** `PEAK CRM AI Assistant (Chatbot Tư vấn, Phân tích Cảm xúc & Gợi ý Hành động)`
- **Business Domain:** `CRM & Sales (Bối cảnh demo: Thương mại Thiết bị Công nghệ - Điện máy)`
- **Product Type:** Installable Odoo Community Custom Module + AI Chatbot
- **Odoo Edition:** Community
- **Odoo Version:** `20.0`
- **Python Version:** `3.12 / 3.13` *(đồng bộ theo bộ cài Odoo 20.0 Community của nhóm)*

## 2. Technology Stack
- **ERP:** Odoo Community
- **Backend:** Python
- **Database:** PostgreSQL
- **AI Provider / API:** `Google Gemini API`
- **Runtime / Deployment:** Docker / Docker Compose (đã kiểm chứng trên máy Leader: Docker 29.7.2, Compose v5.5.1) / Bộ cài Odoo 20.0 Community
- **Project Tracking:** Atlassian Jira (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2`) · tham chiếu phụ trên GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`)

## 3. Architecture Rules
- Tuân thủ kiến trúc và cấu trúc module đã thống nhất của nhóm.
- Tuân thủ quy chuẩn phát triển module của Odoo Community (`__manifest__.py`, `models/`, `views/`, `security/`, `data/`, ...).
- Sử dụng **Odoo ORM** cho mọi thao tác dữ liệu nghiệp vụ, không viết SQL thủ công khi ORM đáp ứng được.
- **Tuyệt đối không sửa file core của Odoo.**
- Tách biệt business logic (Python models/services) khỏi tầng trình bày (XML/OWL views).
- Không tự ý thêm dependency bên ngoài khi chưa thống nhất với nhóm.

## 4. Coding Convention
- Tuân thủ Python PEP 8 và Odoo coding conventions.
- Đặt tên biến, hàm, class, model, view rõ nghĩa và nhất quán.
- Viết hàm gọn, đơn nhiệm; xử lý ngoại lệ rõ ràng và ghi log đủ thông tin phục vụ chẩn đoán.
- Không copy-paste code AI sinh ra nếu chưa đọc hiểu và kiểm chứng logic.

## 5. Security Rules
- **Tuyệt đối không** hardcode API key, password, token vào source code.
- **Tuyệt đối không** commit `.env`, `*.pem`, `*.key` hoặc dữ liệu nhạy cảm lên Git.
- Chỉ dùng `.env.example` để khai báo tên biến mẫu (không ghi giá trị thật).
- Validate đầu vào từ người dùng và phản hồi từ AI/external API.
- Tuân thủ phân quyền Odoo (`ir.model.access.csv` và record rules); không lộ dữ liệu nhạy cảm qua log hay prompt AI.

## 6. Git Workflow (GitHub Flow)
- **Không** code, commit hay push trực tiếp lên nhánh `main`.
- Mọi thay đổi phải làm trên nhánh riêng đặt tên theo chuẩn: `<type>/<issue-id>_<short-name>`
  - Ví dụ: `feat/PEAK-12_crm-lead-chatbot`, `fix/PEAK-15_handle-timeout`, `docs/PEAK-03_srs-draft`, `chore/PEAK-01_docker-setup`
- Commit message theo chuẩn: `<type>: <mô tả ngắn gọn>` (`feat`, `fix`, `docs`, `chore`, `test`, `refactor`).
- Trước khi tạo Pull Request: tự rà soát `git diff` và chạy test thực tế.
- Chỉ merge vào `main` qua Pull Request sau khi có ít nhất 1 thành viên khác review và approve.

## 7. AI Development Rules
- Đọc `AGENTS.md` và các tài liệu liên quan trong `docs/` trước khi bắt đầu task.
- Với task phức tạp hoặc sửa `> 2` file phi cơ học / đụng logic nghiệp vụ, schema DB, API, bảo mật: **lập Implementation Plan ngắn và chờ xác nhận** trước khi sửa code.
- Tôn trọng phạm vi task: không tự ý sửa file thuộc module người khác đang phụ trách nếu không có thỏa thuận.
- Khi debug lỗi: truy tìm **Root Cause** từ log/code thực tế trước khi sửa; tránh lặp vòng thử sai mò.
- Giải thích rõ các thay đổi quan trọng, giả định và trade-off.
- **Không bao giờ** báo test pass khi chưa chạy kiểm chứng thực tế trên bản code mới nhất.

## 8. Testing, Documentation & Release
- Kiểm chứng cài đặt/nâng cấp module Odoo Community sạch và chạy thử các luồng nghiệp vụ chính.
- Kiểm chứng tích hợp AI API cả trường hợp thành công và các case lỗi (timeout, key lỗi, input rỗng).
- Lưu bằng chứng kiểm thử và các vấn đề tồn đọng trong `docs/testing/`.
- Cập nhật `README.md`, `docs/architecture/`, `docs/requirements/`, `docs/deployment/` đồng bộ với hệ thống thực tế.
