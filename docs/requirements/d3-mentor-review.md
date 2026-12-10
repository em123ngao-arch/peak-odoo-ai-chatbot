# Ghi nhận Lịch sử Review Buổi 3 (D3) & Quyết định Chuyển hướng Đề tài

> **Trạng thái lịch sử:** Tài liệu này lưu lại nội dung nhóm PEAK đã trình bày tại buổi **Review D3 (08/12/2026)** và lý do chuyển hướng sang đề tài mới **`PEAK Fleet & Transport AI`**.  
> **Hồ sơ đề tài hiện hành (Active):** Xem tại [Project Brief & Khảo sát](topic-discovery.md), [Phân tích Nghiệp vụ](business-analysis.md), [SRS](srs.md) và [Kiến trúc Giải pháp](../architecture/solution-architecture.md).

---

## 1. Tóm tắt Buổi Review D3 (08/12/2026)

- **Ý tưởng đã trình bày ở D3:** `PEAK CRM AI Assistant` — AI Chatbot tư vấn sản phẩm công nghệ/điện máy, tách phiên chat, phân tích cảm xúc, tạo `crm.lead` + `Activity` Handover và gửi Gmail thông báo.
- **Nhận xét từ Mentor:**
  - Hạ tầng workspace (`Git`, `AGENTS.md`, `Jira`) đạt chuẩn làm việc nhóm.
  - Tuy nhiên **phạm vi đề tài quá cơ bản (mỏng)**: mới dừng ở 1 chức năng tạo/phân loại Lead và gửi email, chưa đủ chiều sâu quy trình ERP đa phòng ban cho 4 thành viên làm trong 15 buổi phát triển; đồng thời trong lớp đã có nhóm làm **Quản lý Kho**, **Quản lý Sự kiện**, **Thanh toán**.
  - Mentor yêu cầu bổ sung chiều sâu tính năng và trình bày lại để chốt Readiness Gate trước Buổi 5.

## 2. Quyết định Chuyển hướng sau D3 (Chốt ngày 09–10/12/2026)

Thay vì giữ đề tài CRM quá mỏng, nhóm PEAK thực hiện khảo sát thực tế mô hình **nhà xe dịch vụ / xe hợp đồng 4–45 chỗ tại Việt Nam** (từ người thân trực tiếp chạy xe du lịch 7 chỗ và quy trình các đơn vị vận tải vừa và nhỏ) và chốt chuyển sang:

- **Đề tài chính thức:** **`PEAK Fleet & Transport AI` — Hệ thống Quản lý Điều hành Nhà xe Dịch vụ & Đội xe Tích hợp AI** trên Odoo Community.
- **Điểm nâng cấp cốt lõi so với bản D3:**
  1. Kế thừa năng lực chat tư vấn, chống Lead rác, phân tích cảm xúc + Handover + gửi Gmail từ ý tưởng cũ, nhưng đưa vào **chuỗi khép kín 7 bước (`Order-to-Settlement`)** liên thông `CRM ↔ Sales ↔ Fleet ↔ HR/Time Off ↔ Maintenance ↔ Expenses`.
  2. Bổ sung AI đạt **Level 3–4**: Tool kiểm tra xe trống & **xe tiện chuyến chiều về**, Tool tra bảng giá gói cố định, Tool gợi ý & **đổi xe khẩn cấp khi xe hỏng (`reassign_trip`)**, và **Gemini Vision** đọc ảnh Odometer + hóa đơn xăng để tính vượt định mức và sinh phiếu chi `hr.expense`.
  3. Bổ sung các nghiệp vụ thực tế Việt Nam: quản lý đặt cọc & quy tắc hủy/hoàn cọc, quản lý nguồn **"bắn cuốc" 2 chiều & hoa hồng**, checklist giao/nhận xe, đối soát tiền mặt tài xế thu hộ, khóa xe đang bảo dưỡng và quyết toán lãi/lỗ từng đầu xe.
