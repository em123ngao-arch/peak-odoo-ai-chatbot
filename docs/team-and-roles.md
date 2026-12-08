# Hồ sơ Nhóm PEAK & Phân công Trách nhiệm

## 1. Thông tin nhóm (Nộp Buổi 2 – D2)

- **Team Name:** PEAK
- **Team Lead:** Nguyễn Duy Bảo (`@em123ngao-arch`)
- **Member List (4 thành viên):**
  1. **Nguyễn Duy Bảo** — GitHub: `em123ngao-arch`
  2. **Đỗ Ngọc Phát** — GitHub: `dongocphat007-ctrl`
  3. **Lâm Chí Vĩ** — GitHub: `lamchivi`
  4. **Nguyễn Duy Quân** — GitHub: `nguyenduyquan0609-cyber`
- **Project Topic:** `Odoo Community Custom Module — AI Chatbot Tư vấn Khách hàng, Phân tích Cảm xúc & Gợi ý Hành động cho Sales trên CRM` *(Bối cảnh demo mẫu: Thiết bị Công nghệ - Điện máy)*

---

## 2. Phân công Ownership (5 mảng gợi ý theo Buổi 2)

> Lưu ý: Ownership là đầu mối chịu trách nhiệm chính, không phải ranh giới độc quyền. Mọi thành viên đều là AI-first developer và cùng tham gia code/tích hợp khi được phân công. Nhóm 4 người có thể kiêm nhiệm.

| STT | Mảng Ownership | Trách nhiệm chính | Người phụ trách (Primary) | Hỗ trợ (Backup) |
| :---: | :--- | :--- | :--- | :--- |
| 1 | **Team Leader & Delivery** | Điều phối công việc, theo dõi milestone, deadline, blockers và báo cáo tiến độ | Nguyễn Duy Bảo | `[Chốt tại D3]` |
| 2 | **Business & Product** | Khảo sát nghiệp vụ Odoo, xác định user/pain points, phạm vi MVP, Acceptance Criteria | Nguyễn Duy Bảo *(đề xuất topic, chốt phân công tại D3)* | `[Chốt cùng team tại D3]` |
| 3 | **Architecture** | Thiết kế giải pháp, ranh giới module Odoo, ghi nhận quyết định kỹ thuật & trade-offs | `[Chốt cùng Phát, Vĩ, Quân tại D3]` | `[Chốt tại D3]` |
| 4 | **Quality & Verification** | Kế hoạch test, kiểm tra Acceptance Criteria, test luồng thực tế, log bug & root cause | `[Chốt cùng Phát, Vĩ, Quân tại D3]` | `[Chốt tại D3]` |
| 5 | **Odoo Module, Deployment & Release** | Đảm bảo module cài đặt/nâng cấp sạch, Docker/deploy config, đóng gói & bàn giao | `[Chốt cùng Phát, Vĩ, Quân tại D3]` | `[Chốt tại D3]` |

---

## 3. Thỏa thuận làm việc nhóm (Team Working Agreement)

- **Công cụ quản lý công việc:** Atlassian Jira Scrum Board (`https://peak-odoo-ai.atlassian.net/jira/software/projects/PEAK/boards/2` — các cột: `To Do`, `In Progress`, `In Review`, `Done`, mã ticket `PEAK-*`), tham chiếu liên kết PR tại GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`).
- **Quy tắc Git & PR:**
  - Không push trực tiếp lên `main`.
  - Mọi PR đều cần tự kiểm tra `git diff` + chạy test thực tế trước khi gửi review.
  - Cần tối thiểu 1 thành viên khác review & approve trước khi merge.
- **Quy tắc bảo mật:** Không gửi/lưu API key, mật khẩu hoặc dữ liệu nhạy cảm vào repo hay chat công khai.
- **Kỷ luật họp & phản hồi:**
  - Đến văn phòng công ty trước **13:25** (Thứ Ba & Thứ Năm, chuyên cần >= 80%).
  - Báo trước lên nhóm kèm lý do nếu đi trễ hoặc vắng mặt.
  - Chủ động phản hồi tin nhắn nhóm để không làm nghẽn tiến độ của các thành viên khác.
