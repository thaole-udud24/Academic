# THHT – Tích hợp Academic → Finance → Notification (Chủ đề 09, quy trình 12 bước Linthicum)

Luồng: **Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên**, kết nối qua RabbitMQ và Integration Layer.

## Cấu trúc
| Thư mục | Nội dung |
|---|---|
| `services/academic` | Academic API (8001) + `outbox_relay` (outbox pattern, publisher confirms) |
| `services/integration` | Integration Layer (8004): validate → transform → route, TransactionLog, trang tra cứu `/`, DLQ, cảnh báo |
| `services/finance` | Finance (8002): đơn giá, khoản thu, chống trùng, BR-07/BR-09/BR-11 |
| `services/notification` | Notification (8003): mẫu tiếng Việt, gửi SMTP tới Mailpit |
| `services/common` | Thư viện dùng chung: envelope, AMQP (retry TTL + DLQ), bảo mật, log che dữ liệu |
| `schemas/` | JSON Schema 2020-12 của 6 sự kiện + envelope (sinh bởi `scripts/gen_schemas.py`) |
| `infra/` | Topology RabbitMQ, khởi tạo Postgres (4 DB / 4 role), `broker-init` |
| `docs/` | Hồ sơ Bước 1–8 và các prompt (xem `docs/README.md`) |
| `tests/` | 58 test: đơn vị, hợp đồng dữ liệu, TC-01…TC-09, API/bảo mật |

## Chạy hệ thống (cần Docker)
```bash
make up          # tạo .env ngẫu nhiên, build, khởi động 10 container
docker compose logs -f seed     # đợi seed xong (khóa học, sinh viên, đơn giá, liên hệ)
```
- Tra cứu giao dịch: http://localhost:8004/ (cần JWT `INTEGRATION_ADMIN`)
- RabbitMQ UI: http://localhost:15672 (user `admin`, mật khẩu trong `.env`)
- Hộp thư thử: http://localhost:8025

Tạo token và đăng ký thử:
```bash
T=$(python scripts/make_token.py --role STUDENT --sub SV001)
curl -s -X POST localhost:8001/registrations -H "Authorization: Bearer $T" -H 'Content-Type: application/json' \
  -d '{"studentId":"SV001","semester":"2026-1","courseIds":["IT101","IT102"]}'
```
Sau vài giây: khoản thu 2.800.000 VND ở Finance (`GET :8002/receivables`), email ở Mailpit.

## Chạy test (không cần Docker)
```bash
pip install -r services/academic/requirements.txt pytest pytest-asyncio aiosqlite httpx
pytest -q
```
Test dùng SQLite và broker giả (`tests/harness.py`) nhưng chạy đúng mã consumer/retry/DLQ thật.

## Giới hạn đã biết
- Chưa chạy thử trên Docker/RabbitMQ/Postgres thật trong môi trường phát triển; broker và DB trong test là giả lập.
- Chưa có: kiểm tra phát lại sự kiện cũ (BL-19), kiểm thử tải TC-10, test E2E bằng testcontainers.
- Bảng tạo bằng `create_all` khi khởi động (không dùng Alembic).
