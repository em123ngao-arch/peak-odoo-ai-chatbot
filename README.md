# Nhóm PEAK — `PEAK Fleet & Transport AI`

Repository làm việc chung của nhóm **PEAK** cho đồ án môn **Chuyên đề Python (Kiến Vua / ANTKING × ITC)**: xây dựng **Odoo Community Custom Module (`peak_fleet_ai`)** tích hợp **AI Agent (Google Gemini API)** phục vụ **Quản lý Điều hành Nhà xe Dịch vụ & Đội xe (4–45 chỗ)**.

> **Trạng thái hiện tại (Cập nhật `21/12/2026` — Sau D6):** Đang triển khai **`PEAK Fleet & Transport AI`** trên **Odoo `20.0` Community (ứng viên mục tiêu) + Google Gemini (`gemini-3.5-flash-lite`)**. Nhóm đã hoàn tất `PEAK-1` (`docker-compose.yml`, skeleton `peak_fleet_ai/`, `POC-01` & `POC-02` — xem [poc-01-02-evidence.md](docs/architecture/poc-01-02-evidence.md)), cân đối lại tải 4/4 dev cho cả 5 Sprint (`PEAK-1..32`), và đang triển khai code Sprint 1 (`PEAK-11..14, 29, 30` & `POC-03..05`) hạn `22/12/2026`.

---

## 1. Thành viên Nhóm & Phân công Sở hữu Tài liệu (Document Owners)

| STT | Thành viên | GitHub | Vai trò Ownership chính | Tài liệu cốt lõi phụ trách |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Nguyễn Duy Bảo** | [@em123ngao-arch](https://github.com/em123ngao-arch) | **Team Leader & Delivery** · **Architecture** | `AGENTS.md`, `docs/team-and-roles.md`, `docs/project-timeline.md`, `docs/architecture/solution-architecture.md`, `docs/architecture/technical-research-and-poc.md` *(phần AI & Kiến trúc)* |
| 2 | **Đỗ Ngọc Phát** | [@dongocphat007-ctrl](https://github.com/dongocphat007-ctrl) | **Business & Product** | `docs/requirements/topic-discovery.md`, `docs/requirements/business-analysis.md`, `docs/requirements/luong-hoat-dong-chinh.md`, `docs/requirements/srs.md` *(phần Yêu cầu & Nghiệp vụ)* |
| 3 | **Lâm Chí Vĩ** | [@lamchivi](https://github.com/lamchivi) | **Odoo Module, Deployment & Release** | `README.md`, `docs/architecture/technical-research-and-poc.md` *(phần Odoo Models & Docker POC)* |
| 4 | **Nguyễn Duy Quân** | [@nguyenduyquan0609-cyber](https://github.com/nguyenduyquan0609-cyber) | **Quality & Verification** | `docs/testing/test-strategy.md`, `docs/requirements/srs.md` *(phần Acceptance Criteria & Quy tắc kiểm chứng)* |

Chi tiết phân công trách nhiệm và thỏa thuận làm việc xem tại [docs/team-and-roles.md](docs/team-and-roles.md).

---

## 2. Công nghệ Sử dụng & Giới hạn Phiên bản

| Thành phần | Lựa chọn của nhóm PEAK | Ghi chú |
| :--- | :--- | :--- |
| **ERP Platform** | **Odoo `20.0` Community** *(miễn phí 100%)* | Mentor cho phép tự chọn `20.0` hoặc `19.0` qua POC; đã test pass **`POC-01`, `POC-02`** trên `odoo:20` (`20.0-20261203`), không dùng Enterprise. |
| **Odoo Community Apps kế thừa** | `fleet`, `hr_fleet`, `maintenance`, `hr`, `hr_holidays`, `hr_expense`, `crm`, `sale_management`, `account`, `mail` | Tránh hoàn toàn Enterprise (`Rental`, `Gantt`, `Planning`, `Helpdesk`, `Payroll`, `Sign`). |
| **Backend & Database** | Python (`3.12 / 3.13`), PostgreSQL | Giao tiếp dữ liệu qua Odoo ORM; thêm row lock ở bước chốt cọc giữ `Quota` và xác nhận gán chuyến `fleet.trip`. |
| **AI Provider** | **Google Gemini API** (`gemini-3.5-flash-lite` Free Tier) | Kết nối qua REST API (`requests` có sẵn) hỗ trợ Function Calling (`thought_signature`), Structured JSON Output và Vision. |
| **Email Notification** | Gmail SMTP qua Odoo Mail | Gửi xác nhận đặt xe, lệnh điều xe và cảnh báo hoàn toàn miễn phí. |
| **Containerization** | Docker & Docker Compose | Hỗ trợ chạy đồng bộ 4 máy cá nhân. |

---

## 3. Cấu trúc Thư mục Dự án

```text
.
├── AGENTS.md                                       # Ngữ cảnh & luật làm việc chung cho Developer và AI
├── README.md                                       # Tài liệu tổng quan, bảng Owners & hướng dẫn setup
├── .gitignore                                      # Chặn commit .env, secret keys, cache Python & file tạm Odoo
├── .env.example                                    # Mẫu biến môi trường cục bộ (không chứa giá trị thật)
├── slideDoc/                                       # Tài liệu bài giảng gốc từ Mentor Kiến Vua × ITC
├── docs/
│   ├── team-and-roles.md                           # Cơ cấu nhóm, Ownership 4 thành viên & quy ước phối hợp
│   ├── development-workflow.md                     # Quy trình Development chuẩn 8 bước (Jira -> Docker -> PR -> Merge)
│   ├── project-timeline.md                         # Kế hoạch 19 buổi & Development Backlog (Buổi 5–19)
│   ├── requirements/
│   │   ├── topic-discovery.md                      # Project Brief & bảng khảo sát so sánh chốt đề tài Nhà xe
│   │   ├── business-analysis.md                    # Phân tích nghiệp vụ As-Is/To-Be, quy tắc BR-01..15 & Swimlane
│   │   ├── luong-hoat-dong-chinh.md                # Kịch bản minh họa 7 bước End-to-End bằng số liệu ví dụ cụ thể
│   │   ├── srs.md                                  # Đặc tả Yêu cầu (Actors, FR/NFR, Scope List 6 cột, MVP Matrix, AC)
│   │   └── d3-mentor-review.md                     # Ghi nhận lịch sử Review D3 trước khi chuyển hướng sang Nhà xe
│   ├── architecture/
│   │   ├── technical-research-and-poc.md           # Nghiên cứu Odoo Models, AI Capabilities & Kế hoạch POC
│   │   ├── poc-01-02-evidence.md                   # Bằng chứng lệnh & log chạy thật POC-01, POC-02 trên Odoo 20.0
│   │   └── solution-architecture.md                # Kiến trúc hệ thống, AI Integration Sequence & 11 Tool Specs
│   ├── testing/
│   │   └── test-strategy.md                        # Chiến lược kiểm thử MVP, Access Rules & AI Fallback
│   └── deployment/                                 # Hướng dẫn cài đặt/triển khai (bổ sung khi code ở Phase Delivery)
├── report/
│   ├── PEAK_Fleet_Transport_AI_Bao_Cao_PreDev.docx # Bản Word báo cáo tổng hợp Pre-Development
│   ├── PEAK_Fleet_Transport_AI_SRS.docx            # Bản Word đặc tả SRS & Scope List
│   └── PEAK_Fleet_Transport_AI_Thuyet_Trinh.pptx   # Bộ Slide thuyết trình dự án
├── docker-compose.yml                              # Stack Docker Odoo 20.0 + PostgreSQL 16 phục vụ POC & Dev
└── odoo_addons/                                    # Chứa custom module `peak_fleet_ai` (đã có skeleton cài POC-01)
```

---

## 4. Hướng dẫn Chuẩn bị Môi trường Phát triển (Development Setup)

> **Lưu ý hiện trạng (`22/12/2026` — Cuối Sprint 1 / Gate S07):** Toàn bộ nhiệm vụ Sprint 1 (`PEAK-1, 11, 12, 13, 14, 29, 30`) đã được hợp nhất lên `main` (`8b65177`, đạt **`28/28` post-tests pass** trên Docker Odoo `20.0` và **`POC-01..05` PASS**, xem [poc-04-and-s07-summary.md](docs/architecture/poc-04-and-s07-summary.md)). Các tính năng chặng tiếp theo (`BR-14 Quota` cọc trên `sale.order`, Chatbot AI Orchestrator, `maintenance_ext`, Quyết toán) sẽ triển khai ở **Sprint 2–5 (`PEAK-15..28, 31, 32`)**.

### Yêu cầu tiên quyết (Prerequisites)
- **Git**
- **Python 3.12+** *(đã kiểm chứng trên máy Leader: `Python 3.13.7`)*
- **Docker Desktop & Docker Compose** *(đã kiểm chứng trên máy Leader: `Docker 29.7.2`)*
- **Google Gemini API Key** miễn phí tạo từ Google AI Studio (mỗi thành viên tự giữ key riêng, không chia sẻ công khai)

Kiểm tra nhanh trên terminal trước khi bắt đầu Buổi 5:
```powershell
git --version
python --version
docker --version
docker compose version
```

### Các bước thiết lập trên máy cá nhân
1. **Clone repository và chuyển sang nhánh làm việc:**
   ```bash
   git clone https://github.com/em123ngao-arch/peak-odoo-ai-chatbot.git
   cd peak-odoo-ai-chatbot
   ```
2. **Cấu hình danh tính Git (nếu máy chưa thiết lập):**
   ```bash
   git config user.name "Tên hoặc GitHub username của bạn"
   git config user.email "email-github-cua-ban@example.com"
   ```
3. **Khởi tạo file biến môi trường cục bộ (tuyệt đối không commit `.env`):**
   ```powershell
   copy .env.example .env
   ```
   Mở `.env` và điền các giá trị cục bộ:
   - `ODOO_VERSION` / `ODOO_DOCKER_TAG`: `20.0` / `20` *(đã kiểm chứng `POC-01`, `POC-02` trên `odoo:20`)*
   - `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`: thông tin DB PostgreSQL local
   - `AI_MODEL`: `gemini-3.5-flash-lite` · `AI_API_KEY`: Gemini API key lấy từ Google AI Studio
   - `GMAIL_SMTP_USER`, `GMAIL_SMTP_APP_PASSWORD`: tài khoản Gmail test gửi thông báo *(tùy chọn khi test luồng email)*
4. **Quy trình chạy Docker & cài module (đã dựng trong `docker-compose.yml` với service `odoo`):**
   - Khởi động container Odoo + PostgreSQL: `docker compose up -d`
   - Cài đặt sạch module trên DB test *(chạy trong container Odoo)*: `docker compose exec -T odoo odoo -d odoo_peak -i peak_fleet_ai --stop-after-init`
   - Nâng cấp sau khi sửa code *(chạy trong container Odoo)*: `docker compose exec -T odoo odoo -d odoo_peak -u peak_fleet_ai --stop-after-init`
   - Truy cập giao diện Odoo tại `http://localhost:8069` (hoặc cổng `ODOO_PORT` trong `.env`).

---

## 5. Quy trình Làm việc & Development Chuẩn Nhóm (GitHub Flow)

Nhóm áp dụng thống nhất **8 bước** từ nhận ticket Jira đến kiểm chứng Docker, mở PR và merge tại [docs/development-workflow.md](docs/development-workflow.md):
1. Nhận ticket từ **Jira Scrum Board** (`PEAK`), đọc đủ 7 tiêu chí & kiểm tra `Blocked by`, chuyển `In Progress`.
2. Pull `main` mới nhất và tách nhánh riêng theo chuẩn `<type>/<issue-id>_<short-name>` (VD `feat/PEAK-11_pricing-vehicle-driver-ext`); không code/push trực tiếp vào `main`.
3. Đọc [AGENTS.md](AGENTS.md); với task sửa `> 2` file hoặc chạm DB/API/phân quyền, lập Plan ngắn trước khi code.
4. Viết code đúng vùng Ownership, tách logic deterministic khỏi LLM, dùng Mock JSON cho unit test AI (`TransactionCase`) để tránh `429`.
5. Kiểm chứng thực tế trên Docker Odoo (`-u peak_fleet_ai --stop-after-init`, `--test-enable`) và bấm kiểm thử UI theo AC.
6. Tự rà `git status` & `git diff` (bảo đảm không lọt `.env`, API key, secret hay file tạm) trước khi push.
7. Mở Pull Request vào `main` kèm mô tả + bằng chứng chạy test thật; chờ **>= 1 thành viên khác + `@em123ngao-arch` review & approve** mới merge.
8. Cập nhật Jira (`Done` sau khi PR đã merge hoặc `Carry-over Policy` nếu trễ) và thông báo nhóm khi qua Điểm hẹn Tích hợp.

---

## 6. Trạng thái Review Tài liệu Pre-Development (Kiểm tra 5 tiêu chí trước D5)

Mỗi tài liệu Must Have đều phải được nhóm tự kiểm tra theo **5 tiêu chí** (*Traceable, Understandable, Actionable, Verifiable, Maintainable*), ghi rõ **Tác giả, Người đóng góp, Reviewer, Ngày cập nhật** ở đầu file và cập nhật trạng thái (`Ready for mentor review` trước D5 → `Updated for D6 Review` sau khi bổ sung chuẩn D6):

| Tài liệu | Tác giả (Author) | Đóng góp (Contributors) | Reviewer nội bộ | Cập nhật | Trạng thái hiện tại |
| :--- | :--- | :--- | :--- | :---: | :--- |
| [AGENTS.md](AGENTS.md) | Nguyễn Duy Bảo | Đỗ Ngọc Phát, Lâm Chí Vĩ | Lâm Chí Vĩ | 21/12/2026 | `Updated Post-D6 (Synced)` *(cập nhật `ir.access.csv` Odoo 20, `write()` guard & `development-workflow.md`)* |
| [topic-discovery.md](docs/requirements/topic-discovery.md) | Đỗ Ngọc Phát | Nguyễn Duy Bảo | Nguyễn Duy Quân | 16/12/2026 | `Updated for D6 Review` |
| [business-analysis.md](docs/requirements/business-analysis.md) | Đỗ Ngọc Phát | Nguyễn Duy Bảo | Lâm Chí Vĩ | 18/12/2026 | `Updated Post-D6 (Synced)` *(bổ sung `BR-15` Snapshot Pricing)* |
| [luong-hoat-dong-chinh.md](docs/requirements/luong-hoat-dong-chinh.md) | Đỗ Ngọc Phát | Nguyễn Duy Bảo | Nguyễn Duy Bảo, Nguyễn Duy Quân | 21/12/2026 | `Updated Post-D6 (Synced)` *(Snapshot Pricing `BR-15` & `ir.access`)* |
| [srs.md](docs/requirements/srs.md) | Đỗ Ngọc Phát, Nguyễn Duy Quân | Nguyễn Duy Bảo | Lâm Chí Vĩ | 21/12/2026 | `Updated Post-D6 (Synced)` *(khớp `PEAK-1..32`, `BR-15`, `ir.access.csv` & `write()` guard)* |
| [technical-research-and-poc.md](docs/architecture/technical-research-and-poc.md) | Nguyễn Duy Bảo, Lâm Chí Vĩ | Nguyễn Duy Quân | Đỗ Ngọc Phát | 21/12/2026 | `Updated Post-D6 (Synced)` *(`POC-01, 02 PASS`; `POC-04` ↔ `PEAK-29`; `BR-15`; `ir.access`)* |
| [solution-architecture.md](docs/architecture/solution-architecture.md) | Nguyễn Duy Bảo | Lâm Chí Vĩ, Đỗ Ngọc Phát | Nguyễn Duy Quân | 21/12/2026 | `Updated Post-D6 (Synced)` *(bổ sung `BR-15`, `ir.access.csv` Odoo 20 & `write()` guard)* |
| [team-and-roles.md](docs/team-and-roles.md) | Nguyễn Duy Bảo | Cả nhóm PEAK | Đỗ Ngọc Phát | 21/12/2026 | `Updated Post-D6 (Rebalanced)` *(đồng đều 4/4 dev ở cả 5 Sprint & `ir.access.csv`)* |
| [development-workflow.md](docs/development-workflow.md) | Nguyễn Duy Bảo, Nguyễn Duy Quân | Đỗ Ngọc Phát, Lâm Chí Vĩ | Cả nhóm PEAK | 21/12/2026 | `New (Post-D6 SOP)` *(8 bước chuẩn Jira → PR → Merge)* |
| [project-timeline.md](docs/project-timeline.md) | Nguyễn Duy Bảo | Cả nhóm PEAK | Đỗ Ngọc Phát, Lâm Chí Vĩ | 21/12/2026 | `Updated Post-D6 (Rebalanced)` *(tách Pre-Dev, cân tải 5 Sprints & `POC-04` prototype)* |
| [test-strategy.md](docs/testing/test-strategy.md) | Nguyễn Duy Quân | Nguyễn Duy Bảo | Đỗ Ngọc Phát | 21/12/2026 | `Updated Post-D6 (Synced)` *(`TC-01..TC-10`, `BR-15`, `ir.access.csv`, `write()` guard, `PEAK-24/32`)* |

---

## 7. Mục lục Tài liệu Cốt lõi Pre-Development

- **Ngữ cảnh & Quy chuẩn AI:** [AGENTS.md](AGENTS.md)
- **Project Brief & Khảo sát chọn đề tài:** [docs/requirements/topic-discovery.md](docs/requirements/topic-discovery.md)
- **Phân tích Nghiệp vụ & Luồng xử lý (Swimlane):** [docs/requirements/business-analysis.md](docs/requirements/business-analysis.md)
- **Kịch bản Minh họa Luồng Chính End-to-End:** [docs/requirements/luong-hoat-dong-chinh.md](docs/requirements/luong-hoat-dong-chinh.md)
- **Đặc tả Yêu cầu Phần mềm (SRS & MVP Matrix):** [docs/requirements/srs.md](docs/requirements/srs.md)
- **Nghiên cứu Kỹ thuật Odoo, AI & Kế hoạch POC:** [docs/architecture/technical-research-and-poc.md](docs/architecture/technical-research-and-poc.md)
- **Kiến trúc Giải pháp & Thiết kế Tích hợp AI:** [docs/architecture/solution-architecture.md](docs/architecture/solution-architecture.md)
- **Phân công Nhóm & Ownership:** [docs/team-and-roles.md](docs/team-and-roles.md)
- **Quy trình Development Chuẩn (8 bước):** [docs/development-workflow.md](docs/development-workflow.md)
- **Lộ trình 19 Buổi & Development Backlog:** [docs/project-timeline.md](docs/project-timeline.md)
- **Chiến lược Kiểm thử (Testing Strategy):** [docs/testing/test-strategy.md](docs/testing/test-strategy.md)
