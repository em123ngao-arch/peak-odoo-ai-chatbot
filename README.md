# Nhóm PEAK — Chuyên đề Python (Kiến Vua × ITC)

Repository làm việc chung của nhóm **PEAK** cho sản phẩm cuối khóa: **Odoo Community custom module cài đặt được, tích hợp AI Chatbot** gắn với nghiệp vụ thực tế.

> Trạng thái hiện tại: **Đã chốt đề tài `PEAK CRM AI Assistant` (`Odoo 20.0 Community` + `Google Gemini API`) và hoàn tất thiết lập GitHub + Jira (`PEAK`).**

---

## 1. Thành viên nhóm PEAK

| STT | Họ và tên | Vai trò | GitHub |
| :--- | :--- | :--- | :--- |
| 1 | **Nguyễn Duy Bảo** | Team Lead | [@em123ngao-arch](https://github.com/em123ngao-arch) |
| 2 | **Đỗ Ngọc Phát** | Thành viên | [@dongocphat007-ctrl](https://github.com/dongocphat007-ctrl) |
| 3 | **Lâm Chí Vĩ** | Thành viên | [@lamchivi](https://github.com/lamchivi) |
| 4 | **Nguyễn Duy Quân** | Thành viên | [@nguyenduyquan0609-cyber](https://github.com/nguyenduyquan0609-cyber) |

Chi tiết phân công 5 mảng Ownership và thỏa thuận làm việc xem tại [docs/team-and-roles.md](docs/team-and-roles.md).

---

## 2. Cấu trúc thư mục

```text
.
├── AGENTS.md                         # Luật dự án & ngữ cảnh chung cho Developer và AI
├── README.md                         # Tài liệu tổng quan và hướng dẫn sử dụng repo
├── .gitignore                        # Chặn secret (.env), cache Python, file tạm Odoo/IDE
├── .env.example                      # Mẫu biến môi trường (không chứa giá trị thật)
├── DOC/                              # Tài liệu slide bài giảng từ mentor
├── docs/
│   ├── team-and-roles.md             # Thông tin nhóm PEAK, ownership và quy ước làm việc
│   ├── project-timeline.md           # Kế hoạch 19 buổi học & milestones
│   ├── requirements/
│   │   ├── topic-discovery.md        # Bảng khảo sát 2–3 mảng Odoo trước khi chốt đề tài
│   │   └── srs-template.md           # Khung đặc tả yêu cầu phần mềm (SRS)
│   ├── architecture/                 # Tài liệu kiến trúc hệ thống & ADR
│   ├── testing/                      # Test plan, test report & known issues
│   └── deployment/                   # Hướng dẫn cài đặt, triển khai & release notes
├── odoo_addons/                      # Nơi chứa Odoo Community custom module của nhóm
└── report/                           # Tài liệu / slide báo cáo & thuyết trình của nhóm
```

---

## 3. Quy trình làm việc Git (GitHub Flow)

Nhóm áp dụng **GitHub Flow** với nhánh `main` là nhánh ổn định:

1. **Ticket:** Nhận task từ bảng **Jira `PEAK`** (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2`, ghi rõ mục tiêu và Acceptance Criteria).
2. **Pull mới nhất & Tạo nhánh:**
   ```bash
   git checkout main
   git pull origin main
   git checkout -b feat/PEAK-01_mo-ta-ngan
   ```
   Tiền tố nhánh: `feat/`, `fix/`, `docs/`, `chore/`, `test/`, `refactor/` kèm mã ticket Jira `PEAK-<số>`.
3. **Load Context:** Mở repo bằng IDE/AI assistant và đảm bảo AI đọc [AGENTS.md](AGENTS.md).
4. **Plan & Approve:** Với task sửa `> 2` file hoặc chạm logic/DB/API, thống nhất kế hoạch trước khi sửa code.
5. **Implement & Test:** Code theo quy ước, chạy lint/test thật trên máy.
6. **Review Diff:** Tự chạy `git status` và `git diff` kiểm tra không lọt secret hay file ngoài phạm vi.
7. **Commit & Push nhánh:**
   ```bash
   git add <files>
   git commit -m "feat: mô tả ngắn gọn thay đổi"
   git push -u origin feat/PEAK-01_mo-ta-ngan
   ```
8. **Pull Request:** Mở PR vào `main`, gắn mã ticket Jira `PEAK-<số>` (hoặc GitHub Issue) và chờ ít nhất **1 thành viên khác review + approve** trước khi merge.

---

## 4. Thiết lập máy cá nhân cho thành viên mới

1. **Clone repository:**
   ```bash
   git clone https://github.com/em123ngao-arch/peak-odoo-ai-chatbot.git
   cd peak-odoo-ai-chatbot
   ```
2. **Cấu hình danh tính Git (nếu chưa đặt):**
   ```bash
   git config user.name "Tên hoặc GitHub username của bạn"
   git config user.email "email-github-cua-ban@example.com"
   ```
3. **Tạo file môi trường cục bộ (không commit):**
   ```bash
   copy .env.example .env
   ```
   Sau đó tự điền thông số cục bộ vào `.env` khi nhóm chốt phiên bản Odoo và AI Provider.

---

## 5. Tài liệu liên quan

- Ngữ cảnh & quy chuẩn AI: [AGENTS.md](AGENTS.md)
- Thông tin nhóm & phân công: [docs/team-and-roles.md](docs/team-and-roles.md)
- Khảo sát chọn đề tài (chờ hoàn thành trước D3): [docs/requirements/topic-discovery.md](docs/requirements/topic-discovery.md)
- Lộ trình 19 buổi: [docs/project-timeline.md](docs/project-timeline.md)
