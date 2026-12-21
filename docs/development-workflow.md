# Quy trình Development Chuẩn Thống nhất — Nhóm PEAK (`PEAK Fleet & Transport AI`)

- **Tác giả (Author):** Nguyễn Duy Bảo (`@em123ngao-arch`), Nguyễn Duy Quân (`@nguyenduyquan0609-cyber`)
- **Người đóng góp (Contributors):** Đỗ Ngọc Phát (`@dongocphat007-ctrl`), Lâm Chí Vĩ (`@lamchivi`)
- **Reviewer nội bộ:** Cả nhóm PEAK (`4/4` thành viên thống nhất áp dụng từ Sprint 1)
- **Ngày cập nhật:** `21/12/2026` *(cập nhật chuẩn phân quyền `ir.access.csv` + `write()` guard trên Odoo `20.0`)*
- **Áp dụng cho:** Toàn bộ `4/4` thành viên khi thực hiện mọi ticket từ `PEAK-11` đến `PEAK-32` trên `Odoo 20.0 Community`.

---

## 0. Chuẩn bị Môi trường Bắt buộc trên Máy Cá nhân (4/4 Thành viên)

Trước khi bắt tay vào ticket đầu tiên, cả `4/4` thành viên phải tự chạy thành công trên máy cá nhân:
1. **Cập nhật nhánh `main` mới nhất:**
   ```powershell
   git checkout main
   git pull origin main
   ```
2. **Tạo file biến môi trường cục bộ (tuyệt đối không commit `.env`):**
   ```powershell
   copy .env.example .env
   ```
   Tự điền `AI_API_KEY` riêng (lấy từ Google AI Studio) vào `.env`.
3. **Khởi động Docker Odoo `20.0` + PostgreSQL `16` & cài thử `peak_fleet_ai`:**
   ```powershell
   docker compose up -d
   docker compose exec -T odoo odoo -d odoo_peak -i peak_fleet_ai --stop-after-init
   ```
4. **Trải nghiệm 1 vòng luồng chuẩn (`Standard/Default`) trên `http://localhost:8069`:**
   Mỗi thành viên tự bấm thử từ `CRM → Sales → Fleet → Maintenance → Expenses` để nắm cách Odoo gốc hoạt động trước khi viết mở rộng.

---

## 1. Quy trình 8 Bước Thực thi Mỗi Ticket (`Jira → Code → Test → PR → Merge`)

### Bước 1 — Nhận Ticket trên Jira & Đọc đủ 7 Tiêu chí
- Mở ticket được giao trên [Jira Board `PEAK`](https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2).
- Kiểm tra trường **`Blocked by` (Chặn bởi)** trong [project-timeline.md](project-timeline.md): nếu ticket tiền đề chưa merge vào `main`, chỉ làm phần độc lập hoặc thông báo nhóm gỡ nghẽn.
- Tự kiểm tra đã nắm chắc **7 nội dung** của ticket: *(1) Mục đích, (2) Công việc cụ thể, (3) Giải pháp kỹ thuật, (4) Cơ sở Estimate/Story Points, (5) Phụ thuộc, (6) AC/DoD, (7) Cách kiểm chứng*.
- Chuyển trạng thái ticket trên Jira sang **`In Progress`**.

### Bước 2 — Tách Nhánh Riêng từ `main` Mới nhất
- **Cấm tuyệt đối** code, commit hay push trực tiếp lên `main`.
- Luôn đứng ở `main` mới nhất rồi tách nhánh theo chuẩn `<type>/<issue-id>_<short-name>`:
  ```powershell
  git checkout main
  git pull origin main
  git checkout -b feat/PEAK-11_pricing-vehicle-driver-ext
  ```
  *(Prefix hợp lệ: `feat/`, `fix/`, `docs/`, `test/`, `refactor/`, `chore/`).*

### Bước 3 — Đọc `AGENTS.md` & Lập Plan Ngắn (Làn Chuẩn)
- Luôn đọc [AGENTS.md](../AGENTS.md) và tài liệu thiết kế liên quan ([SRS](requirements/srs.md), [Business Analysis](requirements/business-analysis.md), [Solution Architecture](architecture/solution-architecture.md)).
- Nếu ticket sửa **`> 2` file phi cơ học**, chạm **DB schema**, **phân quyền (`ir.access.csv` / `write()` guard)**, **API contract** hoặc **logic nghiệp vụ cốt lõi** (cọc `BR-14`, `Snapshot Pricing BR-15`, khóa lịch `fleet.trip`, đối soát/quyết toán): **lập Plan ngắn** (mục tiêu, danh sách file sửa, edge cases, lệnh test) trước khi sửa code.

### Bước 4 — Triển khai Code Đúng Vùng Ownership & Quy chuẩn Kỹ thuật
- Chỉ sửa đúng các file thuộc vùng phụ trách trong [team-and-roles.md](team-and-roles.md); nếu cần đụng file dùng chung (`__manifest__.py`, `models/__init__.py`, `views/peak_menus.xml`), báo trước trên nhóm để tránh conflict khi merge.
- **Tách rạch ròi Logic Odoo vs AI:**
  - Mọi tính toán tiền, `Snapshot Pricing`, khóa trùng lịch, kiểm tra quyền `env.user` phải chạy bằng Python/Odoo ORM (không giao cho LLM).
  - Không tự ý cài thêm package Python ngoài `requirements` mặc định của container `odoo:20` (dùng `requests` có sẵn để gọi Gemini REST API).
  - **Tiết kiệm Quota Free Tier (`429 Rate Limit`):** Unit test tự động (`TransactionCase`) bắt buộc dùng **Mock JSON**; chỉ chạy API thật cho benchmark POC/E2E có kiểm soát.
- **Tự hiểu 100% code mình đẩy lên:** Nếu dùng AI hỗ trợ viết code, phải tự đọc lại, kiểm chứng field/method trên Odoo `20.0` thực tế và giải thích được từng hàm khi review.

### Bước 5 — Kiểm chứng Thực tế trên Docker (`Odoo 20.0`)
Trước khi báo xong, bắt buộc chạy thật trên bản code mới nhất và lưu kết quả:
1. **Nâng cấp module sạch (không `ERROR` trong log):**
   ```powershell
   docker compose exec -T odoo odoo -d odoo_peak -u peak_fleet_ai --stop-after-init
   ```
2. **Chạy unit/workflow test (`TransactionCase`):**
   ```powershell
   docker compose exec -T odoo odoo -d odoo_peak --test-enable -u peak_fleet_ai --stop-after-init
   ```
3. **Kiểm thử thủ công trên trình duyệt (`http://localhost:8069`):** Bấm đủ các case Happy Path & Edge/AccessError theo **Acceptance Criteria (AC)** của ticket.
4. *(Khi gặp lỗi lặp `>= 2` lần)*: Dừng sửa mò, đọc traceback/log Odoo để chốt **Root Cause** rõ ràng rồi mới sửa tiếp.

### Bước 6 — Tự Rà soát Trước khi Mở PR (`Pre-PR Self-Check`)
Chạy 2 lệnh sau để kiểm tra sạch trước khi push:
```powershell
git status
git diff
```
Xác nhận **không lọt**: file `.env`, `AI_API_KEY`, `GMAIL_SMTP_APP_PASSWORD`, file key (`*.pem`, `*.key`), dữ liệu khách hàng thật, file tạm hoặc placeholder chưa hoàn thiện.

### Bước 7 — Mở Pull Request & Review Chéo (`>= 1` Reviewer + Code Owner)
1. Push nhánh cá nhân lên GitHub:
   ```powershell
   git push -u origin <ten-nhanh>
   ```
2. Tạo **Pull Request** nhắm vào nhánh `main`, ghi rõ:
   - Link/Mã ticket Jira (`PEAK-xx`) & tóm tắt thay đổi.
   - **Bằng chứng kiểm chứng thật** (lệnh Docker đã chạy, exit code `0`, tóm tắt test pass hoặc ảnh chụp UI).
3. Chuyển trạng thái Jira sang **`In Review`** (nếu có) và tag **ít nhất 1 thành viên khác + `@em123ngao-arch`** (theo [CODEOWNERS](../.github/CODEOWNERS)) review.
4. Chỉ merge vào `main` sau khi đã xử lý hết comment và được **approve**.

### Bước 8 — Cập nhật Jira & Bàn giao Điểm hẹn Tích hợp (`Integration Gate`)
- Sau khi PR đã merge vào `main` và kéo kiểm tra lại ổn định: chuyển ticket Jira sang **`Done`**.
- Nếu chạm một trong 2 **Điểm hẹn Tích hợp** (`22/12/2026` cuối Sprint 1 hoặc `07/01/2027` giữa Sprint 3), thông báo ngay cho cả nhóm kéo `main` mới nhất để mở khóa các ticket phụ thuộc.
- **Nếu có nguy cơ trễ hạn Sprint (`Carry-over Policy`):** Tuyệt đối không đánh dấu `Done`; ghi rõ trong comment Jira phần đã xong, nguyên nhân vướng, **ETA mới** & ticket bị ảnh hưởng, đồng thời báo Team Lead để điều phối kịp thời.
