# Nghiên cứu Kỹ thuật Odoo, AI & Kế hoạch POC (Technical Research & POC)

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch`), Lâm Chí Vĩ (`@lamchivi`)
- **Người đóng góp (Contributors):** Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`)
- **Ngày cập nhật:** `21/12/2026` *(cập nhật đồng bộ tham chiếu `PEAK-29` cho `POC-04` prototype, Snapshot Pricing `BR-15` & `ir.access` của Odoo `20.0`)*
- **Trạng thái tài liệu:** `Updated Post-D6 (Synced)` *(`POC-01`, `POC-02` đã chạy PASS trên Docker ngày `16/12/2026`; `POC-03`, `POC-04`, `POC-05` giữ hạn tới cuối Sprint 1 `22/12/2026`)*
- **Nguyên tắc kiểm chứng (Buổi 3 Slide 12, 14, 28):** Phân tách rõ thông tin **đã kiểm chứng từ tài liệu chính thức** (`odoo.com`, `ai.google.dev`) với các giả định **chưa chạy thử trên instance địa phương** (`Pending Verification`).

---

## 1. Nghiên cứu Kỹ thuật Odoo Community (Buổi 3 Slide 12)

### 1.1. Danh sách App Community sử dụng & Mô hình Dữ liệu Liên quan

| App Community (`depends`) | Model gốc đã kiểm chứng trên tài liệu Odoo | Vai trò trong `peak_fleet_ai` & Điểm mở rộng dự kiến | Trạng thái kiểm chứng |
| :--- | :--- | :--- | :--- |
| `fleet` | `fleet.vehicle`, `fleet.vehicle.log.contract`, `fleet.vehicle.log.services`, `fleet.vehicle.assignation_log` | Lưu hồ sơ xe, Odometer, hợp đồng đăng kiểm/bảo hiểm, chi phí dịch vụ xe. Mở rộng (`_inherit fleet.vehicle`): phân hạng loại xe (`4/7/16/29/45` chỗ), định mức `Lít/100km`, ngưỡng km bảo dưỡng, cờ trạng thái khóa bảo dưỡng. | **Đã kiểm chứng trên container `Odoo 20.0-20261203` (`POC-01`):** có sẵn `seats`, `odometer`, `fuel_type` |
| `hr_fleet` | Kế thừa `fleet.vehicle` (`driver_employee_id`) | Cầu nối gắn `fleet.vehicle` trực tiếp với `hr.employee` (tài xế) thay vì chỉ `res.partner`, phục vụ đồng bộ nghỉ phép & phiếu chi tài xế. | **Đã kiểm chứng (`POC-01`):** module cài sạch & `fleet.vehicle.driver_employee_id` (`hr.employee`) tồn tại |
| `hr` & `hr_holidays` | `hr.employee`, `hr.leave` | Lưu thông tin tài xế (mở rộng hạng bằng lái, hạn bằng lái) và đọc lịch nghỉ phép đã duyệt để chặn gán trùng lịch. | **Đã kiểm chứng cài sạch (`POC-01`)** · Chờ test rule `hr.leave` ở `PEAK-12` |
| `maintenance` | `maintenance.request`, `maintenance.equipment` | Mở phiếu yêu cầu sửa chữa/bảo dưỡng khi xe hỏng (`reassign_trip`) hoặc tới mốc km; dùng để khóa xe khỏi điều phối khi phiếu chưa đóng. | **Đã kiểm chứng thực tế trên UI, model & view XML `Odoo 20.0` (`POC-01`):** Python model để `equipment_id.required=False` nhưng XML view `maintenance.hr_equipment_request_view_form` ép `required="1"`, và **chưa có `vehicle_id`** → `maintenance_ext.py` + XML view kế thừa phải thêm `vehicle_id` và chỉnh `required="not vehicle_id"` |
| `hr_expense` | `hr.expense` | Ghi nhận phiếu chi xăng dầu, cầu đường đính kèm ảnh hóa đơn gốc từ tài xế; mở rộng thêm `trip_id` và `is_full_tank`. | **Đã kiểm chứng (`POC-02`):** tạo, `action_submit()` & `action_approve()` sạch không `UserError`; bắt buộc có `product_id` (`can_be_expensed=True`) |
| `crm` & `sale_management` | `crm.lead`, `sale.order`, `sale.order.line` | Lưu Lead sau khi AI thu thập đủ thông tin; sinh Báo giá nháp gắn `route_pricing_id` + **snapshot đơn giá/định mức (`BR-15`)**, ghi nhận cọc & kiểm tra `Quota` giữ chỗ (`BR-14`) trước khi tạo `fleet.trip`. | **Đã đối chiếu thực tế quy trình Standard trên `localhost:8069`:** mặc định `Sales` cho `Confirm` nhiều đơn trùng mà chưa kiểm tra `Fleet` → `sale_crm_ext.py` xử lý kiểm tra `Quota`, snapshot giá & `confirmed_deposit_at` |
| `account` & `mail` | `account.move`, `mail.activity`, `mail.thread` | Ghi nhận chứng từ thanh toán quyết toán & gửi email/activity nhắc việc Handover, đăng kiểm. | **Đã kiểm chứng cài sạch (`POC-01`)** · Chờ test SMTP & quyết toán ở `PEAK-17`/`PEAK-21` |

### 1.2. Các Custom Models nhóm thiết kế thêm (`_name`)
- `fleet.route.pricing`: Bảng giá chuẩn theo tuyến/loại xe (`base_price`, `included_km`, `included_hours`, `extra_km_price`, `extra_hour_price`, `holiday_rate`, `night_rate`, `deposit_percent`, `toll_note`), cung cấp hàm xuất dict snapshot (`BR-15`).
- `fleet.trip`: Thực thể trung tâm điều phối (`name`, `sale_order_id`, `route_pricing_id`, `confirmed_deposit_at`, `partner_id`, `vehicle_id`, `driver_employee_id`, `start_datetime`, `end_datetime`, `trip_type` 1/2 chiều, `empty_return_available`, **các trường Snapshot Pricing `BR-15`**: `contract_price`, `included_km`, `included_hours`, `extra_km_price`, `extra_hour_price`, `holiday_rate`, `night_rate`, `deposit_percent`, `pricing_snapshot_at`, cùng `referral_mode`, `referrer_id`, `commission_rate`, `deposit_amount`, `refund_amount`, `cash_collected`, `cash_reconciled`, `start_odometer`, `end_odometer`, `state`).
- `fleet.trip.checklist`: Danh sách kiểm tra giao/nhận xe (tình trạng kỹ thuật + ảnh đính kèm).
- `fleet.ai.session` & `fleet.ai.message`: Quản lý ngữ cảnh phiên chat, trạng thái Handover và audit log các lượt gọi Tool.

### 1.3. Kiểm chứng & Lựa chọn Phiên bản Odoo (`20.0` Community — Xác thực qua POC)
- **Nguyên tắc từ Mentor (D4–D5):** Mentor cho phép nhóm tự lựa chọn **`Odoo 20.0`** hoặc **`Odoo 19.0`**, nhưng **nhóm bắt buộc phải tự kiểm chứng khả thi bằng POC thực tế trước khi chốt** (fallback về `Odoo 19.0` nếu `Odoo 20.0` gặp lỗi tương thích).
- **Kết quả thực thi Docker & POC đến `16/12/2026` (xem log chi tiết tại [poc-01-02-evidence.md](poc-01-02-evidence.md)):**
  - Nhóm đã dựng `docker-compose.yml` (`odoo:20` = **`Odoo 20.0-20261203`**, `postgres:16-alpine`, Python sẵn **`requests 2.31.0`**) và tạo khung skeleton `odoo_addons/peak_fleet_ai/` (`__init__.py`, `__manifest__.py`).
  - Đã chạy **`POC-01`** (cài sạch `88 modules` exit code `0`, `driver_employee_id` tồn tại trên `fleet.vehicle`) và **`POC-02`** (tạo & duyệt `hr.expense` cơ bản không `UserError`). Kết quả này mới xác nhận **phần khung cài đặt & expense cơ bản** chạy được trên `Odoo 20.0-20261203`; quyết định chốt bản cuối cùng của cả kiến trúc vẫn chờ hoàn tất kiểm chứng **`POC-04`** (atomic lock cho `Quota` + `fleet.trip`), `hr_holidays`, `sale_management`, và `maintenance.request` custom view/quyền ở Sprint 1 (`S06–S07`, hạn `22/12`).
  - **Trạng thái code module:** Hiện `peak_fleet_ai/` mới là skeleton; toàn bộ `BR-14`, `Quota`, `maintenance_ext`, `hr.expense` mở rộng và `gemini_client.py` mới ở mức thiết kế tài liệu (`PEAK-11..18`).

---

## 2. Nghiên cứu Tích hợp AI & Chatbot (Buổi 3 Slide 13)

### 2.1. Năng lực Gemini API & Giao thức REST (0đ Free Tier)
Theo tài liệu chính thức `ai.google.dev/gemini-api/docs` (cập nhật kiểm chứng `15–16/12/2026`):
- **Model & Endpoint mục tiêu (Giả thuyết chờ `POC-03` & `POC-05` xác thực trên tài khoản nhóm):** Theo tài liệu tham khảo `ai.google.dev/gemini-api/docs`, nhóm chuyển cấu hình mục tiêu sang **`gemini-3.5-flash-lite`** (`Free Tier` miễn phí Input Text/Ảnh/PDF và Output, thay cho `gemini-2.5-flash` đã bị đánh dấu deprecated) qua `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent` (đọc tên model từ biến môi trường `AI_MODEL` trong `.env`). Việc có tên trong `.env.example` chưa chứng minh endpoint/quota chạy ổn trên API key của nhóm — cần kiểm chứng qua `POC-03` & `POC-05` tại `PEAK-14`. Dùng thư viện `requests` (`2.31.0` có sẵn trong `odoo:20`) để không kéo thêm dependency ngoài.
- **3 cơ chế sử dụng & lưu ý kỹ thuật trong dự án:**
  1. **Function Calling (`tools[].function_declarations`) & `thought_signature`:** Khai báo schema OpenAPI 3.0 cho **11 công cụ** (Khách đặt xe, Điều phối & Đổi xe, **Chatbot Tài xế** hỏi lịch/báo sự cố/checklist và Vision). Theo tài liệu REST API của `gemini-3.5-flash-lite`, phản hồi `functionCall` có thể trả kèm **`thought_signature`** (kể cả khi gọi 1 hoặc nhiều tool song song/tuần tự). Vì vậy `fleet.ai.message` dự kiến lưu cấu trúc JSON nguyên bản của các `model` parts (`model_parts_json`, không giả định 1 cột text đơn lẻ đủ cho mọi chuỗi tool call) để gửi lại chính xác ở lượt `functionResponse`, đồng thời xem lịch sử lưu trữ là dữ liệu **untrusted** khi đọc lại (server luôn kiểm tra lại quyền `env.user` & validation trước khi thực thi tool). Cấu trúc payload thật sẽ được kiểm chứng trong `POC-05`.
  2. **Multimodal Vision (`contents.parts[].inline_data`):** Nhận ảnh JPEG/PNG dạng Base64 (đồng hồ Odometer & hóa đơn xăng/BOT) kèm `generationConfig.responseMimeType = "application/json"` và `responseSchema` để ép xuất JSON đúng cấu trúc.
  3. **Safety & Prompt Design:** System prompt ràng buộc AI **không được tự bịa giá hoặc khẳng định còn xe khi chưa gọi tool**, luôn yêu cầu xác nhận trước hành động ghi.

### 2.2. Phân ranh giới: Việc gì cần LLM vs Việc gì chạy bằng Python/Odoo cố định

| Tác vụ | Dùng LLM (Gemini) | Dùng Python / Odoo ORM cố định | Lý do kỹ thuật |
| :--- | :---: | :---: | :--- |
| Hiểu ý định câu hỏi đặt xe tự do, trả lời tự nhiên, nhận diện cảm xúc bức xúc | ✅ | — | Ngôn ngữ khách đa dạng, không cố định theo menu số. |
| **Tài xế chat trực tiếp (`Driver Chat`):** hỏi lịch chạy, tiền thu hộ, làm checklist bằng ngôn ngữ tự nhiên & báo sự cố/kẹt xe giữa đường | ✅ *(ý định + bóc tách)* | ✅ *(lọc `ir.access` + tạo activity)* | Tài xế đang di chuyển ngại gõ nhiều form; AI chuyển câu nói tự nhiên thành tham số gọi tool đúng chuẩn. |
| **Điều phối / Sales / Quản lý chat Copilot nội bộ:** hỏi nhanh xe trống, xe chiều về, tổng tiền mặt tài xế đang giữ | ✅ *(diễn giải câu hỏi)* | ✅ *(truy vấn ORM thật)* | Giảm thao tác lọc nhiều màn hình nhưng số liệu luôn lấy trực tiếp từ DB Odoo. |
| Chọn nhánh gợi ý xe lớn hơn hoặc giờ lân cận khi hết xe | ✅ *(điều phối gọi tool)* | ✅ *(dữ liệu thật)* | LLM suy luận phương án thay thế từ kết quả tool trả về. |
| Bóc tách số km & tiền từ ảnh công-tơ-mét, hóa đơn xăng | ✅ *(Gemini Vision)* | ✅ *(validate ngưỡng)* | Ảnh hóa đơn VN đa dạng mẫu; code chặn `km_mới < km_cũ`. |
| Tính giá tuyến, phụ phí vượt km/giờ, hoàn/phạt cọc, hoa hồng bắn cuốc | ❌ | ✅ | Tuyệt đối không để LLM làm toán tiền bạc; công thức cố định 100%. |
| Chặn trùng lịch xe/tài xế, kiểm tra nghỉ phép, khóa xe bảo dưỡng, lock DB | ❌ | ✅ | Ràng buộc toàn vẹn dữ liệu phải nằm ở `@api.constrains` & PostgreSQL lock. |
| Cảnh báo đăng kiểm/bảo dưỡng & tính `Lít/100km` bất thường | ❌ | ✅ | Chạy định kỳ bằng `ir.cron` và công thức định lượng ổn định. |

### 2.3. Rủi ro AI & Cách kiểm soát
- **Giới hạn Free Tier (RPM/RPD) & Độ trễ:** Thiết lập `timeout` HTTP (`15–20s`), lưu cache kết quả trong phiên và chuẩn bị **mock data khi chạy test tự động** để không đốt quota.
- **Quyền riêng tư (Note Slide 28 Buổi 1):** Dữ liệu gửi qua Gemini Free Tier có thể được Google dùng cải thiện mô hình → chỉ gửi tên tuyến, khung giờ, ảnh chứng từ test; không gửi dữ liệu thật nhạy cảm hay thông tin tài khoản/API key.
- **Lỗi ảo giác / JSON hỏng / ảnh mờ:** Luôn parse & validate schema bằng Python; khi lỗi hoặc ảnh không rõ, hiển thị ngay **form nhập tay dự phòng** hoặc chuyển Human Handover.

---

## 3. Kế hoạch Kiểm chứng Khả thi Kỹ thuật — POC Plan (Buổi 3 Slide 14)

> **Lưu ý hiện trạng (`18/12/2026`):** Nhóm đã dựng `docker-compose.yml` + khung `odoo_addons/peak_fleet_ai/` và hoàn tất chạy thật **`POC-01` & `POC-02`** trên container **`Odoo 20.0-20261203`**. Các bài **`POC-03`, `POC-04`, `POC-05`** giữ trạng thái **`Pending`** với hạn hoàn thành tới cuối Sprint 1 (`22/12/2026`, thuộc `PEAK-12`, `PEAK-14` & `PEAK-29`).

| Mã POC | Giả định / Câu hỏi kỹ thuật chưa chắc chắn | Giả thuyết (Hypothesis) | Thử nghiệm (Experiment) | Bằng chứng thu được / Cần thu | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `POC-01` | Tập hợp `depends` (`fleet`, `hr_fleet`, `maintenance`, `hr`, `hr_holidays`, `hr_expense`, `crm`, `sale_management`, `account`, `mail`) cài đặt có trơn tru và `hr_fleet` có sẵn `driver_employee_id` trên `Odoo 20.0 Community` không? | Toàn bộ thuộc Odoo 20.0 Community chuẩn và cài được bằng 1 lệnh `-i peak_fleet_ai` trên Docker. | Dựng `docker-compose.yml` (`odoo:20`), cài module skeleton `peak_fleet_ai` và inspect field/view trên `odoo shell` + UI `localhost:8069`. | **Evidence note & raw log ([poc-01-02-raw.txt](poc-01-02-raw.txt)):** `-i` & `-u peak_fleet_ai` exit code `0` (`88 modules`, 0 error); `driver_employee_id` = `hr.employee`; **phát hiện thêm** `maintenance.request` chưa có `vehicle_id` và XML view `maintenance.hr_equipment_request_view_form` đang ép `equipment_id` `required="1"`. | **PASS (16/12/2026)** |
| `POC-02` | Tạo và duyệt `hr.expense` từ code cho tài xế có bị vướng cấu hình kế toán (journal/chart of accounts) khi chưa thiết lập công ty kế toán sâu không? | Tạo được `hr.expense` trạng thái nháp/submitted gắn `employee_id` & ảnh đính kèm ở bản Community mặc định. | Chạy script `odoo shell` tạo `hr.expense`, gọi `action_submit()` & `action_approve()` trên DB `odoo_peak`. | **Đã chạy `16/12`:** `create -> action_submit() -> action_approve()` đều thành công không lỗi `UserError`; lưu ý bắt buộc truyền `product_id` (`can_be_expensed=True`). | **PASS (16/12/2026)** |
| `POC-03` | `gemini-3.5-flash-lite` Vision có đọc chính xác số km trên ảnh đồng hồ công-tơ-mét (chụp ban đêm/hơi nghiêng) và hóa đơn xăng VN không? | Đọc tốt với ảnh rõ, nhưng dễ nhầm với ảnh mờ/lóa đèn; cần bước xác nhận 1 chạm + nhập tay dự phòng. | Test 10 ảnh mẫu (5 ảnh rõ, 5 ảnh mờ/thiếu sáng) gửi qua REST endpoint `inline_data` + `responseSchema` (nằm trong `PEAK-14`). | Bảng tỷ lệ đọc đúng số km/tiền & thời gian phản hồi thực tế. | **Pending (S06–S07, hạn 22/12)** |
| `POC-04` | Cơ chế khóa nguyên tử PostgreSQL (`lock cấp hạng xe` khi `Sales` xác nhận `Quota` cọc + `SELECT ... FOR UPDATE NOWAIT` khi gán xe `fleet.trip`) có chặn được 2 request đồng thời trên `Odoo 20` và đảm bảo rollback sạch không? Ngoài ra hành vi `hr_holidays` (`hr.leave` timezone/date) & `sale_management` có tương thích hoàn toàn không? | Giao dịch đến sau sẽ bị từ chối hoặc chờ tính lại `Quota` sạch sẽ, không để trạng thái dở dang; `hr.leave` & `sale.order` tương thích logic dự kiến. | Đã chạy `TestPoc04ConcurrencyAndCompat` (`--test-enable` pass `15/15`) & script 2-thread `run_poc_04.py` (`odoo shell` exit code `0`): (1) `FOR UPDATE NOWAIT` trên `fleet.trip` từ chối thread 2 sau `34.23 ms` (đã vá `with self.env.cr.savepoint():` trong `fleet_trip.py` để tránh `InFailedSqlTransaction`); (2) phát hiện Odoo 20 dùng `REPEATABLE READ`, tách `lock_cr` gọi `pg_advisory_xact_lock` trước `biz_cr` giúp `2` đơn tranh `1` suất cuối chỉ cho `1` đơn thắng (`confirmed_trips=2`, đơn còn lại rollback sạch); (3) `hr.leave` VN tz & `sale.order`/`maintenance.request` tương thích chuẩn. Xem [poc-04-and-s07-summary.md](poc-04-and-s07-summary.md). | Đúng 1 giao dịch thành công, giao dịch còn lại báo xung đột và rollback sạch; chốt tổng hợp `POC-01..05`. | **PASS (`21/12/2026`)** |
| `POC-05` | Thời gian phản hồi chuỗi 1 lượt chat gọi 2 Tool + giữ `thought_signature` trên `gemini-3.5-flash-lite` Free Tier có giữ được `< 8–10s` không làm treo UI? | Thời gian tổng dưới 10s; nếu vượt `timeout=15s` hoặc thiếu `thought_signature` fallback hoạt động sạch. | Đo thời gian thực tế 10 lượt hội thoại mẫu kèm 1 lượt giả lập ngắt mạng / key sai (nằm trong `PEAK-14`). | Log latency trung bình & kiểm chứng fallback không văng lỗi 500 trên UI Odoo. | **Pending (S06–S07, hạn 22/12)** |
