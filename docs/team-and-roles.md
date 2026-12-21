# Hồ sơ Nhóm PEAK & Phân công Trách nhiệm

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch` — Team Lead & Architecture)
- **Người đóng góp (Contributors):** Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Lâm Chí Vĩ (`@lamchivi`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`)
- **Ngày cập nhật:** `21/12/2026` *(cập nhật sau review PR #13: cân bằng 5 Sprint `44h–48h/người`, cập nhật vùng file Ownership, `ir.access.csv` Odoo `20.0` & 2 Điểm hẹn tích hợp)*
- **Trạng thái tài liệu:** `Updated Post-D6 (Rebalanced)`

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

## 2. Phân công 5 mảng Ownership & Nguyên tắc 4/4 Dev

> **Nguyên tắc bắt buộc từ Buổi D5 (`15/12/2026`):** Toàn bộ **4/4 thành viên đều trực tiếp tham gia lập trình (`dev`)** module `peak_fleet_ai` trên nhánh riêng có PR/commit rõ ràng, đồng thời nắm chắc toàn bộ tài liệu và hiểu rõ **7 nội dung** (mục đích, công việc cụ thể, giải pháp kỹ thuật, cơ sở Estimate/Story Points, phụ thuộc, AC/DoD, cách kiểm chứng) cho từng task của mình trên Jira.

| STT | Mảng Ownership | Trách nhiệm chính | Người phụ trách (Primary) | Hỗ trợ (Backup) |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Team Leader & Delivery** | Điều phối tiến độ 15 buổi, quản lý Jira & `Team Capacity`, gỡ blockers, báo cáo Mentor & điều phối merge PR | **Nguyễn Duy Bảo** | Đỗ Ngọc Phát |
| 2 | **Business & Product** | Khảo sát nghiệp vụ nhà xe, SRS & `Scope List`, quy tắc `BR-01..15`, kiểm soát phạm vi MVP & tài liệu hướng dẫn | **Đỗ Ngọc Phát** | Nguyễn Duy Bảo |
| 3 | **Architecture** | Ranh giới Odoo vs AI, khóa nguyên tử `BR-14`/`FOR UPDATE`, hợp đồng 11 AI Tools & `thought_signature` | **Nguyễn Duy Bảo** | Lâm Chí Vĩ |
| 4 | **Quality & Verification** | Chiến lược kiểm thử `TC-01..TC-10`, ma trận `RBAC`, viết `TransactionCase` & E2E test, rà lỗi `ir.access` / `write()` guard & Root Cause | **Nguyễn Duy Quân** | Đỗ Ngọc Phát |
| 5 | **Odoo Module, Deployment & Release** | Đảm bảo Docker Compose chạy mượt trên 4 máy, `peak_fleet_ai` cài/nâng cấp sạch (`-i`/`-u`), đóng gói phát hành | **Lâm Chí Vĩ** | Nguyễn Duy Bảo |

---

## 3. Quỹ Thời gian (`Team Capacity`), 4 Luồng Code Song song & 2 Điểm hẹn Tích hợp

Để vừa tận dụng tối đa thời gian làm **song song** (`~80%` thời gian), vừa giữ tải cân đối đều nhau ở **từng Sprint (`6–12h/người/tuần`) lẫn tổng (`44h–48h/người` từ `S05–S19`)**, nhóm phân chia rõ vùng file trong `odoo_addons/peak_fleet_ai/`:

| Thành viên | Capacity / tuần | Tổng Effort (`S05–S19`) | Ticket phụ trách (Jira) | Thư mục / File Code phụ trách trực tiếp (Dev) |
| :--- | :---: | :---: | :--- | :--- |
| **Lâm Chí Vĩ** | `10h/tuần` | **`46h`** *(còn `38h` từ `18/12`)* | `PEAK-1`, `PEAK-12`, `PEAK-18`, `PEAK-31`, `PEAK-22`, `PEAK-25` | `docker-compose.yml`, `__manifest__.py`, `models/fleet_trip.py` (chống trùng, `FOR UPDATE NOWAIT`, vượt km/giờ, km tích lũy & hoa hồng bắn cuốc), `models/maintenance_ext.py` (`vehicle_id` & `required="not vehicle_id"`), `wizard/trip_reassign_wizard.py`, `ir.cron` & bất thường xăng `is_full_tank`, `installation-guide.md`. |
| **Đỗ Ngọc Phát** | `10h/tuần` | **`44h`** | `PEAK-11`, `PEAK-30`, `PEAK-17`, `PEAK-20`, `PEAK-27`, `PEAK-28` | `models/fleet_route_pricing.py`, `models/fleet_vehicle_ext.py`, `models/hr_employee_ext.py`, `views/fleet_trip_views.xml` (`Calendar`/`Kanban`) & seed lịch, `models/sale_crm_ext.py` (chốt cọc `BR-14` Quota lock, hủy/hoàn cọc, Gmail/PDF), `wizard/driver_receipt_wizard.py` (1 chạm + nhập tay dự phòng), `models/hr_expense_ext.py` (sinh phiếu chi từ ảnh), Gmail đánh giá sau chuyến (`FR-11`), E2E Đặt xe & `user-guide.md`. |
| **Nguyễn Duy Quân** | `10h/tuần` | **`44h`** | `PEAK-13`, `PEAK-29`, `PEAK-15`, `PEAK-21`, `PEAK-24`, `PEAK-32` | `security/` (`fleet_security.xml` & `ir.access.csv` Odoo `20.0` cho 4 nhóm quyền + `write()` guard), `models/fleet_trip_checklist.py`, test concurrency `POC-04` & tổng hợp POC S07, `models/fleet_ai_session.py` (`model_parts_json` khớp schema `PEAK-14`), `controllers/chat_controller.py`, `static/src/` (OWL Chat Widget 2 kênh), đối soát tiền mặt thu hộ, duyệt chi & Quyết toán Lãi/Lỗ (`account.move`), bộ test `tests/` (`TC-01..TC-10`), `known-issues.md` & nghiệm thu cài sạch/regression (`PEAK-32`). |
| **Nguyễn Duy Bảo** | `10h/tuần` | **`48h`** | `PEAK-14`, `PEAK-16`, `PEAK-19`, `PEAK-23`, `PEAK-26` | `services/gemini_client.py` (`gemini-3.5-flash-lite` + `POC-03/05` + contract `model_parts_json`), `services/ai_orchestrator.py` (9+ AI Tools Khách & Driver Chat), Pivot/Graph & AI Copilot (`FR-12`), kịch bản Demo live. |

### Cơ chế chạy song song & 2 Điểm hẹn bắt buộc (`Integration Gates`)
1. **Chạy song song Sprint 1 (`17/12–22/12`):** Phát code bảng giá/xe (`PEAK-11`, xong `19/12`) rồi làm XML views `fleet.trip` (`PEAK-30`, `20–22/12`); Bảo code `gemini_client.py` + `POC-03/05` (`PEAK-14`); Quân làm nhóm quyền + `hr.expense` domain `ir.access` + `fleet.trip.checklist` (`PEAK-13`) và chạy `POC-04` + tổng hợp POC (`PEAK-29`, `20–22/12`); Vĩ dựng lõi `fleet.trip` + constraints + `FOR UPDATE NOWAIT` (`PEAK-12`). Khi `PEAK-12` hoàn tất cuối Sprint 1 thì Quân ghép domain `ir.access` + `write()` guard cho `fleet.trip` và chạy `POC-04`.
2. **Điểm hẹn 1 (`22/12/2026` — Cuối Sprint 1):** Bắt buộc merge `PEAK-11, 12, 13, 14, 29, 30` vào `main` và chốt phiên bản Odoo để cả 4 người chạy **song song hoàn toàn** trong Sprint 2 (`PEAK-15` Quân, `PEAK-16` Bảo, `PEAK-17` Phát, `PEAK-18` Vĩ).
3. **Điểm hẹn 2 (`07/01/2027` — Giữa Sprint 3):** Bảo (`PEAK-19`), Phát (`PEAK-20`) và Vĩ (`PEAK-31`) chốt trước định dạng **JSON mẫu** cho ảnh Odometer/bill xăng và các field vượt km/hoa hồng từ đầu Sprint 3 (`05/01`) để chạy song song `PEAK-19`, `PEAK-20`, `PEAK-31`, rồi ghép với `PEAK-17` cho Quân chốt `PEAK-21` (Đối soát tiền mặt & Quyết toán Lãi/Lỗ `account.move`).

---

## 4. Thỏa thuận Làm việc Nhóm (Team Working Agreement)

- **Công cụ quản lý công việc:** Atlassian Jira (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2`) · tham chiếu phụ GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`).
- **Quy tắc Git, PR & Quy trình Development:**
  - Tuân thủ thống nhất **8 bước** trong [Quy trình Development Chuẩn](development-workflow.md) cho cả `4/4` thành viên.
  - Tuyệt đối không push trực tiếp lên `main`; mỗi ticket tạo nhánh `<type>/<issue-id>_<short-name>`.
  - Tự kiểm tra `git status`, `git diff`, chạy cài đặt/test trên Docker trước khi tạo Pull Request.
  - Bắt buộc có ít nhất **1 thành viên khác review + approve** trước khi merge vào `main`.
- **Quy tắc bảo mật & AI:** Không commit `.env`, API key, App Password Gmail hoặc dữ liệu khách hàng thật; mọi thành viên phải đọc hiểu và giải thích được code/tài liệu thuộc phần mình phụ trách (không dùng lý do "AI viết").
- **Kỷ luật họp & chuyên cần:** Có mặt trước **13:25** (Thứ Ba & Thứ Năm, chuyên cần `>= 80%`); báo trước khi vắng/trễ; phản hồi nhóm kịp thời để không nghẽn các điểm hẹn PR.
