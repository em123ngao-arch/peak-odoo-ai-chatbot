# Bản ghi Kiểm chứng (`Evidence Note`) `POC-01` & `POC-02` (`16/12/2026`)

- **Người thực hiện / Xác minh:** Nguyễn Duy Bảo (`@em123ngao-arch`)
- **Môi trường Docker kiểm chứng:** `docker-compose.yml` (`postgres:16-alpine` container `peak-odoo-db` + `odoo:20` container `peak-odoo-web`)
- **Phiên bản Odoo thực tế bên trong image `odoo:20`:** `Odoo 20.0-20261203` (`Python 3.12+` runtime có sẵn `requests 2.31.0`)
- **Phạm vi kết luận trung thực:** Đây là **bản ghi kiểm chứng (`Evidence Note`)** kèm đầu ra lệnh thô đính kèm tại [poc-01-02-raw.txt](poc-01-02-raw.txt) (đã bổ sung log chạy lại `-i peak_fleet_ai` trên DB sạch `odoo_peak_clean_d7` với `INSTALL_EXIT=0`, `-u` với `UPGRADE_TEST_EXIT=0` và `odoo shell` với `SHELL_EXIT=0` ngày `21/12/2026`) và bảng đối chiếu luồng mặc định tại [standard-odoo-baseline.md](standard-odoo-baseline.md). Kết quả chỉ chứng minh được skeleton `peak_fleet_ai` cài sạch cùng 10 module `depends` và thao tác tạo/duyệt `hr.expense` cơ bản chạy được trên image `odoo:20.0-20261203`. **Chưa** chứng minh toàn bộ kiến trúc (còn `POC-04`, `hr_holidays`, `sale_management` + `Quota` lock, và custom view/quyền `maintenance.request` phải kiểm chứng ở Sprint 1 đến `22/12/2026`; riêng `Smoke Test`, `POC-03` & `POC-05` đã được kiểm chứng trên nhánh `PEAK-14`). Trạng thái trên `main` hiện có khung `__init__.py` & `__manifest__.py`.

---

## 1. Bằng chứng `POC-01` — Cài sạch `peak_fleet_ai` & Kiểm tra Field/App trên `Odoo 20.0`

### Lệnh đã chạy
```powershell
docker compose up -d
docker compose exec -T odoo odoo -d odoo_peak -i peak_fleet_ai --stop-after-init
```

### Kết quả thực tế quan sát được (`16/12/2026`)
- Exit code: `0` (`88 modules loaded in 53.52s, 62443 queries`, `Registry loaded in 64.870s`), `0 ERROR` *(chỉ có 1 warning không chặn của core `mail`: `markdown2 is not installed, markdown will not be rendered`)*.
- Kiểm tra trên web `http://localhost:8069/odoo/apps`: module `PEAK Fleet & Transport AI` (`peak_fleet_ai`) hiển thị trạng thái đã cài (`Module Info`).
- Kiểm tra qua `odoo shell -d odoo_peak --no-http`:
  - Toàn bộ `10` app trong `depends` (`fleet`, `hr_fleet`, `maintenance`, `hr`, `hr_holidays`, `hr_expense`, `crm`, `sale_management`, `account`, `mail`) + `peak_fleet_ai` đều có `state = 'installed'`.
  - `fleet.vehicle._fields['driver_employee_id']` tồn tại và trỏ tới `hr.employee`; ngoài ra có sẵn `seats`, `odometer`, `odometer_unit`, `fuel_type`, `future_driver_employee_id`.
  - **Phát hiện thực tế trên `maintenance.request` (UI + `odoo shell` + view XML):** Trên model Python `maintenance.request`, `equipment_id.required` = `False` và **chưa có** `vehicle_id`; tuy nhiên trên XML form view `maintenance.hr_equipment_request_view_form` lại gán cứng `<field name="equipment_id" ... required="1"/>` (nên khi bấm lưu phiếu trên UI bị báo `Missing required fields`). Khi triển khai `maintenance_ext.py` và XML kế thừa ở Sprint 2 (`PEAK-18`) cần thêm `vehicle_id` và override thuộc tính view `required="not vehicle_id"` để không phá luồng bảo trì thiết bị chuẩn.

---

## 2. Bằng chứng `POC-02` — Tạo & Duyệt `hr.expense` Tối thiểu trong `Odoo 20.0`

### Lệnh đã chạy (`odoo shell -d odoo_peak --no-http`)
```python
emp = env['hr.employee'].search([], limit=1) or env['hr.employee'].create({'name': 'POC Driver Test'})
exp_prod = env['product.product'].search([('can_be_expensed', '=', True)], limit=1)
exp = env['hr.expense'].create({
    'name': 'POC-02 Fuel Test',
    'employee_id': emp.id,
    'product_id': exp_prod.id,
    'total_amount': 650000.0,
})
print('1. Created:', exp.id, 'state=', exp.state)
exp.action_submit()
print('2. Submitted:', 'state=', exp.state, 'approval_state=', exp.approval_state)
exp.action_approve()
print('3. Approved:', 'state=', exp.state, 'approval_state=', exp.approval_state)
env.cr.rollback()
```

### Kết quả thực tế quan sát được (`16/12/2026`)
```text
1. Created: 2 state= draft
2. Submitted: state= approved approval_state= approved
3. Approved: state= approved approval_state= approved
POC-02 Full Create->Submit->Approve PASSED & rolled back cleanly
```
- **Ghi chú kỹ thuật rút ra:** Trên `Odoo 20.0`, `hr.expense` yêu cầu bắt buộc truyền `product_id` có `can_be_expensed=True` (DB khởi tạo mặc định đã có các sản phẩm như `Mileage`, `Expenses`, `Communication`). Hành vi `action_submit()` khi chạy dưới quyền admin tự chuyển qua `approved`; phần kiểm tra phân quyền duyệt chi giữa `Driver` vs `Manager` và hạch toán sang `account.move` sẽ kiểm chứng riêng ở `PEAK-13` & `PEAK-21`.
