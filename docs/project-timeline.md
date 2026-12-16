# Kế hoạch Dự án 19 Buổi, Team Capacity, Jira & Timeline (`S5–S19`) — Nhóm PEAK

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch` — Team Lead & Architecture)
- **Người đóng góp (Contributors):** Lâm Chí Vĩ (`@lamchivi`), Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Lâm Chí Vĩ (`@lamchivi`)
- **Ngày cập nhật:** `16/12/2026` *(cập nhật chuẩn bị D6: tách lịch sử Jira trước/sau D4, giải trình trễ hạn `PEAK-1`, tách mốc D6 `17/12` vs `22/12`, bổ sung `Team Capacity`, `Story Points`, `Sprint Goal/Demo`, cân bằng 4/4 dev & đồng bộ `TC-01..TC-10`)*
- **Trạng thái tài liệu:** `Updated for D6 Review` *(đồng bộ 1-1 với bảng `Scope List` trong [SRS](requirements/srs.md) và Jira `PEAK-1..PEAK-28`)*
- **Mục tiêu:** Hoàn thành **`peak_fleet_ai`** — Custom Module cài đặt sạch trên **Odoo `20.0` Community** *(đã chạy `POC-01/02` ngày `16/12`; tiếp tục kiểm chứng `POC-04`, `hr_holidays`, `sale_management`, `maintenance` tại `S06–S07` trước khi chốt bản cuối, fallback `19.0` nếu phát sinh blocker)*, tích hợp **Google Gemini (`gemini-3.5-flash-lite` Free Tier)**.

---

## 1. Lịch sử Thiết lập Jira & Quy chuẩn Quản trị Sprint

Nhóm quản trị trực tiếp trên [Jira Board & Timeline `PEAK Fleet & Transport AI`](https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2/timeline?rangeMode=MONTHS):

- **Phân tách mốc khởi tạo Jira (tránh nhầm giữa trước D4 và sau D4):**
  - **Trước Buổi D4 (`08/12/2026`, khớp commit `af0309f`):** Khởi tạo Jira Space `PEAK` và 4 ticket đầu tiên **`PEAK-1..PEAK-4`** (gồm khảo sát 3 mảng, phân công Ownership, bộ docs Pre-Dev ban đầu và nhiệm vụ dựng Odoo đầu kỳ).
  - **Sau Buổi D4 (`13–15/12/2026`, khớp commit `548eb61`):** Mở rộng thành **6 Epics (`PEAK-5..10`)**, **5 Sprints**, tách thêm **`PEAK-11..PEAK-26`**, cấu hình Estimate theo Giờ (`h`) và nối **20 liên kết phụ thuộc** trên Timeline.
  - **Cập nhật chuẩn bị D6 (`16/12/2026`):** Bổ sung **`Story Points`** (độ phức tạp/rủi ro theo dãy `1, 2, 3, 5, 8`), bảng **`Team Capacity`**, **`Sprint Goal / Demo`**, tách `PEAK-27` & `PEAK-28` cho Phát để **4/4 thành viên đều dev xuyên suốt các Sprint**, và nâng `PEAK-24` lên **`TC-01..TC-10`**.
- **Đơn vị Estimate & Story Points:**
  - **`Original estimate` (Giờ — `h`):** Dùng đơn vị giờ (`8h = 1d` trên Jira) phản ánh công sức thật; mọi task đều kèm giải trình cơ sở giờ làm dựa trên số Model/View/Service/Test cần viết.
  - **`Story Points` (`1, 2, 3, 5, 8`):** Phản ánh độ phức tạp kỹ thuật & rủi ro (VD: cấu hình/CRUD đơn giản `2–3 pts`, logic ràng buộc/khóa đồng thời/AI orchestration/Vision `5–8 pts`).
- **Definition of Done (DoD) chung của mọi Task code:**
  1. Code chạy kiểm chứng trên Docker Odoo không lỗi log (`-u peak_fleet_ai`).
  2. Đạt 100% **Acceptance Criteria (AC)** & cách kiểm chứng đã ghi trong ticket.
  3. Đã kiểm tra `git status`/`git diff` (không lọt `.env`/API key) và qua **PR review >= 1 thành viên** trước khi merge vào `main`.
- **Quy tắc xử lý Task trễ / chưa hoàn thành khi kết thúc Sprint (`Carry-over Policy`):**
  1. Không đánh dấu `Done` khi chưa đạt DoD hoặc chưa merge PR.
  2. Thành viên phụ trách ghi rõ nguyên nhân, phần đã xong, phần còn lại và **ETA mới** + ảnh hưởng tới task phụ thuộc trong comment Jira.
  3. Chuyển sang Sprint kế tiếp (nhãn `carry-over`), cập nhật `Remaining Estimate (h)` và ưu tiên xử lý trước task mới.
- **Giải trình minh bạch trường hợp trễ hạn `PEAK-1` (`15/12 → 16/12/2026`):**
  - *Tình huống:* `PEAK-1` có hạn gốc `15/12/2026` (`8h`), nhưng tới sáng `16/12` vẫn `In Progress` và chưa có `docker-compose.yml` + skeleton `peak_fleet_ai` trên Git.
  - *Nguyên nhân:* Ngày `15/12` nhóm tập trung xử lý review D5 và chỉnh sửa lại Scope/tài liệu trên GitHub.
  - *Khắc phục & Ảnh hưởng:* Tối `16/12/2026`, Leader & Vĩ đã dựng xong `docker-compose.yml` (`odoo:20` + `postgres:16-alpine`), tạo skeleton `peak_fleet_ai/`, và chạy pass **`POC-01` & `POC-02`** ([poc-01-02-evidence.md](architecture/poc-01-02-evidence.md)). Do trễ 1 ngày, ngày bắt đầu của **`PEAK-11`** (`15/12 → 17/12`) và **`PEAK-14`** (`15/12 → 17/12`) lùi thành **`17/12 → 19/12`** và **`17/12 → 22/12`**, **giữ nguyên hạn hoàn thành cuối Sprint 1 (`22/12/2026`)**.

---

## 2. Quỹ Thời gian Thực tế (`Team Capacity`) & Đối chiếu Khả thi Timeline

> **Lịch học trực tiếp:** Thứ Ba & Thứ Năm hàng tuần (`13:30–17:30` = `8h/tuần/người`), từ Buổi 5 (`15/12/2026`) đến Buổi 19 (`23/02/2027`).  
> **Lịch nghỉ Tết:** Tạm nghỉ từ `01/02/2027` đến `22/02/2027` *(nếu thi sớm trước Tết vào cuối `01/2027`, nhóm dồn Sprint 5 vào `26–28/01/2027`)*.

| Thành viên | Cam kết giờ/tuần *(trên lớp + ở nhà)* | Số tuần làm việc hiệu quả *(~6 tuần trước Tết + buổi Demo)* | Tổng Capacity khả dụng | Tổng Effort được giao (`S05–S19`) | Mức sử dụng Capacity | Vai trò Dev chính |
| :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| **Nguyễn Duy Bảo** | `10h / tuần` (`8h` lớp + `2h` nhà) | `6 tuần` | **`60h`** | **`48h`** | `80%` | AI Client, 9 AI Tools, Cockpit Pivot/Copilot, Demo |
| **Lâm Chí Vĩ** | `10h / tuần` (`8h` lớp + `2h` nhà) | `6 tuần` | **`60h`** | **`46h`** | `77%` | Docker, `fleet.trip`, Reassign/Bắn cuốc, Cron/Xăng, Delivery |
| **Nguyễn Duy Quân** | `10h / tuần` (`8h` lớp + `2h` nhà) | `6 tuần` | **`60h`** | **`46h`** | `77%` | `ACL/ir.rule`, Checklist, Driver Wizard/`hr.expense`, Lãi/Lỗ, QA |
| **Đỗ Ngọc Phát** | `10h / tuần` (`8h` lớp + `2h` nhà) | `6 tuần` | **`60h`** | **`42h`** | `70%` | `pricing`/Xe ext, Chat Widget, Cọc/`BR-14` Quota, CSKH Gmail, E2E/Guide |
| **TỔNG NHÓM PEAK** | **`40h / tuần`** | **`6 tuần` hiệu quả** | **`240h`** | **`182h`** | **`75.8%`** *(dư ~58h dự phòng)* | **4/4 thành viên đều dev xuyên suốt các Sprint** |

**Kết luận khả thi:** Với `Team Capacity = 40h/tuần` (`240h` trước Tết) so với tổng Effort `182h` (`75.8%` tải, còn `~24%` quỹ dự phòng cho sửa lỗi/lịch thi), kế hoạch **khả thi** nếu giữ kỷ luật 2 điểm hẹn merge (`22/12` cuối Sprint 1 và `07/01` giữa Sprint 3). Nếu tuần nào bị hụt Capacity, kích hoạt quy tắc **`De-scope Fallback`** trong [SRS](requirements/srs.md#6-bảng-phạm-vi-sản-phẩm-scope-list--chuẩn-hóa-cho-d6) (cắt Group 6 `38h` nâng cao để bảo toàn 100% lõi MVP `144h`).

---

## 3. Lộ trình 5 Sprints: Mục tiêu (`Sprint Goal`), Phạm vi & Kết quả Demo

> **Tách rạch ròi Cam kết D6 (`17/12/2026`) vs Cuối Sprint 1 (`22/12/2026`):**  
> - **Báo cáo tại Buổi D6 (`17/12`):** Hoàn tất **`PEAK-1`** (`docker-compose.yml` + skeleton `peak_fleet_ai` cài sạch + **`POC-01` & `POC-02` PASS**), tự bấm chạy thử 1 vòng Odoo `Standard/Default` (`CRM → Sales → Fleet → Maintenance → Expenses`), hoàn tất `SRS Scope List`, `BR-14` thiết kế, `Story Points`, `Team Capacity` và Word/Jira.  
> - **Hoàn tất cuối Sprint 1 (`22/12`):** Xong code nền `PEAK-11..14` cùng các kiểm chứng còn lại (**`POC-03`**, **`POC-04`**, **`POC-05`**, `hr_holidays`, `sale_management`, `maintenance` view).

| Epic / Sprint Jira | Thời gian (`Buổi`) | Mục tiêu Sprint (`Sprint Goal`) | Phạm vi công việc (`Scope`) | Kết quả Demo cuối Sprint (`Demo Deliverable`) | Effort / Story Points |
| :--- | :---: | :--- | :--- | :--- | :---: |
| **`PEAK-5` (`Done`)** / `D1–D4` | `01/12–14/12/2026` (`D1–D4`) | Chốt đề tài, kiến trúc & tài liệu Pre-Dev đạt Readiness Gate | `PEAK-2, 3, 4` *(tạo từ `08/12`, hoàn thiện trước D5)* | Bộ tài liệu Pre-Dev `docs/`, Slide & báo cáo Word | `16h` / `8 pts` *(Done)* |
| **`PEAK-6` (`In Progress`)** / `PEAK Sprint 1` | `15/12–22/12/2026` (`S05–S07`: `15, 17, 22/12`) | Dựng chạy ổn định Odoo `20.0`, chứng minh xong các POC nền & khóa lõi `pricing`/`trip`/`RBAC`/`gemini_client` | **`PEAK-1` (xong `16/12`)**, `PEAK-11`, `PEAK-12` (`POC-04`), `PEAK-13`, `PEAK-14` (`POC-03/05`) | Demo `docker compose up -d`, cài/nâng cấp sạch `peak_fleet_ai`, nhập bảng giá, chặn trùng lịch `fleet.trip`, chứng minh RBAC & log `POC-03/04/05` | **`46h`** / **`23 pts`** |
| **`PEAK-7`** / `PEAK Sprint 2` | `24/12–31/12/2026` (`S08–S10`: `24, 29, 31/12`) | Thông suốt nửa đầu quy trình: Khách chat báo giá thật → Sales chốt cọc giữ `Quota` → Điều phối & Đổi xe hỏng | `PEAK-15`, `PEAK-16`, `PEAK-17` (`BR-14`), `PEAK-18` | Demo live: Khách chat hỏi xe chiều về/giá thật → tạo Lead/Draft → Sales chốt cọc (chặn đơn trùng hết quota) → Điều phối gán & `reassign_trip` khi xe hỏng | **`42h`** / **`24 pts`** |
| **`PEAK-8`** / `PEAK Sprint 3` | `05/01–12/01/2027` (`S11–S13`: `05, 07, 12/01`) | Hoàn chỉnh **MVP End-to-End 7 bước**: Driver AI Chat Check-in/Check-out, Vision đọc ảnh & Quyết toán Lãi/Lỗ | `PEAK-19`, `PEAK-20`, `PEAK-21` | Demo xuyên suốt 1 chuyến từ lúc tài xế hỏi lịch/Check-in/gửi ảnh bill xăng + Odometer (và ca nhập tay ảnh mờ) → Check-out → Kế toán chốt tiền nộp ra Lãi ròng | **`34h`** / **`21 pts`** |
| **`PEAK-9`** / `PEAK Sprint 4` | `14/01–26/01/2027` (`S14–S17`: `14, 19, 21, 26/01`) | Hoàn thiện Chặng 2 Nâng cao (`Medium`) & chạy sạch toàn bộ bộ kiểm thử `TC-01..TC-10` | `PEAK-22`, **`PEAK-27`** *(tách CSKH cho Phát)*, `PEAK-23`, `PEAK-24` (`TC-01..TC-10`) | Demo Cron nhắc hạn, cảnh báo xăng, Gmail đánh giá, Pivot/Copilot Quản lý + Bảng kết quả `test-report.md` Pass `10/10 TC` | **`38h`** / **`21 pts`** |
| **`PEAK-10`** / `PEAK Sprint 5` | `28/01 & 23/02/2027` (`S18–S19`, có thể đẩy cuối `01/2027`) | Đóng gói cài mới DB sạch, hoàn tất tài liệu bàn giao & diễn tập Demo 5 phút | `PEAK-25`, **`PEAK-28`** *(E2E & User Guide — Phát)*, `PEAK-26` | Demo live 5 phút mượt 7 bước trên DB cài mới tinh từ `0` | **`22h`** / **`10 pts`** |

---

## 4. Backlog Chi tiết Đồng bộ 1-1 với `Scope List` & Jira (`PEAK-1..PEAK-28`)

### Epic 0 / `PEAK-5` (`01/12 – 14/12/2026`) — Pre-Development (`Done` — khởi tạo trên Jira từ `08/12`)

| Jira Key | Loại | Công việc cụ thể | Priority / Pts | Assignee | Ngày | Estimate | Trạng thái |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :---: |
| `PEAK-2` | Task | Khảo sát 3 mảng nghiệp vụ Odoo & báo cáo chốt đề tài D3 *(tạo `08/12`)* | High / `2 pts` | **Đỗ Ngọc Phát** | `08/12 → 10/12` | **4h** | `Done` |
| `PEAK-3` | Task | Phân công 5 Ownership cho 4 thành viên & cập nhật Timeline *(tạo `08/12`)* | High / `2 pts` | **Nguyễn Duy Bảo** | `09/12 → 14/12` | **4h** | `Done` |
| `PEAK-4` | Task | Hoàn thiện bộ Pre-Dev Docs & SRS ban đầu cho `PEAK Fleet & Transport AI` *(tạo `08/12`)* | Highest / `4 pts` | **Đỗ Ngọc Phát** | `10/12 → 14/12` | **8h** | `Done` |

### Epic 1 / `PEAK-6` — `PEAK Sprint 1` (`15/12 – 22/12/2026`) — POC & Nền tảng Odoo `20.0`

| Jira Key | Scope SRS | Công việc cụ thể & Cơ sở Estimate (`h`) | Priority / Pts | Assignee | Ngày | Est. | Chặn bởi | Tiêu chí Hoàn thành (AC / DoD) |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :--- | :--- |
| `PEAK-1` | Group 1 *(POC)* | **Dựng Docker `odoo:20`, skeleton `peak_fleet_ai` & chạy `POC-01/02`** *(Tạo `08/12`, hạn `15/12` bị trễ 1 ngày do review D5 → xong tối `16/12`)*. **Cơ sở `8h`:** cấu hình `docker-compose.yml` (`3h`), viết `__manifest__.py` 10 app (`2h`), chạy cài + shell `POC-01/02` + lưu evidence log (`3h`). | Highest / `3 pts` | **Lâm Chí Vĩ** *(hỗ trợ Bảo)* | `15/12 → 16/12` | **8h** | Mentor D4 Gate | `docker compose up -d` ổn định; `-i peak_fleet_ai` exit `0`; `POC-01/02` PASS có [raw log](architecture/poc-01-02-raw.txt). |
| `PEAK-11` | Group 1 (`FR-01`) | **Tạo bảng giá `fleet.route.pricing` & mở rộng `fleet.vehicle` + `hr.employee`** *(Dời Start từ `15/12` → `17/12` do chờ `PEAK-1`)*. **Cơ sở `8h`:** 1 model mới + validation `> 0` (`3h`), 2 `_inherit` xe/tài xế (`2h`), XML views/menu + seed 3 tuyến mẫu (`3h`). | Highest / `3 pts` | **Đỗ Ngọc Phát** | `17/12 → 19/12` | **8h** | `PEAK-1` | Cài/nâng cấp sạch `-u`; tạo/sửa bảng giá chặn số âm; xe phân đủ 5 hạng ghế chuẩn & `hr.employee` có hạng bằng lái. |
| `PEAK-12` | Group 3 (`FR-05`, `POC-04`) | **Xây dựng `fleet.trip` (`Calendar`/`Kanban`) + khóa trùng lịch (đệm 60p, `hr.leave`, bảo dưỡng) & `POC-04` (`FOR UPDATE NOWAIT`)**. **Cơ sở `12h`:** model `fleet.trip` (`4h`), logic ràng buộc `@api.constrains` + `hr.leave` timezone (`4h`), khóa dòng `FOR UPDATE` + `Calendar`/`Kanban` XML + test `POC-04` (`4h`). | Highest / `8 pts` | **Lâm Chí Vĩ** | `17/12 → 22/12` | **12h** | `PEAK-11` | Test trùng giờ/đệm 60p/xuyên đêm/`hr.leave` ném `ValidationError`; `POC-04` chạy 2 thread đồng thời chỉ 1 confirm. |
| `PEAK-13` | Group 1 (`ACT-02..05`) | **Phân quyền `ACL` (`ir.model.access.csv`), `ir.rule` 4 nhóm nội bộ & tạo `fleet.trip.checklist`**. **Cơ sở `8h`:** viết 4 nhóm quyền & `hr.expense` rule làm song song từ `17/12` (`3h`), model `fleet.trip.checklist` (`2h`), ghép `ir.rule` cho `fleet.trip` + viết unit test `AccessError` (`3h`). | Highest / `5 pts` | **Nguyễn Duy Quân** | `17/12 → 22/12` | **8h** | `PEAK-1` *(gắn rule `fleet.trip` sau `PEAK-12`)* | Driver chỉ xem chuyến & phiếu chi của mình; thử đọc chuyến người khác hoặc sửa giá ném `AccessError`. |
| `PEAK-14` | Group 2 (`POC-03, 05`) | **Viết `gemini_client.py` (`gemini-3.5-flash-lite`, `model_parts_json` giữ `thought_signature`) & chạy `POC-03`, `POC-05`** *(Smoke test trước `17/12`, hoàn thiện dịch vụ hạn `22/12`)*. **Cơ sở `10h`:** REST client + retry/timeout/mask key (`4h`), parser JSON Schema Vision + `thought_signature` (`3h`), chạy benchmark `POC-03` 10 ảnh & `POC-05` 10 lượt (`3h`). | Highest / `5 pts` | **Nguyễn Duy Bảo** | `17/12 → 22/12` | **10h** | `PEAK-1` | Trả JSON đúng schema; lưu `thought_signature` chạy multi-step tool call; timeout/key sai trả fallback không HTTP 500. |

### Epic 2 / `PEAK-7` — `PEAK Sprint 2` (`24/12 – 31/12/2026`) — Đặt xe AI, Chốt cọc `Quota` & Điều phối

| Jira Key | Scope SRS | Công việc cụ thể & Cơ sở Estimate (`h`) | Priority / Pts | Assignee | Ngày | Est. | Chặn bởi | Tiêu chí Hoàn thành (AC / DoD) |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :--- | :--- |
| `PEAK-15` | Group 2 (`FR-02, 03, 08`) | **Xây dựng `fleet.ai.session`/`message`, `chat_controller.py` & OWL Chat Widget 2 kênh (Khách/Tài xế)**. **Cơ sở `10h`:** 2 model lưu phiên + `model_parts_json` (`3h`), controller JSON/upload ảnh (`3h`), UI Widget OWL (`4h`). | Highest / `5 pts` | **Đỗ Ngọc Phát** | `24/12 → 29/12` | **10h** | `PEAK-12`, `PEAK-14` | Khách & Tài xế mở widget nhắn tin và tải ảnh lưu đúng session; nhắn "alo" không tạo `crm.lead`. |
| `PEAK-16` | Group 2 (`FR-02, 03`) | **Cài đặt 4 AI Tools đặt xe (`check_vehicle_availability` chiều về, `get_route_price`, `create_booking_draft`, `escalate_to_human`)**. **Cơ sở `12h`:** 4 hàm Python tool + chống trùng SĐT + validation server (`7h`), tích hợp `ai_orchestrator.py` + mock tests (`5h`). | Highest / `8 pts` | **Nguyễn Duy Bảo** | `24/12 → 31/12` | **12h** | `PEAK-12`, `PEAK-14`, `PEAK-15` | Giá khớp 100% DB; ưu tiên xe rảnh chiều về; khách `Negative`/lạ tuyến tắt bot + bật `mail.activity`. |
| `PEAK-17` | Group 3 (`FR-04`, `BR-14`) | **Sales chốt cọc 30%, khóa `Quota` theo hạng xe (`BR-14`), hủy/hoàn cọc 3 mốc & Gmail/PDF xác nhận** *(đã gỡ phụ thuộc `PEAK-16` để code song song)*. **Cơ sở `10h`:** atomic lock check `Quota` + `(confirmed_deposit_at, trip.id)` (`4h`), hủy 3 mốc giải phóng suất (`3h`), QWeb PDF + Gmail template (`3h`). | Highest / `8 pts` | **Đỗ Ngọc Phát** | `24/12 → 31/12` | **10h** | `PEAK-12` | Confirm cọc đồng thời trên 2 đơn khác nhau tranh 1 suất cuối chỉ 1 đơn pass; hủy hoàn `100%/50%/0%` trả ngay suất xe. |
| `PEAK-18` | Group 1 & 3 (`FR-06, 07, 10`) | **Mở rộng `maintenance_ext.py` (`vehicle_id` + `required="not vehicle_id"`), Bắn cuốc 2 chiều & AI `suggest_vehicle_driver` / Wizard `reassign_trip`**. **Cơ sở `10h`:** `maintenance_ext` + XML view + test phiếu chuẩn (`3h`), logic bắn cuốc 2 chiều (`3h`), tool + Wizard đổi xe khẩn (`4h`). | Highest / `5 pts` | **Lâm Chí Vĩ** | `26/12 → 31/12` | **10h** | `PEAK-12` | Tạo phiếu `equipment_id` chuẩn không vỡ; gắn `vehicle_id` khóa xe ngay; `reassign_trip` đổi xe lớn hơn/giờ lân cận sau 1 click. |

### Epic 3 / `PEAK-8` — `PEAK Sprint 3` (`05/01 – 12/01/2027`) — Driver AI Chat, Vision & Quyết toán MVP

| Jira Key | Scope SRS | Công việc cụ thể & Cơ sở Estimate (`h`) | Priority / Pts | Assignee | Ngày | Est. | Chặn bởi | Tiêu chí Hoàn thành (AC / DoD) |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :--- | :--- |
| `PEAK-19` | Group 4 (`FR-08`) | **Driver AI Chat & Vision: cài đặt 5 AI Tools phía Tài xế (`get_driver_trips`, `report_trip_incident`, `update_driver_trip_chat`, `extract_odometer_and_receipt`, `create_expense_from_receipt`)**. **Cơ sở `10h`:** 5 tool tuân thủ `env.user` `ir.rule` + hướng dẫn Check-in/Check-out + prompt Vision JSON (`10h`). | Highest / `8 pts` | **Nguyễn Duy Bảo** | `05/01 → 07/01` | **10h** | `PEAK-14`, `PEAK-15` | Tài xế hỏi *"Chuyến này cần gì?"* chỉ thấy chuyến mình; báo sự cố tạo Activity khẩn; Vision xuất đúng JSON. |
| `PEAK-20` | Group 4 (`FR-08`) | **Xây dựng `driver_receipt_wizard.py` (1 chạm Check-in/Check-out, nhập tay dự phòng ảnh mờ) & `hr_expense_ext.py`**. **Cơ sở `10h`:** Wizard xác nhận + kiểm tra `km_cuối >= km_đầu` (`5h`), sinh `hr.expense` gắn `trip_id`/`attachment_id` + UI fallback nhập tay (`5h`). | Highest / `5 pts` | **Nguyễn Duy Quân** | `05/01 → 07/01` | **10h** | `PEAK-13`, `PEAK-18` | Chặn `km_mới < km_cũ`; ảnh mờ/timeout mở ngay ô nhập tay hoàn tất được Checklist & tạo `hr.expense`. |
| `PEAK-21` | Group 5 (`FR-09`, `BR-07..09`) | **Tự tính vượt km/giờ, đối soát tiền mặt thu hộ (trừ xăng/BOT có bill), hoa hồng & Quyết toán Lãi/Lỗ (`account.move`)**. **Cơ sở `14h`:** công thức vượt km/giờ + trừ ứng xăng/BOT (`5h`), màn hình quyết toán + duyệt chi + chốt `account.move` (`6h`), `TransactionCase` đối chiếu khớp số ví dụ (`3h`). | Highest / `8 pts` | **Nguyễn Duy Quân** | `07/01 → 12/01` | **14h** | `PEAK-17`, `PEAK-19`, `PEAK-20` | Khớp công thức ví dụ `anh Minh` (`2.715.000đ`); đóng chuyến `Done` chỉ khi đối soát tiền mặt khớp. |

### Epic 4 / `PEAK-9` — `PEAK Sprint 4` (`14/01 – 26/01/2027`) — Tính năng Nâng cao & Kiểm thử Toàn diện

| Jira Key | Scope SRS | Công việc cụ thể & Cơ sở Estimate (`h`) | Priority / Pts | Assignee | Ngày | Est. | Chặn bởi | Tiêu chí Hoàn thành (AC / DoD) |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :--- | :--- |
| `PEAK-22` | Group 6 (`FR-10 Cron, 11`) | **Nâng cao: `ir.cron` nhắc hạn đăng kiểm/bảo dưỡng 15 ngày & phát hiện bất thường xăng (`is_full_tank > 20%`)**. **Cơ sở `8h`:** Cron + `mail.activity`/Gmail nhắc hạn (`4h`), logic tính `Lít/100km` giữa 2 lần đổ đầy + gắn cờ `hr.expense` (`4h`). | Medium / `5 pts` | **Lâm Chí Vĩ** | `14/01 → 19/01` | **8h** | `PEAK-21` | Cron tạo đúng nhắc việc trước 15 ngày; 2 lần đổ đầy vượt `> 20%` định mức bật cờ cảnh báo. |
| `PEAK-27` | Group 6 (`FR-11`) | **Nâng cao: Luồng gửi Gmail cảm ơn/đánh giá sau chuyến `Done` & gắn nhãn cảm xúc đánh giá khách hàng**. **Cơ sở `6h`:** trigger gửi mail sau `Done` + form đánh giá (`3h`), gọi Gemini gắn nhãn cảm xúc + phân loại khách (`3h`). | Medium / `3 pts` | **Đỗ Ngọc Phát** | `14/01 → 19/01` | **6h** | `PEAK-21` | Chuyến chuyển `Done` tự gửi mail đánh giá; phản hồi `Negative` gắn cờ cảnh báo cho Quản lý. |
| `PEAK-23` | Group 6 (`FR-12`) | **Nâng cao: Báo cáo `Pivot`/`Graph` (Lãi/Lỗ, Chạy rỗng, TCO) & AI Copilot Quản lý (read-only ORM)**. **Cơ sở `10h`:** XML Pivot/Graph TCO & chạy rỗng (`4h`), Copilot tool đọc tổng hợp DB thật khớp Pivot (`6h`). | Medium / `5 pts` | **Nguyễn Duy Bảo** | `19/01 → 21/01` | **10h** | `PEAK-21` | Copilot trả lời số xe trống/doanh thu/xe lỗ khớp 100% view Pivot trong Odoo, không bịa số. |
| `PEAK-24` | Full QA (`TC-01..TC-10`) | **Hardening & QA: Chạy full `TC-01..TC-10` (bao gồm `TC-10 AI Security` & ma trận `RBAC`), lập `test-report.md`, `known-issues` & fix bug**. **Cơ sở `14h`:** chạy full `TransactionCase` + E2E + security tests (`7h`), tổng hợp báo cáo & fix bug P0/P1 (`7h`). | Highest / `8 pts` | **Nguyễn Duy Quân** | `21/01 → 26/01` | **14h** | `PEAK-21` | Toàn bộ `TC-01..TC-10` pass trên commit mới nhất; bug P0/P1 đã đóng. |

### Epic 5 / `PEAK-10` — `PEAK Sprint 5` (`28/01/2027 & 23/02/2027`) — Đóng gói & Demo

| Jira Key | Scope SRS | Công việc cụ thể & Cơ sở Estimate (`h`) | Priority / Pts | Assignee | Ngày | Est. | Chặn bởi | Tiêu chí Hoàn thành (AC / DoD) |
| :---: | :---: | :--- | :---: | :--- | :---: | :---: | :--- | :--- |
| `PEAK-25` | Delivery | **Viết `installation-guide.md`, `release-notes.md` & kiểm thử cài mới trên DB sạch hoàn toàn**. **Cơ sở `8h`:** viết tài liệu cài đặt/release (`4h`), test cài sạch DB mới từ đầu trên máy thành viên khác (`4h`). | Highest / `3 pts` | **Lâm Chí Vĩ** | `28/01 → 28/01` | **8h** | `PEAK-24` | Thành viên khác clone repo & cài chạy sạch `-i peak_fleet_ai` đúng tài liệu hướng dẫn. |
| `PEAK-28` | QA & Delivery | **Phối hợp QA test E2E luồng Đặt xe–Cọc–Chat Widget & biên soạn `user-guide.md` cho 5 vai trò**. **Cơ sở `8h`:** chạy kiểm thử E2E luồng khách/Sales (`4h`), viết hướng dẫn sử dụng có ảnh chụp (`4h`). | Highest / `3 pts` | **Đỗ Ngọc Phát** | `21/01 → 28/01` | **8h** | `PEAK-21` | E2E luồng đặt xe/cọc/hủy/chat Widget pass; `user-guide.md` đủ 5 vai trò. |
| `PEAK-26` | Delivery | **Chuẩn bị dữ liệu mẫu demo & diễn tập kịch bản Demo live 5 phút** *(có thể đẩy cuối `01/2027` nếu thi trước Tết)*. **Cơ sở `6h`:** seed kịch bản demo 7 bước + diễn tập 4 thành viên (`6h`). | Highest / `3 pts` | **Nguyễn Duy Bảo** | `23/02 → 23/02` | **6h** | `PEAK-25`, `PEAK-28` | Demo chạy mượt trọn 7 bước không lỗi; 4 thành viên giải thích rõ phần code của mình. |
