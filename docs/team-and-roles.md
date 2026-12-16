# Hồ sơ Nhóm PEAK & Phân công Trách nhiệm

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch` — Team Lead & Architecture)
- **Người đóng góp (Contributors):** Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Lâm Chí Vĩ (`@lamchivi`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`)
- **Ngày cập nhật:** `16/12/2026` *(cập nhật chuẩn bị D6: `Team Capacity`, cân bằng 4/4 thành viên đều dev xuyên suốt các Sprint & cơ chế làm việc song song)*
- **Trạng thái tài liệu:** `Updated for D6 Review`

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
| 2 | **Business & Product** | Khảo sát nghiệp vụ nhà xe, SRS & `Scope List`, quy tắc `BR-01..14`, kiểm soát phạm vi MVP & tài liệu hướng dẫn | **Đỗ Ngọc Phát** | Nguyễn Duy Bảo |
| 3 | **Architecture** | Ranh giới Odoo vs AI, khóa nguyên tử `BR-14`/`FOR UPDATE`, hợp đồng 11 AI Tools & `thought_signature` | **Nguyễn Duy Bảo** | Lâm Chí Vĩ |
| 4 | **Quality & Verification** | Chiến lược kiểm thử `TC-01..TC-10`, ma trận `RBAC`, viết `TransactionCase` & E2E test, rà lỗi `ir.rule` & Root Cause | **Nguyễn Duy Quân** | Đỗ Ngọc Phát |
| 5 | **Odoo Module, Deployment & Release** | Đảm bảo Docker Compose chạy mượt trên 4 máy, `peak_fleet_ai` cài/nâng cấp sạch (`-i`/`-u`), đóng gói phát hành | **Lâm Chí Vĩ** | Nguyễn Duy Bảo |

---

## 3. Quỹ Thời gian (`Team Capacity`), 4 Luồng Code Song song & 2 Điểm hẹn Tích hợp

Để vừa tận dụng tối đa thời gian làm **song song** (`~80%` thời gian), vừa giữ tải cân đối đều nhau (~`42h–48h/người` từ `S05–S19`), nhóm phân chia rõ vùng file trong `odoo_addons/peak_fleet_ai/`:

| Thành viên | Capacity / tuần | Tổng Effort (`S05–S19`) | Ticket phụ trách (Jira) | Thư mục / File Code phụ trách trực tiếp (Dev) |
| :--- | :---: | :---: | :--- | :--- |
| **Lâm Chí Vĩ** | `10h/tuần` | **`46h`** | `PEAK-1`, `PEAK-12`, `PEAK-18`, `PEAK-22`, `PEAK-25` | `docker-compose.yml`, `__manifest__.py`, `models/fleet_trip.py` (chống trùng & `POC-04`), `models/maintenance_ext.py` (`vehicle_id` & bỏ bắt buộc `equipment_id` khi gắn xe), `wizard/trip_reassign_wizard.py`, `ir.cron` & bất thường xăng `is_full_tank`, `installation-guide.md`. |
| **Đỗ Ngọc Phát** | `10h/tuần` | **`42h`** | `PEAK-11`, `PEAK-15`, `PEAK-17`, `PEAK-27`, `PEAK-28` | `models/fleet_route_pricing.py`, `models/fleet_vehicle_ext.py`, `models/hr_employee_ext.py`, `controllers/chat_controller.py`, `static/src/` (Chat Widget 2 kênh), `models/sale_crm_ext.py` (chốt cọc `BR-14` Quota lock, hủy/hoàn cọc, Gmail/PDF), Gmail đánh giá sau chuyến (`FR-11`), E2E Đặt xe & `user-guide.md`. |
| **Nguyễn Duy Quân** | `10h/tuần` | **`46h`** | `PEAK-13`, `PEAK-20`, `PEAK-21`, `PEAK-24` | `security/` (`ACL` & `ir.rule` 4 nhóm quyền), `models/fleet_trip_checklist.py`, `wizard/driver_receipt_wizard.py` (xác nhận 1 chạm + nhập tay dự phòng), `models/hr_expense_ext.py` (tiền mặt thu hộ, quyết toán Lãi/Lỗ, `account.move`), bộ test `tests/` (`TC-01..TC-10`). |
| **Nguyễn Duy Bảo** | `10h/tuần` | **`48h`** | `PEAK-14`, `PEAK-16`, `PEAK-19`, `PEAK-23`, `PEAK-26` | `services/gemini_client.py` (`gemini-3.5-flash-lite` + `POC-03/05`), `models/fleet_ai_session.py` (`model_parts_json` giữ `thought_signature`), `services/ai_orchestrator.py` (9+ AI Tools Khách & Driver Chat), Pivot/Graph & AI Copilot (`FR-12`), kịch bản Demo live. |

### Cơ chế chạy song song & 2 Điểm hẹn bắt buộc (`Integration Gates`)
1. **Chạy song song Sprint 1 (`17/12–22/12`):** Phát code bảng giá/xe (`PEAK-11`), Bảo code `gemini_client.py` (`PEAK-14`), Quân làm nhóm quyền + `hr.expense` rules + `fleet.trip.checklist` (`PEAK-13`), cùng lúc Vĩ dựng `fleet.trip` (`PEAK-12`). Chỉ cần khi `PEAK-12` merge cuối Sprint 1 thì Quân thêm 1 đoạn `ir.rule` cho `fleet.trip`.
2. **Điểm hẹn 1 (`22/12/2026` — Cuối Sprint 1):** Bắt buộc merge `fleet.trip` (`PEAK-12`) & `fleet.route.pricing` (`PEAK-11`) vào `main` để cả 3 người chạy **song song hoàn toàn** trong Sprint 2 (`PEAK-15, 16, 17, 18` — riêng `PEAK-17` của Phát không bị `PEAK-16` chặn).
3. **Điểm hẹn 2 (`07/01/2027` — Giữa Sprint 3):** Bảo & Quân chốt trước định dạng **JSON mẫu** cho ảnh Odometer/bill xăng để làm song song `PEAK-19` và `PEAK-20`, rồi ghép với `PEAK-17` cho Quân chốt `PEAK-21` (Quyết toán Lãi/Lỗ).

---

## 4. Thỏa thuận Làm việc Nhóm (Team Working Agreement)

- **Công cụ quản lý công việc:** Atlassian Jira (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2`) · tham chiếu phụ GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`).
- **Quy tắc Git & PR:**
  - Tuyệt đối không push trực tiếp lên `main`; mỗi ticket tạo nhánh `<type>/<issue-id>_<short-name>`.
  - Tự kiểm tra `git status`, `git diff`, chạy cài đặt/test trên Docker trước khi tạo Pull Request.
  - Bắt buộc có ít nhất **1 thành viên khác review + approve** trước khi merge vào `main`.
- **Quy tắc bảo mật & AI:** Không commit `.env`, API key, App Password Gmail hoặc dữ liệu khách hàng thật; mọi thành viên phải đọc hiểu và giải thích được code/tài liệu thuộc phần mình phụ trách (không dùng lý do "AI viết").
- **Kỷ luật họp & chuyên cần:** Có mặt trước **13:25** (Thứ Ba & Thứ Năm, chuyên cần `>= 80%`); báo trước khi vắng/trễ; phản hồi nhóm kịp thời để không nghẽn các điểm hẹn PR.
