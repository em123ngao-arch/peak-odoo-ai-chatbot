# Kế hoạch Dự án 19 Buổi — Nhóm PEAK

> Mục tiêu: Hoàn thành một **Odoo 20.0 Community custom module cài đặt được**, tích hợp **AI Chatbot** giải quyết bài toán nghiệp vụ CRM thực tế. Ưu tiên khởi tạo và phát triển Odoo module sớm, tránh dồn việc sang cuối khóa. *(Lịch học dự kiến: Thứ Ba & Thứ Năm, 13:30–17:30; nghỉ Tết 01/02–22/02/2027)*.

## Tổng quan các giai đoạn

| Giai đoạn | Buổi dự kiến | Mục tiêu chính | Đầu ra (Deliverables) | Phụ trách | Trạng thái |
| :--- | :---: | :--- | :--- | :--- | :--- |
| **Phase 1: Onboarding & Discovery** | D1 – D2 | Chuẩn bị nền tảng Python/Odoo/AI API, lập nhóm PEAK, setup GitHub repo/Projects & khảo sát 3 hướng nghiệp vụ | Hồ sơ nhóm, GitHub repo, `AGENTS.md`, GitHub Projects, bảng khảo sát 3 domain | Cả nhóm | Hoàn thành |
| **Phase 2: Topic Finalization & SRS** | D3 – D4 | Chốt đề tài `PEAK CRM AI Assistant`, thống nhất Odoo 20.0 & Ownership 4 thành viên, hoàn thiện SRS | `topic-discovery.md` đã chốt, `srs.md` + Acceptance Criteria, bản thiết kế kiến trúc sơ bộ | Nguyễn Duy Bảo + Nhóm | Đang thực hiện |
| **Phase 3: Early Odoo Module Foundation** | D4 – D8 | Dựng khung Odoo 20.0 custom module (`__manifest__.py`, models mở rộng `crm.lead` & phiên chat, views Kanban/Form, `ir.model.access.csv`) | Module cài đặt/upgrade sạch trên Odoo 20.0 Community, dữ liệu mẫu Thiết bị Công nghệ - Điện máy | `[Phân công tại D3]` | Chưa bắt đầu |
| **Phase 4: AI Chatbot & Sentiment Integration** | D8 – D13 | Kết nối Gemini API (tư vấn theo dữ liệu ORM, phân tích cảm xúc/tóm tắt JSON, tạo `Activity` Handover khi `Negative`, gợi ý Next Action chặng 2) | Khung chat tích hợp trong Odoo + luồng tạo Lead sạch + xử lý timeout/fallback | `[Phân công tại D3]` | Chưa bắt đầu |
| **Phase 5: Testing & Hardening** | D14 – D16 | Kiểm thử toàn diện (cài sạch, E2E trên UI Odoo, case API lỗi/rỗng/timeout), sửa lỗi theo Root Cause, rà soát phân quyền | `test-plan.md`, `test-report.md`, `known-issues.md`, bằng chứng test thực tế | `[Phân công tại D3]` | Chưa bắt đầu |
| **Phase 6: Packaging, Docs & Handover** | D17 – D19 | Đóng gói triển khai, hoàn thiện tài liệu cài đặt/sử dụng/release, diễn tập demo sản phẩm cuối | `installation-guide.md`, `user-guide.md`, `release-notes.md`, bản demo hoàn chỉnh | Cả nhóm | Chưa bắt đầu |

---

## Theo dõi chi tiết theo Buổi (Điền & cập nhật định kỳ)

| Buổi | Ngày dự kiến | Trọng tâm công việc | Deliverable cụ thể | Owner | Trạng thái |
| :---: | :---: | :--- | :--- | :--- | :--- |
| D1 | `[TBD]` | Định hướng môn học, quy trình AI, ôn Python/Odoo/AI API | Môi trường cá nhân sẵn sàng | Cả nhóm | Hoàn thành |
| D2 | `2026-12-05` – `12-08` | Lập nhóm PEAK, setup GitHub repo/Projects, hoàn thiện `AGENTS.md` & khảo sát 3 hướng đề tài | Repo GitHub, GitHub Projects, `AGENTS.md`, `topic-discovery.md` | Nguyễn Duy Bảo + Nhóm | Hoàn thành |
| D3 | `2026-12-08` (13:30) | **Mentor Review:** Trình bày chốt đề tài CRM AI Chatbot, chốt Ownership 4 người & đồng bộ Odoo 20.0 | PR `docs/2_d3-topic-review`, xác nhận phạm vi MVP từ Mentor | Cả nhóm | Sắp tới |
| D4–D19 | `[Chốt lịch chi tiết sau D3]` | *(Cập nhật chi tiết sau khi Mentor duyệt scope tại D3)* | — | — | — |
