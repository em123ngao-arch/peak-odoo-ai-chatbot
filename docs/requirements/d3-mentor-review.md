# Tài liệu Báo cáo Mentor Review — Buổi 3 (D3)

**Nhóm:** PEAK (Nguyễn Duy Bảo — Team Lead, Đỗ Ngọc Phát, Lâm Chí Vĩ, Nguyễn Duy Quân)  
**Đề tài chốt:** *PEAK CRM AI Assistant — Custom Module AI Chatbot Tư vấn, Phân tích Cảm xúc & Gợi ý Hành động cho Odoo 20.0 Community CRM*  
**Bối cảnh demo mẫu:** *Cửa hàng / Công ty Thiết bị Công nghệ – Điện máy*  
**Repo GitHub:** `https://github.com/em123ngao-arch/peak-odoo-ai-chatbot`  
**GitHub Projects:** `https://github.com/users/em123ngao-arch/projects/1`

---

## 1. Kiến trúc & Luồng xử lý sản phẩm (Trình chiếu cho Mentor)

```mermaid
flowchart TD
    A["Khach hang chat tren Odoo Website / Chat Widget"] --> B["Custom Module + Gemini API doc san pham & FAQ qua ORM"]
    B --> C{"Du thong tin & khach xac nhan?"}
    C -- "Chua du" --> D["Luu vao Phien chat rieng (tranh tao Lead rac)"]
    C -- "Da du" --> E["AI trich xuat JSON: Tom tat + Cam xuc + Y dinh mua"]
    E --> F["Tao/Cap nhat crm.lead + Hien nhan Cam xuc len Kanban & Form"]
    F -- "Positive / High Intent" --> G["Day uu tien cao + Goi y Next Action (bao gia / hen lich)"]
    F -- "Negative / Risk" --> H["Bat Human Handover + Tao Activity Follow-up khan"]
```

---

## 2. Kịch bản Trình bày 3–4 phút (Nói tự nhiên theo 4 ý)

### Ý 1 — Workspace nhóm đã sẵn sàng (30 giây)
> *"Dạ thưa thầy, nhóm em là **PEAK** gồm 4 thành viên. Trước Buổi 3, nhóm đã hoàn tất toàn bộ GitHub repo, thiết lập file luật chung `AGENTS.md`, cấu trúc thư mục `docs/`, và bảng **GitHub Projects** chia rõ các trạng thái `Backlog → Ready → In Progress → In Review → Done` kèm 4 Issue đầu tiên. Toàn bộ cập nhật hồ sơ hôm nay cũng đang được nhóm thực hiện theo nhánh riêng và Pull Request đúng quy trình GitHub Flow."*

### Ý 2 — Quá trình khảo sát & so sánh 3 hướng để chọn 1 đề tài (1 phút)
*(Mở file [topic-discovery.md](topic-discovery.md) chiếu bảng so sánh)*
> *"Theo yêu cầu Buổi 2, nhóm em đã khảo sát 3 hướng ứng dụng AI vào Odoo:*
> 1. ***Mua hàng + Đánh giá chất lượng nhà cung cấp (`Purchase + Quality`):** Nhóm loại vì module `Quality` là tính năng bản **Enterprise**, không có trên Odoo Community, và bài toán thiên về chấm điểm ngầm chứ không phải AI Chatbot.*
> 2. ***Kho 3PL (`Inventory`) — AI kiểm tra quy tắc đóng gói:** Nhóm loại vì nghiệp vụ kho nhiều tầng khá đặc thù, ít đất diễn cho hội thoại Chatbot tự nhiên trong phạm vi 19 buổi.*
> 3. ***`CRM` (+ Website Chat) — AI Chatbot Tư vấn, Phân tích Cảm xúc & Gợi ý Hành động cho Sales:** Đây là hướng nhóm em **chốt chọn**."*

### Ý 3 — Giải pháp, Bài toán thực tế & Khả thi trên Odoo Community (1.5 phút)
> *"Nhóm em lấy bối cảnh demo là một **công ty/cửa hàng Thiết bị Công nghệ – Điện máy** đang dùng **Odoo 20.0 Community**:*
> - ***Nỗi đau thực tế:*** *Khách hỏi thông số, giá, bảo hành hoặc khiếu nại ngoài giờ nhiều → rep chậm mất khách; tin nhắn dài Sales ngại nhập tay hoặc tạo Lead rác; không phát hiện kịp khách đang bực bội/rủi ro bỏ đi; và bản Community không có sẵn *Odoo Studio / AI Fields* như bản Enterprise.*
> - ***Cách module nhóm giải quyết:***
>   1. *Gói gọn thành **1 Custom Module cài được trên Odoo 20.0 Community** (`crm`, `mail`, `product`/`website`).*
>   2. *Khách chat ngay trong Odoo → AI đọc thông tin sản phẩm thật qua ORM để tư vấn, tách bảng **Phiên chat** riêng và chỉ tạo `crm.lead` sau bước xác nhận để chống Lead rác.*
>   3. *Tự động **tóm tắt hội thoại + gắn nhãn Cảm xúc (`Positive / Neutral / Negative`) & Rủi ro** hiển thị trực quan ngay trên **Kanban & Form CRM**.*
>   4. *Nếu khách **`Negative` / bức xúc**: tự bật **Human Handover** giao cho nhân viên/quản lý và tạo ngay **`Activity` nhắc follow-up khẩn**.*"

### Ý 4 — Phạm vi MVP & Kế hoạch 19 buổi (30 giây)
> *"Nhóm em chia rõ **2 chặng** để bảo đảm tiến độ 19 buổi:*
> - ***MVP bắt buộc (làm sớm từ Buổi 4–12):*** *Module cài sạch trên Odoo 20.0 Community + Chat Widget + Tạo Lead sạch kèm Tóm tắt & Cảm xúc trên Kanban/Form + `Activity` Handover khi `Negative`.*
> - ***Nâng cao (Buổi 13–17):*** *Nút AI gợi ý `Next Action` + nháp email/tin nhắn phản hồi cho Sales và thống kê nhanh.*
>
> *Dạ thầy cho nhóm em xin ý kiến về **phạm vi MVP** như vậy cho 19 buổi đã vừa sức và hợp lý chưa ạ?"*

---

## 3. Bộ 7 Câu hỏi Mentor hay vặn nhất & Cách trả lời chắc chắn

1. **"Ngoài thị trường (Odoo Enterprise / Apps Store / n8n) có sẵn rồi, tụi em làm có gì khác?"**
   - *Trả lời thẳng, không chém gió:* *"Dạ đúng là ý tưởng Chatbot và Sentiment Analysis không mới — bản Odoo Enterprise có sẵn qua Studio/AI Fields, còn chợ Apps Store có các module bán lẻ hoặc người ta nối qua `n8n`. Tuy nhiên ở bản **Odoo Community miễn phí** thì hoàn toàn không có sẵn; nếu ghép nhiều module rời hoặc dùng `n8n` bên ngoài thì giao diện Kanban/Form CRM thiếu liền mạch và khó kiểm soát Lead rác/bảo mật dữ liệu. Nhóm em tự code **1 Custom Module thống nhất miễn phí** trên Community để giải quyết trọn quy trình ngay trong giao diện Odoo."*

2. **"Cái này giống Odoo Studio / AI Fields trong video Odoo 19 — tụi em có dùng Studio không?"**
   - *Trả lời:* *"Dạ không ạ. `Odoo Studio` và `AI Fields` chỉ có trên bản Enterprise trả phí. Nhóm em tự lập trình hoàn toàn bằng Python models/services, XML views, security rules và JS/OWL trên **Odoo 20.0 Community**."*

3. **"Lỡ khách mới nhắn 'alo' hoặc hỏi vớ vẩn mà tạo Lead thì rác hết CRM sao?"**
   - *Trả lời:* *"Nhóm em tách riêng bảng lưu **Phiên chat (`Chat Session`)** và **`crm.lead`**. Chỉ khi Chatbot thu thập đủ thông tin cơ bản (Tên, SĐT/Email, Nhu cầu) và qua bước xác nhận thì hệ thống mới tạo `crm.lead` — đúng nguyên tắc trên Slide 8 Buổi 2."*

4. **"Làm sao để Chatbot không tự bịa giá sản phẩm hay chính sách bảo hành?"**
   - *Trả lời:* *"Module đọc trực tiếp danh mục sản phẩm, giá bán và FAQ từ database Odoo qua **ORM** (dùng ngữ cảnh dữ liệu thật / Function Calling), đồng thời ràng buộc prompt chỉ trả lời dựa trên dữ liệu Odoo cung cấp."*

5. **"Có kết nối Zalo hay Facebook Messenger thật không?"**
   - *Trả lời:* *"Ở bản MVP, để tránh kẹt thủ tục duyệt app/webhook bên thứ 3 làm chậm tiến độ code lõi, nhóm em tích hợp khung chat **trực tiếp trên Odoo Website / Chat Widget**. Do tầng xử lý AI Service tách riêng khỏi kênh chat, sau này khi lõi chạy ổn định có thể mở rộng nối webhook Zalo/Facebook rất dễ dàng."*

6. **"Nếu Gemini API lỗi, timeout hoặc trả sai định dạng JSON thì sao?"**
   - *Trả lời:* *"Tầng AI Service có cấu hình `timeout`, validate cấu trúc JSON trả về và `try/except`; nếu API gặp sự cố, hệ thống ghi log chẩn đoán, vẫn lưu nguyên tin nhắn của khách vào Odoo và tự bật fallback **Human Handover** sang nhân viên trực để không mất khách."*

7. **"Các bạn chia việc 4 người thế nào để không giẫm chân nhau?"**
   - *Trả lời:* *"Mỗi thành viên nhận mảng rõ ràng trên GitHub Projects (`Odoo CRM Models & Security`, `AI Gemini Service`, `Chat UI Widget`, `QA/Docker & Product`), mọi code đều đi qua nhánh riêng, `AGENTS.md`, kiểm tra `git diff` và Pull Request có người khác review mới merge vào `main`."*

---

## 4. Checklist 5 phút trước 13:25 chiều nay

- [ ] Mở sẵn 3 tab trên trình duyệt:
  1. Repo GitHub (`https://github.com/em123ngao-arch/peak-odoo-ai-chatbot`)
  2. Bảng GitHub Projects (`https://github.com/users/em123ngao-arch/projects/1`)
  3. File `topic-discovery.md` & `d3-mentor-review.md` trên nhánh `docs/2_d3-topic-review` (hoặc trang Pull Request)
- [ ] Gặp Phát, Vĩ, Quân lúc vào lớp (trước 13:25):
  - Xác nhận cả 3 đã accept lời mời repo + GitHub Projects và đều đang có bộ cài **Odoo 20.0 Community**.
  - Chốt nhanh tên phân công 5 mảng Ownership vào [team-and-roles.md](../team-and-roles.md).
  - Gán **Assignees** và **Due Date** cho 4 thẻ Issue trên GitHub Projects.
