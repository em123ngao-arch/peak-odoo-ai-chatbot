# Kế hoạch Dự án 19 Buổi, Timeline & Jira Setup (`S5–S19`) — Nhóm PEAK

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch` — Team Lead & Architecture)
- **Người đóng góp (Contributors):** Lâm Chí Vĩ (`@lamchivi`), Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Lâm Chí Vĩ (`@lamchivi`)
- **Ngày cập nhật:** `14/12/2026` *(chốt Odoo 20.0, Driver Chat AI, Estimate thống nhất theo Giờ (`h`), ngày cụ thể 15 buổi bắt đầu Thứ Ba 15/12/2026 & quy ước Jira Sprint)*
- **Trạng thái tài liệu:** `Ready for mentor review` *(bắt đầu nhập Epic/Sprint lên Jira từ Thứ Hai `14/12/2026`)*
- **Mục tiêu:** Hoàn thành **`peak_fleet_ai`** — Custom Module cài đặt sạch trên **Odoo `20.0` Community**, tích hợp **Google Gemini (`gemini-2.5-flash`)**, tối ưu trọn quy trình 7 bước Nhà xe Hợp đồng và **Chatbot Tài xế**.

---

## 1. Quy chuẩn Cấu hình Jira & Quản trị Sprint (Áp dụng từ Thứ Hai `14/12/2026`)

Nhóm thống nhất vận hành [Jira Board `PEAK`](https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2) và **Jira Timeline** theo chuẩn dự án thực tế:

- **Đơn vị Estimate thống nhất:** Toàn bộ Story/Task dùng **duy nhất đơn vị Giờ (`h`)** *(gắn vào trường `Original Estimate` / `Story Points (Hours)` thống nhất trên Jira; trung bình mỗi thành viên đóng góp ~6–10h/tuần gồm giờ học tại lớp Thứ 3 & Thứ 5 + làm việc thêm ở nhà)*.
- **Cấu trúc Epic → Sprint → Task:**
  - `5 Epics` tương ứng 5 chặng từ `S5` đến `S19` (chỉnh Start/Due Date trên tab **Timeline** của Jira).
  - Mỗi Task/Story bắt buộc có: `Assignee`, `Estimate (h)`, `Priority` (`P0/Highest`, `P1/High`), `Status` (`To Do → In Progress → In Review → Blocked → Done`), `Acceptance Criteria (AC)`, `Epic Link`, `Deliverable` và liên kết phụ thuộc (`Blocks / Is blocked by`).
- **Definition of Done (DoD) chung của mọi Task code:**
  1. Code chạy kiểm chứng trên Docker **Odoo `20.0`** không lỗi log (`-u peak_fleet_ai`).
  2. Đạt 100% **Acceptance Criteria** ghi trong ticket & có bằng chứng (test case/ảnh/log).
  3. Đã kiểm tra `git status`/`git diff` (không lọt `.env`/API key) và qua **PR review >= 1 thành viên** trước khi merge vào `main`.
- **Quy tắc xử lý Task chưa hoàn thành khi kết thúc Sprint (Carry-over Policy):**
  1. **Tuyệt đối không** đánh dấu `Done` khi chưa đạt DoD hoặc chưa merge PR.
  2. Cuối buổi cuối Sprint, thành viên phụ trách ghi rõ phần đã xong + phần còn dở vào bình luận trên Jira.
  3. Chuyển task chưa xong (hoặc tách phần dở thành ticket mới) sang **Sprint kế tiếp**, gắn nhãn `carry-over`, cập nhật lại `Remaining Estimate (h)` và ưu tiên xử lý trước các task mới.
- **Xử lý Blocker & Câu hỏi cho Mentor:** Khi gặp vướng mắc kỹ thuật hoặc chưa rõ AC, chuyển status sang **`Blocked`**, ghi rõ nguyên nhân + câu hỏi cụ thể ngay trong mô tả/comment Jira và báo nhóm để hỏi Mentor kịp thời.

---

## 2. Lộ trình Tổng thể & Timeline 15 Buổi học Trực tiếp (`S5–S19`)

> **Lịch học dự kiến:** Thứ Ba & Thứ Năm hàng tuần (`13:30–17:30`), bắt đầu Buổi 5 (`S05`) vào **Thứ Ba `15/12/2026`**.  
> **Lưu ý lịch nghỉ Tết:** Tạm nghỉ từ `01/02/2027` đến `22/02/2027` *(nếu lịch trường chốt kết thúc/demo trước Tết vào cuối `01/2027` theo Slide 20 Buổi 3, nhóm sẽ gộp nhẹ Sprint 4–5 vào `26–28/01/2027` để kịp nghiệm thu)*.  
> **Ưu tiên kiến trúc:** Có module **`peak_fleet_ai` cài được trên Odoo `20.0` ngay từ Buổi 5–6** để kiểm chứng sớm.

| Epic / Phase | Sprint | Buổi học | Ngày dự kiến | Cột mốc chính (Milestone) & Đầu ra (Deliverable) | Phụ trách chính | Tổng Estimate |
| :--- | :---: | :---: | :---: | :--- | :--- | :---: |
| **Pre-Dev: D1–D4** | Pre-Dev | `D1–D4` | `01/12–13/12/2026` | Chốt đề tài `PEAK Fleet & Transport AI`, `Odoo 20.0`, `Gemini 2.5 Flash`, hoàn thiện bộ Pre-Dev Docs (`Ready for mentor review`) & Slide mới | Cả nhóm | — |
| **Epic 1: POC & Nền tảng Odoo 20.0** | **Sprint 1** | `S05–S07` | `15/12, 17/12, 22/12/2026` | **Milestone 1 (Early Running Module):** Docker `odoo:20` + `docker-compose.yml` chạy thông, kết quả `POC-01..05`, cài sạch `peak_fleet_ai`, xong `fleet.route.pricing`, `fleet.trip` chống trùng + `ACL/ir.rule` | Vĩ + Bảo + Phát + Quân | **46h** |
| **Epic 2: Đặt xe AI, Cọc/Hủy & Điều phối** | **Sprint 2** | `S08–S10` | `24/12, 29/12, 31/12/2026` | **Milestone 2:** Chat Widget khách đặt xe 24/7 (`check_vehicle_availability` gồm xe chiều về, `get_route_price`, `create_booking_draft`, `escalate_to_human`), xác nhận cọc 30%/hủy hoàn cọc + Gmail/PDF, bắn cuốc 2 chiều, `suggest_vehicle_driver` & `reassign_trip` | Phát + Bảo + Vĩ | **42h** |
| **Epic 3: Driver AI Chat, Vision & Quyết toán** | **Sprint 3** | `S11–S13` | `05/01, 07/01, 12/01/2027` | **Milestone 3 (MVP End-to-End 7 Bước):** **Chatbot Tài xế** (`get_driver_trips`, `report_trip_incident`, `update_driver_trip_chat`), Gemini Vision đọc Odometer/hóa đơn xăng + nhập tay dự phòng, đối soát tiền mặt thu hộ & quyết toán lãi/lỗ | Quân + Bảo | **34h** |
| **Epic 4: Nâng cao & Kiểm thử Toàn diện** | **Sprint 4** | `S14–S17` | `14/01, 19/01, 21/01, 26/01/2027` | **Milestone 4:** `ir.cron` nhắc hạn đăng kiểm/bảo dưỡng, cảnh báo xăng vượt định mức (`is_full_tank`), Gmail đánh giá sau chuyến, Pivot KPI & Copilot Quản lý; chạy full bộ test + `test-report.md` | Vĩ + Bảo + Quân + Phát | **42h** |
| **Epic 5: Đóng gói & Demo Cuối khóa** | **Sprint 5** | `S18–S19` | `28/01/2027 & 23/02/2027` *(hoặc trước Tết)* | **Milestone 5 (Release):** `installation-guide.md`, `user-guide.md`, `release-notes.md`, kiểm thử cài mới trên DB sạch và diễn tập Demo live 5 phút | Cả nhóm | **18h** |

---

## 3. Development Backlog Chi tiết (S5–S19) — Sẵn sàng nhập JIRA

### Epic 1 / Sprint 1 (`S05–S07`: `15/12 – 22/12/2026`) — POC & Xương sống Odoo `20.0` (Ưu tiên chạy sớm)

| Task ID | Công việc cụ thể | Liên kết SRS / POC | Ưu tiên | Owner | Ngày dự kiến | Estimate | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-05` | Dựng `docker-compose.yml` (`odoo:20` + `postgres:16-alpine`) + skeleton `peak_fleet_ai` & chạy `POC-01`, `POC-02` (`fleet`, `hr_fleet`, `hr_expense`, `maintenance`) | `POC-01`, `POC-02` | P0 | **Lâm Chí Vĩ** | `15/12/2026` (`S05`) | **8h** | Mentor D4 Gate | Container chạy ổn định; cài thử module skeleton exit code `0`; cập nhật log & kết quả `POC-01..02` vào docs |
| `PEAK-06` | Tạo model `fleet.route.pricing` (bảng giá gói, định mức km/giờ, hệ số lễ/đêm, % cọc) + mở rộng `fleet.vehicle`, `hr.employee` + seed data mẫu | `FR-01` | P0 | **Đỗ Ngọc Phát** | `15–17/12/2026` (`S05–S06`) | **8h** | `PEAK-05` | Cài/nâng cấp sạch (`-i`/`-u`); tạo/sửa bảng giá có validation `> 0`; seed tuyến mẫu hiển thị trên UI |
| `PEAK-07` | Xây dựng model `fleet.trip` (`Calendar`/`Kanban`/`Form`), ràng buộc chống trùng giờ + đệm `60p` + xuyên đêm + nghỉ phép + bảo trì + khóa row `FOR UPDATE NOWAIT` | `FR-05`, `POC-04` | P0 | **Lâm Chí Vĩ** | `17–22/12/2026` (`S06–S07`) | **12h** | `PEAK-06` | Test trùng lịch/nghỉ phép/xe bảo trì ném `ValidationError`; test 2 request song song chỉ cho 1 confirm |
| `PEAK-08` | Thiết lập `security/ir.model.access.csv` và `security/fleet_security.xml` (`ir.rule` cho 4 nhóm nội bộ: Driver, Dispatcher, Sales, Manager) | `ACT-02..05` | P0 | **Nguyễn Duy Quân** | `17–22/12/2026` (`S06–S07`) | **8h** | `PEAK-07` | Driver chỉ đọc chuyến & chi phí của chính mình; không sửa bảng giá hay duyệt chi |
| `PEAK-09` | Viết `gemini_client.py` (REST `gemini-2.5-flash`, `timeout=15s`, mask API key) & chạy `POC-03`, `POC-05` kiểm chứng Vision 10 ảnh mẫu + latency | `POC-03`, `POC-05` | P0 | **Nguyễn Duy Bảo** | `15–22/12/2026` (`S05–S07`) | **10h** | `PEAK-05` | Gọi Gemini thành công với JSON schema; mock test API timeout/lỗi trả fallback sạch |

### Epic 2 / Sprint 2 (`S08–S10`: `24/12 – 31/12/2026`) — Đặt xe AI, Cọc/Hủy, Bắn cuốc & Điều phối

| Task ID | Công việc cụ thể | Liên kết SRS | Ưu tiên | Owner | Ngày dự kiến | Estimate | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-10` | Xây dựng `fleet.ai.session`, `chat_controller.py` và Odoo Chat Widget **2 kênh** (Khách đặt xe & **Driver Chat** trên mobile/web + bảng Handover) | `FR-02`, `FR-03`, `FR-08` | P0 | **Đỗ Ngọc Phát** | `24–29/12/2026` (`S08–S09`) | **10h** | `PEAK-07` | Khách gửi tin & tài xế gửi tin/ảnh lưu đúng phiên chat; chưa tạo Lead rác khi hỏi dạo |
| `PEAK-11` | Cài đặt 4 AI Tools đặt xe trong `ai_orchestrator.py`: `check_vehicle_availability` (gồm xe tiện chuyến chiều về), `get_route_price`, `create_booking_draft`, `escalate_to_human` | `FR-02`, `FR-03` | P0 | **Nguyễn Duy Bảo** | `24–31/12/2026` (`S08–S10`) | **12h** | `PEAK-09`, `PEAK-10` | AI trả đúng giá từ DB; gợi ý đúng xe trống chiều về; tạo Lead + Quote nháp; dừng bot khi `Negative` |
| `PEAK-12` | Luồng Sales xác nhận cọc (`30%`), sinh `fleet.trip`, gửi Gmail xác nhận + PDF QWeb, quy tắc hủy chuyến hoàn/phạt cọc (`>=7d`/`48h–7d`/`<48h`) | `FR-04` | P0 | **Đỗ Ngọc Phát** | `29–31/12/2026` (`S09–S10`) | **10h** | `PEAK-07`, `PEAK-11` | Xác nhận cọc tạo `fleet.trip` & log Gmail; hủy ở 3 mốc tính đúng tiền hoàn/phạt và nhả xe |
| `PEAK-13` | Cài đặt bắn cuốc 2 chiều (`referrer_id`, chuyển nhà xe ngoài) trên `fleet.trip` + Tool AI `suggest_vehicle_driver` & Wizard `reassign_trip` khi xe hỏng | `FR-06`, `FR-07`, `FR-10` | P0 | **Lâm Chí Vĩ** + **Bảo** | `29–31/12/2026` (`S09–S10`) | **10h** | `PEAK-07`, `PEAK-09` | Xe hỏng mở `maintenance.request` tự khóa xe; `reassign_trip` gợi ý xe lớn hơn/giờ lân cận và đổi chuyến sau 1 click |

### Epic 3 / Sprint 3 (`S11–S13`: `05/01 – 12/01/2027`) — Driver AI Chat, Vision & Quyết toán Lãi/Lỗ (Chốt MVP)

| Task ID | Công việc cụ thể | Liên kết SRS | Ưu tiên | Owner | Ngày dự kiến | Estimate | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-14` | Xây dựng `fleet.trip.checklist`, `driver_receipt_wizard.py` & **5 Tools phía Tài xế**: `get_driver_trips`, `report_trip_incident`, `update_driver_trip_chat`, `extract_odometer_and_receipt`, `create_expense_from_receipt` (+ nhập tay dự phòng) | `FR-08` | P0 | **Nguyễn Duy Quân** + **Bảo** | `05–07/01/2027` (`S11–S12`) | **20h** *(Bảo 10h, Quân 10h)* | `PEAK-08`, `PEAK-09`, `PEAK-10` | Tài xế hỏi lịch chỉ thấy chuyến mình (`ir.rule`); báo sự cố bật `mail.activity` khẩn sau 1 chạm; Vision điền sẵn Wizard, chặn `km_mới < km_cũ`; ảnh mờ mở nhập tay tạo `hr.expense` |
| `PEAK-15` | Luồng tự tính vượt km gói, đối soát tiền mặt tài xế thu hộ, phụ cấp tài xế, hoa hồng bắn cuốc & chốt lãi/lỗ ròng chuyến (`Trip Settlement`) | `FR-09` | P0 | **Nguyễn Duy Quân** | `07–12/01/2027` (`S12–S13`) | **14h** | `PEAK-12`, `PEAK-14` | Khớp công thức quyết toán lãi/lỗ ròng với kịch bản mẫu; test trọn luồng 7 bước Core MVP |

### Epic 4 / Sprint 4 (`S14–S17`: `14/01 – 26/01/2027`) — Tính năng Nâng cao & Kiểm thử Toàn diện

| Task ID | Công việc cụ thể | Liên kết SRS | Ưu tiên | Owner | Ngày dự kiến | Estimate | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-16` | Nâng cao 1: `ir.cron` nhắc hạn đăng kiểm/bảo hiểm/bằng lái/km bảo dưỡng; phát hiện bất thường xăng (`is_full_tank`); Gmail đánh giá sau chuyến | `FR-10`, `FR-11` | P1 | **Lâm Chí Vĩ** + **Phát** | `14–19/01/2027` (`S14–S15`) | **12h** | `PEAK-15` | Cron tạo đúng `mail.activity`; 2 lần đổ đầy bình vượt định mức bật cờ cảnh báo trên `hr.expense` |
| `PEAK-17` | Nâng cao 2: Báo cáo Pivot/Graph (Lãi/Lỗ đầu xe, % xe chạy rỗng, TCO) & AI Copilot cho Quản lý/Điều phối *(+ Telegram Webhook nếu dư thời gian)* | `FR-12` | P1 | **Nguyễn Duy Bảo** + **Quân** | `19–21/01/2027` (`S15–S16`) | **14h** | `PEAK-15` | Copilot truy vấn số liệu ORM thật trùng khớp Pivot view; không bịa số liệu |
| `PEAK-18` | Hardening & QA: Chạy toàn bộ `TC-01..TC-09` (Unit/Workflow/`ir.rule`/Fallback), lập `test-report.md` & `known-issues.md`, fix bug theo Root Cause | `Test Strategy` | P0 | **Nguyễn Duy Quân** + Cả nhóm | `21–26/01/2027` (`S16–S17`) | **16h** | `PEAK-15` | Toàn bộ MVP test cases pass trên commit mới nhất; các bug P0/P1 đã đóng |

### Epic 5 / Sprint 5 (`S18–S19`: `28/01/2027 & 23/02/2027`) — Đóng gói & Bàn giao Cuối khóa

| Task ID | Công việc cụ thể | Liên kết SRS | Ưu tiên | Owner | Ngày dự kiến | Estimate | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-19` | Hoàn tất tài liệu Delivery (`installation-guide.md`, `user-guide.md`, `release-notes.md`), đóng gói sạch & test cài trên DB mới tinh | — | P0 | **Lâm Chí Vĩ** + Cả nhóm | `28/01/2027` (`S18`) | **10h** | `PEAK-18` | Thành viên khác clone repo & cài chạy sạch theo đúng hướng dẫn README/Docs |
| `PEAK-20` | Chuẩn bị dữ liệu demo & diễn tập kịch bản Demo 5 phút (Khách chat → Chốt cọc → **Tài xế chat hỏi/báo hỏng xe `reassign_trip`** → Vision Odometer/xăng → Quyết toán lãi/lỗ) | — | P0 | Cả nhóm | `23/02/2027` (`S19`) *(hoặc `28/01` nếu thi trước Tết)* | **8h** | `PEAK-19` | Demo chạy mượt liên tục không lỗi, mỗi thành viên giải thích rõ code & nghiệp vụ phần mình |
