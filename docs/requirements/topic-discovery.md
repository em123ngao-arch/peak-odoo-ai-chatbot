# Project Brief & Khảo sát Chọn Đề tài — `PEAK Fleet & Transport AI`

- **Tác giả (Author):** Đỗ Ngọc Phát (`@dongocphat007-ctrl` — Business & Product)
- **Người đóng góp (Contributors):** Nguyễn Duy Bảo (`@em123ngao-arch`)
- **Reviewer nội bộ:** Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Ngày cập nhật:** `12/12/2026` *(cập nhật chốt Odoo 20.0, Gemini 2.5 Flash & Chatbot Tài xế theo góp ý D4)*
- **Trạng thái tài liệu:** `Internal Review` *(chờ rà soát cuối trước khi chuyển `Ready for mentor review`)*

---

## 1. Project Brief (Tóm tắt Dự án — Buổi 3 Slide 8)

- **Tên sản phẩm / Module:** **`PEAK Fleet & Transport AI`** (`odoo_addons/peak_fleet_ai/`)
- **Lĩnh vực nghiệp vụ:** Quản lý Điều hành Nhà xe Dịch vụ & Đội xe Vận tải Hợp đồng (4–45 chỗ) trên nền **Odoo Community** (Open Source).
- **Đối tượng phục vụ (Target Users):**
  - **Doanh nghiệp mục tiêu:** Các nhà xe dịch vụ du lịch / xe hợp đồng quy mô vừa và nhỏ (~5–50 đầu xe), hợp tác xã/đội xe liên kết thường xuyên chia sẻ cuốc xe ("bắn cuốc").
  - **5 vai trò thao tác trực tiếp:** Khách hàng thuê xe, Nhân viên Sales / Tổng đài, Điều phối viên (Dispatcher), Tài xế, Quản lý Nhà xe / Kế toán.
- **Vấn đề cốt lõi cần giải quyết (Business Problem):**
  1. **Thất thoát & chậm trễ tiếp khách:** Khách hỏi thuê xe ngoài giờ không có người trực tra lịch xe trống và bảng giá gói → mất khách; hoặc nhân viên báo nhầm xe đang bận/đang bảo dưỡng.
  2. **Rủi ro vận hành khi điều phối thủ công:** Điều phối viên dò lịch bằng Excel/Zalo dễ xếp trùng xe (nhất là chuyến nhiều ngày qua đêm hoặc không chừa thời gian quay đầu dọn xe), gán nhầm tài xế đang nghỉ phép/hết bằng lái, hoặc xe quá hạn đăng kiểm. Khi xe hỏng giữa đường, tìm xe thay thế rất chậm.
  3. **Lãng phí chiều về & sai sót "bắn cuốc":** Xe chạy 1 chiều xong phải quay đầu rỗng tốn xăng; việc ghi nhận bạn bè/CTV giới thiệu khách ("bắn cuốc" chia hoa hồng 10–15%) bằng sổ tay dễ quên/sai lệch.
  4. **Áp lực nhập liệu của tài xế & thất thoát dòng tiền:** Tài xế chạy ngoài đường ngại mở phần mềm gõ công-tơ-mét và hóa đơn xăng giấy; kế toán thiếu chứng từ gắn theo chuyến và khó đối soát tiền mặt tài xế thu hộ cuối chuyến.
- **Mục tiêu dự án & Đóng góp của AI (Level 3–4 Tool Calling & Vision):**
  - **Đóng gói trên nền tảng:** **1 Odoo `20.0` Community Custom Module (`peak_fleet_ai`)** + **Google Gemini API (`gemini-2.5-flash` Free Tier)**, tối ưu **trọn quy trình khép kín 7 bước** từ lúc khách nhắn tin hỏi xe đến lúc quyết toán lãi/lỗ từng chuyến và từng đầu xe.
  - **AI phục vụ đa vai trò (Chatbot 2 kênh Khách + Tài xế/Nội bộ — Level 3–4):**
    - *Phía Khách hàng & Sales:* Trả lời 24/7, gọi Tool kiểm tra lịch xe trống thực tế (ưu tiên **xe tiện chuyến chiều về**), lấy giá chuẩn từ bảng giá gói (không bịa giá), tạo Lead + Báo giá nháp & bàn giao khi bức xúc.
    - *Phía Điều phối viên:* Gợi ý cặp Xe + Tài xế hợp lệ, hỗ trợ đổi xe khẩn cấp khi hỏng xe (`reassign_trip`).
    - *Phía Tài xế (Driver AI Assistant):* Tài xế chat trực tiếp bằng ngôn ngữ tự nhiên ngay trên điện thoại để hỏi lịch chạy/số tiền cần thu hộ (`get_driver_trips`), khai báo checklist & trả khách (`update_driver_trip_chat`), báo sự cố/kẹt xe giữa đường (`report_trip_incident`) và gửi ảnh Odometer/hóa đơn xăng qua **Gemini Vision** tạo phiếu chi (có nút xác nhận 1 chạm & nhập tay dự phòng).
- **Phạm vi & Ranh giới (Scope Boundaries):**
  - **Trong phạm vi:** Xe dịch vụ hợp đồng chở khách (4–45 chỗ), đặt cọc & quy tắc hủy hoàn cọc, lịch điều phối `Calendar`/`Kanban`, bắn cuốc 2 chiều, ảnh Odometer/xăng & đối soát tiền mặt tài xế, quyết toán lãi/lỗ chuyến, khóa xe khi bảo dưỡng (`maintenance`), và các mục Nâng cao (nhắc đăng kiểm `ir.cron`, bất thường nhiên liệu, đánh giá sau chuyến, Dashboard KPI & Copilot).
  - **Ngoài phạm vi (Explicitly Excluded):** Bãi giữ xe quẹt thẻ (Parking), bán vé chọn từng ghế sơ đồ kiểu xe khách tuyến cố định, gửi hàng hóa bưu cục/chành xe, lắp đặt phần cứng GPS/Camera thật, Google Maps API trả phí, SMS/Zalo ZNS trả phí, cổng thanh toán ngân hàng thật, và mọi module Odoo Enterprise (`Rental`, `Gantt`, `Planning`, `Helpdesk`, `Payroll`).

---

## 2. Quá trình Khảo sát & So sánh Đề tài (7 Tiêu chí Buổi 2 Slide 12)

Sau buổi Review D3 (08/12/2026), Mentor nhận xét đề tài D3 ban đầu (*CRM Chatbot Điện máy chỉ dừng ở phân loại Lead & gửi Gmail*) còn quá mỏng. Đồng thời, trong lớp đã có các nhóm chọn **Quản lý Kho**, **Quản lý Sự kiện** và **Thanh toán**. Nhóm PEAK đã khảo sát và đối chiếu 4 hướng để chốt duy nhất 1 đề tài:

| Tiêu chí | Hướng chọn (**CHỐT**): **Quản lý Nhà xe Dịch vụ (`PEAK Fleet & Transport AI`)** | Hướng D3 cũ (**CHUYỂN HƯỚNG**): **CRM Chatbot Điện máy** | Hướng loại 1 (**TRÙNG LỚP**): **Inventory 3PL** | Hướng loại 2 (**BẪY ENTERPRISE**): **Purchase + Quality** |
| :--- | :--- | :--- | :--- | :--- |
| **1. Business Domain** | `Fleet` + `CRM` + `Sales` + `Maintenance` + `Expenses` + `HR/Time Off` | `CRM` + `Product` + `Mail` | `Inventory (stock)` | `Purchase` + `Quality` |
| **2. Target Users** | Khách thuê xe, Sales, Điều phối viên, Tài xế, Quản lý/Kế toán | Khách mua hàng, Sales, Quản lý | Nhân viên kho, Quản lý kho | Mua hàng, QC |
| **3. Current Process** | Đặt xe qua Web/Zalo, dò lịch Excel, chia hoa hồng bắn cuốc bằng sổ tay, giữ hóa đơn xăng giấy | Nhắn hỏi rải rác, nhập Lead tay | Tra file quy tắc đóng gói giấy | Chấm điểm NCC bằng Excel |
| **4. Business Problem** | Trùng lịch xe/tài xế, xe hỏng giữa đường khó đổi gấp, lỗ chiều về xe rỗng, sót hoa hồng bắn cuốc, thiếu chứng từ xăng & tiền mặt tài xế thu hộ | Mỏng nghiệp vụ (chỉ dừng ở tạo Lead & gửi Gmail) | Trùng nhóm Kho trong lớp; ít tương tác hội thoại tự nhiên | Thiên về chấm điểm ngầm, ít vai trò Chatbot |
| **5. AI Opportunity (Level 3–4)** | Tool check xe trống + xe tiện chuyến chiều về, báo giá gói từ DB, `reassign_trip` đổi xe khi hỏng, Vision đọc ảnh Odometer/hóa đơn xăng, Copilot quản lý | Chủ yếu RAG sản phẩm + tóm tắt JSON (mới ở Level 1–2) | Chủ yếu RAG tra quy tắc đóng gói | Chủ yếu chạy script chấm điểm ngầm |
| **6. Odoo Data** | `fleet.vehicle`, `maintenance.request`, `hr.employee`, `hr.leave`, `hr.expense`, `crm.lead`, `sale.order`, custom `fleet.trip`, `fleet.route.pricing`, `fleet.ai.session` | `crm.lead`, `product.template`, custom `chat.session` | `stock.picking`, `stock.quant.package` | `purchase.order`, `quality.alert` |
| **7. Community Feasibility** | **100% Community & 0đ:** Không dùng `Rental`/`Gantt`/`Planning`; dùng `Calendar`/`Kanban`, Gemini Free Tier & Gmail SMTP | Khả thi nhưng quá mỏng cho 15 buổi (4 người) | Khả thi nhưng trùng đề tài nhóm khác | **Không khả thi Community:** `Quality` & `Studio` là Enterprise |

---

## 3. Lý do Chốt Đề tài & Phù hợp với Định hướng Môn học

1. **Tên gọi & hình hài rõ ràng, không trùng lặp:** Ngang tầm rõ ràng với *Quản lý Kho*, *Quản lý Sự kiện* và *Thanh toán* trong lớp.
2. **Căn cứ khảo sát thực tế tại Việt Nam:** Dựa trên quy trình thực tế của tài xế chạy xe 7 chỗ dịch vụ du lịch (tìm khách qua web & bạn bè "bắn cuốc" ăn hoa hồng 10–15%, gói định mức km/giờ + phụ phí phát sinh, bài toán chiều về xe rỗng) và đối chiếu cách vận hành phần mềm nhà xe Việt Nam.
3. **Thể hiện trọn vẹn giá trị Odoo ERP + AI Level 3–4:** Liên thông 7 app Community miễn phí quanh thực thể trung tâm `fleet.trip`, ràng buộc chặt chống trùng lịch & khóa xe bảo dưỡng, truy vết lãi/lỗ tới từng đầu xe và đạt chuẩn AI Tool Calling + Vision có Human-in-the-loop.
