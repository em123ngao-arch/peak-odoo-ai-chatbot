# Kế hoạch Dự án 19 Buổi, Timeline & Jira Setup (`S5–S19`) — Nhóm PEAK

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch` — Team Lead & Architecture)
- **Người đóng góp (Contributors):** Lâm Chí Vĩ (`@lamchivi`), Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Lâm Chí Vĩ (`@lamchivi`)
- **Ngày cập nhật:** `14/12/2026` *(đã khởi tạo & đồng bộ mã ticket thật `PEAK-1..PEAK-26` từ Jira `PEAK Fleet & Transport AI`)*
- **Trạng thái tài liệu:** `Ready for mentor review` *(đã cấu hình xong 6 Epics, 5 Sprints, 26 work items & 20 dependency links trên Jira)*
- **Mục tiêu:** Hoàn thành **`peak_fleet_ai`** — Custom Module cài đặt sạch trên **Odoo `20.0` Community**, tích hợp **Google Gemini (`gemini-2.5-flash`)**, tối ưu trọn quy trình 7 bước Nhà xe Hợp đồng và **Chatbot Tài xế**.

---

## 1. Quy chuẩn Cấu hình Jira & Quản trị Sprint (Đã áp dụng trên Jira `PEAK`)

Nhóm vận hành trực tiếp [Jira Board & Timeline `PEAK Fleet & Transport AI`](https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2/timeline?rangeMode=MONTHS) theo chuẩn dự án thực tế:

- **Đơn vị Estimate thống nhất:** Toàn bộ Story/Task dùng **duy nhất đơn vị Giờ (`h`)** qua trường **`Original estimate` / `Time` Estimation** trên Jira *(Jira tự hiển thị quy đổi `8h = 1d`; trung bình mỗi thành viên đóng góp ~6–10h/tuần gồm giờ học Thứ 3 & Thứ 5 + làm việc thêm ở nhà)*.
- **Cấu trúc Epic → Sprint → Task/Story:**
  - `6 Epics` (`PEAK-5` cho Pre-Dev D1–D4 `Done` và `PEAK-6..PEAK-10` cho 5 chặng từ `S5` đến `S19`), gắn đủ `Start date` và `Due date` trên tab **Timeline**.
  - Mỗi Task/Story bắt buộc có: `Assignee`, `Original estimate (h)`, `Priority` (`Highest`, `High`), `Status` (`To Do → In Progress → In Review → Done`), `Acceptance Criteria (AC)`, `Deliverable`, `DoD`, `Parent` (Epic), `Sprint` và liên kết phụ thuộc (`blocks / is blocked by`).
- **Definition of Done (DoD) chung của mọi Task code:**
  1. Code chạy kiểm chứng trên Docker **Odoo `20.0`** không lỗi log (`-u peak_fleet_ai`).
  2. Đạt 100% **Acceptance Criteria** ghi trong ticket & có bằng chứng (test case/ảnh/log).
  3. Đã kiểm tra `git status`/`git diff` (không lọt `.env`/API key) và qua **PR review >= 1 thành viên** trước khi merge vào `main`.
- **Quy tắc xử lý Task chưa hoàn thành khi kết thúc Sprint (Carry-over Policy):**
  1. **Tuyệt đối không** đánh dấu `Done` khi chưa đạt DoD hoặc chưa merge PR.
  2. Cuối buổi cuối Sprint, thành viên phụ trách ghi rõ phần đã xong + phần còn dở vào bình luận trên Jira.
  3. Chuyển task chưa xong (hoặc tách phần dở thành ticket mới) sang **Sprint kế tiếp**, gắn nhãn `carry-over`, cập nhật lại `Remaining Estimate (h)` và ưu tiên xử lý trước các task mới.
- **Xử lý Blocker & Câu hỏi cho Mentor:** Khi gặp vướng mắc kỹ thuật hoặc chưa rõ AC, gắn cờ `Flagged (Impediment)` trên Jira card, ghi rõ nguyên nhân + câu hỏi cụ thể trong mô tả/comment và báo nhóm để hỏi Mentor kịp thời.

---

## 2. Lộ trình Tổng thể & Timeline 15 Buổi học Trực tiếp (`D1–S19`)

> **Lịch học dự kiến:** Thứ Ba & Thứ Năm hàng tuần (`13:30–17:30`), bắt đầu Buổi 5 (`S05`) vào **Thứ Ba `15/12/2026`**.  
> **Lưu ý lịch nghỉ Tết:** Tạm nghỉ từ `01/02/2027` đến `22/02/2027` *(nếu lịch trường chốt kết thúc/demo trước Tết vào cuối `01/2027` theo Slide 20 Buổi 3, nhóm sẽ gộp Sprint 4–5 vào `26–28/01/2027` để kịp nghiệm thu)*.  
> **Ưu tiên kiến trúc:** Có module **`peak_fleet_ai` cài được trên Odoo `20.0` ngay từ Buổi 5–6 (`PEAK-1`, `PEAK-11`)** để kiểm chứng sớm.

| Epic Jira | Sprint Jira | Buổi | Ngày dự kiến | Cột mốc chính (Milestone) & Đầu ra (Deliverable) | Phụ trách Epic | Tổng Estimate |
| :--- | :--- | :---: | :---: | :--- | :--- | :---: |
| **`PEAK-5` (`Done`)**: `[D1–D4] Phase 1–2: Pre-Dev & Readiness Gate` | `PEAK Sprint 1` *(gộp D3–D4)* | `D1–D4` | `01/12–14/12/2026` | Chốt đề tài `PEAK Fleet & Transport AI`, `Odoo 20.0`, `Gemini 2.5 Flash`, bộ Pre-Dev Docs `Ready for mentor review` & Slide/Word (`PEAK-2`, `PEAK-3`, `PEAK-4` đã `Done`) | **Nguyễn Duy Bảo** | **16h** |
| **`PEAK-6` (`In Progress`)**: `[S05–S07] Phase 3: POC & Nền tảng Odoo 20.0` | `PEAK Sprint 1 (D3–S07: Odoo)` | `S05–S07` | `15/12, 17/12, 22/12/2026` | **Milestone 1 (Early Running Module):** Docker `odoo:20` + `docker-compose.yml` chạy thông, kết quả `POC-01..05`, cài sạch `peak_fleet_ai`, xong `fleet.route.pricing`, `fleet.trip` chống trùng + `ACL/ir.rule` | **Vĩ Lâm** | **46h** |
| **`PEAK-7` (`To Do`)**: `[S08–S10] Phase 4A: Chatbot Đặt xe AI, Cọc/Hủy & Điều phối` | `PEAK Sprint 2 (S08–S10: AI)` | `S08–S10` | `24/12, 29/12, 31/12/2026` | **Milestone 2:** Chat Widget 2 kênh, 4 AI Tools đặt xe (`check_vehicle_availability` gồm xe chiều về, `get_route_price`, `create_booking_draft`, `escalate_to_human`), xác nhận cọc 30%/hủy + Gmail/PDF, bắn cuốc 2 chiều, `suggest_vehicle_driver` & `reassign_trip` | **Đỗ Ngọc Phát** | **42h** |
| **`PEAK-8` (`To Do`)**: `[S11–S13] Phase 4B: Driver AI Chat, Vision & Quyết toán MVP` | `PEAK Sprint 3 (S11–S13: MVP)` | `S11–S13` | `05/01, 07/01, 12/01/2027` | **Milestone 3 (MVP End-to-End 7 Bước):** **Chatbot Tài xế** (`get_driver_trips`, `report_trip_incident`, `update_driver_trip_chat`), Gemini Vision đọc Odometer/hóa đơn xăng + nhập tay dự phòng, đối soát tiền mặt thu hộ & quyết toán lãi/lỗ | **Quân Nguyễn Duy** | **34h** |
| **`PEAK-9` (`To Do`)**: `[S14–S17] Phase 5: Tính năng Nâng cao & Kiểm thử Toàn diện` | `PEAK Sprint 4 (S14–S17: QA)` | `S14–S17` | `14/01, 19/01, 21/01, 26/01/2027` | **Milestone 4:** `ir.cron` nhắc hạn đăng kiểm/bảo dưỡng, cảnh báo xăng (`is_full_tank`), Gmail đánh giá sau chuyến, Pivot KPI & Copilot Quản lý; chạy full `TC-01..TC-09` + `test-report.md` | **Quân Nguyễn Duy** | **42h** |
| **`PEAK-10` (`To Do`)**: `[S18–S19] Phase 6: Đóng gói Triển khai & Diễn tập Demo` | `PEAK Sprint 5 (S18–S19: Demo)` | `S18–S19` | `28/01/2027 & 23/02/2027` *(hoặc cuối 01/2027)* | **Milestone 5 (Release):** `installation-guide.md`, `user-guide.md`, `release-notes.md`, kiểm thử cài mới trên DB sạch và diễn tập Demo live 5 phút | **Nguyễn Duy Bảo** | **18h** |

---

## 3. Backlog Chi tiết Đồng bộ 1-1 với JIRA (`PEAK-1`..`PEAK-26`)

### Epic 0 / `PEAK-5` (`D1–D4`: `01/12 – 14/12/2026`) — Pre-Development & Readiness Gate (`Done`)

| Jira Key | Loại | Công việc cụ thể | Priority | Assignee | Ngày (`Start → Due`) | Estimate | Trạng thái |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :---: |
| `PEAK-2` | Task | Khảo sát 3 mảng nghiệp vụ Odoo & báo cáo chốt đề tài D3 | High | **Đỗ Ngọc Phát** | `08/12 → 10/12/2026` | **4h** | `Done` |
| `PEAK-3` | Task | Phân công 5 Ownership cho 4 thành viên & cập nhật Timeline 19 buổi | High | **Nguyễn Duy Bảo** | `09/12 → 14/12/2026` | **4h** | `Done` |
| `PEAK-4` | Task | Hoàn thiện bộ Pre-Dev Docs & SRS cho `PEAK Fleet & Transport AI` | Highest | **Đỗ Ngọc Phát** | `10/12 → 14/12/2026` | **8h** | `Done` |

### Epic 1 / `PEAK-6` — `PEAK Sprint 1` (`S05–S07`: `15/12 – 22/12/2026`) — POC & Nền tảng Odoo `20.0`

| Jira Key | Loại | Công việc cụ thể | SRS / POC | Priority | Assignee | Ngày (`Start → Due`) | Estimate | Chặn bởi (`Is blocked by`) | Tiêu chí Hoàn thành (DoD) |
| :---: | :---: | :--- | :---: | :---: | :--- | :---: | :---: | :---: | :--- |
| `PEAK-1` | Task | `[S05]` Chốt Odoo 20.0, dựng `docker-compose.yml` & chạy `POC-01/02` cho `peak_fleet_ai` *(In Progress)* | `POC-01, 02` | Highest | **Vĩ Lâm** | `15/12 → 15/12` | **8h** | Mentor D4 Gate | Container `odoo:20` + Postgres lên ổn định; cài module skeleton exit code `0`; ghi log POC |
| `PEAK-11` | Task | `[S05–S06]` Tạo cấu trúc `peak_fleet_ai`, bảng giá `fleet.route.pricing` & mở rộng Xe/Tài xế | `FR-01` | Highest | **Đỗ Ngọc Phát** | `15/12 → 17/12` | **8h** | `PEAK-1` | Cài/nâng cấp sạch (`-i`/`-u`); tạo/sửa bảng giá có validation `> 0`; seed tuyến mẫu |
| `PEAK-12` | Task | `[S06–S07]` Xây dựng `fleet.trip` (`Calendar`/`Kanban`) & khóa chống trùng lịch + `FOR UPDATE` | `FR-05`, `POC-04` | Highest | **Vĩ Lâm** | `17/12 → 22/12` | **12h** | `PEAK-11` | Test trùng giờ + đệm 60p/nghỉ phép/bảo trì ném `ValidationError`; 2 request đồng thời chỉ 1 confirm |
| `PEAK-13` | Task | `[S06–S07]` Phân quyền `ACL` (`ir.model.access.csv`) & `ir.rule` cho 4 nhóm nội bộ | `ACT-02..05` | Highest | **Quân Nguyễn Duy** | `17/12 → 22/12` | **8h** | `PEAK-12` | Driver chỉ đọc chuyến & chi phí của chính mình; sửa bảng giá/duyệt chi ném `AccessError` |
| `PEAK-14` | Task | `[S05–S07]` Viết `gemini_client.py` (`gemini-2.5-flash`) & chạy `POC-03`, `POC-05` Vision/Latency | `POC-03, 05` | Highest | **Nguyễn Duy Bảo** | `15/12 → 22/12` | **10h** | `PEAK-1` | Gọi Gemini thành công với JSON schema; mock API timeout/lỗi trả fallback không lộ key |

### Epic 2 / `PEAK-7` — `PEAK Sprint 2` (`S08–S10`: `24/12 – 31/12/2026`) — Đặt xe AI, Cọc/Hủy & Điều phối

| Jira Key | Loại | Công việc cụ thể | SRS | Priority | Assignee | Ngày (`Start → Due`) | Estimate | Chặn bởi (`Is blocked by`) | Tiêu chí Hoàn thành (DoD) |
| :---: | :---: | :--- | :---: | :---: | :--- | :---: | :---: | :---: | :--- |
| `PEAK-15` | Story | `[S08–S09]` Xây dựng `fleet.ai.session`, `chat_controller` & Chat Widget 2 kênh (Khách/Tài xế) | `FR-02, 03, 08` | Highest | **Đỗ Ngọc Phát** | `24/12 → 29/12` | **10h** | `PEAK-12` | Khách nhắn chat & tài xế gửi ảnh lưu đúng session; hỏi dạo không tạo `crm.lead` rác |
| `PEAK-16` | Story | `[S08–S10]` Cài đặt 4 AI Tools đặt xe (`check_vehicle_availability`, `get_route_price`, `create_booking_draft`, `escalate_to_human`) | `FR-02, 03` | Highest | **Nguyễn Duy Bảo** | `24/12 → 31/12` | **12h** | `PEAK-14`, `PEAK-15` | Giá khớp 100% DB; ưu tiên xe trống chiều về; khách `Negative` tắt bot + bật `mail.activity` |
| `PEAK-17` | Story | `[S09–S10]` Luồng Sales chốt cọc 30%, sinh `fleet.trip`, Gmail/PDF & quy tắc hủy hoàn cọc | `FR-04` | Highest | **Đỗ Ngọc Phát** | `29/12 → 31/12` | **10h** | `PEAK-12`, `PEAK-16` | Xác nhận cọc sinh `fleet.trip` & log Gmail; test hủy 3 mốc tính đúng hoàn/phạt & nhả xe |
| `PEAK-18` | Story | `[S09–S10]` Bắn cuốc 2 chiều + AI `suggest_vehicle_driver` & Wizard `reassign_trip` khi xe hỏng | `FR-06, 07, 10` | Highest | **Vĩ Lâm** | `29/12 → 31/12` | **10h** | `PEAK-12` | Mở `maintenance.request` khóa xe hỏng ngay; `reassign_trip` đổi xe sau 1 click & báo mail |

### Epic 3 / `PEAK-8` — `PEAK Sprint 3` (`S11–S13`: `05/01 – 12/01/2027`) — Driver AI Chat, Vision & Quyết toán MVP

| Jira Key | Loại | Công việc cụ thể | SRS | Priority | Assignee | Ngày (`Start → Due`) | Estimate | Chặn bởi (`Is blocked by`) | Tiêu chí Hoàn thành (DoD) |
| :---: | :---: | :--- | :---: | :---: | :--- | :---: | :---: | :---: | :--- |
| `PEAK-19` | Story | `[S11–S12]` Driver AI Chat & Vision: 5 AI Tools phía Tài xế & bóc tách Odometer/hóa đơn xăng | `FR-08` | Highest | **Nguyễn Duy Bảo** | `05/01 → 07/01` | **10h** | `PEAK-14` | Tài xế hỏi lịch chỉ thấy chuyến mình (`ir.rule`); báo sự cố bật `mail.activity` khẩn; Vision trả JSON đúng |
| `PEAK-20` | Story | `[S11–S12]` Xây dựng Checklist giao/nhận xe, Wizard xác nhận 1 chạm, nhập tay dự phòng & `hr.expense` | `FR-08` | Highest | **Quân Nguyễn Duy** | `05/01 → 07/01` | **10h** | `PEAK-13` | Chặn `km_mới < km_cũ`; ảnh mờ/lỗi API mở nhập tay hoàn tất được luồng & tạo `hr.expense` |
| `PEAK-21` | Story | `[S12–S13]` Tự tính vượt km/giờ, đối soát tiền mặt thu hộ, hoa hồng & Quyết toán Lãi/Lỗ | `FR-09`, `BR-07..09` | Highest | **Quân Nguyễn Duy** | `07/01 → 12/01` | **14h** | `PEAK-17`, `PEAK-19`, `PEAK-20` | Khớp công thức ví dụ chuẩn; hoàn tất toàn bộ chuỗi 7 bước Core MVP |

### Epic 4 / `PEAK-9` — `PEAK Sprint 4` (`S14–S17`: `14/01 – 26/01/2027`) — Tính năng Nâng cao & Kiểm thử

| Jira Key | Loại | Công việc cụ thể | SRS / Test | Priority | Assignee | Ngày (`Start → Due`) | Estimate | Chặn bởi (`Is blocked by`) | Tiêu chí Hoàn thành (DoD) |
| :---: | :---: | :--- | :---: | :---: | :--- | :---: | :---: | :---: | :--- |
| `PEAK-22` | Story | `[S14–S15]` Nâng cao: `ir.cron` nhắc hạn đăng kiểm/bảo dưỡng, cảnh báo xăng `is_full_tank` & Gmail đánh giá | `FR-10, 11` | High | **Vĩ Lâm** | `14/01 → 19/01` | **12h** | `PEAK-21` | Cron tạo đúng `mail.activity`; 2 lần đổ đầy bình vượt định mức bật cờ cảnh báo `hr.expense` |
| `PEAK-23` | Story | `[S15–S16]` Nâng cao: Báo cáo Pivot/Graph (Lãi/Lỗ, Chạy rỗng, TCO) & AI Copilot Quản lý | `FR-12` | High | **Nguyễn Duy Bảo** | `19/01 → 21/01` | **14h** | `PEAK-21` | Copilot truy vấn số liệu ORM thật khớp 100% Pivot view trong Odoo, không bịa số |
| `PEAK-24` | Task | `[S16–S17]` Hardening & QA: Chạy full `TC-01..TC-09`, lập `test-report.md`, `known-issues` & fix bug | `Test Strategy` | Highest | **Quân Nguyễn Duy** | `21/01 → 26/01` | **16h** | `PEAK-21` | Toàn bộ MVP + phân quyền + fallback test pass trên commit mới nhất; các bug P0/P1 đã đóng |

### Epic 5 / `PEAK-10` — `PEAK Sprint 5` (`S18–S19`: `28/01/2027 & 23/02/2027`) — Đóng gói & Demo

| Jira Key | Loại | Công việc cụ thể | Priority | Assignee | Ngày (`Start → Due`) | Estimate | Chặn bởi (`Is blocked by`) | Tiêu chí Hoàn thành (DoD) |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :---: | :--- |
| `PEAK-25` | Task | `[S18]` Viết tài liệu Delivery (`installation/user guide`, `release notes`) & test cài DB mới sạch | Highest | **Vĩ Lâm** | `28/01 → 28/01` | **10h** | `PEAK-24` | Thành viên khác clone repo & cài chạy sạch (`-i peak_fleet_ai`) theo đúng hướng dẫn |
| `PEAK-26` | Task | `[S19]` Chuẩn bị dữ liệu demo & diễn tập kịch bản Demo live 5 phút *(có thể đẩy cuối 01/2027 nếu thi trước Tết)* | Highest | **Nguyễn Duy Bảo** | `23/02 → 23/02` | **8h** | `PEAK-25` | Demo chạy mượt 7 bước không lỗi, 4 thành viên giải thích rõ phần mình code |
