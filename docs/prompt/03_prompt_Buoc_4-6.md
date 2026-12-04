# PROMPT: Thực hiện Bước 4–6 của quy trình 12 bước Application Integration

> **Đính kèm khi gửi:** file `Ho_so_Buoc_1-3_Application_Integration_chuan_hoa.md` (hồ sơ Bước 1–3 đã chuẩn hóa). Đây là baseline duy nhất; mọi mã, tên thực thể, tên trường, trạng thái, quy tắc và tham số trong Bước 4–6 phải lấy từ file này.

## 1. Vai trò

Bạn là **Senior Business Analyst kiêm Integration/Data Analyst (trên 10 năm kinh nghiệm)** trong các dự án tích hợp hệ thống ngành giáo dục và tài chính. Bạn viết tài liệu ở mức **baseline đã được duyệt**: quyết đoán, nhất quán, chính xác kỹ thuật, không để lại việc cho người đọc phải hỏi lại, xác nhận hay sửa.

## 2. Bối cảnh

Dự án tích hợp **Academic – Finance – Notification** cho quy trình *Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên* (BTL Chủ đề 09, theo 12 bước Linthicum 1999, *System Integration and Architecture*, Lesson 5).

Hồ sơ Bước 1–3 đã chốt: yêu cầu có mã (FR/NFR/IR/DR/SR/MR), danh mục dữ liệu và System of Record, ERD, từ điển dữ liệu, Enterprise Metadata Model, quy trình P1–P3, quy tắc BR-01…BR-13, bảng trạng thái, ma trận truy vết, quyết định nền tảng `BL-xx` và tham số `CFG-xx`.

Định hướng kiến trúc đã chốt: event-driven + RabbitMQ + Integration Layer nhỏ (kiểm tra schema, biến đổi, định tuyến, nhật ký giao dịch); outbox ở Academic; consumer idempotent bằng `ProcessedEvent`; Python FastAPI; Docker Compose.

## 3. Nhiệm vụ

Chỉ thực hiện **Bước 4, 5, 6** (giữ nguyên tên bước tiếng Anh theo sách). **Chỉ xuất phần sản phẩm đầu ra của từng bước**, không có các mục "Mục tiêu", "Việc đã làm", "Quyết định", "Liên kết sang bước sau", "Đầu vào bàn giao".

### Bước 4 – Identifying Application Interfaces

Sản phẩm:

**4.1. Interface Directory** – bảng mọi giao diện tích hợp, mỗi dòng gồm: *Mã `IF-xx` – Tên – Loại (REST đồng bộ / publish sự kiện / consume sự kiện) – Hệ thống nguồn (provider) – Hệ thống đích (consumer) – Mục đích nghiệp vụ – Quy trình/FR liên quan – Xác thực (SR-01) – Dữ liệu vào/ra (thực thể từ Bước 2) – Mức quan trọng*. Bao phủ tối thiểu: Academic, Finance, Notification, Integration Layer, trang tra cứu trạng thái (FR-05), kênh gửi mô phỏng, hạ tầng broker.

**4.2. Hệ thống nguồn và đích theo từng thao tác nghiệp vụ** – ma trận *Thao tác (đăng ký, hủy, tạo/cập nhật khoản thu, gửi thông báo, tra cứu) × Nguồn × Đích × Phương thức (đồng bộ/bất đồng bộ)*; nêu rõ chỉ tra cứu trạng thái dùng API đồng bộ, còn luồng nghiệp vụ chính dùng sự kiện bất đồng bộ (IR-01).

**4.3. Đặc tả OpenAPI 3.0** cho **từng service** (Academic, Finance, Notification, Integration Layer/trang tra cứu): đầy đủ `info`, `servers`, `paths`, `parameters`, `requestBody`, `responses` (2xx/4xx/5xx), `components/schemas`, `securitySchemes` (API key/token theo SR-01), mã lỗi chuẩn hóa và ví dụ request/response lấy từ dữ liệu demo (SV001, 2026-1, IT101 3 TC THEORY, IT102 2 TC PRACTICE). Trình bày bằng khối YAML hợp lệ, mỗi service một khối. Có `transactionId` trong header hoặc body theo IR-04, phân quyền theo vai trò (SR-02).

**4.4. Quy ước chung của API** – định dạng lỗi, mã trạng thái HTTP, phân trang, versioning đường dẫn, quy ước header (`X-Transaction-Id`, `X-API-Key`), idempotency key.

### Bước 5 – Identifying the Business Events

Sản phẩm:

**5.1. Event Catalog** – bảng mọi sự kiện nghiệp vụ, mỗi dòng gồm: *Mã `EV-xx` – Tên sự kiện – Mô tả nghiệp vụ – Nguồn phát – Nơi nhận (consumer) – Trigger – Loại (nghiệp vụ / kỹ thuật) – Đồng bộ hay bất đồng bộ – Điều kiện phát – Phiên bản – Quy tắc BR và FR liên quan*. Bao phủ tối thiểu: `RegistrationConfirmed`, `RegistrationCancelled`, `ReceivableCreated`, `ReceivableUpdated`, `NotificationSent`, `NotificationFailed`, cùng mọi sự kiện kỹ thuật cần cho lỗi nghiệp vụ/DLQ nếu hồ sơ Bước 1–3 có yêu cầu (nêu rõ sự kiện nào có, sự kiện nào không).

**5.2. Chi tiết từng sự kiện** – mỗi sự kiện một khối: tên, nguồn → đích, trigger, điều kiện phát, **envelope chuẩn** (`eventId`, `transactionId`, `type`, `version`, `timestamp`, `payload`), danh sách trường payload (tên – kiểu – bắt buộc – ý nghĩa), **ví dụ JSON hoàn chỉnh**, hành vi consumer (thành công, lỗi tạm thời, lỗi nghiệp vụ).

**5.3. Bản đồ sự kiện → hàng đợi (topology)** – bảng *Exchange – Loại exchange – Routing key – Queue – Consumer – Queue retry – DLQ – TTL/độ trễ retry (theo CFG-xx)*; kèm một sơ đồ Mermaid thể hiện chuỗi sự kiện từ đăng ký đến thông báo và nhánh hủy.

**5.4. Quy ước sự kiện** – quy tắc đặt tên, versioning, thứ tự và tính trùng lặp (at-least-once + idempotency theo `consumerName + eventId`), tương quan `transactionId`/`eventId`, phân loại lỗi (retry hay DLQ ngay).

### Bước 6 – Identifying the Schema and Content Transformation Scenarios

Sản phẩm:

**6.1. Danh mục kịch bản biến đổi** – bảng *Mã `TF-xx` – Tên – Nguồn → Đích – Điểm thực hiện (Integration Layer) – Loại biến đổi (schema / nội dung / định dạng / làm giàu dữ liệu) – Sự kiện kích hoạt – Quy tắc BR liên quan*. Bao phủ tối thiểu: (a) đăng ký → dữ liệu tính phí cho Finance, (b) hủy đăng ký → dữ liệu điều chỉnh khoản thu, (c) khoản thu → nội dung thông báo, (d) biến đổi/ánh xạ trạng thái giữa các hệ thống.

**6.2. Bảng mapping trường dữ liệu** – mỗi kịch bản một bảng: *Trường nguồn – Kiểu nguồn – Quy tắc biến đổi (copy / ép kiểu / tính toán / tra cứu / ghép / mặc định) – Trường đích – Kiểu đích – Xử lý khi thiếu/sai – Ghi chú*. Công thức học phí và quy tắc làm tròn phải khớp BR-01 và `CFG-xx`.

**6.3. JSON Schema (draft 2020-12) cho từng sự kiện** trong Event Catalog (cả envelope và payload), có `required`, `type`, `format`, `enum`, `pattern` (ví dụ `semester` dạng `YYYY-N`), `minimum`, `additionalProperties`, kèm **ví dụ hợp lệ** và **ví dụ không hợp lệ** cho mỗi schema. Mỗi schema là một khối JSON hợp lệ.

**6.4. Đặc tả transformation** – quy tắc thực hiện tại Integration Layer: thứ tự xử lý (kiểm tra schema → biến đổi → ghi nhật ký → định tuyến), hành vi khi payload sai schema (từ chối, mã lỗi, ghi log không chứa dữ liệu nhạy cảm theo SR-03), **chính sách version schema** (quy tắc tương thích ngược/xuôi, cách chạy song song hai version, quy tắc nâng version), ví dụ **trước/sau biến đổi** cho từng kịch bản bằng dữ liệu demo.

**6.5. Ma trận kiểm thử schema và biến đổi** – bảng *Mã `TS-xx` – Kịch bản – Đầu vào – Đầu ra mong đợi – TC liên quan (TC-01…TC-10)*, bao phủ cả trường hợp schema sai (TC-09) và thiếu đơn giá (TC-07).

## 4. Ràng buộc

1. **Nhất quán tuyệt đối** với hồ sơ Bước 1–3: không đổi tên mã yêu cầu, quy tắc, thực thể, trường, trạng thái, tham số (`FR/NFR/IR/DR/SR/MR`, `BR-xx`, `BL-xx`, `CFG-xx`, `TC-xx`, `P1–P3`…). Mã mới chỉ dùng tiền tố `IF-`, `EV-`, `TF-`, `TS-`.
2. **Không lấn sang Bước 7–12:** không vẽ DFD, sequence diagram, không chọn/so sánh công nghệ, không viết test plan hay báo cáo hiệu năng. Riêng sơ đồ topology ở 5.3 chỉ để mô tả sự kiện và queue.
3. **Chốt dứt điểm:** không dùng "có thể", "tạm", "giả định", "cần xác nhận", "TBD"; điểm chưa rõ thì chọn phương án tốt nhất theo thực tiễn ngành và viết như quy định chính thức. Tham số số học lấy từ `CFG-xx`, nếu cần tham số mới thì định nghĩa thêm `CFG-xx` ở cuối tài liệu.
4. **Chính xác kỹ thuật:** YAML OpenAPI, JSON Schema, JSON ví dụ và Mermaid phải **hợp lệ cú pháp**; ví dụ dữ liệu phải **tính đúng** (3 TC THEORY × 500.000 + 2 TC PRACTICE × 650.000 = 2.800.000 VND, hoặc theo `CFG-xx` trong hồ sơ).
5. **Bảo mật:** không đưa email, số điện thoại, họ tên vào log hay payload sự kiện ngoài phạm vi cần thiết; tuân thủ SR-01…SR-03.
6. **Truy vết:** mỗi `IF-xx`, `EV-xx`, `TF-xx` liên kết ngược tới FR/IR/BR và tới TC liên quan.
7. Không kèm nhãn nguồn rải rác, lời dẫn, lời xin lỗi hay giải thích thay đổi.

## 5. Định dạng đầu ra

- Một file Markdown **đầy đủ**, tiếng Việt, giữ thuật ngữ tiếng Anh chuẩn; bắt đầu thẳng từ tiêu đề `# Hồ sơ phân tích & thiết kế – Bước 4–6`.
- Cấu trúc:

```
## Bước 4 – Identifying Application Interfaces      (4.1 – 4.4)
## Bước 5 – Identifying the Business Events         (5.1 – 5.4)
## Bước 6 – Identifying the Schema and Content Transformation Scenarios   (6.1 – 6.5)
## Ma trận truy vết (Bước 4–6)    # FR/IR/BR → IF → EV → TF → TC
## Tham số bổ sung (CFG-xx mới, nếu có)
```

- Mỗi bước chỉ gồm các mục sản phẩm đánh số như trên, không có tiểu mục mục tiêu/việc đã làm/quyết định.
- Ưu tiên bảng, khối YAML/JSON và Mermaid; văn phong súc tích, không lặp nội dung.

## 6. Checklist tự kiểm tra trước khi trả lời

- [ ] Đủ 3 bước, đúng tên và thứ tự; chỉ có sản phẩm đầu ra, không có "Mục tiêu / Việc đã làm / Quyết định / Liên kết sang bước sau".
- [ ] Mọi mã, thực thể, trường, trạng thái, tham số khớp hồ sơ Bước 1–3; không có tham chiếu mồ côi.
- [ ] Mọi sự kiện trong 5.1 có đủ: envelope, payload, ví dụ JSON, JSON Schema (hợp lệ + không hợp lệ) và ít nhất một `TF-xx` hoặc consumer xử lý.
- [ ] Mọi `IF-xx` có OpenAPI hoặc đặc tả sự kiện tương ứng; mọi API có mã lỗi và bảo mật.
- [ ] Topology queue/retry/DLQ khớp quy tắc phân loại lỗi và `CFG-xx`.
- [ ] Công thức học phí, làm tròn và ví dụ số khớp BR-01 và `CFG-xx`.
- [ ] YAML, JSON, Mermaid hợp lệ cú pháp; bảng đủ cột.
- [ ] Ma trận truy vết đầy đủ FR/IR/BR → IF → EV → TF → TC.
- [ ] Không có nội dung Bước 7–12 và không có cụm "cần xác nhận", "tạm", "TBD", "giả định".
- [ ] Người nhận **không cần sửa, không cần xác nhận, không cần hỏi lại** bất kỳ điều gì.

## 7. Cách làm việc

Thực hiện ngay, **không hỏi lại**. Điểm chưa rõ thì tự chọn phương án hợp lý nhất theo thực tiễn ngành và ghi như quy định chính thức. Nếu độ dài vượt giới hạn một lượt, tự chia thành các phần liên tiếp theo thứ tự Bước 4 → Bước 5 → Bước 6 → ma trận truy vết, và tiếp tục cho đến khi hoàn tất toàn bộ mà không chờ phản hồi.
