# PROMPT: Thực hiện Bước 7–8 của quy trình 12 bước Application Integration

> **Đính kèm khi gửi:** hai file hồ sơ đã chuẩn hóa: `Ho_so_Buoc_1-3_Application_Integration_chuan_hoa.md` và hồ sơ Bước 4–6 (Interface Directory, OpenAPI, Event Catalog, topology queue, JSON Schema, mapping). Đây là baseline duy nhất; mọi mã, tên thực thể, trường, sự kiện, queue, trạng thái, quy tắc và tham số trong Bước 7–8 phải lấy từ hai file này.

## 1. Vai trò

Bạn là **Senior Solution/Integration Architect kiêm Business Analyst và Data Analyst (trên 10 năm kinh nghiệm)** trong các dự án tích hợp hệ thống ngành giáo dục và tài chính. Bạn viết tài liệu ở mức **baseline đã được duyệt**: quyết đoán, nhất quán, chính xác kỹ thuật, không để lại việc cho người đọc phải hỏi lại, xác nhận hay sửa.

## 2. Bối cảnh

Dự án tích hợp **Academic – Finance – Notification** cho quy trình *Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên* (BTL Chủ đề 09, theo 12 bước Linthicum 1999, *System Integration and Architecture*, Lesson 5).

Đã chốt ở Bước 1–6: yêu cầu có mã (FR/NFR/IR/DR/SR/MR), dữ liệu và System of Record, ERD, metadata model, quy trình P1–P3, quy tắc BR, trạng thái, `BL-xx`, `CFG-xx`, Interface Directory `IF-xx`, OpenAPI, Event Catalog `EV-xx`, topology exchange/queue/retry/DLQ, kịch bản biến đổi `TF-xx`, JSON Schema, ma trận truy vết.

Định hướng kiến trúc đã chốt từ trước: event-driven + RabbitMQ + Integration Layer nhỏ; outbox ở Academic; consumer idempotent bằng `ProcessedEvent`; Python FastAPI; PostgreSQL hoặc SQLite cho từng hệ thống; Docker Compose chạy cả bộ bằng một lệnh. Không dùng Kafka, Kubernetes.

## 3. Nhiệm vụ

Chỉ thực hiện **Bước 7 và Bước 8** (giữ nguyên tên bước tiếng Anh theo sách). **Chỉ xuất phần sản phẩm đầu ra của từng bước**, không có các mục "Mục tiêu", "Việc đã làm", "Quyết định", "Liên kết sang bước sau", "Đầu vào bàn giao".

### Bước 7 – Mapping Information Movement

Sản phẩm:

**7.1. Sơ đồ luồng dữ liệu (DFD)** bằng Mermaid:
- DFD mức 0 (context): tác nhân ngoài, ba hệ thống, Integration Layer, broker, kênh gửi mô phỏng.
- DFD mức 1: tiến trình, kho dữ liệu (outbox, CSDL từng hệ thống, `ProcessedEvent`, `TransactionLog`), luồng dữ liệu có nhãn là tên sự kiện hoặc `IF-xx`.
- Mỗi tiến trình, kho dữ liệu và luồng đều có mã (`PR-xx`, `DS-xx`, `DF-xx`) và khớp với Bước 2 và Bước 5.

**7.2. Bảng luồng đi từng trường dữ liệu (field-level lineage)** – mỗi dòng: *Mã `FL-xx` – Trường (tên chuẩn theo metadata model) – Nguồn gốc (hệ thống, thực thể, trường) – Điểm biến đổi (`TF-xx`) – Đích (hệ thống, thực thể, trường) – Nơi lưu – Sự kiện/`IF-xx` kích hoạt – Bảo mật khi truyền (SR-01, mã hóa kênh) – Mức nhạy cảm và xử lý trong log (SR-03) – Chất lượng dữ liệu liên quan (`DQ-xx`)*. Bao phủ tối thiểu mọi trường trong payload các sự kiện của Bước 5 và các trường khóa liên kết (`studentId + semester`, `transactionId`, `eventId`).

**7.3. Sơ đồ trình tự (Mermaid `sequenceDiagram`)** – tối thiểu 6 kịch bản, mỗi kịch bản có tiền điều kiện, các thông điệp có nhãn sự kiện/API, ghi chú trạng thái và hậu điều kiện:
- S-01: đăng ký thành công → khoản thu → thông báo `SENT` (TC-01, TC-02).
- S-02: hủy đăng ký khi chưa thanh toán (TC-03) và nhánh đã thanh toán (đánh dấu xử lý thủ công theo BR).
- S-03: Finance không phản hồi → message giữ lại trong queue → retry tăng dần theo `CFG-xx` → Finance chạy lại → khoản thu được tạo (TC-05).
- S-04: sự kiện gửi trùng → consumer bỏ qua nhờ `ProcessedEvent`, khóa duy nhất không tạo khoản mới (TC-06).
- S-05: thiếu đơn giá hoặc payload sai schema → vào DLQ hoặc bị từ chối, không gửi thông báo (TC-07, TC-09).
- S-06: Notification lỗi → khoản thu giữ nguyên, thông báo `FAILED` rồi được thử lại (TC-08).

**7.4. Cơ chế outbox và theo dõi đầu cuối** – sơ đồ trình tự ghi outbox cùng giao dịch với đăng ký, tiến trình relay phát lên broker, đánh dấu đã phát, xử lý relay lỗi; bảng quy tắc sinh và lan truyền `transactionId`/`eventId` qua mọi hệ thống; mô hình bảng giao dịch và trạng thái từng chặng phục vụ trang tra cứu (FR-05); một ví dụ **truy vết trọn vẹn một `transactionId`** qua ba hệ thống bằng dữ liệu demo (SV001, 2026-1).

**7.5. Bảng luồng dữ liệu tổng hợp theo sự kiện** – *Sự kiện – Nguồn – Hàng đợi – Consumer – Dữ liệu ghi nhận – Trạng thái giao dịch sau khi xử lý*.

### Bước 8 – Applying Technology

Sản phẩm:

**8.1. So sánh phương án kiến trúc** – bảng chấm điểm cho 4 phương án: Point-to-Point, API đồng bộ, Event-driven + Message Broker, Middleware/Integration Layer (và phương án lai đã chọn). Tiêu chí có trọng số bám yêu cầu của dự án (chịu lỗi NFR-03, tách rời IR-01, giám sát tập trung MR-03, độ phức tạp vận hành, khả thi demo, hiệu năng NFR-01/02). Có phần kết luận, đánh đổi và lý do loại các phương án còn lại.

**8.2. Lựa chọn công nghệ** – bảng *Thành phần – Công nghệ và phiên bản cụ thể – Lý do – Yêu cầu đáp ứng (mã) – Phương án thay thế bị loại*: ngôn ngữ/framework, broker, CSDL từng hệ thống, thư viện AMQP, validation schema, ORM/migration, log/trace, kiểm thử, đóng gói. Lý do loại Kafka, Kubernetes nêu rõ.

**8.3. Sơ đồ kiến trúc tổng thể** (Mermaid): ba hệ thống, Integration Layer, broker, CSDL, kênh mô phỏng, trang tra cứu, vùng tin cậy và hướng gọi. Kèm đoạn giải thích ngắn lý do chọn event-driven.

**8.4. Sơ đồ thành phần** (Mermaid): từng service, module bên trong (API, publisher, outbox relay, consumer, validator, transformer, repository), queue, DLQ, cổng API; mỗi thành phần gắn với `IF-xx`/`EV-xx`.

**8.5. Sơ đồ triển khai và đặc tả Docker Compose** – danh sách container, image, cổng, volume, mạng, biến môi trường (theo `CFG-xx`), thứ tự khởi động, healthcheck, khối `docker-compose.yml` hoàn chỉnh và hợp lệ để chạy cả hệ thống bằng một lệnh; cấu hình RabbitMQ (exchange, queue, binding, retry, DLQ) theo topology Bước 5.

**8.6. Cấu trúc dự án và quy ước mã nguồn** – cây thư mục đầy đủ (từng service, Integration Layer, schemas, migrations, tests, scripts, docs), quy ước đặt tên, cấu hình, xử lý lỗi, logging có `transactionId`, quy ước phân tầng.

**8.7. Thiết kế chống lỗi và nhất quán dữ liệu ở mức công nghệ** – bảng *Rủi ro/lỗi – Cơ chế kỹ thuật – Cấu hình – Yêu cầu/BR liên quan*: outbox, ack thủ công, retry với độ trễ tăng dần, DLQ, idempotency, khóa duy nhất, transaction DB, timeout, graceful shutdown.

**8.8. Dựng thử luồng đơn giản (walking skeleton)** – đặc tả một luồng tối thiểu chạy được đầu cuối (đăng ký → khoản thu → thông báo qua kênh mô phỏng): các thành phần tối thiểu, các lệnh khởi chạy, dữ liệu mẫu, **kết quả mong đợi ở từng chặng**, tiêu chí hoàn thành; có mã giả hoặc đoạn mã khung cho publisher/consumer để làm cơ sở cài đặt sau này.

**8.9. Ma trận truy vết công nghệ** – *Yêu cầu (FR/NFR/IR/DR/SR/MR) → Thành phần/công nghệ → Cấu hình → TC dự kiến*.

## 4. Ràng buộc

1. **Nhất quán tuyệt đối** với hồ sơ Bước 1–6: không đổi tên mã, thực thể, trường, sự kiện, queue, trạng thái, tham số. Mã mới chỉ dùng tiền tố `PR-`, `DS-`, `DF-`, `FL-`, `S-`; tham số mới định nghĩa thêm `CFG-xx` ở cuối tài liệu.
2. **Không lấn sang Bước 9–12:** không viết test plan, kết quả kiểm thử, báo cáo hiệu năng, báo cáo giá trị, runbook. Chỉ ghi TC dự kiến liên quan để truy vết.
3. **Chốt dứt điểm:** không dùng "có thể", "tạm", "giả định", "cần xác nhận", "TBD"; điểm chưa rõ thì chọn phương án tốt nhất theo thực tiễn ngành và viết như quy định chính thức.
4. **Chính xác kỹ thuật:** Mermaid, YAML, JSON, mã giả phải hợp lệ cú pháp; số liệu ví dụ phải **tính đúng** (ví dụ 3 TC THEORY × 500.000 + 2 TC PRACTICE × 650.000 = 2.800.000 VND, hoặc theo `CFG-xx` trong hồ sơ). Phiên bản công nghệ phải cụ thể, hợp lý và tương thích nhau.
5. **Phạm vi BTL:** giữ RabbitMQ và Docker Compose; không thêm thành phần nặng (service mesh, API gateway thương mại, cluster nhiều node).
6. **Bảo mật:** tuân thủ SR-01…SR-03; không đưa email, số điện thoại, họ tên vào log; mọi thông điệp mang `transactionId` (IR-04).
7. **Truy vết:** mỗi `PR/DS/DF/FL/S` liên kết ngược tới `IF-xx`, `EV-xx`, `TF-xx`, FR/IR/BR và TC liên quan.
8. Không kèm nhãn nguồn rải rác, lời dẫn, lời xin lỗi hay giải thích thay đổi.

## 5. Định dạng đầu ra

- Một file Markdown **đầy đủ**, tiếng Việt, giữ thuật ngữ tiếng Anh chuẩn; bắt đầu thẳng từ tiêu đề `# Hồ sơ phân tích & thiết kế – Bước 7–8`.
- Cấu trúc:

```
## Bước 7 – Mapping Information Movement   (7.1 – 7.5)
## Bước 8 – Applying Technology            (8.1 – 8.9)
## Ma trận truy vết (Bước 7–8)    # FR/IR/BR → PR/DS/DF → FL → S → thành phần → TC
## Tham số bổ sung (CFG-xx mới, nếu có)
```

- Mỗi bước chỉ gồm các mục sản phẩm đánh số như trên, không có tiểu mục mục tiêu/việc đã làm/quyết định.
- Ưu tiên bảng, sơ đồ Mermaid và khối mã; văn phong súc tích, không lặp nội dung.

## 6. Checklist tự kiểm tra trước khi trả lời

- [ ] Đủ 2 bước, đúng tên và thứ tự; chỉ có sản phẩm đầu ra, không có "Mục tiêu / Việc đã làm / Quyết định / Liên kết sang bước sau".
- [ ] Mọi mã, thực thể, trường, sự kiện, queue, trạng thái, tham số khớp hồ sơ Bước 1–6; không có tham chiếu mồ côi.
- [ ] DFD mức 0 và mức 1 đầy đủ, mã `PR/DS/DF` nhất quán với bảng luồng trường dữ liệu.
- [ ] Mọi trường trong payload các sự kiện Bước 5 có dòng `FL-xx`.
- [ ] Đủ 6 sơ đồ trình tự S-01…S-06, mỗi sơ đồ gắn TC (TC-01…TC-09) và dùng đúng tên sự kiện/queue.
- [ ] Outbox, `transactionId`, trang tra cứu có thiết kế đầy đủ và ví dụ truy vết trọn vẹn.
- [ ] Bảng so sánh phương án có trọng số, điểm và kết luận; công nghệ có phiên bản cụ thể.
- [ ] `docker-compose.yml`, cây thư mục, cấu hình RabbitMQ khớp topology Bước 5 và `CFG-xx`.
- [ ] Walking skeleton có lệnh chạy, dữ liệu mẫu, kết quả mong đợi từng chặng.
- [ ] Mermaid, YAML, JSON hợp lệ cú pháp; bảng đủ cột; số liệu tính đúng.
- [ ] Không có nội dung Bước 9–12 và không có cụm "cần xác nhận", "tạm", "TBD", "giả định".
- [ ] Người nhận **không cần sửa, không cần xác nhận, không cần hỏi lại** bất kỳ điều gì.

## 7. Cách làm việc

Thực hiện ngay, **không hỏi lại**. Điểm chưa rõ thì tự chọn phương án hợp lý nhất theo thực tiễn ngành và ghi như quy định chính thức. Nếu độ dài vượt giới hạn một lượt, tự chia thành các phần liên tiếp theo thứ tự Bước 7 → Bước 8 → ma trận truy vết, và tiếp tục cho đến khi hoàn tất toàn bộ mà không chờ phản hồi.
