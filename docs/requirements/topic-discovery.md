# Khảo sát & So sánh Đề tài Odoo (Báo cáo Mentor Review D3)

> Nhiệm vụ Buổi 3: So sánh **3 mảng nghiệp vụ trên Odoo Community** theo 7 tiêu chí chuẩn (Buổi 2 Slide 12) và **chốt DUY NHẤT 1 Project Topic** kèm lý do chọn, bài toán thực tế, đóng góp của AI Chatbot và phạm vi MVP.

---

## 1. Bảng so sánh 3 hướng nghiệp vụ đã khảo sát

| Tiêu chí | Hướng 1 (**CHỐT**): **CRM Chatbot, Cảm xúc & Gợi ý Next Action** | Hướng 2 (**LOẠI**): **Inventory 3PL — AI Kiểm tra Quy tắc Đóng gói** | Hướng 3 (**LOẠI**): **Purchase + Quality — AI Đánh giá Nhà cung cấp** |
| :--- | :--- | :--- | :--- |
| **Người phụ trách khảo sát** | Nguyễn Duy Bảo (Team Lead) | Nguyễn Duy Bảo (Team Lead) | Nguyễn Duy Bảo (Team Lead) |
| **1. Business Domain (Odoo App)** | **CRM (`crm`)** *(+ `mail`, `product`/`website`)* | **Inventory (`stock`)** *(kho phân phối / logistics 3PL)* | **Purchase (`purchase`) + Quality (`quality_control`)** |
| **2. Target Users (Người dùng mục tiêu)** | Khách hàng hỏi mua/hỗ trợ, Nhân viên Sales, Quản lý kinh doanh | Nhân viên đóng gói kho, Quản lý vận hành kho 3PL | Nhân viên mua hàng, Bộ phận QC/kiểm định chất lượng |
| **3. Current Process (Quy trình hiện tại)** | Khách nhắn hỏi rải rác ngoài giờ; Sales đọc lại hội thoại dài, nhập `crm.lead` thủ công và tự đoán thái độ khách để xử lý | Mỗi khách hàng 3PL có quy tắc đóng gói riêng (hàng dễ vỡ, nhiệt độ, chống đóng chung); nhân viên phải ghi nhớ hoặc tra file thủ công | Tạo Yêu cầu báo giá (RFQ) và đơn mua hàng, theo dõi lỗi hàng nhập rời rạc; đánh giá nhà cung cấp theo cảm tính hoặc Excel |
| **4. Business Problem (Vấn đề / Điểm nghẽn)** | Trả lời chậm làm mất khách; nhập tay thiếu dữ liệu hoặc tạo Lead rác; không phát hiện kịp khách đang bực bội/rủi ro bỏ đi; Sales mới lúng túng bước tiếp theo | Quy tắc nhiều gây chậm đào tạo và sai sót đóng gói, nhưng nghiệp vụ đặc thù hẹp và ít có tương tác hội thoại Chatbot tự nhiên | Phát hiện nhà cung cấp kém chậm, nhưng bản chất bài toán thiên về chấm điểm ngầm tự động chứ không phải Chatbot |
| **5. Chatbot Opportunity (AI giúp gì?)** | Chatbot Hybrid tư vấn theo dữ liệu Odoo thật, thu thập thông tin tạo Lead có xác nhận, tóm tắt, chấm cảm xúc/rủi ro lên Kanban/Form, gợi ý Next Action & bật Human Handover khẩn khi khách `Negative` | Chỉ đóng vai trò tra cứu tài liệu quy tắc (RAG) để sinh hướng dẫn đóng gói theo phiếu xuất kho | Chủ yếu chạy action ngầm chấm điểm nhà cung cấp dựa trên cảnh báo chất lượng |
| **6. Odoo Data (Models cần dùng)** | `crm.lead`, `res.partner`, `mail.activity`, `product.template`, custom models (`chat.session`, `chat.message`, `ai.config`) | `stock.picking`, `stock.move`, `stock.quant.package`, `product.template`, file quy tắc co-pack | `purchase.order`, `res.partner`, `quality.alert` *(thuộc module Quality)* |
| **7. Feasibility trên Odoo Community** | **Khả thi 100%:** `crm`, `mail`, `product`, `website` đều có sẵn miễn phí trong **Odoo 20.0 Community**, không cần Odoo Studio hay AI Fields của bản Enterprise | **Khả thi trung bình:** `stock` có sẵn trên Community nhưng luồng Pick–Pack–Ship nhiều bước phức tạp, dễ quá tải nếu chưa rành kho Odoo | **KHÔNG khả thi mượt trên Community:** `quality` / `quality_control` (Quality Alerts) và `Odoo Studio` đều là tính năng **Enterprise-only** |

---

## 2. Kết luận chốt Đề tài (Báo cáo D3)

- **Đề tài được chọn:** **Odoo 20.0 Community Custom Module — AI Chatbot Tư vấn Khách hàng, Phân tích Cảm xúc & Gợi ý Hành động cho Sales trên CRM** *(tên dự án: `PEAK CRM AI Assistant`)*.
- **Bối cảnh dữ liệu demo mẫu:** **Cửa hàng / Công ty Thiết bị Công nghệ – Điện máy** *(khách hàng hỏi thông số kỹ thuật, giá bán, chính sách bảo hành, hoặc khiếu nại giao hàng chậm / sản phẩm lỗi)*. Module được thiết kế tổng quát cho mọi doanh nghiệp thương mại/dịch vụ dùng Odoo Community CRM.
- **Lý do chọn (Rationale):**
  1. **Đúng trọng tâm Chatbot + ERP:** Gắn trực tiếp hội thoại khách hàng với pipeline CRM, giữ nguyên giá trị lõi của cả *AI Chatbot* lẫn *Odoo Custom Module*.
  2. **Khả thi 100% trên Odoo 20.0 Community:** Không vướng module trả phí như `Quality` hay `Odoo Studio`, rất phù hợp cho nhóm 4 người triển khai sớm trong 19 buổi.
  3. **Giải quyết khoảng trống thực tế ở bản Community:** Trên thị trường, **Odoo Enterprise** đã có sẵn *AI Fields / Sentiment Analysis* qua Odoo Studio, còn chợ Apps Store có các module bán lẻ (hoặc phải dùng `n8n` bên ngoài). Tuy nhiên **Odoo Community gốc có `0` tính năng AI**, còn giải pháp lắp ghép rời rạc dễ thiếu liền mạch trên giao diện Kanban/Form và khó kiểm soát Lead rác/bảo mật dữ liệu. Module của nhóm gom trọn một luồng thống nhất, miễn phí mã nguồn ngay trong Odoo Community.
- **Bài toán nghiệp vụ giải quyết:** Giảm thời gian phản hồi ngoài giờ, chống tạo Lead rác nhờ tách bảng phiên chat trước khi xác nhận tạo `crm.lead`, giúp Sales nhìn thấy ngay tóm tắt hội thoại + nhãn cảm xúc (`Positive / Neutral / Negative`) + mức rủi ro ngay trên Kanban/Form, và cứu kịp khách hàng bức xúc qua `Activity` + Human Handover.
- **Phạm vi triển khai (Chia 2 chặng cho 19 buổi):**
  - **Chặng 1 — MVP bắt buộc:**
    1. Custom module cài đặt & nâng cấp sạch trên **Odoo 20.0 Community**.
    2. Giao diện chat tích hợp trực tiếp trong Odoo (Website/Widget nội bộ, tách bảng phiên chat khỏi `crm.lead`).
    3. Tích hợp **Google Gemini API** đọc danh mục sản phẩm/FAQ thật qua Odoo ORM để trả lời (tránh bịa giá) + kiểm soát `timeout`/lỗi fallback.
    4. Tạo/cập nhật `crm.lead` sau xác nhận kèm **Tóm tắt hội thoại + Nhãn Cảm xúc (`Positive / Neutral / Negative`) & Ý định/Rủi ro** hiển thị trên Form & Kanban CRM.
    5. Tự động bật **Human Handover** + tạo **`mail.activity` follow-up khẩn** khi phát hiện khách `Negative` hoặc khi API AI lỗi.
  - **Chặng 2 — Nâng cao (sau khi hoàn tất MVP):**
    1. Chức năng AI đề xuất **Next Action** + nháp email/tin nhắn phản hồi ngay trên màn hình Lead.
    2. Báo cáo/thống kê nhanh tỷ lệ cảm xúc và chuyển đổi Lead từ Chatbot.
- **Thông số kỹ thuật dự kiến:** **Odoo 20.0 Community** + **PostgreSQL** + **Google Gemini API** *(cấu hình bảo mật key qua `.env`, không hardcode)*.
