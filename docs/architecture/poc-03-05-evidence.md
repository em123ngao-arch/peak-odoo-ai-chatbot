# Báo cáo Kiểm chứng `Smoke Test`, `POC-03` (Vision) & `POC-05` (`gemini-3.5-flash-lite`)

- **Ngày kiểm chứng:** `21/12/2026`
- **Model kiểm chứng thực tế:** `gemini-3.5-flash-lite` qua endpoint `generativelanguage.googleapis.com/v1beta/models/gemini-3.5-flash-lite:generateContent`
- **Mã nguồn dịch vụ:** [gemini_client.py](../../odoo_addons/peak_fleet_ai/services/gemini_client.py) · **Mock tests:** [test_gemini_client_mock.py](../../odoo_addons/peak_fleet_ai/tests/test_gemini_client_mock.py) · **Benchmark script:** [run_poc_03_05.py](../../odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py)

---

## 1. Unit Test Tự động (Mock JSON + Docker Odoo 20.0 `--test-enable`)

- **Standalone Python (chạy trực tiếp ngoài Odoo, không cần cài `odoo`/`psycopg2`):**
  ```powershell
  python odoo_addons/peak_fleet_ai/tests/test_gemini_client_mock.py -v
  ```
  Kết quả: **`Ran 6 tests in 0.009s` — `OK`** (`STANDALONE_EXIT=0`).
  *(Lưu ý: không dùng `python -m unittest odoo_addons/...` khi chạy ngoài Docker vì package `peak_fleet_ai/__init__.py` import `models` phụ thuộc Odoo/`psycopg2`.)*
- **Trong Docker Odoo `20.0-20261203` (`odoo_peak_all_s1` sau khi gộp `PR #14, #17, #18`):**
  ```powershell
  docker compose exec -T odoo odoo -d odoo_peak_all_s1 --no-http --test-enable --test-tags /peak_fleet_ai -u peak_fleet_ai --stop-after-init
  ```
  Kết quả: **`0 failed, 0 error(s) of 18 tests when loading database 'odoo_peak_all_s1'`** (`DOCKER_S1_EXIT=0`, gồm `6/6` `TestGeminiClientMock` + `7/7` `TestFleetTrip` + `5/5` `TestPeakSecurityAndChecklist`).

---

## 2. Live `Smoke Test` & `POC-05` — Multi-turn `thoughtSignature` & Fault Injection

- **Lệnh đã chạy:** `python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --poc05` (`POC05_EXIT=0`).
- **Phát hiện thực tế từ API `gemini-3.5-flash-lite`:**
  - Trường chữ ký suy luận trả về trong `candidates[0].content.parts[0]` là **`thoughtSignature`** (camelCase) kèm `functionCall.id`. Vì `gemini_client.py` bảo toàn nguyên mảng `model_parts`, lượt `Turn 2` gửi lại `role: "model"` + `functionResponse` hoạt động chính xác qua REST `generateContent`.
- **Kết quả đo thực tế (`21/12/2026`, bản cập nhật sau review PR #16):**
  - `Turn 1` (`get_route_price`, `HCM-VT`, `16` chỗ): `ok = true`, `has_thought_signature = true`, latency **`1469 ms` (`1.47s`)**.
  - `Turn 2` (replay `model_parts` + `functionResponse`): `ok = true`, latency **`1952 ms` (`1.95s`)**, trả lời: *"Giá xe 16 chỗ tuyến Hồ Chí Minh - Vũng Tàu là **3.200.000 VNĐ** (đã bao gồm 220 km)."*
  - **Fault injection (API key sai):** trả `{ok: false, fallback: true, error_code: "AUTH_ERROR", status_code: 400, latency_ms: 590}` (đã nhận diện cả HTTP `400 API_KEY_INVALID`), log mask key (`***0000`) và không gây HTTP 500.

---

## 3. Live `POC-03` — Vision JSON (`10` ảnh mẫu tổng hợp: `5` rõ + `5` mờ/tối)

> **Lưu ý trung thực & Tái lập bộ ảnh kiểm thử:** Bộ 10 ảnh chạy bên dưới là **ảnh kiểm thử tổng hợp tạo bằng Python Pillow (`480x220` PNG)** mô phỏng Odometer/hóa đơn xăng (5 ảnh nét, 5 ảnh làm mờ `GaussianBlur radius=3.5` / giảm sáng `0.38–0.75`). Để tái lập đúng 10 ảnh mẫu trên máy bất kỳ có cài Pillow:
> ```powershell
> python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --generate-fixtures ./tmp_poc03_images
> python odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --vision-dir ./tmp_poc03_images
> ```
> Có thể thay thư mục bằng ảnh chụp điện thoại thực tế trước buổi demo cuối.

- **Tổng kết 10/10 lượt gọi API thật (`time.sleep(2.0)` giữa các ảnh, `0` lỗi `429`):**
  - **5/5 ảnh rõ (`01..05`):** nhận diện đúng `100%` số km Odometer (`125430`, `89210`, `142880`) và tổng tiền (`885000`, `720000`, `550000`), `confidence = "high"`.
  - **5/5 ảnh mờ/tối/không đọc được (`06..10`):** không bịa số (`odometer_km = null`, `total_amount = null`), trả **`confidence = "low"`** (`100%` kích hoạt luồng nhập tay dự phòng phía `PEAK-20`).
  - **Latency trung bình:** **`3516 ms` (`~3.52s` / ảnh)** — min `2587 ms`, max `4518 ms` (đạt mục tiêu `< 8–10s`).

| # | Tên ảnh fixture | Kết quả `parsed` | `confidence` | Latency |
| :-: | :--- | :--- | :---: | :---: |
| 1 | `01_clear_odo.png` (`ODO: 125430 km`) | `odometer_km: 125430` | `high` | `2741 ms` |
| 2 | `02_clear_odo.png` (`ODO: 089210 km`) | `odometer_km: 89210` | `high` | `2587 ms` |
| 3 | `03_clear_fuel.png` (`TOTAL: 885000 VND`) | `total_amount: 885000` | `high` | `4518 ms` |
| 4 | `04_clear_fuel.png` (`TOTAL: 720000 VND`) | `total_amount: 720000` | `high` | `3902 ms` |
| 5 | `05_clear_mixed.png` (`ODO: 142880`, `550000`) | `odometer_km: 142880, total_amount: 550000` | `high` | `3954 ms` |
| 6 | `06_blur_odo.png` *(làm mờ)* | `odometer_km: null, total_amount: null` | `low` | `3948 ms` |
| 7 | `07_blur_fuel.png` *(làm mờ)* | `odometer_km: null, total_amount: null` | `low` | `3650 ms` |
| 8 | `08_dark_odo.png` *(mờ + tối)* | `odometer_km: null, total_amount: null` | `low` | `3315 ms` |
| 9 | `09_dark_fuel.png` *(mờ + tối)* | `odometer_km: null, total_amount: null` | `low` | `3589 ms` |
| 10 | `10_unreadable.png` *(không đọc được)* | `odometer_km: null, total_amount: null` | `low` | `2957 ms` |
