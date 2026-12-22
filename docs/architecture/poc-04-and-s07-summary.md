# Báo cáo Kiểm chứng `POC-04` (Concurrency & Tương thích) & Tổng hợp `POC-01..05` (`Odoo 20.0`)

- **Ticket:** `PEAK-29` (Quân — `@nguyenduyquan0609-cyber`)
- **Ngày kiểm chứng:** `21/12/2026`
- **Môi trường:** Docker `odoo:20` (`Odoo 20.0-20261215`) + `postgres:16-alpine` (database `odoo_peak`)
- **Mã nguồn kiểm chứng:**
  - Script 2-thread thực tế: [run_poc_04.py](../../odoo_addons/peak_fleet_ai/scripts/run_poc_04.py)
  - Bộ test tự động (`TransactionCase`): [test_poc_04_concurrency.py](../../odoo_addons/peak_fleet_ai/tests/test_poc_04_concurrency.py)
  - Vá lỗi `savepoint()` phát hiện từ `POC-04`: [fleet_trip.py](../../odoo_addons/peak_fleet_ai/models/fleet_trip.py)

---

## 1. Kết quả Kiểm chứng Tự động (`--test-enable`) & Script 2-Thread Thực tế

### 1.1. Unit Tests trên Docker Odoo `20.0` (`--test-enable`)

```powershell
docker compose exec -T odoo odoo -d odoo_peak --no-http --test-enable --test-tags /peak_fleet_ai -u peak_fleet_ai --stop-after-init
```

- Kết quả: **`0 failed, 0 error(s) of 15 tests when loading database 'odoo_peak'`** (`exit code 0`), gồm `7` test `fleet.trip`, `5` test phân quyền/checklist và `3` test `TestPoc04ConcurrencyAndCompat` (`pg_try_advisory_xact_lock` trên 2 PostgreSQL cursor độc lập, `Quota` slot cuối + savepoint rollback, và tương thích `hr.leave` / `sale.order` / `maintenance.request`).

### 1.2. Live 2-Thread Concurrency Script (`odoo shell`)

```powershell
Get-Content odoo_addons/peak_fleet_ai/scripts/run_poc_04.py -Raw | docker compose exec -T odoo odoo shell -d odoo_peak --no-http
```

- Kết quả thô thực tế (`POC04_SCRIPT_EXIT=0`, dọn sạch bản ghi test sau khi chạy):

```text
2026-12-21 14:30:08,802 122 ERROR odoo_peak odoo.sql_db: bad query: b'SELECT id FROM fleet_vehicle WHERE id IN (40) ORDER BY id FOR UPDATE NOWAIT'
ERROR: could not obtain lock on row in relation "fleet_vehicle"

[PASS] POC-04A 2-Thread FOR UPDATE NOWAIT: {'t2': {'ok': False, 'error_type': 'UserError', 'message': 'The selected vehicle or driver is currently being confirmed by another dispatcher. Please refresh and try again.', 'latency_ms': 34.23}, 't1': {'ok': True, 'state': 'confirmed'}} DB states=(confirmed, draft)
[PASS] POC-04B 2-Thread pg_advisory_xact_lock Quota (2 slots, 1 used, 2 competing): {'SO_B': {'ok': True, 'order_state': 'sale', 'trip_id': 90, 'remaining_before': 1, 'latency_ms': 146.12}, 'SO_A': {'ok': False, 'error': 'Het Quota hang 7 cho (active=2/2); rollback don.', 'latency_ms': 151.02}} confirmed_trips=2
[PASS] POC-04C Compatibility: {'hr_leave_vn_timezone_blocked': True, 'maintenance_request_id': 5, 'maintenance_has_vehicle_id_on_main': False}
POC04_SCRIPT_EXIT=0
```

---

## 2. Hai Phát hiện Kỹ thuật Quan trọng trên `Odoo 20.0` + `PostgreSQL 16`

Việc chạy 2 thread thật (thay vì chỉ mock đơn luồng) đã phát hiện **2 vấn đề kỹ thuật cốt lõi** cần khóa chặt trước Sprint 2:

1. **Bắt buộc bọc `SAVEPOINT` quanh `SELECT ... FOR UPDATE NOWAIT` (`fleet_trip.py`):**
   - Trước khi vá: khi PostgreSQL thật trả lỗi `LockNotAvailable (55P03)`, toàn bộ transaction hiện tại lập tức bị đánh dấu `aborted` (`InFailedSqlTransaction`), khiến ngay cả hàm dịch chuỗi lỗi `_("...")` ở `except` (do gọi `res.users.context_get()`) cũng văng `psycopg2.errors.InFailedSqlTransaction` thay vì trả `UserError` sạch. Mock test đơn luồng trong `PEAK-12` không tái hiện được trạng thái `aborted` này của Postgres.
   - Đã khắc phục ngay trong `PEAK-29`: bọc `with self.env.cr.savepoint():` quanh 2 lệnh `FOR UPDATE NOWAIT` trong `fleet.trip._acquire_resource_locks()`, đảm bảo PostgreSQL rollback savepoint sạch trước khi raise `UserError` (latency từ chối luồng 2: **`34.23 ms`**).
2. **`Odoo 20.0` chạy `REPEATABLE READ` — Lưu ý Bắt buộc cho `pg_advisory_xact_lock` (`BR-14` / `PEAK-17`):**
   - Kết quả đo trực tiếp `SHOW transaction_isolation;` trên `odoo_peak`: **`('repeatable read',)`**.
   - Hệ quả thực tế đã tái hiện: nếu Thread B gọi `SELECT pg_advisory_xact_lock(...)` trên **cùng transaction/cursor** dùng để đếm `Quota`, snapshot MVCC của Thread B bị đóng băng *trước khi* Thread A commit; sau khi Thread A nhả khóa, Thread B vẫn đọc snapshot cũ (`remaining = 1`) và cho xác nhận vượt suất.
   - **Giải pháp chuẩn chốt cho `PEAK-17` (Sprint 2):** Tách cursor khóa (`lock_cr = Registry(dbname).cursor()`) gọi `pg_advisory_xact_lock(hashtext(key))` **trước khi** mở transaction/cursor nghiệp vụ (`biz_cr`) đếm `Quota` và xác nhận `sale.order` -> `fleet.trip`, rồi mới `lock_cr.rollback()/close()`. Khi đó Thread thua mở `biz_cr` *sau* khi Thread thắng đã commit, đọc đúng `active = 2/2` (`remaining = 0`) và rollback sạch.

---

## 3. Kiểm tra Tương thích Module Cộng đồng `Odoo 20.0`

| Thành phần kiểm tra | Kết quả trên `Odoo 20.0-20261215` | Ghi chú triển khai |
| :--- | :---: | :--- |
| **`hr_holidays` (`hr.leave`) + Múi giờ VN** | **Tương thích (`PASS`)** | Odoo 20 dùng `work_entry_type_id` (`hr.work.entry.type`), lưu `date_from`/`date_to` naive UTC trong DB. Ca test nghỉ `08:00–17:00 VN` (`01:00–10:00 UTC`) chặn chính xác chuyến `07:30–09:30 VN` bằng `ValidationError`. |
| **`sale_management` (`sale.order`)** | **Tương thích (`PASS`)** | Xác nhận đơn dịch vụ (`type='service'`) chuyển `draft -> sale` sạch trong luồng khóa Quota cọc `pg_advisory_xact_lock`. |
| **`maintenance` (`maintenance.request`)** | **Xác nhận `POC-01` (`False` trên `main`)** | Trên `main` trước `PEAK-18`, `maintenance.request` yêu cầu `equipment_id` và chưa có `vehicle_id` (`maintenance_has_vehicle_id_on_main: False`), khớp kế hoạch mở rộng `maintenance_ext.py` ở Sprint 2 (`PEAK-18`). |

---

## 4. Bảng Tổng hợp Chốt `POC-01..05` trên `Odoo 20.0` Community

| Mã POC | Nội dung kiểm chứng | Tài liệu bằng chứng | Trạng thái | Quyết định Kiến trúc chốt |
| :---: | :--- | :--- | :---: | :--- |
| **`POC-01`** | Khả năng nối `maintenance.request` với `fleet.vehicle` & cài sạch 10 module Community | [poc-01-02-evidence.md](poc-01-02-evidence.md) | **PASS (`16/12/2026`)** | Dùng Odoo `20.0` Community + mở rộng `vehicle_id` trong `PEAK-18`. |
| **`POC-02`** | `hr.expense` + gắn chuyến `trip_id` + xác thực `mail.thread` (PDF/ảnh hóa đơn) | [poc-01-02-evidence.md](poc-01-02-evidence.md) | **PASS (`16/12/2026`)** | Kết nối `hr.expense` với `fleet.trip` qua `trip_id` trong `PEAK-21`. |
| **`POC-03`** | Vision JSON đọc Odometer & hóa đơn xăng (`10` ảnh mẫu: `5` rõ + `5` mờ/tối) | [poc-03-05-evidence.md](poc-03-05-evidence.md) *(đã merge `main` `489fa1d`)* | **Verified (`21/12/2026`)** | `5/5` ảnh rõ đạt `confidence='high'`, `5/5` ảnh mờ trả `null` + `confidence='low'`, avg `3516 ms` trên `gemini-3.5-flash-lite`. |
| **`POC-04`** | `FOR UPDATE NOWAIT` 2 thread + `pg_advisory_xact_lock` `Quota` + tương thích `hr.leave`/`sale`/`maintenance` | Tài liệu này (`PEAK-29`) | **PASS (`21/12/2026`)** | Dùng `savepoint()` cho `NOWAIT` và tách `lock_cr` trước `biz_cr` do `REPEATABLE READ` để chống double-booking & vượt Quota `100%`. |
| **`POC-05`** | Latency Tool Calling multi-turn giữ `thoughtSignature` trên `gemini-3.5-flash-lite` + fallback | [poc-03-05-evidence.md](poc-03-05-evidence.md) *(đã merge `main` `489fa1d`)* | **Verified (`21/12/2026`)** | `Turn 1`: `1.22s`, `Turn 2`: `1.18s` (đạt `< 8–10s`), bảo toàn `thoughtSignature` + fallback `HTTP_400` (`AUTH_ERROR`) không văng 500. |

**Kết luận S07:** Toàn bộ `5/5` giả định kỹ thuật `POC-01..05` đã được kiểm chứng thực tế trên `Odoo 20.0-20261215` (`PostgreSQL 16` + `gemini-3.5-flash-lite`), sẵn sàng làm nền tảng triển khai Sprint 2–5.
