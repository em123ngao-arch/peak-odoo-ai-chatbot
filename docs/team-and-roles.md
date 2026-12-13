# Hồ sơ Nhóm PEAK & Phân công Trách nhiệm

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch` — Team Lead & Architecture)
- **Người đóng góp (Contributors):** Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Lâm Chí Vĩ (`@lamchivi`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`)
- **Ngày cập nhật:** `12/12/2026` *(cập nhật phân công mảng Chatbot Tài xế & Odoo 20.0)*
- **Trạng thái tài liệu:** `Internal Review` *(chờ rà soát cuối trước khi chuyển `Ready for mentor review`)*

---

## 1. Thông tin Nhóm

- **Team Name:** PEAK
- **Team Lead:** Nguyễn Duy Bảo (`@em123ngao-arch`)
- **Danh sách Thành viên (4 thành viên):**
  1. **Nguyễn Duy Bảo** — GitHub: `em123ngao-arch`
  2. **Đỗ Ngọc Phát** — GitHub: `dongocphat007-ctrl`
  3. **Lâm Chí Vĩ** — GitHub: `lamchivi`
  4. **Nguyễn Duy Quân** — GitHub: `nguyenduyquan0609-cyber`
- **Project Topic:** **`PEAK Fleet & Transport AI`** — *Hệ thống Quản lý Điều hành Nhà xe Dịch vụ & Đội xe Tích hợp AI Agent trên Odoo Community*

---

## 2. Phân công 5 mảng Ownership Chính (Chốt cho D4–D19)

> Lưu ý: Ownership là đầu mối chịu trách nhiệm chất lượng cuối của mảng đó; mọi thành viên vẫn cùng tham gia viết code/review theo quy trình GitHub Flow để mỗi cá nhân đều có đóng góp rõ ràng trong lịch sử Git.

| STT | Mảng Ownership | Trách nhiệm chính | Người phụ trách (Primary) | Hỗ trợ (Backup) |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Team Leader & Delivery** | Điều phối tiến độ 15 buổi, quản lý Jira board, gỡ blockers, báo cáo Mentor & điều phối merge PR | **Nguyễn Duy Bảo** | Đỗ Ngọc Phát |
| 2 | **Business & Product** | Khảo sát nghiệp vụ nhà xe, đặc tả Project Brief, Business Analysis, Use Cases, kiểm soát phạm vi MVP | **Đỗ Ngọc Phát** | Nguyễn Duy Bảo |
| 3 | **Architecture** | Thiết kế ranh giới Odoo vs AI, thiết kế DB `fleet.trip`/pricing, hợp đồng 11 AI Tools, ADR & review thiết kế | **Nguyễn Duy Bảo** | Lâm Chí Vĩ |
| 4 | **Quality & Verification** | Chiến lược kiểm thử, Acceptance Criteria, viết Odoo `TransactionCase` & E2E test, rà lỗi `ir.rule` & Root Cause | **Nguyễn Duy Quân** | Đỗ Ngọc Phát |
| 5 | **Odoo Module, Deployment & Release** | Đảm bảo Docker Compose chạy mượt trên 4 máy, `peak_fleet_ai` cài/nâng cấp sạch (`-i`/`-u`), đóng gói phát hành | **Lâm Chí Vĩ** | Nguyễn Duy Bảo |

---

## 3. Phân chia 4 Luồng Code Song song (`odoo_addons/peak_fleet_ai/`)

Để giảm tối đa xung đột Git (merge conflicts) trong 15 buổi phát triển (S5–S19), module `peak_fleet_ai` được chia theo 4 vùng code tách biệt:

| Thành viên | Luồng phụ trách chính | Thư mục / Thành phần chịu trách nhiệm |
| :--- | :--- | :--- |
| **Lâm Chí Vĩ** | **Hạ tầng Docker, Core `fleet.trip` & Bảo dưỡng** | `docker-compose.yml`, `__manifest__.py`, `models/fleet_trip.py`, `models/fleet_vehicle_ext.py`, `models/hr_employee_ext.py`, `models/maintenance_ext.py`, `views/` (`Calendar`/`Kanban`/`Form` chuyến), `ir.cron` nhắc hạn |
| **Nguyễn Duy Bảo** | **AI Agent Core & Gemini Integration** | `services/gemini_client.py`, `services/ai_orchestrator.py` (11 Tools: Khách, Điều phối, **Driver Chat** & Vision; JSON validation, fallback timeout), `models/fleet_ai_session.py`, `wizard/trip_reassign_wizard.py`, AI Copilot *(Nâng cao)* |
| **Đỗ Ngọc Phát** | **Chat UI, Đặt xe, Bảng giá, Cọc & "Bắn cuốc"** | `controllers/chat_controller.py`, `static/src/` (Odoo Chat Widget 2 kênh Khách/Tài xế & Handover UI), `models/fleet_route_pricing.py`, `models/sale_crm_ext.py` (cọc 30%, hủy/hoàn cọc, Gmail xác nhận, bắn cuốc 2 chiều), `report/trip_dispatch_report.xml` (PDF QWeb) |
| **Nguyễn Duy Quân** | **Tài xế Vision, Quyết toán, Phân quyền & QA** | `wizard/driver_receipt_wizard.py` (xác nhận Driver Chat Checklist/Odometer/xăng + nhập tay dự phòng), `models/fleet_trip_checklist.py`, `models/hr_expense_ext.py` (tiền mặt tài xế, quyết toán lãi/lỗ, bất thường xăng dầu), `security/` (`ACL` & `ir.rule`), `tests/` & Pivot/Graph báo cáo |

---

## 4. Thỏa thuận Làm việc Nhóm (Team Working Agreement)

- **Công cụ quản lý công việc:** Atlassian Jira (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2`) · tham chiếu phụ GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`).
- **Quy tắc Git & PR:**
  - Tuyệt đối không push trực tiếp lên `main`; mỗi ticket tạo nhánh `<type>/<issue-id>_<short-name>`.
  - Tự kiểm tra `git status`, `git diff`, chạy cài đặt/test trên Docker trước khi tạo Pull Request.
  - Bắt buộc có ít nhất **1 thành viên khác review + approve** trước khi merge vào `main`.
- **Quy tắc bảo mật & AI:** Không commit `.env`, API key, App Password Gmail hoặc dữ liệu khách hàng thật; mọi thành viên phải đọc hiểu và giải thích được code/tài liệu thuộc phần mình phụ trách (không dùng lý do "AI viết").
- **Kỷ luật họp & chuyên cần:** Có mặt trước **13:25** (Thứ Ba & Thứ Năm, chuyên cần `>= 80%`); báo trước khi vắng/trễ; phản hồi nhóm kịp thời để không nghẽn phụ thuộc PR của người khác.
