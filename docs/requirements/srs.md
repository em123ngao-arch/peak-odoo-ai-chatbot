# Software Requirements Specification (SRS) — `PEAK Fleet & Transport AI`

- **Tác giả (Authors):** Đỗ Ngọc Phát (`@dongocphat007-ctrl` — Business & Product), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber` — Quality & Verification)
- **Người đóng góp (Contributors):** Nguyễn Duy Bảo (`@em123ngao-arch`)
- **Reviewer nội bộ:** Lâm Chí Vĩ (`@lamchivi`)
- **Ngày cập nhật:** `14/12/2026` *(chốt Odoo 20.0, Gemini 2.5 Flash & bổ sung Driver Chat AI theo D4)*
- **Trạng thái tài liệu:** `Ready for mentor review`
- **Tài liệu liên quan:** [Project Brief](topic-discovery.md) · [Phân tích Nghiệp vụ & Swimlane](business-analysis.md) · [Kịch bản Minh họa End-to-End](luong-hoat-dong-chinh.md) · [Kiến trúc Giải pháp](../architecture/solution-architecture.md) · [Chiến lược Kiểm thử](../testing/test-strategy.md)

---

## 1. Giới thiệu, Mục tiêu & Phạm vi Sản phẩm

- **Tên module:** `peak_fleet_ai` (`PEAK Fleet & Transport AI`)
- **Mục tiêu:** Cung cấp một custom module cài đặt sạch trên Odoo Community tích hợp Google Gemini AI để tự động hóa trọn vòng đời 7 bước của một chuyến xe dịch vụ/hợp đồng (4–45 chỗ): từ chat tư vấn đặt xe (gồm xe tiện chuyến chiều về & bảng giá gói), chốt cọc & điều phối chống trùng, xử lý khẩn cấp đổi xe hỏng, đọc ảnh Odometer/hóa đơn xăng, đến đối soát tiền mặt tài xế, tính hoa hồng bắn cuốc và quyết toán lãi/lỗ từng đầu xe.
- **Phạm vi:** Chi tiết bối cảnh & ranh giới xem tại [Project Brief](topic-discovery.md#1-project-brief-tóm-tắt-dự-án--buổi-3-slide-8) và phân tách MVP ở [Mục 6](#6-ma-trận-mvp--ưu-tiên-phạm-vi-buổi-3-slide-18).

---

## 2. Tác nhân & Nhóm Quyền (Actors & Roles)

| Mã vai trò | Tác nhân | Nhóm quyền Odoo tương ứng | Phạm vi truy cập dữ liệu (`ir.rule` / `ACL`) |
| :---: | :--- | :--- | :--- |
| `ACT-01` | **Khách hàng thuê xe** | Public / Website Chat / Portal *(Nâng cao)* | Chỉ tương tác qua phiên chat của chính mình; không truy cập dữ liệu nội bộ Odoo. |
| `ACT-02` | **Sales / Tổng đài** | `PEAK Fleet: Sales` | Xem bảng giá gói, xem Lead/Báo giá nháp, xử lý hộp thư Handover, xác nhận cọc & hủy chuyến. Không sửa cấu hình xe hay duyệt chi phí. |
| `ACT-03` | **Điều phối viên** | `PEAK Fleet: Dispatcher` | Xem toàn bộ đội xe, lịch `fleet.trip` (Calendar/Kanban), tài xế & đơn nghỉ phép (read), gán/đổi chuyến (`reassign_trip`), ghi nhận bắn cuốc, mở phiếu bảo dưỡng. Không tự duyệt chi phí kế toán. |
| `ACT-04` | **Tài xế** | `PEAK Fleet: Driver` | **Record rule chặt:** Chỉ xem & cập nhật các chuyến `fleet.trip` được gán cho chính mình (`driver_employee_id.user_id = user.id`), nhập Checklist xe, gửi ảnh Odometer/xăng tạo phiếu chi của mình, ghi nhận tiền mặt thu hộ. Không xem báo giá/lãi lỗ xe khác. |
| `ACT-05` | **Quản lý / Kế toán** | `PEAK Fleet: Manager` | Toàn quyền cấu hình bảng giá, định mức, thời gian đệm, duyệt chi `hr.expense`, đối soát tiền mặt nộp & hoa hồng bắn cuốc, xem báo cáo lãi/lỗ & Copilot. |

---

## 3. Yêu cầu Chức năng (Functional Requirements & Acceptance Criteria)

> Quy ước ưu tiên: **`Must Have (MVP)`** = bắt buộc hoàn thiện chạy mượt để nghiệm thu; **`Should / Could Have (Nâng cao)`** = làm ở Chặng 2 sau khi MVP thông suốt.

| Mã FR | Tên chức năng | Đầu vào (Input) | Xử lý (Processing) & Quyền hạn | Đầu ra (Output) & Ngoại lệ | Tiêu chí Nghiệm thu (Acceptance Criteria) | Mức |
| :---: | :--- | :--- | :--- | :--- | :--- | :---: |
| `FR-01` | **Quản lý Bảng giá Tuyến & Hệ số** | Tên tuyến, loại xe (4/7/16/29/45 chỗ), giá gói, định mức km/giờ, đơn giá vượt km/giờ, hệ số lễ/đêm, ghi chú BOT, % cọc. | Chỉ `Manager` tạo/sửa; `Sales`/`Dispatcher` chỉ đọc. Validate giá và định mức `> 0`. | Bản ghi `fleet.route.pricing` làm nguồn sự thật duy nhất cho báo giá & AI. | - `Manager` tạo/sửa bảng giá thành công.<br>- `Driver` không thấy menu/không sửa được bảng giá.<br>- Nhập giá âm bị chặn validation. | **MVP** |
| `FR-02` | **Chat Tư vấn Xe trống & Tiện chuyến chiều về** | Tin nhắn khách hàng (tuyến, ngày đi/về, số người, 1 hay 2 chiều) trong Odoo Chat Widget. | Lưu phiên vào `fleet.ai.session` (chưa tạo Lead). AI gọi `check_vehicle_availability` + `get_route_price` qua ORM; nếu tuyến 1 chiều trùng chuyến quay đầu trống của một chuyến khác → đánh dấu ưu tiên tiện chuyến. | Câu trả lời tự nhiên kèm loại xe còn trống, giá gói đúng DB và gợi ý tiện chuyến (nếu có). Nếu API lỗi → thông báo chuyển nhân viên. | - Giá AI trả về khớp 100% `fleet.route.pricing`.<br>- Nếu nhắn "alo"/hỏi chơi chưa đủ thông tin → `crm.lead` không bị tạo.<br>- Có ít nhất 1 case test xe trống chiều về được AI gợi ý đúng. | **MVP** |
| `FR-03` | **Tạo Lead, Báo giá nháp & Handover** | Tên, SĐT, điểm đón, ngày giờ, xác nhận đặt từ khách; hoặc tín hiệu `Negative` / yêu cầu ngoài bảng giá. | Khi khách đủ thông tin & xác nhận → AI gọi `create_booking_draft` kiểm tra trùng SĐT để gộp/tạo `crm.lead` + `sale.order` nháp (ghi cọc mặc định 30%). Nếu `Negative`/lỗi/khiếu nại → gọi `escalate_to_human`. | `crm.lead` + `sale.order` trạng thái `draft`; hoặc tắt bot ở phiên chat + tạo `mail.activity` & gửi Gmail cảnh báo `Sales`. | - Tạo Lead + Báo giá nháp đúng số tiền gói & cọc 30%.<br>- Khi nhập câu khiếu nại bức xúc → bot dừng trả lời tự động và tạo Activity cho Sales. | **MVP** |
| `FR-04` | **Xác nhận Cọc, Hủy chuyến & Hoàn/Phạt cọc** | Thao tác `Xác nhận cọc` hoặc `Hủy chuyến` từ `Sales`/`Manager` trên Báo giá / Chuyến. | `Xác nhận cọc`: đổi trạng thái cọc, gửi **Gmail xác nhận** (kèm PDF QWeb xác nhận đặt xe) và tự sinh `fleet.trip`. `Hủy chuyến`: tính mốc giờ trước khởi hành (`>=7d`: hoàn 100%, `48h–7d`: hoàn 50%, `<48h`: 0%) và giải phóng xe. | Chuyến `fleet.trip` mở ở trạng thái `Confirmed` hoặc `Cancelled` kèm số tiền hoàn/phạt tính tự động. | - Xác nhận cọc tạo đúng 1 `fleet.trip` và log gửi mail thành công.<br>- Test hủy ở 3 mốc thời gian cho ra đúng số tiền hoàn/phạt và xe trở về trạng thái rảnh. | **MVP** |
| `FR-05` | **Quản lý Chuyến xe (`fleet.trip`) & Khóa chống trùng lịch** | Chọn Xe, Tài xế, Giờ đi/Giờ về (kể cả qua đêm), Điểm đón/trả, Loại 1/2 chiều, Nguồn "bắn cuốc" (nếu có). | Kiểm tra `[start_dt, end_dt + turnaround_buffer]` (`60 phút` mặc định); kiểm tra xe không bảo trì (`maintenance.request`), còn đăng kiểm/bảo hiểm; tài xế đủ hạng bằng & không có `hr.leave` đã duyệt; dùng `FOR UPDATE NOWAIT` khi confirm. | Lưu & hiển thị trên `Calendar`/`Kanban` theo trạng thái; chặn lỗi rõ ràng bằng `ValidationError` nếu vi phạm. | - Gán 2 chuyến trùng giờ (hoặc sát < 60 phút quay đầu, hoặc xuyên đêm giao nhau) bị chặn.<br>- Gán tài xế đang nghỉ phép hoặc xe đang bảo trì bị chặn.<br>- 2 request đồng thời trên 1 xe không thể cùng xác nhận thành công. | **MVP** |
| `FR-06` | **AI Gợi ý Điều phối & Đổi xe Khẩn cấp (`reassign_trip`)** | Yêu cầu từ `Dispatcher` khi xếp chuyến mới hoặc báo xe/tài xế gặp sự cố giữa đường. | AI gọi `suggest_vehicle_driver` hoặc `reassign_trip`: lọc xe cùng cỡ hợp lệ; nếu hết xe cùng cỡ → tự kiểm tra nhánh xe lớn hơn hoặc khung giờ lân cận; trả phương án chờ xác nhận 1 chạm. | Đề xuất Top phương án hợp lệ; khi `Dispatcher` bấm Xác nhận → cập nhật xe/tài xế mới, mở `maintenance.request` khóa xe hỏng và gửi Gmail báo khách. | - Khi xe cùng cỡ hết → AI đề xuất được xe lớn hơn hoặc giờ lân cận hợp lệ.<br>- Bấm xác nhận đổi xe khẩn cấp khóa xe hỏng khỏi danh sách khả dụng ngay lập tức. | **MVP** |
| `FR-07` | **Quản lý "Bắn cuốc" 2 chiều & Hoa hồng** | Nguồn chuyến: Trực tiếp / Nhận từ đối tác (`referrer_id`, `% hoa hồng`) / Chuyển đối tác ngoài (tên nhà xe ngoài, giá giao). | Tự tính `commission_amount` khi chuyến chuyển trạng thái `Done`; đánh dấu trạng thái đối soát hoa hồng `Chưa chi / Đã chi`. | Số tiền hoa hồng tự động cộng vào chi phí chuyến và bảng tổng hợp theo người giới thiệu. | - Nhập cuốc 3.000.000đ, hoa hồng 10% → khi hoàn thành chuyến tính đúng `300.000đ` hoa hồng và trừ vào lãi ròng chuyến. | **MVP** |
| `FR-08` | **Driver AI Chat (Hỏi lịch, Checklist, Báo sự cố & Vision Odometer/Xăng)** | Tài xế chat tự nhiên trên **Driver Chat** (*hỏi chuyến hôm nay*, *báo kẹt xe/hỏng xe*, *khai báo checklist*) và tải ảnh đồng hồ km (đầu/cuối) hoặc ảnh hóa đơn xăng/BOT (hoặc nhập tay dự phòng). | AI gọi `get_driver_trips` (lọc chặt theo `ir.rule` của tài xế), `report_trip_incident` (tạo `mail.activity` khẩn gửi Điều phối/Sales), `extract_odometer_and_receipt` & `update_driver_trip_chat` (gom checklist + số liệu chờ 1 chạm). Server kiểm tra `new_km >= prev_km`. Tài xế bấm **Xác nhận 1 chạm** → cập nhật Checklist/Odometer, tính vượt km, tạo `hr.expense` và ghi nhận tiền mặt thu hộ. | Trả lịch chuyến + tiền cần thu của đúng tài xế; phát cảnh báo sự cố tới Điều phối; cập nhật `fleet.trip` & `hr.expense` sau 1 chạm. Ảnh mờ/timeout mở ô nhập tay. | - Tài xế chat hỏi *"Hôm nay tôi chạy chuyến nào?"* chỉ thấy đúng chuyến của mình (chặn xem chuyến tài xế khác).<br>- Nhắn *"Xe thủng lốp ở Long Thành"* tạo Activity khẩn tới Điều phối sau xác nhận.<br>- Ảnh rõ trích xuất đúng số vào màn hình chờ 1 chạm; ảnh mờ hoặc `km_cuối < km_đầu` chặn lỗi & mở nhập tay hoàn tất được luồng. | **MVP** |
| `FR-09` | **Đối soát Tiền mặt Tài xế & Quyết toán Lãi/Lỗ Chuyến** | Số tiền cọc đã thu, phụ phí vượt km/giờ, chi phí `hr.expense`, phụ cấp tài xế, hoa hồng bắn cuốc, số tiền mặt tài xế thu hộ. | Tổng hợp trên 1 màn hình Quyết toán; `Manager` đối soát tiền mặt tài xế đã nộp (`Chưa nộp / Đã nộp`), duyệt `hr.expense` và chốt thanh toán/hóa đơn `account.move` đóng chuyến `Done`. | Lãi ròng chuyến = `(Giá hợp đồng + Vượt km/giờ) - (Xăng/BOT + Phụ cấp + Sửa chữa/Bắn cuốc)`. | - Công thức quyết toán khớp từng đồng với dữ liệu mẫu test.<br>- `Driver` xem được chuyến và số tiền mình cần nộp nhưng không duyệt quyết toán được. | **MVP** |
| `FR-10` | **Khóa xe Bảo dưỡng & Tự động Nhắc hạn (`ir.cron`)** | Phiếu `maintenance.request`; ngày hết hạn đăng kiểm, bảo hiểm, bằng lái và ngưỡng km bảo dưỡng. | **MVP:** Mở phiếu `maintenance.request` → khóa xe khỏi điều phối & cộng chi phí sửa chữa vào sổ xe. **Nâng cao:** `ir.cron` chạy hằng ngày tạo `mail.activity` + Gmail nhắc trước 15 ngày. | Xe bảo dưỡng không xuất hiện trong gợi ý AI/điều phối; nhắc việc tự động tạo đúng hạn. | - Tạo `maintenance.request` cho xe A → xe A không thể chọn trên `fleet.trip` mới.<br>- Đóng phiếu bảo dưỡng → xe A khả dụng trở lại. | **MVP** *(Khóa xe)* / **Nâng cao** *(Cron)* |
| `FR-11` | **Phát hiện Bất thường Nhiên liệu & Chăm sóc Sau chuyến** | Các lần đổ đầy bình (`is_full_tank = True`), định mức `Lít/100km` của xe; sự kiện chuyến `Done`. | Tính `(Tổng lít giữa 2 lần đổ đầy) / (km2 - km1) * 100`; vượt ngưỡng (VD `> 20%`) → gắn cờ cảnh báo trước khi duyệt chi. Sau chuyến gửi Gmail cảm ơn + đánh giá & gắn AI phân tích cảm xúc. | Cờ cảnh báo bất thường trên `hr.expense`; bản ghi đánh giá chuyến đi & phân loại khách quen/VIP. | - Test chuỗi 2 lần đổ đầy bình vượt 25% định mức → cờ cảnh báo bật trên phiếu chi. | **Nâng cao** |
| `FR-12` | **Dashboard KPI (Chạy rỗng/TCO) & AI Copilot Quản lý** | Câu hỏi tiếng Việt của `Manager` và dữ liệu lịch sử chuyến/chi phí/bảo dưỡng. | Báo cáo Pivot/Graph (tỷ lệ lấp đầy, % chuyến tận dụng chiều về, TCO chi phí/km, Lãi/Lỗ từng đầu xe); AI Copilot gọi tool truy vấn số liệu tổng hợp ORM (read-only) & gửi báo cáo tuần qua Gmail. | Biểu đồ trực quan và câu trả lời dựa 100% trên dữ liệu thật từ DB (kèm trích dẫn số chuyến/xe). | - Copilot trả lời đúng số lượng xe trống/doanh thu/xe chi phí cao khớp với Pivot view trong Odoo. | **Nâng cao** |

---

## 4. Yêu cầu Phi chức năng (Non-Functional Requirements)

1. **Cài đặt & Nâng cấp (Installability):** Module `peak_fleet_ai` cài đặt và nâng cấp sạch qua CLI (`-i` / `-u`) trên Odoo Community mà không có `Error` trong log, không sửa core Odoo.
2. **Bảo mật & Phân quyền:** Tuân thủ `ir.model.access.csv` và `ir.rule` theo 5 nhóm quyền; API Key & App Password đọc qua biến môi trường / cấu hình server bảo mật, không commit lên Git; mọi lời gọi LLM từ chat đều được server kiểm tra quyền user hiện tại.
3. **Độ tin cậy & Xử lý lỗi AI (Reliability):** Mọi HTTP request tới Gemini API có `timeout` rõ ràng (VD `15–20s`); response phải parse & validate JSON schema trước khi dùng; nếu timeout, sai schema hoặc hết quota Free Tier → log lỗi (ẩn key), giữ nguyên tin nhắn trong phiên chat và tự chuyển sang fallback nhập tay hoặc Human Handover.
4. **Hiệu năng & Chi phí 0đ:** Giao dịch đặt lịch/khóa xe phản hồi `< 2s`; toàn bộ stack vận hành với chi phí `0đ` (không dùng API trả phí ngoài Gemini Free Tier & Gmail SMTP).

---

## 5. Ràng buộc Nghiệp vụ & Giả định

- **Ràng buộc nghiệp vụ:** Chi tiết `BR-01` đến `BR-13` quy định tại [Phân tích Nghiệp vụ](business-analysis.md#4-quy-tắc-nghiệp-vụ--tình-huống-ngoại-lệ-business-rules--exceptions) và minh họa số liệu tại [Kịch bản Minh họa End-to-End](luong-hoat-dong-chinh.md).
- **Giả định & Điểm đã chốt trước Buổi 5:**
  - **Phiên bản Odoo (Đã chốt ở D4):** Sử dụng chính thức **`Odoo 20.0` Community** (`docker tag: odoo:20`) và **Google Gemini (`gemini-2.5-flash` Free Tier)** theo xác nhận của Mentor ngày `10/12/2026`.
  - Xác nhận thực tế hành vi cầu nối `hr_fleet` và luồng `hr.expense` không cần cấu hình kế toán sâu khi cài trên container Odoo 20.0 Community ở `POC-01` & `POC-02` tại [Kế hoạch POC](../architecture/technical-research-and-poc.md).
  - Nếu triển khai quy định giới hạn giờ lái xe liên tục/trong ngày (mục Nâng cao), nhóm phải tra cứu đúng văn bản Luật Giao thông đường bộ hiện hành tại Việt Nam thay vì dùng con số ước lượng.

---

## 6. Ma trận MVP & Ưu tiên Phạm vi (Buổi 3 Slide 18)

| Giá trị / Công sức | Công sức Thấp – Trung bình | Công sức Cao |
| :--- | :--- | :--- |
| **Giá trị Cao** | **LÀM TRƯỚC (Core MVP):**<br>- Bảng giá `fleet.route.pricing` + hệ số lễ/đêm (`FR-01`)<br>- Chuyến `fleet.trip` Calendar/Kanban + khóa trùng (`FR-05`)<br>- Bắn cuốc 2 chiều (`FR-07`) & Hủy/hoàn cọc (`FR-04`)<br>- Tài xế thu tiền mặt & Quyết toán lãi/lỗ (`FR-09`)<br>- Khóa xe khi mở bảo dưỡng (`FR-10` phần khóa) | **CHIA NHỎ ĐỂ LÀM (Core MVP gọn):**<br>- Chat Widget Odoo 2 kênh: Khách đặt xe (`FR-02`, `FR-03`) & **Tài xế chat hỏi lịch / báo sự cố / checklist (`FR-08`)**<br>- AI Gợi ý & `reassign_trip` xe hỏng (`FR-06`)<br>- Gemini Vision đọc Odometer/xăng + xác nhận 1 chạm + nhập tay dự phòng (`FR-08`) |
| **Giá trị Bổ sung** | **COULD HAVE (Chặng 2 Nâng cao):**<br>- Cron nhắc đăng kiểm/bảo dưỡng & Gmail (`FR-10`)<br>- Phát hiện bất thường nhiên liệu `is_full_tank` (`FR-11`)<br>- Đánh giá sau chuyến (`FR-11`) & Pivot KPI chạy rỗng (`FR-12`) | **COULD HAVE (Làm khi dư thời gian) / OUT OF SCOPE:**<br>- *Nâng cao:* Copilot Quản lý, Cổng Portal, Telegram Bot, Báo cáo tuần Gmail<br>- *Out-of-Scope (Loại hẳn):* Vision so sánh vết trầy xe ngoài trời *(rủi ro báo giả do ánh sáng/góc chụp)*, Bãi giữ xe Parking, Vé sơ đồ từng ghế, Chành xe hàng hóa, GPS/Camera phần cứng, Google Maps API trả phí, Odoo Enterprise modules |
