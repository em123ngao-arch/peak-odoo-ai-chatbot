# Kế hoạch Dự án 19 Buổi & Development Backlog (S5–S19) — Nhóm PEAK

> **Document Owner:** Nguyễn Duy Bảo (`@em123ngao-arch` — Team Lead & Architecture)  
> **Mục tiêu:** Hoàn thành **`peak_fleet_ai`** — Custom Module cài đặt sạch trên **Odoo Community**, tích hợp **Google Gemini AI Agent**, hoàn thiện quy trình khép kín 7 bước quản lý Nhà xe Dịch vụ. *(Lịch học dự kiến: Thứ Ba & Thứ Năm, 13:30–17:30; nghỉ Tết 01/02–22/02/2027).*

---

## 1. Tổng quan Lộ trình 19 Buổi (4 Buổi Pre-Dev + 15 Buổi Dev)

| Giai đoạn | Buổi | Mục tiêu chính | Đầu ra (Deliverables) | Phụ trách chính | Trạng thái |
| :--- | :---: | :--- | :--- | :--- | :---: |
| **Phase 1: Onboarding & Discovery** | D1 – D2 | Lập nhóm PEAK, setup GitHub/Jira/AGENTS.md, cài công cụ nền | Repo GitHub, `AGENTS.md`, Jira board, khảo sát sơ bộ | Cả nhóm | Hoàn thành |
| **Phase 2: Pre-Dev Docs & Readiness** | D3 – D4 | Chốt đề tài `PEAK Fleet & Transport AI` sau review D3; hoàn tất bộ Pre-Dev Docs đạt Readiness Gate trước **CN 13/12/2026** | `topic-discovery.md`, `business-analysis.md`, `srs.md`, `technical-research-and-poc.md`, `solution-architecture.md`, `test-strategy.md`, `README.md`, chốt phiên bản Odoo `19`/`20` với Mentor | Bảo + Phát + Vĩ + Quân | Đang thực hiện |
| **Phase 3: POC & Odoo Foundation (MVP)** | S5 – S7 | Chạy `POC-01`..`POC-05`, dựng Docker Odoo Community + PostgreSQL, khung module `peak_fleet_ai`, `fleet.trip` + ràng buộc chống trùng + bảng giá + phân quyền | `docker-compose.yml`, module cài/nâng cấp sạch (`-i`/`-u`), màn hình Calendar/Kanban chuyến, `ACL` + `ir.rule`, kết quả POC | Vĩ + Bảo + Quân | Kế hoạch |
| **Phase 4: Core MVP Workflows & AI Tools** | S8 – S13 | Hoàn thiện luồng Chat đặt xe (`FR-02`/`03`), xác nhận cọc/hủy/Gmail (`FR-04`), bắn cuốc 2 chiều (`FR-07`), AI gợi ý & `reassign_trip` (`FR-06`), Vision đọc Odometer/xăng + quyết toán (`FR-08`/`09`), khóa bảo dưỡng (`FR-10`) | Toàn bộ chuỗi khép kín 7 bước Core MVP chạy thông suốt trên UI Odoo + fallback lỗi API/ảnh mờ | Phát + Bảo + Vĩ + Quân | Kế hoạch |
| **Phase 5: Advanced Features & Hardening** | S14 – S17 | Phát triển Chặng 2 (Cron nhắc đăng kiểm/bảo dưỡng, bất thường xăng dầu `is_full_tank`, đánh giá sau chuyến, Pivot KPI & Copilot), chạy toàn bộ test plan & sửa bug Root Cause | `test-report.md`, `known-issues.md`, test suite tự động pass & bằng chứng E2E | Quân + Cả nhóm | Kế hoạch |
| **Phase 6: Packaging, Docs & Demo Handover** | S18 – S19 | Đóng gói triển khai, hoàn tất tài liệu giao nộp (`user-guide`, `installation-guide`, `release-notes`), diễn tập demo kịch bản 5 phút | Sản phẩm hoàn chỉnh cài mới sạch, demo live & bàn giao cuối khóa | Cả nhóm | Kế hoạch |

---

## 2. Development Backlog Chi tiết theo Buổi (Sessions 5–19 — Buổi 3 Slide 19–20)

> Mỗi task gắn với yêu cầu tại [SRS](requirements/srs.md) và phải qua Pull Request + kiểm chứng trước khi tính Done.

### Sprint 1 (Buổi 5–7): Hạ tầng, POC & Xương sống Dữ liệu Odoo (MVP Foundation)

| Task ID | Công việc cụ thể | Liên kết | Ưu tiên | Owner | Buổi | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-05` | Chốt phiên bản Odoo (`19.0`/`20.0`) với Mentor; tạo `docker-compose.yml` + chạy `POC-01` & `POC-02` kiểm chứng `fleet`, `hr_fleet`, `hr_expense`, `maintenance` | `POC-01`, `POC-02` | P0 | **Lâm Chí Vĩ** | S5 | Mentor Gate | Container Odoo + Postgres lên ổn định; log terminal cài thử skeleton không lỗi; ghi nhận kết quả POC vào repo |
| `PEAK-06` | Tạo cấu trúc chuẩn `odoo_addons/peak_fleet_ai/` (`__manifest__.py`, `fleet.route.pricing`, mở rộng `fleet.vehicle`, `hr.employee`) + dữ liệu mẫu tuyến | `FR-01` | P0 | **Đỗ Ngọc Phát** | S5–S6 | `PEAK-05` | Cài/nâng cấp sạch (`-i`/`-u`); tạo/sửa bảng giá có validation `> 0`; có seed data mẫu |
| `PEAK-07` | Xây dựng model `fleet.trip` (`Calendar`/`Kanban`/`Form`), ràng buộc chống trùng lịch + đệm `60p` + xuyên đêm + nghỉ phép + bảo trì + khóa row `FOR UPDATE NOWAIT` | `FR-05`, `POC-04` | P0 | **Lâm Chí Vĩ** | S6–S7 | `PEAK-06` | Test trùng lịch/nghỉ phép/xe bảo trì ném `ValidationError`; test 2 request song song chỉ cho 1 confirm |
| `PEAK-08` | Thiết lập `security/ir.model.access.csv` và `security/fleet_security.xml` (`ir.rule` cho 4 nhóm nội bộ: Driver, Dispatcher, Sales, Manager) | `ACT-02..05` | P0 | **Nguyễn Duy Quân** | S6–S7 | `PEAK-07` | Driver chỉ đọc chuyến & chi phí của chính mình; không sửa được bảng giá hay duyệt chi |
| `PEAK-09` | Chạy `POC-03` & `POC-05`: viết `gemini_client.py` (REST + `timeout=15s` + mask API key) & kiểm chứng Vision đọc 10 ảnh mẫu + latency | `POC-03`, `POC-05` | P0 | **Nguyễn Duy Bảo** | S5–S7 | `PEAK-05` | Gọi Gemini thành công với JSON schema; mock test API timeout/lỗi trả fallback không sập app |

### Sprint 2 (Buổi 8–10): Luồng Đặt xe, Báo giá/Cọc, Bắn cuốc & Điều phối AI (MVP Core Part 1)

| Task ID | Công việc cụ thể | Liên kết | Ưu tiên | Owner | Buổi | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-10` | Xây dựng `fleet.ai.session`, `chat_controller.py` và Odoo Chat Widget (lưu tin nhắn, upload ảnh, bảng Handover) | `FR-02`, `FR-03` | P0 | **Đỗ Ngọc Phát** | S8–S9 | `PEAK-07` | Khách gửi tin nhắn/tài xế gửi ảnh lưu đúng phiên chat; chưa tạo Lead rác khi hỏi dạo |
| `PEAK-11` | Cài đặt 4 AI Tools đặt xe trong `ai_orchestrator.py`: `check_vehicle_availability` (gồm xe tiện chuyến chiều về), `get_route_price`, `create_booking_draft`, `escalate_to_human` | `FR-02`, `FR-03` | P0 | **Nguyễn Duy Bảo** | S8–S10 | `PEAK-09`, `PEAK-10` | AI trả đúng giá từ DB; gợi ý đúng xe trống chiều về; tạo Lead + Quote nháp khi khách xác nhận; dừng bot khi `Negative` |
| `PEAK-12` | Luồng Sales xác nhận cọc (`30%`), sinh `fleet.trip`, gửi Gmail xác nhận + PDF QWeb, quy tắc hủy chuyến hoàn/phạt cọc (`>=7d`/`48h–7d`/`<48h`) | `FR-04` | P0 | **Đỗ Ngọc Phát** | S9–S10 | `PEAK-07`, `PEAK-11` | Bấm xác nhận cọc tạo `fleet.trip` & log gửi Gmail; hủy chuyến ở 3 mốc tính đúng tiền hoàn/phạt và nhả xe |
| `PEAK-13` | Cài đặt bắn cuốc 2 chiều (`referrer_id`, chuyển nhà xe ngoài) trên `fleet.trip` + Tool AI `suggest_vehicle_driver` & Wizard `reassign_trip` khi xe hỏng | `FR-06`, `FR-07`, `FR-10` | P0 | **Lâm Chí Vĩ** + **Bảo** | S9–S10 | `PEAK-07`, `PEAK-09` | Xe hỏng mở `maintenance.request` tự khóa xe; `reassign_trip` gợi ý xe lớn hơn/giờ lân cận và chuyển chuyến sau 1 click xác nhận |

### Sprint 3 (Buổi 11–13): Vận hành Tài xế Vision, Quyết toán & Khép kín MVP

| Task ID | Công việc cụ thể | Liên kết | Ưu tiên | Owner | Buổi | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-14` | Xây dựng `fleet.trip.checklist` (trước/sau chuyến) + `driver_receipt_wizard.py` + 2 Tools `extract_odometer_and_receipt` & `create_expense_from_receipt` (có nhập tay dự phòng) | `FR-08` | P0 | **Nguyễn Duy Quân** + **Bảo** | S11–S12 | `PEAK-08`, `PEAK-09` | Chụp ảnh Odometer/xăng hiện trước số liệu chờ xác nhận 1 chạm; chặn `km_mới < km_cũ`; ảnh mờ cho nhập tay tạo được `hr.expense` |
| `PEAK-15` | Luồng tự tính vượt km gói, đối soát tiền mặt tài xế thu hộ, phụ cấp tài xế, hoa hồng bắn cuốc & chốt lãi/lỗ ròng chuyến (`Trip Settlement`) | `FR-09` | P0 | **Nguyễn Duy Quân** | S12–S13 | `PEAK-12`, `PEAK-14` | Khớp công thức quyết toán lãi/lỗ ròng với kịch bản mẫu; hoàn tất kiểm thử toàn bộ chuỗi 7 bước Core MVP |

### Sprint 4 (Buổi 14–17): Tính năng Nâng cao & Kiểm thử Toàn diện

| Task ID | Công việc cụ thể | Liên kết | Ưu tiên | Owner | Buổi | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-16` | Nâng cao 1: `ir.cron` nhắc hạn đăng kiểm/bảo hiểm/bằng lái/km bảo dưỡng; phát hiện bất thường nhiên liệu `is_full_tank`; Gmail đánh giá sau chuyến | `FR-10`, `FR-11` | P1 | **Lâm Chí Vĩ** + **Phát** | S14–S15 | `PEAK-15` | Cron tạo đúng `mail.activity`; 2 lần đổ đầy bình vượt định mức bật cờ cảnh báo trên `hr.expense` |
| `PEAK-17` | Nâng cao 2: Báo cáo Pivot/Graph (Lãi/Lỗ đầu xe, % xe chạy rỗng, TCO) & AI Copilot cho Quản lý *(+ Portal/Telegram nếu còn thời gian)* | `FR-12` | P1 | **Nguyễn Duy Bảo** + **Quân** | S15–S16 | `PEAK-15` | Copilot truy vấn số liệu ORM thật trùng khớp Pivot view; không bịa số liệu |
| `PEAK-18` | Hardening: Chạy toàn bộ unit/workflow/security/fallback test, lập `test-report.md` & `known-issues.md`, fix bug theo Root Cause | `Test Strategy` | P0 | **Nguyễn Duy Quân** + Cả nhóm | S16–S17 | `PEAK-15` | Toàn bộ MVP test cases pass trên commit mới nhất; mọi bug nghiêm trọng đã đóng |

### Sprint 5 (Buổi 18–19): Đóng gói & Bàn giao Cuối khóa

| Task ID | Công việc cụ thể | Liên kết | Ưu tiên | Owner | Buổi | Phụ thuộc | Tiêu chí Hoàn thành (DoD) |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :--- |
| `PEAK-19` | Hoàn tất tài liệu Delivery (`installation-guide.md`, `user-guide.md`, `release-notes.md`), đóng gói sạch & kiểm thử cài trên DB mới tinh | — | P0 | **Lâm Chí Vĩ** + Cả nhóm | S18 | `PEAK-18` | Thành viên khác clone repo & cài chạy sạch theo đúng hướng dẫn trong README/Docs |
| `PEAK-20` | Chuẩn bị dữ liệu demo & diễn tập kịch bản Demo 5 phút (đặt xe → chốt cọc → xe hỏng `reassign_trip` → Vision Odometer/xăng → quyết toán lãi/lỗ) | — | P0 | Cả nhóm | S19 | `PEAK-19` | Demo chạy mượt liên tục không lỗi, mỗi thành viên giải thích rõ phần code & nghiệp vụ của mình |
