# Phân tích Nghiệp vụ & Luồng Xử lý (Business Analysis & Workflow)

- **Tác giả (Author):** Đỗ Ngọc Phát (`@dongocphat007-ctrl` — Business & Product)
- **Người đóng góp (Contributors):** Nguyễn Duy Bảo (`@em123ngao-arch`)
- **Reviewer nội bộ:** Lâm Chí Vĩ (`@lamchivi`)
- **Ngày cập nhật:** `18/12/2026` *(bổ sung `BR-15` Snapshot đơn giá & định mức tại thời điểm tạo đơn trên `sale.order` & `fleet.trip`)*
- **Trạng thái tài liệu:** `Updated Post-D6 (Synced)`
- **Tham chiếu liên quan:** [Project Brief](topic-discovery.md) · [Kịch bản Minh họa End-to-End](luong-hoat-dong-chinh.md) · [SRS & MVP Scope](srs.md) · [Kiến trúc Giải pháp](../architecture/solution-architecture.md)

---

## 1. Bối cảnh Nghiệp vụ Nhà xe Dịch vụ tại Việt Nam

Khảo sát thực tế hoạt động của các nhà xe dịch vụ / đội xe hợp đồng du lịch (4–45 chỗ, quy mô 5–50 xe) cho thấy quy trình kiếm khách và vận hành mang những đặc thù riêng:

- **Nguồn khách đa dạng:** Khách đặt trực tiếp qua Website/Chat/Zalo **VÀ** nguồn giới thiệu từ bạn bè / cộng tác viên / tài xế khác (**"bắn cuốc"** — cắt lại hoa hồng môi giới khoảng `10% – 15%`). Khi đội mình hết xe, nhà xe cũng có thể bắn ngược cuốc cho đối tác ngoài để giữ khách và ăn chênh lệch.
- **Cấu trúc giá theo gói định mức:** Giá thuê xe hợp đồng tính theo **gói tuyến / số ngày** kèm **định mức km và giờ tối đa** (VD: tuyến Vũng Tàu 2 ngày 1 đêm tối đa 280 km), quy định **hệ số mùa lễ / cuối tuần / chạy đêm**, **tỷ lệ đặt cọc (30%–50%)**, và **đơn giá phát sinh vượt km / vượt giờ** (VD: `10.000–15.000đ/km`, `50.000–100.000đ/giờ` với xe 7 chỗ), cộng thỏa thuận rõ phí cầu đường (BOT) / bến bãi.
- **Bài toán chiều về xe rỗng:** Khi khách thuê 1 chiều đi tỉnh, xe chạy không tải quay về tốn nhiên liệu; nhà xe luôn ưu tiên tìm khách tiện chuyến chiều ngược lại với mức giá tốt.
- **Thao tác của tài xế ngoài đường:** Tài xế chạy cả ngày không có thời gian mở phần mềm ERP phức tạp; họ cần chụp ảnh **công-tơ-mét (Odometer)** đầu/cuối chuyến, ảnh **hóa đơn đổ xăng/BOT**, xác nhận nhanh tình trạng xe và ghi nhận khoản **tiền mặt thu hộ phần còn lại** từ khách để cuối chuyến nộp lại kế toán.

---

## 2. Các Tác nhân & Trách nhiệm (Actors & Responsibilities)

| STT | Vai trò | Trách nhiệm chính trong quy trình |
| :---: | :--- | :--- |
| 1 | **Khách hàng thuê xe** | Hỏi xe trống, xem báo giá gói minh bạch, đặt giữ chỗ, thanh toán cọc, nhận xác nhận lịch trình, đánh giá chuyến đi hoặc khiếu nại. |
| 2 | **Sales / Tổng đài** | Rà các Lead & Báo giá nháp do AI gom đủ thông tin, gọi xác nhận điểm đón + cọc trong ~30 giây, bấm duyệt mở chuyến, xử lý ca bàn giao khách bức xúc (`Handover`), ghi nhận hủy/hoàn cọc. |
| 3 | **Điều phối viên (Dispatcher)** | Xếp cặp Xe + Tài xế trên lịch `Calendar`/`Kanban`, ghi nhận nguồn "bắn cuốc" (nhận từ đối tác hoặc chuyển đối tác khi hết xe), xử lý khẩn cấp đổi xe khi xe hỏng/tài xế nghỉ đột xuất. |
| 4 | **Tài xế** | **Chat trực tiếp với Chatbot Tài xế (`Driver Chat`)** để hỏi lịch chạy/số tiền thu hộ của mình, khai báo Checklist giao/nhận xe, báo khẩn sự cố/kẹt xe giữa đường, gửi ảnh Odometer & hóa đơn xăng (hoặc nhập tay dự phòng), xác nhận 1 chạm, nộp tiền mặt thu hộ về công ty. |
| 5 | **Quản lý Nhà xe / Kế toán** | Duyệt phiếu chi `hr.expense`, đối soát tiền mặt tài xế nộp & công nợ hoa hồng bắn cuốc, khóa/mở xe bảo dưỡng, theo dõi hạn đăng kiểm/bảo hiểm, xem báo cáo lãi/lỗ từng đầu xe. |

---

## 3. Đối chiếu Quy trình Hiện tại (As-Is) vs Quy trình Đề xuất (To-Be)

### A. Quy trình Hiện tại (Thủ công — As-Is)
1. Khách nhắn tin hỏi thuê xe ngoài giờ → không ai trực trả lời hoặc trả lời chậm mất khách; hoặc tổng đài phải hỏi lại Điều phối xem lịch trên Excel rồi tự tính giá tay.
2. Điều phối mở nhiều file Excel / nhóm Zalo (lịch chạy, nghỉ phép tài xế, hạn đăng kiểm) dò bằng mắt → dễ gán trùng lịch xe/tài xế, quên thời gian quay đầu dọn xe; xe hỏng giữa đường phải gọi điện từng người dò tìm xe thay thế.
3. Cuốc xe 1 chiều về rỗng không được đánh dấu công khai để Sales biết mà bán giá tiện chuyến; tiền hoa hồng "bắn cuốc" ghi sổ tay dễ sót/nhầm.
4. Tài xế giữ hóa đơn xăng giấy, tự nhẩm số km vượt gói; cuối chuyến kế toán mất nhiều thời gian ghép chứng từ, đối chiếu tiền mặt thu hộ và không tách được lãi/lỗ theo từng đầu xe.

### B. Quy trình Khép kín 7 Bước Đề xuất (To-Be: `Order-to-Settlement`)
1. **Bước 1 — Tiếp nhận & Báo giá 24/7 *(AI Chatbot)*:** Khách nhắn yêu cầu → AI lưu vào phiên chat riêng (không tạo Lead rác) → gọi Tool kiểm tra xe trống thật (ưu tiên gợi ý **xe tiện chuyến chiều về**) và tra bảng giá gói `fleet.route.pricing` (có hệ số lễ/đêm) → đủ thông tin xác nhận mới tạo `crm.lead` + Báo giá nháp `sale.order` (ghi cọc 30%).
2. **Bước 2 — Chốt cọc, Giữ `Quota` & Mở chuyến *(Sales + Odoo)*:** Sales kiểm tra báo giá nháp, gọi khách 30s chốt điểm đón & thu cọc → bấm Xác nhận → Odoo thực thi trong **transaction khóa nguyên tử cấp hạng xe (`BR-14`)** kiểm tra **`Quota` xe cùng cỡ trống**, tạo `fleet.trip` (sinh `trip.id`) và lưu **`(confirmed_deposit_at, trip.id)`**, đồng thời gửi **Gmail xác nhận** kèm PDF. *(Nếu hết xe cùng cỡ: chặn nhận đơn thường, chỉ cho chọn nâng cỡ hoặc chuyển đối tác ngoài. Nếu khách hủy: Odoo áp quy tắc hoàn/phạt cọc và giải phóng suất xe ngay trong transaction).*
3. **Bước 3 — Điều phối & Bắn cuốc *(AI + Điều phối viên + Ràng buộc ORM)*:** Điều phối viên dùng Tool AI gợi ý Xe + Tài xế hợp lệ; Odoo khóa cứng chống trùng lịch (đệm quay đầu, qua đêm, nghỉ phép, hết bằng lái, bảo dưỡng, khóa dòng song song). Ghi nhận người "bắn cuốc" nếu có (hoặc chuyển đối tác ngoài nếu hết xe). *(Nếu xe hỏng đột xuất: AI chạy Tool `reassign_trip` tìm xe cùng loại/lớn hơn + tài xế thay thế và mở phiếu bảo dưỡng khóa xe hỏng).*
4. **Bước 4 — Giao xe & Khởi hành *(Driver Chatbot + Checklist + Vision)*:** Tài xế mở khung **Driver Chat** trên điện thoại, hỏi nhanh thông tin điểm đón/tiền thu hộ của chuyến (`get_driver_trips`), nhắn kiểm tra xe & chụp ảnh Odometer đầu chuyến → AI đọc số km và điền sẵn Checklist → Tài xế bấm xác nhận 1 chạm (có nhập tay dự phòng) → chuyển trạng thái `Đang chạy`.
5. **Bước 5 — Chi phí dọc đường & Báo sự cố qua Chat *(Driver Chat + Vision)*:** Đổ xăng/BOT xong, tài xế chụp ảnh hóa đơn gửi thẳng vào chat → Gemini Vision bóc tách số lít, số tiền, ngày → Tài xế xác nhận 1 chạm tạo `hr.expense`. Nếu gặp **hỏng xe / kẹt xe giữa đường**, tài xế nhắn ngay 1 câu vào chat (`report_trip_incident`) → AI tự báo Điều phối kèm gợi ý đổi xe (`reassign_trip`) và soạn sẵn tin nhắn báo khách cho Sales duyệt.
6. **Bước 6 — Trả khách & Chốt số liệu qua Chat *(Driver Chat + Vision + Logic Odoo)*:** Tài xế nhắn trả khách + chụp ảnh Odometer cuối (`update_driver_trip_chat`) → Odoo tự tính `(km cuối - km đầu)` trừ định mức gói để **tính phụ phí vượt km/giờ**, ghi nhận khoản **tiền mặt tài xế thu hộ** và tự tính **hoa hồng bắn cuốc**.
7. **Bước 7 — Quyết toán & Đóng chuyến *(Kế toán/Quản lý)*:** Đối soát tiền mặt tài xế nộp, duyệt phiếu chi `hr.expense`, chốt thanh toán hóa đơn phần còn lại → đóng chuyến `Hoàn thành` và ghi nhận **Lãi/Lỗ ròng** vào sổ đầu xe. *(Nâng cao: gửi Gmail đánh giá sau chuyến, phát hiện bất thường nhiên liệu, Cron nhắc đăng kiểm & Dashboard/Copilot).*

---

## 4. Quy tắc Nghiệp vụ & Tình huống Ngoại lệ (Business Rules & Exceptions)

> Xem ví dụ tính toán từng bước minh họa bằng số liệu giả định tại [Luồng Hoạt động Chính — Kịch bản Minh họa End-to-End](luong-hoat-dong-chinh.md).

- **BR-01 (Thời gian đệm & Xuyên đêm):** Kiểm tra giao thoa khoảng `[start_dt, end_dt + turnaround_buffer]` (`60 phút` mặc định cấu hình được), bao phủ chuyến 1 ngày và nhiều ngày qua đêm.
- **BR-02 (Khóa xe & Khóa tài xế không hợp lệ):** Cấm xác nhận chuyến nếu xe đang có phiếu `maintenance.request` chưa đóng hoặc hết hạn đăng kiểm/bảo hiểm; cấm gán tài xế đang có `hr.leave` đã duyệt hoặc hết hạn bằng lái / sai hạng bằng.
- **BR-03 (Khóa đồng thời):** Khi bấm xác nhận gán xe/tài xế, thực hiện row lock ở mức transaction DB để 2 điều phối viên không thể gán cùng 1 xe tại cùng thời điểm.
- **BR-04 (Quy tắc Hủy chuyến & Hoàn cọc):** Hủy trước `>= 7 ngày`: hoàn `100%` tiền cọc; hủy trước `48 giờ – < 7 ngày`: hoàn `50%` cọc; hủy `< 48 giờ` hoặc không đến: mất cọc (`0%` hoàn), tự động mở khóa lịch xe.
- **BR-05 (Xác nhận trước khi ghi từ AI & Dự phòng ảnh mờ):** AI không tự chốt cọc hay tự duyệt phiếu chi; số Odometer mới đọc từ ảnh phải `>= Odometer trước` và không tăng vượt ngưỡng vô lý; khi ảnh mờ hoặc Gemini API timeout, giao diện bật ngay **ô nhập tay dự phòng**.
- **BR-06 (Human Handover):** Khi khách mang cảm xúc `Negative`, đòi chiết khấu/ngoại lệ ngoài bảng giá, hoặc hệ thống gặp lỗi không xử lý được, dừng bot ngay lập tức và tạo `mail.activity` + Gmail cảnh báo chuyển sang nhân viên.
- **BR-07 (Tính phụ phí Vượt km & Vượt giờ):** `km_thực = end_odometer - start_odometer`. Nếu `km_thực > included_km` thì tính phụ phí `(km_thực - included_km) * extra_km_price`; tương tự với giờ vượt định mức (`extra_hour_price`). Toàn bộ giá hợp đồng, định mức km/giờ và đơn giá vượt phải lấy từ **dữ liệu đã snapshot trên `fleet.trip` (`BR-15`)**, không lấy động từ bảng giá hiện hành. Tổng phải thu = `giá hợp đồng + phụ phí`.
- **BR-08 (Bắn cuốc 2 chiều & Công thức Hoa hồng):** Chuyến ghi nguồn `Trực tiếp`, `Nhận từ đối tác` (`referrer_id`, hoa hồng `%` tính trên **giá hợp đồng gốc** trước phụ phí), hoặc `Chuyển đối tác ngoài` (ghi tên nhà xe nhận & giá giao, phần chênh lệch hạch toán vào lãi/lỗ chuyến).
- **BR-09 (Đối soát Tiền mặt Thu hộ & Khấu trừ Chi phí ứng):** `Tiền mặt thu hộ = Tổng phải thu - Tiền cọc đã đóng`. Nếu tài xế cầm tiền mặt thu hộ và tự ứng xăng/BOT có hóa đơn hợp lệ (`hr.expense`), cho phép **khấu trừ thẳng khi nộp tiền mặt**; nếu khách chuyển khoản `100%` thì kế toán hoàn ứng riêng. Chuyến chỉ được đóng `Done` khi số đối soát khớp.
- **BR-10 (Kiểm soát & Duyệt Phiếu chi `hr.expense`):** Mọi hóa đơn xăng/BOT dọc đường phải gắn đúng `trip_id`, `vehicle_id` và ảnh chứng từ gốc; các khoản chi vượt ngưỡng cấu hình hoặc sai lệch số liệu bắt buộc qua `Manager` bấm duyệt trước khi quyết toán.
- **BR-11 (Phát hiện Bất thường Nhiên liệu — Nâng cao):** Chỉ tính mức tiêu thụ thực tế giữa **2 lần đổ đầy bình liên tiếp** (`is_full_tank = True`) theo công thức `Lít * 100 / (km2 - km1)`; nếu vượt định mức xe quá ngưỡng (VD `> 20%`), gắn cờ cảnh báo trên `hr.expense` trước khi duyệt chi.
- **BR-12 (Km tích lũy & Nhắc hạn Định kỳ):** Mỗi khi kết thúc chuyến, cộng dồn km chạy vào hồ sơ xe `fleet.vehicle` để theo dõi mốc bảo dưỡng; ở giai đoạn Nâng cao, `ir.cron` hằng ngày quét và nhắc trước 15 ngày các mốc hết hạn đăng kiểm, bảo hiểm, bằng lái và bảo dưỡng.
- **BR-13 (Hạch toán Chi phí Sửa chữa Xe hỏng):** Khi xe gặp sự cố giữa đường phải đổi xe thay thế (`reassign_trip`), chi phí cứu hộ/sửa chữa hạch toán trực tiếp vào `maintenance.request` của **xe bị hỏng**, không tính đè vào chi phí vận hành của xe thay thế.
- **BR-14 (Chống Overbooking & Vòng đời Quota khi 2 Khách đặt trùng khung giờ):**
  1. **Báo giá nháp (`Draft`) chưa giữ suất:** Chỉ tạo khi khách chat, không khóa xe để tránh Lead ảo chiếm chỗ.
  2. **Nhóm hạng xe & Quy tắc nâng hạng (`Seat Pool`):** Toàn bộ đội xe phân rõ theo hạng ghế chuẩn (`4`, `7`, `16`, `29`, `45` chỗ). Đơn đặt xe `7 chỗ` chỉ chiếm 1 suất của pool `7 chỗ` (không đếm gộp xe `16 chỗ` vào pool `7 chỗ` để tránh đếm trùng 1 xe cho nhiều hạng). Nếu hết xe `7 chỗ` và khách/điều phối chuyển sang nâng hạng `16 chỗ`, suất được trừ vào pool `16 chỗ` tại thời điểm chuyển hạng trong cùng transaction khóa.
  3. **Xác nhận cọc thủ công & Khóa nguyên tử (`Atomic Lock`):** Ở phạm vi 0đ không có cổng thanh toán tự động, cọc được xác nhận khi Sales nhận chuyển khoản/tiền mặt và bấm `Xác nhận cọc` trên `sale.order`. Tại thao tác này, server **khóa cấp tài nguyên theo hạng xe** (VD: lock bản ghi cấu hình hạng xe `fleet.seat.category` hoặc `pg_advisory_xact_lock` trong transaction PostgreSQL — khóa riêng từng `sale.order` là chưa đủ khi 2 đơn khác nhau cùng tranh 1 suất cuối), tính lại `Quota = Tổng xe cùng hạng hoạt động (không có maintenance.request mở) - Số chuyến đang chiếm suất trùng [start_dt, end_dt + 60p]`.
  4. **Thứ tự ưu tiên & Nhả suất:** Nếu còn suất (`>= 1`) ngay bên trong transaction đang khóa hạng xe, hệ thống tạo ngay bản ghi `fleet.trip` (sinh `trip.id` tuần tự từ PostgreSQL) rồi gán đồng thời **`confirmed_deposit_at` (server timestamp)** và **`trip.id`** — dùng cặp **`(confirmed_deposit_at, trip.id)`** để xếp thứ tự tuyệt đối cho Điều phối ngay cả khi 2 giao dịch sát giây *(lưu ý: cơ chế khóa pool ở bước 3 mới là chốt chặn chống tranh suất; cặp timestamp/ID chỉ dùng sắp thứ tự)*. Nếu hết suất (`0`), transaction từ chối xác nhận thường; Sales chỉ có thể tư vấn khách nâng cỡ xe còn suất hoặc đánh dấu nhận dạng `Chuyển đối tác ngoài`. Suất chỉ được giải phóng ngay khi chuyến chuyển trạng thái `Cancelled`, chuyển sang `Chuyển đối tác ngoài`, hoặc đổi giờ/hạng xe (tính lại quota mới trong cùng transaction khóa). *(Lưu ý hiện trạng: đây là thiết kế mục tiêu trong tài liệu, sẽ hiện thực hóa bằng code tại `PEAK-17` & `PEAK-12`).*
- **BR-15 (Snapshot Đơn giá & Định mức theo Thời điểm Tạo Đơn — Snapshot Pricing):**
  1. Khi tạo báo giá nháp `sale.order` (từ AI hoặc Sales) và khi chốt cọc sinh chuyến `fleet.trip`, hệ thống lưu `route_pricing_id` để truy vết nguồn bảng giá theo ID, **đồng thời sao chép cứng (snapshot) toàn bộ đơn giá & định mức tại thời điểm tạo/chốt** (`contract_price`, `included_km`, `included_hours`, `extra_km_price`, `extra_hour_price`, `holiday_rate`, `night_rate`, `deposit_percent`, `pricing_snapshot_at`).
  2. **Cấm dùng `related=` động** trỏ trực tiếp về `fleet.route.pricing` cho các trường tính tiền. Khi Quản lý cập nhật giá mới trên `fleet.route.pricing`, giá mới chỉ áp dụng cho các báo giá/đơn tạo sau thời điểm sửa, bảo toàn 100% giá hợp đồng, phụ phí vượt km/giờ (`BR-07`), hoa hồng bắn cuốc (`BR-08`) và quyết toán lãi/lỗ (`FR-09`) của các đơn và chuyến cũ.

---

## 5. Sơ đồ Luồng Xử lý Phối hợp (Swimlane Diagram — Buổi 3 Slide 10)

```mermaid
sequenceDiagram
    actor U as Khách hàng / Tài xế
    participant AI as Gemini AI Agent (Untrusted)
    participant ODOO as Odoo Custom Module (ORM + Rules)
    actor STAFF as Sales / Điều phối / Kế toán

    rect rgb(235, 245, 255)
    Note over U,STAFF: Chặng Đặt xe (Khách hàng -> Sales)
    U->>ODOO: Nhắn hỏi thuê xe (lưu fleet.ai.session)
    ODOO->>AI: Gửi ngữ cảnh hội thoại + Tool Definitions
    AI-->>ODOO: Gọi check_vehicle_availability + get_route_price
    ODOO-->>AI: Trả xe trống (gồm tiện chuyến chiều về) & giá gói từ DB
    AI-->>U: Trả lời tình trạng xe, giá gói, định mức km/giờ
    alt Khách bức xúc / Hỏi ngoài quy chuẩn / AI lỗi
        AI-->>ODOO: Gọi escalate_to_human (hoặc Fallback lỗi)
        ODOO->>STAFF: Tạo Activity khẩn + Gmail Handover (khóa bot)
    else Khách cung cấp đủ Tên, SĐT, Lộ trình & Đồng ý đặt
        AI-->>ODOO: Gọi create_booking_draft
        ODOO->>STAFF: Tạo crm.lead + Báo giá nháp sale.order (cọc 30%)
        STAFF->>U: Gọi 30s xác nhận điểm đón & cọc
        STAFF->>ODOO: Bấm Xác nhận cọc -> Khóa nguyên tử Pool check Quota & ghi (timestamp, trip.id) (BR-14) -> Gửi Gmail + Mở fleet.trip
    end
    end

    rect rgb(240, 252, 240)
    Note over U,STAFF: Chặng Điều phối & Sự cố xe hỏng
    STAFF->>ODOO: Yêu cầu gợi ý / gán Xe & Tài xế
    ODOO->>AI: Gọi suggest_vehicle_driver (hoặc reassign_trip nếu hỏng xe)
    ODOO-->>AI: Dữ liệu xe/tài xế không trùng lịch, không nghỉ phép, không bảo trì
    AI-->>STAFF: Đề xuất cặp Xe-Tài xế (hoặc xe lớn hơn / giờ lân cận)
    STAFF->>ODOO: Xác nhận điều phối (ORM khóa row + lưu nguồn bắn cuốc)
    end

    rect rgb(255, 248, 235)
    Note over U,STAFF: Chặng Thực địa Tài xế (Driver Chat + Vision) & Quyết toán
    U->>ODOO: Tài xế chat hỏi lịch chuyến / báo sự cố / nhắn Checklist & gửi ảnh Odometer, hóa đơn xăng
    alt Hỏi lịch chuyến của tôi
        ODOO->>AI: Gọi get_driver_trips (lọc theo driver_employee_id của user hiện tại)
        AI-->>U: Trả giờ đón, địa chỉ, SĐT khách & tiền mặt cần thu hộ
    else Báo kẹt xe / hỏng xe giữa đường
        ODOO->>AI: Gọi report_trip_incident
        AI-->>U: Tóm tắt sự cố -> Tài xế bấm Xác nhận gửi khẩn
        ODOO->>STAFF: Bật Activity khẩn cho Điều phối/Sales (+ gợi ý reassign_trip)
    else Đọc ảnh Odometer / Hóa đơn xăng / Chốt trả khách
        ODOO->>AI: Gửi ảnh/tin nhắn qua extract_odometer_and_receipt + update_driver_trip_chat
        AI-->>ODOO: JSON (km, số lít, tiền, checklist, tiền mặt thu hộ)
        alt Ảnh mờ / Số km nhỏ hơn km cũ / API timeout
            ODOO-->>U: Báo cảnh báo & mở Form nhập tay dự phòng
        else Số liệu hợp lệ
            ODOO-->>U: Hiện thẻ tóm tắt -> Tài xế bấm Xác nhận 1 chạm
            U->>ODOO: Xác nhận
            ODOO->>ODOO: Cập nhật Checklist/Odometer + Tính vượt km + Tạo hr.expense + Ghi tiền mặt thu hộ
        end
    end
    STAFF->>ODOO: Đối soát tiền mặt, duyệt chi & hoa hồng bắn cuốc -> Đóng chuyến (Lãi/Lỗ)
    end
```
