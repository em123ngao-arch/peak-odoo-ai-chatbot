# Đối chiếu Quy trình Odoo 20.0 Standard vs Nghiệp vụ PEAK (`CRM → Sales → Fleet → Maintenance → Expenses`)

- **Phiên bản kiểm chứng:** Odoo `20.0` Community (`odoo:20`, `20.0-20261203`)
- **Mục tiêu:** Ghi nhận kết quả chạy thử quy trình mặc định trên Docker Odoo `20.0` và chỉ rõ các khoảng trống nghiệp vụ mà module `peak_fleet_ai` cần mở rộng.

| Chặng | Module Standard Odoo `20.0` | Mặc định Odoo đã có | Khoảng trống so với Nghiệp vụ PEAK | Hướng mở rộng trong `peak_fleet_ai` |
| :--- | :--- | :--- | :--- | :--- |
| 1. Tiếp nhận & Báo giá | `crm`, `sale_management` | Tạo `crm.lead`, `sale.order`, xác nhận đơn hàng & mẫu in PDF cơ bản | Chưa có Chatbot AI 24/7 tự báo giá theo tuyến/hạng xe; Sales xác nhận đơn chưa khóa `Quota` theo hạng xe (`BR-14`) và chưa lưu Snapshot giá chuyến (`BR-15`) | `PEAK-15`, `PEAK-16`, `PEAK-17`, `fleet.route.pricing` (`PEAK-11`) |
| 2. Điều phối xe & Tài xế | `fleet`, `hr`, `hr_holidays` | Quản lý danh sách xe, hợp đồng xe, nhân viên, ngày nghỉ phép | Chưa có model `fleet.trip` chuyên dụng theo giờ/tuyến, chưa có khóa trùng lịch (đệm 60p, xuyên đêm, `hr.leave` timezone, `FOR UPDATE NOWAIT`), chưa có xe tiện chuyến chiều về & bắn cuốc | `PEAK-12` (`fleet.trip`), `PEAK-30` (Calendar/Kanban), `PEAK-18` (bắn cuốc & `reassign_trip`) |
| 3. Bảo dưỡng & Đăng kiểm | `maintenance` | Phiếu bảo dưỡng `maintenance.request` gắn với `equipment_id` | `maintenance.request` mặc định **thiếu `vehicle_id`** và view XML ép `equipment_id required="1"`, chưa tự chặn xe trên lịch điều phối khi xe đang bảo dưỡng | `PEAK-18` (`maintenance_ext.py`: thêm `vehicle_id` + `required="not vehicle_id"`, giữ nguyên luồng `equipment_id` chuẩn) |
| 4. Tài xế & Chi phí | `hr_expense` | Tạo phiếu chi cơ bản, đính kèm hóa đơn, duyệt chi | Chưa có Chatbot Tài xế + Vision đọc Odometer/hóa đơn xăng (`gemini_client.py`), chưa gắn `trip_id` & `is_full_tank` để phát hiện gian lận xăng, chưa có `write()` guard theo field cho Tài xế | `PEAK-13` (`ir.access.csv` + `write()` guard), `PEAK-14` (`gemini_client.py`), `PEAK-19`, `PEAK-20` |
| 5. Quyết toán | `account` | Ghi nhận bút toán/hóa đơn chuẩn | Chưa tự động tính phụ phí vượt km/giờ, hoa hồng bắn cuốc, đối soát tiền mặt thu hộ trừ ứng xăng/BOT ra Lãi ròng từng chuyến | `PEAK-31`, `PEAK-21` |
