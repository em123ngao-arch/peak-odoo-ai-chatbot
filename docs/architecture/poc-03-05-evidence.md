# Báo cáo Kiểm chứng `Smoke Test`, `POC-03` (Vision) & `POC-05` (`gemini-3.5-flash-lite`)

- **Ngày kiểm chứng:** `21/12/2026` *(bổ sung kiểm chứng ảnh thật `POC-03`, `POC-05` & `8/8` mock tests ngày `24/12/2026` trên nhánh `feat/PEAK-14_real-vision-cli`)*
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

---

## 4. Kiểm chứng Bổ sung trên Ảnh Thật & Re-run `POC-05` (`24/12/2026`, nhánh `feat/PEAK-14_real-vision-cli`)

### 4.1. Mock Unit Tests Offline (`0` token)
```powershell
python -B odoo_addons/peak_fleet_ai/tests/test_gemini_client_mock.py -v
```
- Kết quả: **`Ran 8 tests in 0.005s` — `OK`** (`MOCK_EXIT=0`; chủ task tự chạy tay trước đó: `8/8 OK` trong `0.020s`).
- *Ghi chú trung thực:* `test_04` tên ghi `400_401` nhưng thân hàm hiện mới mock `Timeout` + HTTP `400 API_KEY_INVALID` (chưa mock HTTP `401`); `test_05` chưa assert `mock_post.call_count == 2`.

### 4.2. Live `POC-05` (`--poc05 --no-prompt` & `--smoke --no-prompt`)
- **`--poc05 --no-prompt` (`POC05_EXIT=0`):**
  - `Turn 1`: `ok = true`, `turn1_has_thought_signature = true`, `get_route_price(route_code="HCM-VT", seat_class=16)`, latency **`738 ms`**.
  - `Turn 2`: `ok = true`, latency **`1312 ms`**, reply: *"Giá thuê xe 16 chỗ tuyến HCM đi Vũng Tàu là **3.200.000 VNĐ** (đã bao gồm 220 km)."*
  - **Fault injection (key giả):** `ok = false`, `fallback = true`, `error_code = "AUTH_ERROR"`, `status_code = 400`, latency **`836 ms`**, log che key `***0000`.
- **`--smoke --no-prompt` riêng cùng buổi (`SMOKE_EXIT=0`):** `Turn 1` `1153 ms` (`thoughtSignature = true`), `Turn 2` `3029 ms`.
- *Lưu ý:* `DEMO_TOOLS` dùng giá mẫu cứng (`3.200.000 VNĐ`); nối ORM database Odoo thật thuộc phạm vi `PEAK-16` (Sprint 2).

### 4.3. Live `POC-03` trên `9` Ảnh Chụp Thật (`img_test/`, gitignored local)
```powershell
python -B odoo_addons/peak_fleet_ai/scripts/run_poc_03_05.py --vision-dir img_test --no-prompt
```
- Kết quả batch (`VISION_EXIT=0`, `time.sleep(2.0)` giữa các ảnh, `0` lỗi `429`): **`min = 1389 ms | avg = 3878 ms | max = 7108 ms`** (tất cả `< timeout 15s`).
- Chủ task tự tay chạy trước đó `2` ảnh lẻ: `bill-cay-xăng.jpg` (`null/low`, `9374 ms`) và `bill_chuan.png` (`600000`, `high`, `7650 ms`).

| # | File trong `img_test/` | Odometer | Tổng tiền (VND) | `confidence` | Latency | Ghi nhận đối chiếu trực quan |
| :-: | :--- | :---: | :---: | :---: | :---: | :--- |
| 1 | `bill-cay-xăng.jpg` | `-` | `-` | `low` | `6140 ms` | Màn hình LED cột bơm xăng có bóng chấm mờ (`22 KB`); prompt chưa hỗ trợ LED nên không bịa số |
| 2 | `bill-chuptay.webp` | `-` | `1316400` | `high` | `5797 ms` | Khớp hóa đơn `1.316.400đ` (`1.196.727 + 119.673`) |
| 3 | `bill-mo.jpg` | `-` | `35056.0` | `high` | `7108 ms` | Khớp hóa đơn nhỏ/hơi mờ (`35.056đ`) |
| 4 | `bill_chuan.png` | `-` | `600000.0` | `high` | `1814 ms` | Khớp hóa đơn Petrolimex (`545.455 + 54.545 = 600.000đ`) |
| 5 | `download.webp` | `120629` | `-` | `high` | `1662 ms` | Khớp (`PASS`) |
| 6 | `mo.webp` | `-` | `-` | `low` | `5345 ms` | Mờ, không bịa số (`PASS`) |
| 7 | `odo-ro1.jpg` | `349999` | `-` | `high` | `1389 ms` | Khớp, bỏ qua trip `593.5` |
| 8 | `odo-ro2.jpg` | `115040` | `-` | `high` | `1923 ms` | Khớp lần này *(ghi nhận trung thực: trước đó cùng ảnh từng đọc thành `1150406` khi gộp bánh xe thập phân trắng)* |
| 9 | `wase.jpg` | `2570` | `-` | `high` | `3731 ms` | Khớp (`2570.3 km`; lần trước đo `10931 ms`) |

- *Bổ sung lượt chạy lại cùng ngày sau khi đồng bộ `img_test/expected.json` cho đủ `9` ảnh:* **`Total: 9 | PASS: 8 | FAIL: 1 | CHECK: 0`** (`VISION_EXIT=1`, `min = 1744 ms | avg = 3652 ms | max = 6174 ms`). Ảnh `FAIL` duy nhất là **`odo-ro2.jpg`** (lần này trả `null/low`, khác với `115040/high` ở lượt trước và `1150406/high` trước đó — xác thực rõ tính dao động thực tế trên đồng hồ bụi bị kim che một phần & bánh xe thập phân trắng).

### 4.4. Hạn chế Trung thực & Hướng Xử lý cho Sprint 2–3
- Bộ ảnh thật mới có **`9/10`** ảnh; ảnh mẫu công-tơ-mét rõ web dùng đơn vị `MPH` (trừ `wase.jpg` là `km/h` thật tại VN).
- Kết quả Vision có thể dao động giữa các lần chạy (điển hình `odo-ro2.jpg`: `1150406` vs `115040`) vì chưa đặt `temperature = 0` và prompt chưa cảnh báo rõ bánh xe thập phân khác màu bên phải / màn hình LED cột bơm xăng → **bắt buộc giữ bước tài xế xác nhận/sửa tay 1 chạm trong `PEAK-20`**.
- `VISION_OCR_SCHEMA` hiện chỉ gồm `odometer_km`, `total_amount`, `confidence` (chưa tách `receipt_type` xăng vs BOT hay số lít cho bài toán cảnh báo hao xăng `PEAK-22`).
- `extract_vision_json` mới kiểm tra `isinstance(parsed, dict)`, chưa kiểm tra kiểu từng cột bằng Python.
