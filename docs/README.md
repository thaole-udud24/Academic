# Tài liệu dự án THHT – BTL Chủ đề 09

Vận dụng quy trình 12 bước (Linthicum 1999) tích hợp Academic – Finance – Notification (Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên).

## Hồ sơ (sản phẩm đầu ra từng bước)
| File | Bước | Nội dung |
|---|---|---|
| `ho-so/01_Ho_so_Buoc_1-3_Phan_tich.md` | 1–3 | Yêu cầu (FR/NFR/IR/DR/SR/MR), dữ liệu và ERD, quy trình P1–P3, BR-01…13, BL-01…19, CFG-01…09, TC-01…10 |
| `ho-so/02_Ho_so_Buoc_4-6_Giao_dien_Su_kien_Bien_doi.md` | 4–6 | Interface Directory IF-01…16, OpenAPI 4 service, Event Catalog EV-01…06, topology, JSON Schema, biến đổi TF-01…04, ma trận TS-01…16 |
| `ho-so/03_Ho_so_Buoc_7-8_Trien_khai.md` | 7–8 | DFD, sequence, outbox, so sánh kiến trúc, công nghệ, Docker Compose, cấu trúc dự án (đã đồng bộ với mã nguồn) |

Bước 9–12 (kiểm thử, triển khai, vận hành, bảo trì) chưa có hồ sơ.

## Prompt dùng để sinh hồ sơ
| File | Dùng cho |
|---|---|
| `prompt/01_prompt_Buoc_1-3.md` | Sinh hồ sơ Bước 1–3 |
| `prompt/02_phan_hoi_hoan_thien_Buoc_1-3.md` | Phản hồi chuẩn hóa hồ sơ Bước 1–3 |
| `prompt/03_prompt_Buoc_4-6.md` | Sinh hồ sơ Bước 4–6 |
| `prompt/04_prompt_Buoc_7-8.md` | Sinh hồ sơ Bước 7–8 |

## Mã nguồn
Thư mục gốc dự án (`services/`, `schemas/`, `infra/`, `tests/`). Cách chạy: xem `README.md` ở thư mục gốc.

## Lưu ý
- Hồ sơ Bước 4–6 được viết sau Bước 7–8; mã `IF`, `EV`, `TF` đã được đối chiếu và khớp với Bước 7–8 và mã nguồn. Các mã `PR`, `DS`, `DF`, `FL`, `S` dùng trong Bước 7–8 chưa có định nghĩa riêng ở Bước 4–6.
- Schema ở mục 6.3 của Bước 4–6 là bản sao của thư mục `schemas/`; ví dụ hợp lệ và không hợp lệ được kiểm tự động khi sinh tài liệu.
- Chưa chạy thử trên Docker, RabbitMQ, PostgreSQL thật; test dùng broker giả và SQLite.
