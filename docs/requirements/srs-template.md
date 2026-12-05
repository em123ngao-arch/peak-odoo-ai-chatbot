# Software Requirements Specification (SRS) — `[Tên dự án - TBD]`

> Tài liệu này sẽ được hoàn thiện ngay sau khi nhóm PEAK chốt đề tài tại Buổi 3.

## 1. Giới thiệu & Mục tiêu sản phẩm
- **Tên module dự kiến:** `[TBD]`
- **Phiên bản Odoo Community mục tiêu:** `[TBD]`
- **Tóm tắt bài toán:** `[TBD]`
- **Phạm vi MVP (In-scope / Out-of-scope):** `[TBD]`

## 2. Tác nhân sử dụng (Target Users & Roles)
| Vai trò | Mô tả | Nhu cầu chính | Quyền hạn trên Odoo |
| :--- | :--- | :--- | :--- |
| `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

## 3. Yêu cầu chức năng (Functional Requirements)
| Mã yêu cầu | Tên chức năng | Mô tả chi tiết luồng xử lý | Dữ liệu Odoo liên quan | Tiêu chí nghiệm thu (Acceptance Criteria) |
| :---: | :--- | :--- | :--- | :--- |
| `FR-01` | `[TBD]` | `[TBD]` | `[TBD]` | `[TBD]` |

## 4. Thiết kế Tích hợp AI Chatbot
- **Hình thức chatbot:** `[Rule-based / AI-powered / Hybrid]`
- **Kênh tương tác trong Odoo:** `[Odoo Backend Widget / Discuss / Website Live Chat / Portal...]`
- **Kỹ thuật AI áp dụng:** `[Prompting / RAG / Tool Use - Function Calling]`
- **Cơ chế an toàn & kiểm soát lỗi:** `[Fallback khi API lỗi, giới hạn quyền truy cập dữ liệu, xác nhận trước khi ghi DB]`

## 5. Yêu cầu phi chức năng (Non-functional Requirements)
- **Cài đặt & Nâng cấp:** Module cài đặt/upgrade được sạch trên Odoo Community không lỗi.
- **Bảo mật:** Không lộ API key, tuân thủ `ir.model.access.csv` và record rules.
- **Hiệu năng & Độ tin cậy:** Xử lý timeout khi gọi AI API, log lỗi rõ ràng không làm treo UI Odoo.
