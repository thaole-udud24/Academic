# Báo cáo BTL Chủ đề 09: Vận dụng quy trình 12 bước trong triển khai dự án tích hợp hệ thống

**Dự án:** Tích hợp Academic – Finance – Notification cho quy trình "Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên".
**Nguồn quy trình:** 12 bước Application Integration (Linthicum, 1999) — xem `b_i_btl_ch_09.md`.

Đây là báo cáo tổng hợp, dùng để nộp và để người đọc/giảng viên điều hướng nhanh tới từng sản phẩm bàn giao. Nó không chép lại nội dung 4 hồ sơ chi tiết (01–04) mà trỏ đến đúng mục trong từng file, kèm tóm tắt ngắn cho các mục có thể trình bày cô đọng.

---

## Mục lục

1. [Tổng quan dự án](#1-tổng-quan-dự-án)
2. [Bản đồ 13 sản phẩm bàn giao](#2-bản-đồ-13-sản-phẩm-bàn-giao)
   - [SP1 – Hồ sơ phân tích và thiết kế theo 12 bước](#sp1)
   - [SP2 – Sơ đồ kiến trúc tổng thể](#sp2)
   - [SP3 – Sơ đồ thành phần](#sp3)
   - [SP4 – Sơ đồ luồng dữ liệu](#sp4)
   - [SP5 – Sơ đồ trình tự](#sp5)
   - [SP6 – Mô hình dữ liệu và schema thông điệp](#sp6)
   - [SP7 – Đặc tả API và sự kiện](#sp7)
   - [SP8 – Tài liệu quy tắc nghiệp vụ](#sp8)
   - [SP9 – Ma trận truy vết](#sp9)
   - [SP10 – Kịch bản kiểm thử](#sp10)
   - [SP11 – Kết quả kiểm thử](#sp11)
   - [SP12 – Minh chứng demo](#sp12)
   - [SP13 – Phương án giám sát và bảo trì](#sp13)
3. [Bảng kiểm (checklist) cuối cùng](#3-bảng-kiểm-checklist-cuối-cùng)

---

## 1. Tổng quan dự án

**Bối cảnh và vấn đề.** Một trường đại học quy mô vừa (~10.000 sinh viên) có ba hệ thống độc lập do ba đơn vị vận hành: Phòng Đào tạo (Academic), Phòng Kế hoạch – Tài chính (Finance), đơn vị CNTT/Công tác sinh viên (Notification). Khi tách rời, Finance phải nhập tay dữ liệu đăng ký, sinh viên không biết học phí kịp thời, dữ liệu giữa hai hệ thống lệch khi hủy/đổi đăng ký, và không ai truy vết được một đăng ký đã "đi" đến đâu. Chi tiết: `b_i_btl_ch_09.md` mục 1.

**Mục tiêu và phạm vi.** Xây dựng hồ sơ phân tích/thiết kế theo đúng 12 bước Application Integration (Linthicum), kèm một luồng tích hợp chạy được ở mức demo: khoản học phí được tạo tự động — đúng, không trùng; sinh viên được báo ngay; hệ thống nào lỗi cũng không mất dữ liệu. Phạm vi gồm luồng đăng ký thành công và luồng hủy đăng ký; trao đổi dữ liệu có biến đổi schema; xử lý lỗi, retry, chống trùng khoản thu, theo dõi giao dịch đầu cuối theo `transactionId`. Ngoài phạm vi: thanh toán thực, xếp thời khóa biểu, quản lý điểm, SSO thật, gửi SMS/email thật, miễn giảm/học bổng. Chi tiết: `b_i_btl_ch_09.md` mục 1, 2.4.

**Yêu cầu hệ thống.** Nhóm yêu cầu chức năng (FR-01…FR-06), phi chức năng (NFR-01…NFR-03), tích hợp (IR-01…IR-04), dữ liệu (DR-01…DR-03), bảo mật (SR-01…SR-03), giám sát/lỗi (MR-01…MR-04) — bảng đầy đủ tại `b_i_btl_ch_09.md` mục 3; bảng yêu cầu có mã chi tiết hơn (đã gán mã truy vết) tại `01_Ho_so_Buoc_1-3_Phan_tich.md` mục 1.3.

**Kiến trúc và công nghệ.** Phương án chọn: Event-driven + Message Broker, với một Integration Layer nhỏ lo biến đổi schema và ghi nhật ký giao dịch tập trung. Stack: Python/FastAPI cho 4 dịch vụ (academic, finance, notification, integration), RabbitMQ làm broker, PostgreSQL cho từng hệ thống, Docker Compose chạy toàn bộ bằng một lệnh. So sánh phương án và lý do chọn: `b_i_btl_ch_09.md` mục 5; áp dụng cụ thể và sơ đồ kiến trúc thật khớp mã nguồn: `03_Ho_so_Buoc_7-8_Trien_khai.md` mục 8.1–8.6.

**Đối tượng tham gia.** Sinh viên; cán bộ Đào tạo; cán bộ Tài chính; quản trị tích hợp (giám sát luồng, xử lý DLQ). Xem `b_i_btl_ch_09.md` mục 1, mục 2.1.

---

## 2. Bản đồ 13 sản phẩm bàn giao

Theo `b_i_btl_ch_09.md` mục 7 "Sản phẩm bàn giao". Với mỗi sản phẩm: nội dung tối thiểu theo đề bài, nơi đáp ứng đầy đủ, và tóm tắt ngắn nếu phù hợp.

### <a id="sp1"></a>SP1 – Hồ sơ phân tích và thiết kế theo 12 bước

**Yêu cầu:** mỗi bước một mục: mục tiêu, việc đã làm, quyết định, sản phẩm, liên kết sang bước sau.

**Nơi đáp ứng:** toàn bộ 4 hồ sơ chi tiết, mỗi hồ sơ phụ trách một nhóm bước:

| Bước | File | Mục |
| :---: | :--- | :--- |
| 1 – Understanding the Enterprise and Problem Domain | `01_Ho_so_Buoc_1-3_Phan_tich.md` | Bước 1 (1.1–1.4) |
| 2 – Making Sense of the Data | `01_Ho_so_Buoc_1-3_Phan_tich.md` | Bước 2 (2.1–2.5) |
| 3 – Making Sense of the Processes | `01_Ho_so_Buoc_1-3_Phan_tich.md` | Bước 3 (3.1–3.6) |
| 4 – Identifying Application Interfaces | `02_Ho_so_Buoc_4-6_Giao_dien_Su_kien_Bien_doi.md` | Bước 4 (4.1–4.4) |
| 5 – Identifying the Business Events | `02_Ho_so_Buoc_4-6_Giao_dien_Su_kien_Bien_doi.md` | Bước 5 (5.1–5.4) |
| 6 – Identifying the Schema and Content Transformation Scenarios | `02_Ho_so_Buoc_4-6_Giao_dien_Su_kien_Bien_doi.md` | Bước 6 (6.1–6.5) |
| 7 – Mapping Information Movement | `03_Ho_so_Buoc_7-8_Trien_khai.md` | Bước 7 (7.1–7.5) |
| 8 – Applying Technology | `03_Ho_so_Buoc_7-8_Trien_khai.md` | Bước 8 (8.1–8.9) |
| 9 – Testing, Testing, and Testing | `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` | Bước 9 (9.1–9.3) |
| 10 – Considering Performance | `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` | Bước 10 (10.1–10.4) |
| 11 – Defining the Value | `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` | Bước 11 (11.1–11.4) |
| 12 – Creating Maintenance Procedures | `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` | Bước 12 (12.1–12.10) |

Mỗi hồ sơ con có thêm "Ma trận truy vết" riêng cho các bước mình phụ trách, và một mục "Ghi chú về nguồn" phân biệt rõ nội dung lấy theo sách Linthicum và nội dung do nhóm đề xuất — tránh lẫn hai loại khi chấm điểm.

Bản ánh xạ tổng quan (một dòng mỗi bước, không đi sâu) đã có sẵn ở `b_i_btl_ch_09.md` mục 6.

---

### <a id="sp2"></a>SP2 – Sơ đồ kiến trúc tổng thể

**Yêu cầu:** 3 hệ thống, Integration Layer, broker, CSDL; giải thích lý do chọn event-driven.

**Nơi đáp ứng đầy đủ:** `03_Ho_so_Buoc_7-8_Trien_khai.md` mục 8.3 (sơ đồ kiến trúc tổng thể, dạng mermaid, khớp 4 service thật trong `services/`) và mục 8.1 (bảng so sánh Point-to-Point / API đồng bộ / Event-driven / Middleware, lý do chọn).

**Tóm tắt:** 4 service độc lập (Academic, Integration, Finance, Notification), mỗi service một CSDL PostgreSQL riêng (`DR-01`), giao tiếp hoàn toàn qua RabbitMQ (5 exchange topic/direct), không gọi REST trực tiếp giữa các service nghiệp vụ. Integration Layer là lớp duy nhất biến đổi schema và ghi nhật ký giao dịch tập trung.

---

### <a id="sp3"></a>SP3 – Sơ đồ thành phần

**Yêu cầu:** các service, queue, publisher, consumer, cổng API.

**Nơi đáp ứng đầy đủ:** `03_Ho_so_Buoc_7-8_Trien_khai.md` mục 8.4 (sơ đồ thành phần mermaid: liệt kê consumer/publisher/cổng API theo đúng tên hàm và route trong `services/*/main.py`) và mục 8.5 (sơ đồ triển khai Docker Compose, map 1-1 với `docker-compose.yml`).

---

### <a id="sp4"></a>SP4 – Sơ đồ luồng dữ liệu

**Yêu cầu:** trường dữ liệu đi từ đâu đến đâu, nơi lưu, điểm biến đổi.

**Nơi đáp ứng đầy đủ:** `03_Ho_so_Buoc_7-8_Trien_khai.md` mục 7.1 (DFD) và mục 7.2 (bảng field-level lineage — từng trường dữ liệu, nguồn, đích, nơi lưu, điểm biến đổi, mã DF-xx). Mục 7.5 tổng hợp lại theo từng sự kiện (EV-01…EV-06).

---

### <a id="sp5"></a>SP5 – Sơ đồ trình tự

**Yêu cầu:** ít nhất 3 kịch bản: thành công, hủy đăng ký, Finance lỗi và retry.

**Nơi đáp ứng đầy đủ:** `03_Ho_so_Buoc_7-8_Trien_khai.md` mục 7.3 — gồm nhiều kịch bản mermaid sequence diagram hơn mức tối thiểu: luồng thành công, luồng hủy đăng ký, Finance lỗi tạm thời rồi retry, payload sai schema bị từ chối tại Integration Layer. Các kịch bản khớp với thiết kế retry/DLQ thật trong `services/common/amqp.py`.

---

### <a id="sp6"></a>SP6 – Mô hình dữ liệu và schema thông điệp

**Yêu cầu:** ERD từng hệ thống, metadata model chung, JSON Schema từng sự kiện.

**Nơi đáp ứng đầy đủ:**
- ERD từng hệ thống + metadata model chung: `01_Ho_so_Buoc_1-3_Phan_tich.md` mục 2.2 (ERD), 2.4 (Enterprise Metadata Model).
- JSON Schema từng sự kiện: `02_Ho_so_Buoc_4-6_Giao_dien_Su_kien_Bien_doi.md` mục 6.3 — đối chiếu trực tiếp với các file thật trong `schemas/` (`envelope-1.0.json`, `RegistrationConfirmed-1.0.json`, `RegistrationCancelled-1.0.json`, `ReceivableCreated-1.0.json`, `FinanceRegistrationConfirmed-1.0.json`, `FinanceRegistrationCancelled-1.0.json`, `NotificationReceivable-1.0.json`, `NotificationSent-1.0.json`, `NotificationFailed-1.0.json`, `StepLogged-1.0.json`).

---

### <a id="sp7"></a>SP7 – Đặc tả API và sự kiện

**Yêu cầu:** OpenAPI từng service; danh mục sự kiện (tên, nguồn, nơi nhận, payload, ví dụ).

**Nơi đáp ứng đầy đủ:** `02_Ho_so_Buoc_4-6_Giao_dien_Su_kien_Bien_doi.md` mục 4.3 (đặc tả OpenAPI 3.0 đầy đủ cho 4 service, đã đối chiếu với route thật: `academic_app/main.py`, `finance_app/main.py`, `integration_app/main.py`, `notification_app/main.py`) và mục 5.1–5.2 (Event Catalog + chi tiết từng sự kiện).

**Tóm tắt danh mục sự kiện (đã kiểm chứng khớp `infra/rabbitmq/topology.json` và `services/common/amqp.py`):**

| Sự kiện | Nguồn | Exchange → Queue | Phát lại/DLQ |
| :--- | :--- | :--- | :--- |
| `RegistrationConfirmed`, `RegistrationCancelled` | Academic (outbox relay) | `academic.events` → `il.registration.in` | retry 5s/30s/120s → `il.registration.in.dlq` |
| (chuyển tiếp Finance) | Integration Layer | `integration.out` (`finance.registration`) → `finance.registration.in` | retry 5s/30s/120s → `finance.registration.in.dlq` |
| `ReceivableCreated` | Finance | `finance.events` → `il.receivable.in` | retry 5s/30s/120s → `il.receivable.in.dlq` |
| (chuyển tiếp Notification) | Integration Layer | `integration.out` (`notification.receivable`) → `notification.receivable.in` | retry 5s/30s/120s → `notification.receivable.in.dlq` |
| `NotificationSent`, `NotificationFailed` | Notification | `notification.events` → `il.notification.result.in` | retry 5s/30s/120s → `il.notification.result.in.dlq` |
| `StepLogged` | Academic, Finance, Notification | `integration.log` → `il.log.in` | không retry (log phụ, không ảnh hưởng luồng nghiệp vụ) |

Các giá trị TTL (5000/30000/120000 ms) và danh sách 5 queue DLQ (`il.registration.in.dlq`, `finance.registration.in.dlq`, `il.receivable.in.dlq`, `notification.receivable.in.dlq`, `il.notification.result.in.dlq`) đã được đối chiếu trực tiếp với `infra/rabbitmq/topology.json` và `services/integration/integration_app/dlq.py` — khớp hoàn toàn với tài liệu.

**API DLQ (Integration Layer, xác thực role `INTEGRATION_ADMIN`):** `GET /dlq` (tổng hợp), `GET /dlq/{queue}` (xem nội dung), `POST /dlq/replay` (phát lại) — đúng với `services/integration/integration_app/main.py`.

---

### <a id="sp8"></a>SP8 – Tài liệu quy tắc nghiệp vụ

**Yêu cầu:** mỗi quy tắc có mã, điều kiện, kết quả, ngoại lệ.

**Nơi đáp ứng đầy đủ:** `01_Ho_so_Buoc_1-3_Phan_tich.md` mục 3.4 (bảng quy tắc nghiệp vụ đầy đủ mã `BR-xx`, mở rộng từ 6 quy tắc đề xuất ở `b_i_btl_ch_09.md` mục 2.3 thành bộ quy tắc chi tiết khớp code thật, ví dụ BR-08 chống trùng theo `eventId`, BR-09 bỏ qua sự kiện cũ theo `lastEventAt`, BR-11 giữ `unitPrice` cũ khi đơn giá đã sửa — các mã này đã được đối chiếu với `services/finance/finance_app/repo.py`, `tuition.py`).

---

### <a id="sp9"></a>SP9 – Ma trận truy vết

**Yêu cầu:** Yêu cầu → quy tắc/thiết kế → API/sự kiện → test case.

**Nơi đáp ứng đầy đủ:** mỗi hồ sơ con có ma trận truy vết riêng cho phạm vi của mình:
- `01_Ho_so_Buoc_1-3_Phan_tich.md` mục "Ma trận truy vết (Bước 1–3)" — theo yêu cầu và theo test case (chiều ngược).
- `02_Ho_so_Buoc_4-6_Giao_dien_Su_kien_Bien_doi.md` mục "Ma trận truy vết (Bước 4–6)".
- `03_Ho_so_Buoc_7-8_Trien_khai.md` mục "Ma trận truy vết (Bước 7–8)".
- Bước 9–12 gắn trực tiếp mã `TC-xx`/`OP-xx` vào từng mục trong `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` thay vì bảng riêng.

Gộp lại, bốn ma trận này phủ toàn bộ chuỗi Yêu cầu (FR/NFR/IR/DR/SR/MR) → Quy tắc (BR) → Interface/Event (IF/EV) → Test case (TC).

---

### <a id="sp10"></a>SP10 – Kịch bản kiểm thử

**Yêu cầu:** mã, mục tiêu, dữ liệu vào, bước thực hiện, kết quả mong đợi.

**Nơi đáp ứng đầy đủ:** `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` mục 9.1–9.2. Đáng chú ý: mục 9.2 đối chiếu từng mã `TC-01`…`TC-09` gốc (đặt tên ở `b_i_btl_ch_09.md` mục 8.3) với **tên hàm test thật** trong `tests/test_tc01_tc02.py`, `tests/test_tc03_tc05.py`, `tests/test_tc06_tc09.py`, và ghi rõ các trường hợp nội dung thật khác với mô tả gốc (ví dụ TC-04, TC-05, TC-06 gốc mô tả khác với kịch bản mà test thật kiểm — đã chỉnh lại đúng nội dung thật, không giữ mô tả sai).

---

### <a id="sp11"></a>SP11 – Kết quả kiểm thử

**Yêu cầu:** bảng pass/fail, log hoặc ảnh chụp, lỗi phát hiện và cách sửa.

**Nơi đáp ứng:** `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` mục 9.1 (cách chạy: `pytest`, `Makefile`), mục 9.3 (khoảng trống kiểm thử đã biết, lấy từ README mục "Giới hạn đã biết" — không thổi phồng kết quả). Vì đây là tài liệu thiết kế/chuẩn bị nộp, **ảnh chụp/log pass-fail thật cần chạy `pytest` trên máy của nhóm trước khi nộp** và chèn vào mục này hoặc đính kèm riêng — đây là phần nhóm cần tự bổ sung bằng kết quả chạy thực tế, tài liệu không thể tạo thay.

---

### <a id="sp12"></a>SP12 – Minh chứng demo

**Yêu cầu:** video hoặc ảnh chụp từng bước, mã nguồn, README chạy bằng một lệnh.

**Nơi đáp ứng:**
- Mã nguồn: toàn bộ `services/`, `schemas/`, `tests/`, `infra/`, `scripts/` trong repo.
- README chạy bằng một lệnh: `README.md` ở gốc dự án (`docker compose up`, xem `Makefile`).
- Luồng demo bước-by-bước (để quay video hoặc chụp ảnh theo): `b_i_btl_ch_09.md` mục 8.1, minh họa sâu hơn (có ví dụ số liệu `SV001`) tại `03_Ho_so_Buoc_7-8_Trien_khai.md` mục 7.3 và mục 8.8 (walking skeleton).
- **Còn thiếu / nhóm cần tự làm:** video hoặc ảnh chụp demo thật — không nằm trong phạm vi tài liệu, cần quay/chụp khi chạy `docker compose up` trên máy thật.

---

### <a id="sp13"></a>SP13 – Phương án giám sát và bảo trì

**Yêu cầu:** runbook xử lý DLQ, phân công, chỉ số theo dõi, khôi phục sự cố; kèm báo cáo giá trị và hiệu năng.

**Nơi đáp ứng đầy đủ:**
- Runbook DLQ và vận hành: `04_Ho_so_Buoc_9-12_Kiem_thu_Gia_tri_Bao_tri.md` mục 12.1–12.9 (OP-01…OP-08: theo dõi hàng đợi, xem DLQ an toàn, tra cứu giao dịch, phát lại DLQ, dừng êm/khởi động lại, xoay bí mật, đọc log, sao lưu/khôi phục PostgreSQL — mỗi mục đối chiếu với API/script thật, ví dụ OP-03 dùng đúng `POST /dlq/replay`).
- Chỉ số theo dõi tối thiểu: mục 12.10.
- Báo cáo giá trị (hard money, soft money): Bước 11, mục 11.1–11.4 cùng file.
- Báo cáo hiệu năng: Bước 10, mục 10.1–10.4 — ghi rõ mục tiêu đặt ra (NFR-01, NFR-02) và những gì đã **thực sự đo được** so với phương án đề xuất chưa triển khai, tránh báo cáo số liệu hiệu năng không có thật.

---

## 3. Bảng kiểm (checklist) cuối cùng

| # | Tên sản phẩm | Nơi đáp ứng (file + mục) | Trạng thái |
| :---: | :--- | :--- | :--- |
| 1 | Hồ sơ phân tích và thiết kế theo 12 bước | 01/02/03/04, mỗi file 3 bước | Đầy đủ |
| 2 | Sơ đồ kiến trúc tổng thể | 03, mục 8.1 & 8.3 | Đầy đủ |
| 3 | Sơ đồ thành phần | 03, mục 8.4–8.5 | Đầy đủ |
| 4 | Sơ đồ luồng dữ liệu | 03, mục 7.1–7.2, 7.5 | Đầy đủ |
| 5 | Sơ đồ trình tự (≥3 kịch bản) | 03, mục 7.3 | Đầy đủ |
| 6 | Mô hình dữ liệu và schema thông điệp | 01 mục 2.2/2.4; 02 mục 6.3; `schemas/*.json` | Đầy đủ |
| 7 | Đặc tả API và sự kiện | 02, mục 4.3, 5.1–5.2 | Đầy đủ |
| 8 | Tài liệu quy tắc nghiệp vụ | 01, mục 3.4 | Đầy đủ |
| 9 | Ma trận truy vết | 01/02/03 mục "Ma trận truy vết"; 04 gắn mã trực tiếp | Đầy đủ |
| 10 | Kịch bản kiểm thử | 04, mục 9.1–9.2 | Đầy đủ |
| 11 | Kết quả kiểm thử | 04, mục 9.1, 9.3 | Có ghi chú giới hạn — cần chạy `pytest` thật và chèn log/ảnh chụp trước khi nộp |
| 12 | Minh chứng demo | README gốc; `b_i_btl_ch_09.md` mục 8.1; 03 mục 7.3, 8.8 | Có ghi chú giới hạn — cần tự quay video/chụp ảnh khi chạy demo thật |
| 13 | Phương án giám sát và bảo trì (kèm giá trị, hiệu năng) | 04, mục 10–12 | Đầy đủ |

**Ghi chú kiểm tra tính nhất quán (phiên làm việc này).** Đã đối chiếu trực tiếp với mã nguồn (`services/**/*.py`, `services/common/amqp.py`, `infra/rabbitmq/topology.json`, `schemas/*.json`, `tests/*.py`, `docker-compose.yml`): tên route API, tên exchange/queue, giá trị TTL retry (5000/30000/120000 ms), danh sách 5 queue DLQ, endpoint `GET /dlq`, `GET /dlq/{queue}`, `POST /dlq/replay`, và các mã `TC-xx` gắn với tên hàm test thật. Không phát hiện sai lệch nào giữa nội dung các hồ sơ 01–04 và mã nguồn thật tại thời điểm kiểm tra — các hồ sơ đã tự ghi chú rõ những nơi mô tả gốc ở `b_i_btl_ch_09.md` khác với hành vi thật của code (ví dụ nội dung thật của TC-03…TC-06), nên không cần sửa.
