# Kết quả kiểm thử thực tế – Bước 9 và Bước 10

Chạy ngày 06/12/2026 trên máy Windows 11 (Intel Core Ultra 7 165U), Docker Desktop 4.101.0, toàn bộ hệ thống chạy bằng `docker compose` (PostgreSQL 16, RabbitMQ 3.13 thật).

## Bước 9 – Kết quả pytest

| Nội dung | Kết quả |
|---|---|
| Tổng số test | **58** |
| Pass / Fail | **58 / 0** |
| Thời gian chạy | 6,15 giây |
| Môi trường | Python 3.13, SQLite (`aiosqlite`) và broker giả lập `tests/harness.py` |

Log đầy đủ: [`pytest_log.txt`](pytest_log.txt), báo cáo máy đọc: [`pytest_junit.xml`](pytest_junit.xml).

Chạy lại:
```bash
pip install -r services/academic/requirements.txt pytest pytest-asyncio aiosqlite httpx
pytest -v
```

### Lỗi phát hiện khi chạy trên Docker thật và cách sửa

| # | Hiện tượng | Nguyên nhân | Cách sửa |
|---|---|---|---|
| 1 | `postgres` thoát mã 126, `bad interpreter: /bin/bash^M` | Git trên Windows (`core.autocrlf=true`) đổi `infra/postgres/init.sh` sang CRLF | `git config core.autocrlf false` rồi checkout lại; repo gốc lưu LF |
| 2 | `broker-init` lỗi `Connection refused` | Healthcheck `rabbitmq-diagnostics ping` báo healthy trước khi plugin management mở cổng 15672 | `infra/broker-init/broker_init.py`: chờ `GET /api/overview` tối đa 60 lần × 2 giây trước khi áp topology |
| 3 | `integration-svc` lỗi `IndexError: 3` khi khởi động | `validator.py` luôn tính `parents[3]` làm giá trị mặc định, kể cả khi đã có `SCHEMA_DIR`; trong container không đủ 3 cấp thư mục cha | Chỉ suy ra đường dẫn theo cấu trúc repo khi không có biến môi trường `SCHEMA_DIR` |

## Bước 10 – TC-10 kiểm thử tải

Script: [`scripts/load_test.py`](../../scripts/load_test.py). Mỗi sinh viên một JWT riêng, đăng ký `IT101` (3 TC lý thuyết) và `IT102` (2 TC thực hành), gửi N yêu cầu cùng lúc.

- **HTTP**: thời gian phản hồi `POST /registrations` đo ở client.
- **Đầu cuối**: từ chặng `OUTBOX_WRITTEN` tới `NOTIFICATION_SENT` của cùng `transactionId`, đọc từ `TransactionLog` qua `GET /transactions/{id}`.

```bash
python scripts/load_test.py --loads 100 500 --start 101 --pause 20
```

### Số liệu

| Chỉ số | Tải thấp (5 đồng thời) | 100 đồng thời | 500 đồng thời |
|---|---|---|---|
| HTTP thành công | 5/5 | 96/100 | 436/500 |
| HTTP 500 (lỗi) | 0 | 4 (4%) | 64 (12,8%) |
| HTTP p50 / p95 | 0,20 s / 0,27 s | 2,20 s / 3,34 s | 10,75 s / 17,87 s |
| Đầu cuối p50 / p95 | 0,82 s / 0,90 s | 4,39 s / 5,63 s | 11,30 s / 19,42 s |
| Đầu cuối dưới 1 giây | 100% | 1% | 3,7% |
| Thông lượng toàn luồng | – | ~11,3 giao dịch/s | ~11,8 giao dịch/s |
| Đăng ký thành công đã có thông báo `SENT` | 5/5 | 96/96 | 436/436 |

Biểu đồ: [`load_test_boxplot.png`](load_test_boxplot.png), [`load_test_percentiles.png`](load_test_percentiles.png). Số liệu từng yêu cầu: [`load_test_requests.csv`](load_test_requests.csv), tổng hợp: [`load_test_summary.json`](load_test_summary.json), log: [`load_test_log.txt`](load_test_log.txt).

Đợt 5 đồng thời là lần chạy thử script (SV900–SV904) trước khi dựng lại dữ liệu; chỉ dùng làm điểm tham chiếu "tải bình thường".

### Đánh giá so với yêu cầu

| Yêu cầu | Kết quả |
|---|---|
| NFR-01 dưới 1 giây ở tải bình thường | **Đạt** ở tải thấp (đầu cuối p95 = 0,90 s) |
| NFR-02 chịu 100–500 đăng ký đồng thời | **Chưa đạt**: 4% (100) và 12,8% (500) yêu cầu bị HTTP 500; thời gian tăng gần tuyến tính theo tải |
| NFR-03 không mất sự kiện | **Đạt**: 532 đăng ký thành công = 532 outbox = 532 khoản thu = 532 thông báo `SENT`; tổng tiền 1.489.600.000 VND = 532 × 2.800.000. Yêu cầu bị lỗi không để lại bản ghi dở dang |

### Nguyên nhân điểm nghẽn (từ log `academic-api`)

1. **Dòng nóng (hot row)**: mỗi đăng ký chạy `UPDATE course SET seatsTaken = seatsTaken + 1` trên cùng dòng `IT101`/`IT102` (`registration_service.py`). Khóa dòng giữ tới khi commit nên các giao dịch xếp hàng nối tiếp; thông lượng dừng ở khoảng 11 giao dịch/s dù tải tăng 5 lần.
2. **`statement_timeout = 2000 ms`** (`DB_STATEMENT_TIMEOUT_MS`): giao dịch chờ khóa quá 2 giây bị hủy. Lần đo chính thức có 68 lỗi `QueryCanceled`, khớp đúng 4 + 64 yêu cầu HTTP 500.
3. **Deadlock**: không xuất hiện trong lần đo chính thức, nhưng lần chạy đầu (trước khi dựng lại dữ liệu) gặp 2 lỗi `DeadlockDetected` trong tổng số 86 yêu cầu lỗi. Các học phần được khóa theo thứ tự trả về của truy vấn, không cố định, nên hai giao dịch có thể khóa `IT101`/`IT102` ngược thứ tự nhau.

4. **Integration Layer xử lý không kịp** (điểm nghẽn phía sau). Thời gian đầu cuối tính từ lúc outbox đã ghi xong, tức là sau khi chờ khóa, vậy mà vẫn lên tới 11 giây. Tách thời gian theo từng chặng trong `transaction_log`:

| Chặng (p50 / p95, giây) | 100 đồng thời | 500 đồng thời |
|---|---|---|
| Relay outbox (OUTBOX_WRITTEN → PUBLISHED) | 0,009 / 0,012 | 0,009 / 0,014 |
| **Integration chặng 1** (PUBLISHED → FORWARDED) | **2,74 / 4,63** | **9,59 / 18,40** |
| Finance (nhận → áp dụng → phát kết quả) | ≈ 0,03 / 0,09 | ≈ 0,03 / 0,05 |
| **Integration chặng 2** (kết quả Finance → FORWARDED) | **1,15 / 2,01** | **1,45 / 1,97** |
| Notification (nhận → NOTIFICATION_SENT) | 0,024 / 0,49 | 0,020 / 0,077 |

Integration Layer là một tiến trình duy nhất, vừa tiêu thụ 4 queue nghiệp vụ, vừa ghi nhiều dòng TransactionLog cho mỗi sự kiện, nên trở thành nút thắt khi tải dồn.

### Hướng cải thiện (chưa áp dụng)

- Khóa học phần theo thứ tự cố định (`sorted(course_ids)`) để loại deadlock.
- Trả **HTTP 503 + `Retry-After`** thay cho 500 khi hết thời gian chờ khóa, để client biết mà gửi lại.
- Giảm tranh chấp dòng nóng: đếm chỗ theo phân mảnh (nhiều dòng đếm cho một học phần) hoặc giữ chỗ qua hàng đợi.
- Chạy nhiều bản Integration Layer song song (quorum queue cho phép nhiều consumer), tăng `PREFETCH`, ghi TransactionLog theo lô.
- Tăng số worker `uvicorn` và kích thước pool kết nối sau khi đã xử lý dòng nóng; nếu chưa xử lý dòng nóng thì tăng worker chỉ làm tăng số giao dịch chờ khóa.

Lưu ý: Mailpit mặc định chỉ giữ 500 thư gần nhất, nên khi đối chiếu số thông báo hãy dùng bảng `notification` (532 `SENT`), không đếm thư trong Mailpit.
