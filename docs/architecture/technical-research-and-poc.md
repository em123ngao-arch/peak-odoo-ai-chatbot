# Nghiên cứu Kỹ thuật Odoo, AI & Kế hoạch POC (Technical Research & POC)

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch`), Lâm Chí Vĩ (`@lamchivi`)
- **Người đóng góp (Contributors):** Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Reviewer nội bộ:** Đỗ Ngọc Phát (`@dongocphat007-ctrl`)
- **Ngày cập nhật:** `14/12/2026` *(cập nhật chốt Odoo 20.0 + Gemini 2.5 Flash & Driver Chat theo góp ý D4)*
- **Trạng thái tài liệu:** `Ready for mentor review` *(các bài test `POC-01..05` sẵn sàng chạy ở Buổi 5 `15/12/2026`)*
- **Nguyên tắc kiểm chứng (Buổi 3 Slide 12, 14, 28):** Phân tách rõ thông tin **đã kiểm chứng từ tài liệu chính thức** (`odoo.com`, `ai.google.dev`) với các giả định **chưa chạy thử trên instance địa phương** (`Pending Verification`).

---

## 1. Nghiên cứu Kỹ thuật Odoo Community (Buổi 3 Slide 12)

### 1.1. Danh sách App Community sử dụng & Mô hình Dữ liệu Liên quan

| App Community (`depends`) | Model gốc đã kiểm chứng trên tài liệu Odoo | Vai trò trong `peak_fleet_ai` & Điểm mở rộng dự kiến | Trạng thái kiểm chứng |
| :--- | :--- | :--- | :--- |
| `fleet` | `fleet.vehicle`, `fleet.vehicle.log.contract`, `fleet.vehicle.log.services`, `fleet.vehicle.assignation_log` | Lưu hồ sơ xe, Odometer, hợp đồng đăng kiểm/bảo hiểm, chi phí dịch vụ xe. Mặc định `driver_id` trên `fleet.vehicle` trỏ tới `res.partner`. Mở rộng (`_inherit fleet.vehicle`): số chỗ, định mức `Lít/100km`, ngưỡng km bảo dưỡng, cờ trạng thái khóa bảo dưỡng. | Đã đối chiếu docs `odoo.com` · Chờ kiểm chứng field chi tiết trên container nhóm |
| `hr_fleet` | Kế thừa `fleet.vehicle` (`driver_employee_id`) | Cầu nối gắn `fleet.vehicle` trực tiếp với `hr.employee` (tài xế) thay vì chỉ `res.partner`, phục vụ đồng bộ nghỉ phép & phiếu chi tài xế. | Đã đối chiếu docs `odoo.com` · Chờ POC xác nhận tồn tại & cài đặt trên bản Odoo nhóm |
| `hr` & `hr_holidays` | `hr.employee`, `hr.leave` | Lưu thông tin tài xế (mở rộng hạng bằng lái, hạn bằng lái) và đọc lịch nghỉ phép đã duyệt để chặn gán trùng lịch. | Đã đối chiếu docs `odoo.com` · Chờ kiểm chứng |
| `maintenance` | `maintenance.request`, `maintenance.equipment` | Mở phiếu yêu cầu sửa chữa/bảo dưỡng khi xe hỏng (`reassign_trip`) hoặc tới mốc km; dùng để khóa xe khỏi điều phối khi phiếu chưa đóng. | Đã đối chiếu docs `odoo.com` · Chờ test liên kết trực tiếp `vehicle_id` ↔ `maintenance.request` |
| `hr_expense` | `hr.expense` | Ghi nhận phiếu chi xăng dầu, cầu đường đính kèm ảnh hóa đơn gốc từ tài xế; mở rộng thêm `trip_id` và `is_full_tank`. | Đã đối chiếu docs `odoo.com` · Chờ POC kiểm tra quyền kế toán tối thiểu |
| `crm` & `sale_management` | `crm.lead`, `sale.order`, `sale.order.line` | Lưu Lead sau khi AI thu thập đủ thông tin; sinh Báo giá nháp gắn bảng giá tuyến, ghi nhận cọc & liên kết tạo `fleet.trip`. | Đã đối chiếu docs `odoo.com` · Chờ kiểm chứng |
| `account` & `mail` | `account.move`, `mail.activity`, `mail.thread` | Ghi nhận chứng từ thanh toán quyết toán & gửi email/activity nhắc việc Handover, đăng kiểm. | Đã đối chiếu docs `odoo.com` · Chờ kiểm chứng |

### 1.2. Các Custom Models nhóm thiết kế thêm (`_name`)
- `fleet.route.pricing`: Bảng giá chuẩn theo tuyến/loại xe (`base_price`, `included_km`, `included_hours`, `extra_km_price`, `extra_hour_price`, `holiday_rate`, `night_rate`, `deposit_percent`, `toll_note`).
- `fleet.trip`: Thực thể trung tâm điều phối (`name`, `sale_order_id`, `partner_id`, `vehicle_id`, `driver_employee_id`, `start_datetime`, `end_datetime`, `trip_type` 1/2 chiều, `empty_return_available`, `referral_mode`, `referrer_id`, `commission_rate`, `deposit_amount`, `refund_amount`, `cash_collected`, `cash_reconciled`, `start_odometer`, `end_odometer`, `state`).
- `fleet.trip.checklist`: Danh sách kiểm tra giao/nhận xe (tình trạng kỹ thuật + ảnh đính kèm).
- `fleet.ai.session` & `fleet.ai.message`: Quản lý ngữ cảnh phiên chat, trạng thái Handover và audit log các lượt gọi Tool.

### 1.3. Chốt Phiên bản Odoo (`20.0` Community — Quyết định tại Buổi D4)
- **Quyết định chính thức:** Tại buổi Review D4 (`10/12/2026`), Mentor đã thống nhất cho nhóm PEAK sử dụng **`Odoo 20.0` Community** (`docker tag: odoo:20`, `postgres:16-alpine`), thay cho mức baseline tham khảo `Odoo 19` ghi trên Slide 7 & 28 của Buổi 3.
- **Hiện trạng Docker cục bộ (đã kiểm tra ngày `10/12/2026`):** Máy Leader đã có sẵn image `odoo:20` (`3.59 GB`) và `postgres:16-alpine` (`420 MB`), sẵn sàng dựng `docker-compose.yml` và chạy `POC-01`–`POC-05` ngay khi bắt đầu Buổi 5 (`15/12/2026`).

---

## 2. Nghiên cứu Tích hợp AI & Chatbot (Buổi 3 Slide 13)

### 2.1. Năng lực Gemini API & Giao thức REST (0đ Free Tier)
Theo tài liệu chính thức `ai.google.dev/gemini-api/docs`:
- **Model & Endpoint mục tiêu:** `gemini-2.5-flash` qua `POST https://generativelanguage.googleapis.com/v1beta/models/gemini-2.5-flash:generateContent`. Dùng thư viện `requests` (có sẵn trong Odoo Python runtime) để tránh kéo thêm dependency cài đặt phức tạp trên máy 4 thành viên.
- **3 cơ chế sử dụng trong dự án:**
  1. **Function Calling (`tools[].function_declarations`):** Khai báo schema OpenAPI 3.0 cho **11 công cụ** (Khách đặt xe, Điều phối & Đổi xe, **Chatbot Tài xế** hỏi lịch/báo sự cố/checklist và Vision); Gemini chỉ đề xuất `functionCall` + `arguments`, phía server Odoo thực thi bằng ORM và trả kết quả về để AI tổng hợp câu trả lời.
  2. **Multimodal Vision (`contents.parts[].inline_data`):** Nhận ảnh JPEG/PNG dạng Base64 (đồng hồ Odometer & hóa đơn xăng/BOT) kèm `generationConfig.responseMimeType = "application/json"` và `responseSchema` để ép xuất JSON đúng cấu trúc.
  3. **Safety & Prompt Design:** System prompt ràng buộc AI **không được tự bịa giá hoặc khẳng định còn xe khi chưa gọi tool**, luôn yêu cầu xác nhận trước hành động ghi.

### 2.2. Phân ranh giới: Việc gì cần LLM vs Việc gì chạy bằng Python/Odoo cố định

| Tác vụ | Dùng LLM (Gemini) | Dùng Python / Odoo ORM cố định | Lý do kỹ thuật |
| :--- | :---: | :---: | :--- |
| Hiểu ý định câu hỏi đặt xe tự do, trả lời tự nhiên, nhận diện cảm xúc bức xúc | ✅ | — | Ngôn ngữ khách đa dạng, không cố định theo menu số. |
| **Tài xế chat trực tiếp (`Driver Chat`):** hỏi lịch chạy, tiền thu hộ, làm checklist bằng ngôn ngữ tự nhiên & báo sự cố/kẹt xe giữa đường | ✅ *(ý định + bóc tách)* | ✅ *(lọc `ir.rule` + tạo activity)* | Tài xế đang di chuyển ngại gõ nhiều form; AI chuyển câu nói tự nhiên thành tham số gọi tool đúng chuẩn. |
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

> **Lưu ý trung thực:** Hiện tại máy phát triển đã tải sẵn image `odoo:20` và `postgres:16-alpine`, nhưng thư mục `odoo_addons/` chưa chứa code và chưa dựng `docker-compose.yml` cho module `peak_fleet_ai`. Toàn bộ các giả định kỹ thuật bên dưới được ghi nhận rõ ở trạng thái **`Pending (S5)`**, không đánh dấu đã xác nhận khi chưa có bằng chứng chạy thật.

| Mã POC | Giả định / Câu hỏi kỹ thuật chưa chắc chắn | Giả thuyết (Hypothesis) | Thử nghiệm (Experiment S4–S5) | Bằng chứng cần thu | Trạng thái |
| :--- | :--- | :--- | :--- | :--- | :---: |
| `POC-01` | Tập hợp `depends` (`fleet`, `hr_fleet`, `maintenance`, `hr`, `hr_holidays`, `hr_expense`, `crm`, `sale_management`, `account`, `mail`) cài đặt có trơn tru và `hr_fleet` có sẵn `driver_employee_id` trên `Odoo 20.0 Community` không? | Toàn bộ thuộc Odoo 20.0 Community chuẩn và cài được bằng 1 lệnh `-i peak_fleet_ai` trên Docker. | Dựng `docker-compose.yml` (`odoo:20`), cài module skeleton chứa `__manifest__.py` tối thiểu (`name`, `version`, `depends`, `license`, `installable: True`) và đọc definition field trên shell Odoo. | Log terminal cài sạch exit code `0` & kết quả inspect `fleet.vehicle._fields`. | **Pending (S5)** |
| `POC-02` | Tạo và duyệt `hr.expense` từ code cho tài xế có bị vướng cấu hình kế toán (journal/chart of accounts) khi chưa thiết lập công ty kế toán sâu không? | Tạo được `hr.expense` trạng thái nháp/submitted gắn `employee_id` & ảnh đính kèm ở bản Community mặc định. | Chạy script test ORM tạo `hr.expense` trên DB vừa cài `peak_fleet_ai`. | Tạo & đọc lại bản ghi `hr.expense` thành công không lỗi `UserError`. | **Pending (S5)** |
| `POC-03` | `gemini-2.5-flash` Vision có đọc chính xác số km trên ảnh đồng hồ công-tơ-mét (chụp ban đêm/hơi nghiêng) và hóa đơn xăng VN không? | Đọc tốt với ảnh rõ, nhưng dễ nhầm với ảnh mờ/lóa đèn; cần bước xác nhận 1 chạm + nhập tay dự phòng. | Test 10 ảnh mẫu (5 ảnh rõ, 5 ảnh mờ/thiếu sáng) gửi qua REST endpoint `inline_data` + `responseSchema`. | Bảng tỷ lệ đọc đúng số km/tiền & thời gian phản hồi thực tế. | **Pending (S5)** |
| `POC-04` | Cơ chế `SELECT ... FOR UPDATE NOWAIT` trong `action_confirm` trên `fleet.trip` có chặn được 2 request gán trùng 1 xe cùng lúc trong Odoo PostgreSQL không? | Giao dịch đến sau sẽ bị PostgreSQL từ chối và module bắt lỗi trả về `UserError` rõ ràng cho người dùng. | Dùng 2 thread Python/HTTP gọi xác nhận 2 chuyến cùng 1 xe trùng giờ đồng thời. | Đúng 1 chuyến `Confirmed`, chuyến còn lại nhận thông báo xung đột. | **Pending (S5)** |
| `POC-05` | Thời gian phản hồi chuỗi 1 lượt chat gọi 2 Tool (`check_vehicle_availability` + `get_route_price`) với Gemini Free Tier có giữ được `< 8–10s` không làm treo UI? | Thời gian tổng dưới 10s; nếu vượt `timeout=15s` fallback hoạt động sạch. | Đo thời gian thực tế 10 lượt hội thoại mẫu kèm 1 lượt giả lập ngắt mạng / key sai. | Log latency trung bình & kiểm chứng fallback không văng lỗi 500 trên UI Odoo. | **Pending (S5)** |
