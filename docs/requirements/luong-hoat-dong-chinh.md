# Luồng Hoạt động Chính của Hệ thống — Kịch bản Minh họa End-to-End

- **Tác giả (Author):** Đỗ Ngọc Phát (`@dongocphat007-ctrl` — Business & Product)
- **Người đóng góp (Contributors):** Nguyễn Duy Bảo (`@em123ngao-arch`)
- **Reviewer nội bộ:** Nguyễn Duy Bảo (`@em123ngao-arch`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Ngày cập nhật:** `21/12/2026` *(cập nhật Bước 1/2/6 ghi rõ quy tắc Snapshot đơn giá theo ID `BR-15` & `ir.access` Odoo `20.0`)*
- **Trạng thái tài liệu:** `Updated Post-D6 (Synced)`
- **Tài liệu liên quan:** [Phân tích Nghiệp vụ](business-analysis.md) · [SRS & MVP Scope](srs.md) · [Project Brief](topic-discovery.md)

> **Cách đọc tài liệu này:** Tài liệu này minh họa trực quan chuỗi quy trình `Order-to-Settlement` (đã đặc tả ở [business-analysis.md](business-analysis.md)) bằng **một ví dụ xuyên suốt** (*anh Minh thuê xe đi Vũng Tàu*), kèm sơ đồ nhỏ và bảng *"ai làm gì"*. Số tiền, số km là **số giả định để minh họa**. Mã `BR-xx`, `FR-xx` trỏ trực tiếp về [business-analysis.md](business-analysis.md) và [srs.md](srs.md).

---

## 1. Bức tranh tổng thể trong 1 phút

Một chuyến xe đi qua **7 bước**, từ lúc khách nhắn tin đến lúc biết chuyến lãi hay lỗ bao nhiêu:

```mermaid
flowchart LR
    B1["1. Tiếp nhận<br/>& báo giá"] --> B2["2. Chốt cọc<br/>& mở chuyến"]
    B2 --> B3["3. Điều phối<br/>xe + tài xế"]
    B3 --> B4["4. Giao xe<br/>& khởi hành"]
    B4 --> B5["5. Chi phí<br/>dọc đường"]
    B5 --> B6["6. Trả khách<br/>& tính phát sinh"]
    B6 --> B7["7. Quyết toán<br/>& đóng chuyến"]
```

| Bước | Ai là nhân vật chính | AI giúp gì | Kết quả cuối bước |
| :---: | :--- | :--- | :--- |
| 1 | Khách + AI chat | Trả lời xe trống, báo giá từ dữ liệu thật | Lead + Báo giá nháp |
| 2 | Sales | Không (Sales tự quyết) | Chuyến `fleet.trip` được tạo, khách nhận Gmail |
| 3 | Điều phối viên | Gợi ý cặp Xe + Tài xế hợp lệ | Chuyến có xe + tài xế, lịch bị khóa |
| 4 | Tài xế | **Driver Chat** (`get_driver_trips`, checklist) + đọc số km từ ảnh Odometer | Chuyến chuyển `Đang chạy` |
| 5 | Tài xế | Đọc hóa đơn xăng/BOT từ ảnh; **Driver Chat** báo kẹt xe/hỏng xe (`report_trip_incident`) | Phiếu chi gắn đúng chuyến + xe (hoặc cảnh báo khẩn) |
| 6 | Tài xế + hệ thống | **Driver Chat** (`update_driver_trip_chat`) + đọc Odometer cuối | Biết phụ phí vượt km/giờ, tiền thu hộ |
| 7 | Kế toán / Quản lý | Không | Chuyến `Hoàn thành`, có lãi/lỗ ròng |

**Nguyên tắc xuyên suốt:** AI chỉ **gợi ý và đọc ảnh**. Mọi thao tác ghi dữ liệu quan trọng (chốt cọc, gán xe, duyệt chi, đóng chuyến) đều do **người bấm xác nhận** (`BR-05`).

---

## 2. Ví dụ xuyên suốt

**Anh Minh** muốn thuê xe 7 chỗ đi **Vũng Tàu 2 ngày 1 đêm**, khởi hành **sáng thứ Bảy 06:00**, về **tối Chủ nhật**. Anh được **anh Hùng** (bạn của chủ xe) giới thiệu, nên đây là một **cuốc nhận từ đối tác**, nhà xe chia hoa hồng 10% cho anh Hùng.

Số liệu giả định dùng cho cả ví dụ:

| Mục | Giá trị |
| :--- | :--- |
| Giá gói Vũng Tàu 2N1Đ (xe 7 chỗ) | `3.500.000đ` |
| Hệ số cuối tuần | `1,1` → giá hợp đồng **`3.850.000đ`** |
| Cọc 30% | **`1.155.000đ`** |
| Định mức | `280 km`, `48 giờ` |
| Đơn giá vượt | `12.000đ/km`, `80.000đ/giờ` |
| Hoa hồng cho người giới thiệu | `10%` giá hợp đồng = `385.000đ` |

---

## 3. Chi tiết từng bước

### Bước 1 — Tiếp nhận & Báo giá 24/7

**Chuyện gì xảy ra:** Tối thứ Ba lúc 21:30 (ngoài giờ làm việc), anh Minh nhắn trên website: "Cuối tuần này cho mình thuê xe 7 chỗ đi Vũng Tàu 2 ngày 1 đêm". Không cần chờ nhân viên, AI trả lời ngay.

```mermaid
flowchart TD
    A["Khách nhắn tin hỏi thuê xe"] --> B["AI hỏi đủ thông tin:<br/>tuyến, ngày giờ, số người, 1 hay 2 chiều"]
    B --> C["AI tra xe trống và giá gói<br/>từ dữ liệu thật trong Odoo"]
    C --> D{"Khách bức xúc / đòi giá<br/>ngoài bảng / AI lỗi?"}
    D -- Có --> E["Dừng bot, chuyển nhân viên<br/>Handover BR-06"]
    D -- Không --> F{"Khách đồng ý đặt<br/>và đã cho Tên + SĐT?"}
    F -- Chưa --> B
    F -- Rồi --> G["Tạo Lead + Báo giá nháp<br/>cọc 30%"]
```

| Ai | Làm gì |
| :--- | :--- |
| **Khách (anh Minh)** | Nhắn nhu cầu; trả lời các câu AI hỏi thêm; đồng ý đặt và để lại tên, số điện thoại. |
| **AI** | Hỏi đủ thông tin; gọi `check_vehicle_availability` xem xe nào rảnh (ưu tiên xe tiện chuyến chiều về); gọi `get_route_price` lấy giá gói + hệ số; trả lời giá, định mức km/giờ. **Không tự bịa giá.** |
| **Odoo** | Lưu hội thoại vào phiên chat `fleet.ai.session`. **Chưa tạo Lead** khi khách mới hỏi thăm, để tránh Lead rác. Khi khách đồng ý đặt, kiểm tra trùng SĐT rồi tạo hoặc gộp `crm.lead`, tạo `sale.order` nháp ghi **snapshot cứng đơn giá/định mức từ ID bảng giá (`BR-15`)** và cọc 30% *(lưu ý: bản nháp `Draft` chưa giữ suất xe theo `BR-14`, nhưng đơn giá đã được chốt cứng lúc tạo đơn)*. |

**Kết quả bước 1:** Có Lead và Báo giá nháp `3.850.000đ`, cọc `1.155.000đ`, chờ Sales xử lý sáng hôm sau.

**Nếu có sự cố:** Khách giận, đòi giảm giá ngoài bảng, hoặc AI lỗi → dừng bot, tạo Activity khẩn + Gmail cho Sales (`BR-06`). Hội thoại giữ nguyên để Sales đọc tiếp.

---

### Bước 2 — Chốt cọc & Mở chuyến

**Chuyện gì xảy ra:** Sáng thứ Tư, Sales thấy Báo giá nháp của anh Minh. Sales gọi khoảng 30 giây: xác nhận điểm đón, hỏi ai giới thiệu (anh Hùng), hướng dẫn chuyển cọc. Khi nhận được cọc, Sales bấm **Xác nhận**.

```mermaid
flowchart TD
    A["Sales mở Báo giá nháp"] --> B["Gọi khách 30 giây:<br/>xác nhận điểm đón, người giới thiệu, cọc"]
    B --> C{"Khách đồng ý<br/>và đã cọc?"}
    C -- Không --> D["Hủy / giữ Lead để chăm sóc"]
    C -- Có --> E["Sales bấm Xác nhận"]
    E --> Q{"Còn Quota xe 7 chỗ<br/>trùng khung giờ (BR-14)?"}
    Q -- Hết suất --> H["Chặn nhận đơn thường:<br/>nâng cỡ xe / chuyển đối tác"]
    Q -- Còn suất --> F["Ghi timestamp ưu tiên + gửi Gmail/PDF"]
    Q -- Còn suất --> G["Odoo tạo Chuyến fleet.trip<br/>trạng thái Chờ điều phối"]
```

| Ai | Làm gì |
| :--- | :--- |
| **Sales** | Kiểm tra báo giá do AI tạo; gọi khách xác nhận; ghi nhận đã nhận cọc; bấm Xác nhận *(nếu hết xe cùng cỡ thì tư vấn nâng cỡ hoặc chuyển đối tác ngoài)*. |
| **Odoo** | Khóa kiểm tra **`Quota` xe cùng cỡ trống** và lưu **`timestamp` (`confirmed_deposit_at`)** để Điều phối biết ai đặt trước (`BR-14`); gửi Gmail xác nhận kèm PDF; tự tạo `fleet.trip` trạng thái `Chờ điều phối` kèm **bộ đơn giá/định mức đã snapshot (`BR-15`)** từ báo giá. |

**Kết quả bước 2:** Chuyến của anh Minh xuất hiện trong danh sách chờ điều phối.

**Nếu khách hủy sau khi cọc (`BR-04`):**

| Hủy trước giờ khởi hành | Hoàn cọc | Với cọc `1.155.000đ` |
| :--- | :---: | :---: |
| Từ 7 ngày trở lên | 100% | `1.155.000đ` |
| Từ 48 giờ đến dưới 7 ngày | 50% | `577.500đ` |
| Dưới 48 giờ hoặc không đến | 0% | mất cọc |

Khi hủy, Odoo tự nhả lịch xe để chuyến khác dùng được.

---

### Bước 3 — Điều phối Xe + Tài xế & ghi nguồn "bắn cuốc"

**Chuyện gì xảy ra:** Điều phối viên mở chuyến của anh Minh. Thay vì dò Excel, anh bấm nhờ AI gợi ý. AI trả về vài phương án, ví dụ "Xe 51A-123.45 + tài xế Tâm" vì xe cùng cỡ, rảnh cả cuối tuần, tài xế đủ bằng và không nghỉ phép. Điều phối chọn phương án, ghi nguồn chuyến là **"Nhận từ đối tác: anh Hùng, 10%"**, rồi xác nhận.

```mermaid
flowchart TD
    A["Điều phối mở chuyến Chờ điều phối"] --> B["Bấm nhờ AI gợi ý Xe + Tài xế"]
    B --> C["AI trả về các phương án hợp lệ"]
    C --> D["Điều phối chọn 1 phương án<br/>và ghi nguồn chuyến"]
    D --> E{"Odoo kiểm tra BR-01, 02, 03"}
    E -- Không hợp lệ --> F["Báo rõ lý do:<br/>trùng lịch / xe bảo dưỡng / tài xế nghỉ phép / hết hạn giấy tờ"]
    F --> B
    E -- Hợp lệ --> G["Lưu, khóa lịch xe + tài xế<br/>hiện trên Calendar / Kanban"]
    C -. Hết xe cùng cỡ .-> H["Chuyển đối tác ngoài<br/>ghi tên nhà xe + giá giao"]
```

Odoo kiểm tra các điều kiện sau trước khi cho gán:

| Kiểm tra | Ví dụ | Quy tắc |
| :--- | :--- | :--- |
| Xe không trùng lịch, có chừa thời gian đệm sau chuyến trước | Chuyến trước kết thúc 18:00 → xe rảnh từ 19:00 | `BR-01` |
| Xe không đang bảo dưỡng, đăng kiểm/bảo hiểm còn hạn | Xe có phiếu bảo dưỡng chưa đóng → chặn | `BR-02` |
| Tài xế không nghỉ phép, bằng còn hạn và đúng hạng | Tài xế có đơn nghỉ đã duyệt → chặn | `BR-02` |
| Hai điều phối không gán cùng lúc một xe | Người bấm sau nhận thông báo | `BR-03` |

**Ba loại nguồn chuyến điều phối cần ghi:**

| Nguồn | Ý nghĩa | Ảnh hưởng tiền |
| :--- | :--- | :--- |
| Trực tiếp | Khách đặt thẳng, không qua ai | Không có hoa hồng |
| Nhận từ đối tác | Có người giới thiệu (như anh Hùng) | Chi hoa hồng theo % (`BR-08`) |
| Chuyển đối tác ngoài | Nhà xe hết xe, giao cuốc cho nhà xe khác | Ghi tên nhà xe + giá giao, chênh lệch vào lãi/lỗ |

**Kết quả bước 3:** Chuyến có xe + tài xế, tài xế thấy lịch của mình trên điện thoại.

---

### Bước 4 — Giao xe & Khởi hành

**Chuyện gì xảy ra:** Sáng thứ Bảy, tài xế Tâm mở khung **Driver Chat** trên điện thoại nhắn: *"Hôm nay tôi chạy chuyến nào, khách đã cọc bao nhiêu?"* — AI (`get_driver_trips`, chỉ trả đúng chuyến của anh Tâm theo `ir.access`) báo ngay giờ đón, SĐT anh Minh và số tiền mặt dự kiến thu. Sau đó anh Tâm nhắn kèm chụp ảnh: *"Chuẩn bị khởi hành, lốp/đèn/máy lạnh bình thường"* và ảnh công-tơ-mét `42.000 km`.

```mermaid
flowchart TD
    A["Tài xế tích Checklist trước chuyến"] --> B["Chụp ảnh Odometer đầu chuyến"]
    B --> C["AI đọc số km từ ảnh"]
    C --> D{"Ảnh rõ và số hợp lệ?<br/>BR-05"}
    D -- Không --> E["Hiện ô nhập tay dự phòng"]
    D -- Có --> F["Hiện số km để tài xế xem"]
    E --> G["Tài xế xác nhận 1 chạm"]
    F --> G
    G --> H["Ghi km đầu, chuyển Đang chạy"]
```

| Ai | Làm gì |
| :--- | :--- |
| **Tài xế** | Chat hỏi lịch/tiền thu hộ (`get_driver_trips`); nhắn/tích checklist (`update_driver_trip_chat`); chụp ảnh; bấm xác nhận 1 chạm (hoặc nhập tay). |
| **AI** | Trả đúng lịch chuyến của tài xế đó, gom thông tin checklist và đọc số km trên ảnh (`extract_odometer_and_receipt`). |
| **Odoo** | Kiểm tra số mới `>=` số trước đó và không tăng vô lý (`BR-05`); lưu ảnh làm chứng từ; chuyển trạng thái `Đang chạy`. |

**Vì sao cần bước xác nhận:** AI có thể đọc nhầm số. Tài xế nhìn lại và bấm xác nhận để dữ liệu đáng tin cậy.

---

### Bước 5 — Chi phí dọc đường

**Chuyện gì xảy ra:** Tài xế đổ xăng `650.000đ` và qua trạm BOT `120.000đ`. Mỗi lần, anh chụp ảnh hóa đơn gửi vào ứng dụng.

```mermaid
flowchart TD
    A["Tài xế chụp ảnh hóa đơn xăng / BOT"] --> B["AI đọc số lít, số tiền, ngày"]
    B --> C["Hiện tóm tắt cho tài xế xem"]
    C --> D["Tài xế xác nhận 1 chạm"]
    D --> E["Odoo tạo phiếu chi hr.expense<br/>gắn đúng chuyến + đầu xe + ảnh gốc"]
```

**Kết quả bước 5:** Phiếu chi đã nằm sẵn đúng chuyến và đúng xe, **kế toán không phải ghép chứng từ giấy** vào cuối chuyến. Khoản vượt ngưỡng cấu hình cần Quản lý duyệt (`BR-10`).

---

### Bước 6 — Trả khách & Tự tính phát sinh

**Chuyện gì xảy ra:** Tối Chủ nhật, anh Tâm trả khách xong, nhắn vào **Driver Chat**: *"Đã trả khách xong, thu hộ 3.215.000đ tiền mặt, xe bình thường"* (`update_driver_trip_chat`), làm **Checklist sau chuyến** và chụp Odometer cuối `42.310 km`. Hệ thống tự tính, anh không phải nhẩm.

```mermaid
flowchart TD
    A["Tài xế làm Checklist sau chuyến"] --> B["Chụp Odometer cuối"]
    B --> C["AI đọc, tài xế xác nhận 1 chạm"]
    C --> D["Odoo tính km thực = km cuối - km đầu"]
    D --> E["So với định mức → tính phụ phí vượt km / giờ"]
    E --> F["Ghi tiền mặt tài xế thu hộ"]
    F --> G["Cộng km tích lũy vào xe"]
    G --> H["Tự tính hoa hồng bắn cuốc"]
```

**Cách tính trong ví dụ (`BR-07`, dùng bộ giá đã snapshot theo `BR-15` trên `fleet.trip` — kể cả khi Quản lý đổi bảng giá mới về sau):**

| Khoản | Cách tính | Kết quả |
| :--- | :--- | :---: |
| Km thực | `42.310 − 42.000` | `310 km` |
| Vượt km | `310 − 280 = 30 km` × `12.000đ` | `360.000đ` |
| Vượt giờ | `2 giờ` × `80.000đ` | `160.000đ` |
| **Phụ phí** | `360.000 + 160.000` | **`520.000đ`** |
| Tổng khách phải trả | `3.850.000 + 520.000` | **`4.370.000đ`** |
| Đã cọc | | `1.155.000đ` |
| **Tiền mặt tài xế thu hộ** | `4.370.000 − 1.155.000` | **`3.215.000đ`** |

Km tích lũy của xe cũng được cộng thêm để Odoo biết **khi nào xe tới mốc bảo dưỡng** (`BR-12`).

---

### Bước 7 — Quyết toán & Đóng chuyến

**Chuyện gì xảy ra:** Tài xế nộp tiền mặt thu hộ cho kế toán. Kế toán đối chiếu, duyệt các phiếu chi, rồi đóng chuyến. Hệ thống hiện ngay chuyến này lãi bao nhiêu.

```mermaid
flowchart TD
    A["Tài xế nộp tiền mặt thu hộ"] --> B["Kế toán đối soát số tiền"]
    B --> C{"Khớp số liệu?<br/>BR-09"}
    C -- Không --> D["Cảnh báo, xử lý chênh lệch<br/>chưa đóng chuyến"]
    D --> B
    C -- Có --> E["Kế toán duyệt phiếu chi<br/>và công nợ hoa hồng"]
    E --> F["Đóng chuyến: Hoàn thành"]
    F --> G["Ghi Lãi / Lỗ ròng vào sổ đầu xe"]
```

**Tiền tài xế nộp `[ĐÃ CHỐT]` (`BR-09`):** Tài xế tự ứng xăng và BOT có hóa đơn hợp lệ (`770.000đ`) **được khấu trừ thẳng khi nộp tiền mặt thu hộ**: `3.215.000 − 770.000` = **`2.445.000đ`**. Trường hợp khách chuyển khoản `100%` (tài xế không cầm tiền mặt), kế toán hoàn ứng riêng cho tài xế qua phiếu chi `hr.expense`.

**Lãi/Lỗ ròng của chuyến (`FR-09`):**

| Khoản | Số tiền |
| :--- | :---: |
| Doanh thu = giá hợp đồng + phụ phí (`3.850.000 + 520.000`) | `4.370.000đ` |
| Xăng | `650.000đ` |
| BOT | `120.000đ` |
| Phụ cấp tài xế | `500.000đ` |
| Hoa hồng anh Hùng (10% giá hợp đồng) | `385.000đ` |
| **Tổng chi phí** | **`1.655.000đ`** |
| **Lãi ròng** (`4.370.000 − 1.655.000`) | **`2.715.000đ`** |

**Công thức hoa hồng `[ĐÃ CHỐT]` (`BR-08`):** Hoa hồng bắn cuốc tính theo `%` trên **giá hợp đồng gốc** (`3.850.000đ`), không tính trên phần phụ phí vượt km/giờ phát sinh dọc đường.

---

## 4. Các Luồng Phụ Thường Gặp

### 4.1. Xe hỏng giữa chuyến

**Tình huống:** Đang chạy trên đường, xe của anh Tâm nổ lốp, anh nhắn ngay vào **Driver Chat**: *"Xe 51A-123.45 bị nổ lốp ở Long Thành, không đi tiếp được"*.

```mermaid
flowchart TD
    A["Tài xế nhắn báo hỏng xe trên Driver Chat"] --> B["AI gọi report_trip_incident → Tài xế xác nhận 1 chạm"]
    B --> C["Bật cảnh báo khẩn cho Điều phối & chạy reassign_trip"]
    C --> D["AI tìm xe thay: cùng cỡ, nếu không có thì xe lớn hơn hoặc giờ lân cận"]
    D --> E["Điều phối xác nhận 1 chạm đổi xe"]
    E --> F["Mở maintenance.request khóa xe hỏng & gửi Gmail báo khách"]
```

Chi phí cứu hộ/sửa chữa tính cho **xe hỏng**, không tính cho chuyến thay thế (`BR-13`).

### 4.2. Khách hủy chuyến
Sales bấm Hủy → Odoo tính hoàn cọc theo bảng ở Bước 2 (`BR-04`) → nhả lịch xe và tài xế → gửi Gmail xác nhận hủy.

### 4.3. Bảo dưỡng và giấy tờ (chạy song song, không chờ có chuyến)

```mermaid
flowchart TD
    A["Km tích lũy tăng sau mỗi chuyến"] --> B{"Tới mốc bảo dưỡng<br/>hoặc sắp hết hạn giấy tờ?"}
    B -- Chưa --> A
    B -- Sắp tới --> C["Cron nhắc trước hạn<br/>(Nâng cao)"]
    B -- Tới hạn --> D["Mở maintenance.request<br/>khóa xe khỏi điều phối BR-02"]
    D --> E["Sửa chữa xong, đóng phiếu"]
    E --> F["Xe khả dụng trở lại"]
```

- **MVP:** mở phiếu bảo dưỡng thì xe bị khóa; đóng phiếu thì mở lại; chi phí gắn vào xe.
- **Nâng cao:** Cron tự nhắc đăng kiểm, bảo hiểm, bằng lái (`BR-12`).

### 4.4. Hết xe → chuyển cuốc cho đối tác
Khi điều phối không còn xe phù hợp, thay vì từ chối khách, ghi nguồn chuyến là **"Chuyển đối tác ngoài"** kèm tên nhà xe nhận và giá giao. Nhà xe vẫn giữ khách và ăn chênh lệch (`BR-08`).

---

## 5. Tóm tắt "Việc của từng người trong một chuyến"

| Vai trò | Việc phải làm | Khi nào |
| :--- | :--- | :--- |
| **Khách** | Nhắn nhu cầu → để lại tên, SĐT → chuyển cọc → nhận Gmail xác nhận | Bước 1, 2 |
| **Sales** | Gọi xác nhận 30 giây → bấm Xác nhận cọc; xử lý ca Handover; xử lý hủy | Bước 2, ngoại lệ |
| **Điều phối** | Nhờ AI gợi ý → chọn Xe + Tài xế → ghi nguồn chuyến; xử lý xe hỏng; mở phiếu bảo dưỡng | Bước 3, luồng phụ |
| **Tài xế** | **Driver Chat** (hỏi lịch, checklist, báo sự cố/kẹt xe, chốt trả khách) + chụp ảnh Odometer/hóa đơn → xác nhận 1 chạm → nộp tiền thu hộ | Bước 4, 5, 6, 7 |
| **Kế toán / Quản lý** | Đối soát tiền mặt → duyệt phiếu chi + hoa hồng → đóng chuyến → xem lãi/lỗ | Bước 7 |
| **AI** | Chat đặt xe & báo giá thật; **Driver Chat** (trả lịch, gom checklist/sự cố); gợi ý điều phối; đọc ảnh. **Không** tự chốt, tự duyệt | Bước 1, 3, 4, 5, 6 |

## 6. Dữ liệu được tạo ra qua từng bước

| Sau bước | Dữ liệu mới trong Odoo |
| :---: | :--- |
| 1 | `fleet.ai.session`, `crm.lead`, `sale.order` (nháp) |
| 2 | `fleet.trip` (Chờ điều phối), Gmail xác nhận |
| 3 | Gán xe + tài xế, nguồn chuyến, khóa lịch |
| 4 | Ảnh + số Odometer đầu, Checklist trước chuyến |
| 5 | `hr.expense` gắn chuyến + xe, ảnh hóa đơn |
| 6 | Ảnh + số Odometer cuối, phụ phí, tiền thu hộ, hoa hồng, km tích lũy |
| 7 | Chuyến `Hoàn thành`, lãi/lỗ ròng theo xe |
