# Nhóm PEAK — `PEAK Fleet & Transport AI`

Repository làm việc chung của nhóm **PEAK** cho đồ án môn **Chuyên đề Python (Kiến Vua / ANTKING × ITC)**: xây dựng **Odoo Community Custom Module (`peak_fleet_ai`)** tích hợp **AI Agent (Google Gemini API)** phục vụ **Quản lý Điều hành Nhà xe Dịch vụ & Đội xe (4–45 chỗ)**.

> **Trạng thái hiện tại (Cập nhật `14/12/2026` — Ready for Mentor Review):** Đã chốt **`PEAK Fleet & Transport AI`** trên **Odoo `20.0` Community + Google Gemini (`gemini-2.5-flash`)** theo góp ý D4 của Mentor (bổ sung **Chatbot tương tác cho Tài xế** & **Copilot nội bộ**). Toàn bộ tài liệu Must Have đã được nhóm rà chéo theo 5 tiêu chí và chuyển sang trạng thái **`Ready for mentor review`** trước khi nhập Jira từ Thứ Hai `14/12` và bắt đầu code ở Buổi 5 (`Thứ Ba 15/12/2026`).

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
| **ERP Platform** | **Odoo `20.0` Community** *(miễn phí 100%)* | **Đã chốt với Mentor tại D4 (10/12/2026):** dùng bản **`20.0` Community**, không dùng `19.0` và tuyệt đối không dùng module Enterprise. |
| **Odoo Community Apps kế thừa** | `fleet`, `hr_fleet`, `maintenance`, `hr`, `hr_holidays`, `hr_expense`, `crm`, `sale_management`, `account`, `mail` | Tránh hoàn toàn Enterprise (`Rental`, `Gantt`, `Planning`, `Helpdesk`, `Payroll`, `Sign`). |
| **Backend & Database** | Python (`3.12 / 3.13`), PostgreSQL | Giao tiếp dữ liệu qua Odoo ORM; chỉ thêm row lock `FOR UPDATE NOWAIT` tại điểm xác nhận gán chuyến. |
| **AI Provider** | **Google Gemini API** (`gemini-2.5-flash` Free Tier) | Kết nối qua REST API (`requests` có sẵn) hỗ trợ Function Calling, Structured JSON Output và Vision. |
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
│   ├── project-timeline.md                         # Kế hoạch 19 buổi & Development Backlog (Buổi 5–19)
│   ├── requirements/
│   │   ├── topic-discovery.md                      # Project Brief & bảng khảo sát so sánh chốt đề tài Nhà xe
│   │   ├── business-analysis.md                    # Phân tích nghiệp vụ As-Is/To-Be, quy tắc BR-01..13 & Swimlane
│   │   ├── luong-hoat-dong-chinh.md                # Kịch bản minh họa 7 bước End-to-End bằng số liệu ví dụ cụ thể
│   │   ├── srs.md                                  # Đặc tả Yêu cầu (Actors, Use Cases, FR/NFR, MVP Matrix, AC)
│   │   └── d3-mentor-review.md                     # Ghi nhận lịch sử Review D3 trước khi chuyển hướng sang Nhà xe
│   ├── architecture/
│   │   ├── technical-research-and-poc.md           # Nghiên cứu Odoo Models, AI Capabilities & Kế hoạch POC
│   │   └── solution-architecture.md                # Kiến trúc hệ thống, AI Integration Sequence & 11 Tool Specs
│   ├── testing/
│   │   └── test-strategy.md                        # Chiến lược kiểm thử MVP, Access Rules & AI Fallback
│   └── deployment/                                 # Hướng dẫn cài đặt/triển khai (bổ sung khi code ở Phase Delivery)
├── report/
│   ├── PEAK_Fleet_Transport_AI_Bao_Cao_PreDev.docx # Bản Word báo cáo tổng hợp Pre-Development
│   └── PEAK_Fleet_Transport_AI_SRS.docx            # Bản Word đặc tả SRS & Ma trận MVP
└── odoo_addons/                                    # Chứa custom module `peak_fleet_ai` (khởi tạo từ Buổi 5)
```

---

## 4. Hướng dẫn Chuẩn bị Môi trường Phát triển (Development Setup)

> **Lưu ý hiện trạng:** Bộ tài liệu Pre-Development đã sẵn sàng ở trạng thái **`Ready for mentor review`**. Bộ file `docker-compose.yml` và skeleton `odoo_addons/peak_fleet_ai/` sẽ được tạo ở **Buổi 5 (`15/12/2026` — POC & Module Foundation)** ngay sau khi Mentor duyệt Readiness Gate.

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
   - `ODOO_VERSION`: `20.0` *(đã chốt theo Mentor tại D4)*
   - `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`: thông tin DB PostgreSQL local
   - `AI_API_KEY`: Gemini API key lấy từ Google AI Studio
   - `GMAIL_SMTP_USER`, `GMAIL_SMTP_APP_PASSWORD`: tài khoản Gmail test gửi thông báo *(tùy chọn khi test luồng email)*
4. **Quy trình chạy Docker & cài module (áp dụng ngay từ Buổi 5 khi có `docker-compose.yml` và `odoo_addons/peak_fleet_ai`):**
   - Khởi động container Odoo + PostgreSQL: `docker compose up -d`
   - Cài đặt sạch module trên DB test *(chạy trong container Odoo)*: `docker compose exec <odoo-service> odoo -d <db> -i peak_fleet_ai --stop-after-init`
   - Nâng cấp sau khi sửa code *(chạy trong container Odoo)*: `docker compose exec <odoo-service> odoo -d <db> -u peak_fleet_ai --stop-after-init`
   - Truy cập giao diện Odoo tại `http://localhost:8069` (hoặc cổng `ODOO_PORT` trong `.env`).

---

## 5. Quy trình Làm việc Nhóm (GitHub Flow)

Nhóm áp dụng **GitHub Flow** với nhánh `main` là nhánh ổn định:
1. Nhận ticket từ **Jira Scrum Board** (`PEAK`) gắn rõ tiêu chí hoàn thành (DoD).
2. Luôn pull `main` mới nhất và tạo nhánh riêng theo chuẩn `<type>/<issue-id>_<short-name>` (ví dụ `feat/PEAK-05_fleet-trip-model`). Không push trực tiếp vào `main`.
3. Đọc [AGENTS.md](AGENTS.md) trước khi dùng AI hỗ trợ code; với task sửa `> 2` file hoặc chạm DB/API/phân quyền, lập Plan duyệt trước khi code.
4. Tự kiểm tra `git status`, `git diff` (bảo đảm không lọt `.env`, key, hay placeholder) và chạy test/cài đặt thực tế trước khi đẩy nhánh.
5. Tạo Pull Request vào `main`, chờ ít nhất **1 thành viên khác review và approve** mới merge.

---

## 6. Trạng thái Review Tài liệu Pre-Development (Kiểm tra 5 tiêu chí trước D5)

Mỗi tài liệu Must Have đều phải được nhóm tự kiểm tra theo **5 tiêu chí** (*Traceable, Understandable, Actionable, Verifiable, Maintainable*), ghi rõ **Tác giả, Người đóng góp, Reviewer, Ngày cập nhật** ở đầu file và chuyển trạng thái **`Ready for mentor review`** sau khi thành viên rà soát xong:

| Tài liệu | Tác giả (Author) | Đóng góp (Contributors) | Reviewer nội bộ | Cập nhật | Trạng thái hiện tại |
| :--- | :--- | :--- | :--- | :---: | :--- |
| [AGENTS.md](AGENTS.md) | Nguyễn Duy Bảo | Đỗ Ngọc Phát, Lâm Chí Vĩ | Lâm Chí Vĩ | 14/12/2026 | `Ready for mentor review` |
| [topic-discovery.md](docs/requirements/topic-discovery.md) | Đỗ Ngọc Phát | Nguyễn Duy Bảo | Nguyễn Duy Quân | 14/12/2026 | `Ready for mentor review` |
| [business-analysis.md](docs/requirements/business-analysis.md) | Đỗ Ngọc Phát | Nguyễn Duy Bảo | Lâm Chí Vĩ | 14/12/2026 | `Ready for mentor review` |
| [luong-hoat-dong-chinh.md](docs/requirements/luong-hoat-dong-chinh.md) | Đỗ Ngọc Phát | Nguyễn Duy Bảo | Nguyễn Duy Bảo, Nguyễn Duy Quân | 14/12/2026 | `Ready for mentor review` |
| [srs.md](docs/requirements/srs.md) | Đỗ Ngọc Phát, Nguyễn Duy Quân | Nguyễn Duy Bảo | Lâm Chí Vĩ | 14/12/2026 | `Ready for mentor review` |
| [technical-research-and-poc.md](docs/architecture/technical-research-and-poc.md) | Nguyễn Duy Bảo, Lâm Chí Vĩ | Nguyễn Duy Quân | Đỗ Ngọc Phát | 14/12/2026 | `Ready for mentor review` *(thực thi POC ở S5)* |
| [solution-architecture.md](docs/architecture/solution-architecture.md) | Nguyễn Duy Bảo | Lâm Chí Vĩ, Đỗ Ngọc Phát | Nguyễn Duy Quân | 14/12/2026 | `Ready for mentor review` |
| [team-and-roles.md](docs/team-and-roles.md) | Nguyễn Duy Bảo | Cả nhóm PEAK | Đỗ Ngọc Phát | 14/12/2026 | `Ready for mentor review` |
| [project-timeline.md](docs/project-timeline.md) | Nguyễn Duy Bảo | Cả nhóm PEAK | Đỗ Ngọc Phát, Lâm Chí Vĩ | 14/12/2026 | `Ready for mentor review` *(nhập Jira từ Thứ Hai 14/12)* |
| [test-strategy.md](docs/testing/test-strategy.md) | Nguyễn Duy Quân | Nguyễn Duy Bảo | Đỗ Ngọc Phát | 14/12/2026 | `Ready for mentor review` |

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
- **Lộ trình 19 Buổi & Development Backlog:** [docs/project-timeline.md](docs/project-timeline.md)
- **Chiến lược Kiểm thử (Testing Strategy):** [docs/testing/test-strategy.md](docs/testing/test-strategy.md)
