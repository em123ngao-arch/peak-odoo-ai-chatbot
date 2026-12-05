# Kế hoạch Dự án 19 Buổi — Nhóm PEAK

> Mục tiêu: Hoàn thành một **Odoo Community custom module cài đặt được**, tích hợp **AI Chatbot** giải quyết bài toán nghiệp vụ cụ thể. Ưu tiên khởi tạo và phát triển Odoo module sớm, tránh dồn việc sang cuối khóa.

## Tổng quan các giai đoạn

| Giai đoạn | Buổi dự kiến | Mục tiêu chính | Đầu ra (Deliverables) | Phụ trách | Trạng thái |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **Phase 1: Onboarding & Discovery** | D1 – D2 | Chuẩn bị nền tảng Python/Odoo/AI API, lập nhóm PEAK, setup Git workspace & bắt đầu research 2–3 hướng nghiệp vụ | Hồ sơ nhóm, GitHub repo, `AGENTS.md`, GitHub Projects, phiếu khảo sát domain | Cả nhóm | Đang thực hiện |
| **Phase 2: Topic Finalization & SRS** | Trước D3 – D4 | Chốt 1 đề tài duy nhất, thống nhất kiến trúc & tech stack, hoàn thiện đặc tả yêu cầu (SRS) | Đề tài đã chốt, SRS + Acceptance Criteria, bản thiết kế kiến trúc sơ bộ | `[TBD]` | Chưa bắt đầu |
| **Phase 3: Early Odoo Module Foundation** | D4 – D8 | Dựng khung Odoo custom module cài đặt được (`__manifest__.py`, models, views, security), chạy ổn định trên Odoo Community | Module cài đặt/upgrade sạch trên Docker/local Odoo, dữ liệu mẫu | `[TBD]` | Chưa bắt đầu |
| **Phase 4: AI Chatbot Integration** | D8 – D13 | Kết nối AI API + workflow nghiệp vụ vào Odoo module (RAG / Function Calling / Human Handover tùy scope đã chốt) | Luồng chatbot tương tác trực tiếp với dữ liệu Odoo, xử lý lỗi & fallback | `[TBD]` | Chưa bắt đầu |
| **Phase 5: Testing & Hardening** | D14 – D16 | Kiểm thử toàn diện (unit/integration/E2E trên UI Odoo), sửa lỗi theo Root Cause, rà soát bảo mật & phân quyền | `test-plan.md`, `test-report.md`, `known-issues.md`, bằng chứng test thực tế | `[TBD]` | Chưa bắt đầu |
| **Phase 6: Packaging, Docs & Handover** | D17 – D19 | Đóng gói triển khai, hoàn thiện tài liệu cài đặt/sử dụng/release, diễn tập demo sản phẩm cuối | `installation-guide.md`, `user-guide.md`, `release-notes.md`, bản demo hoàn chỉnh | Cả nhóm | Chưa bắt đầu |

---

## Theo dõi chi tiết theo Buổi (Điền & cập nhật định kỳ)

| Buổi | Ngày dự kiến | Trọng tâm công việc | Deliverable cụ thể | Owner | Trạng thái |
| :---: | :---: | :--- | :--- | :--- | :--- |
| D1 | `[TBD]` | Định hướng môn học, quy trình AI, ôn Python/Odoo/AI API | Môi trường cá nhân sẵn sàng | Cả nhóm | Hoàn thành |
| D2 | `[TBD]` | Lập nhóm PEAK, setup Git workspace, bắt đầu research 2–3 lĩnh vực | Repo GitHub, `AGENTS.md`, khung `docs/` | Nguyễn Duy Bảo + Nhóm | Đang làm |
| D3 | `[TBD]` | **Mentor Review:** Chốt 1 đề tài, trình bày workspace & timeline 19 buổi | `topic-discovery.md` đã chốt, timeline đầy đủ | Cả nhóm | Sắp tới |
| D4–D19 | `[TBD]` | *(Cập nhật chi tiết sau khi chốt đề tài ở D3)* | — | — | — |
