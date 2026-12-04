# Đề bài BTL Chủ đề 09: Vận dụng quy trình 12 bước trong triển khai dự án tích hợp hệ thống

* **Dự án:** Tích hợp Academic – Finance – Notification cho quy trình *"Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên"*.
* **Nhóm thực hiện:** [tên nhóm / số thành viên].
* **Nguồn quy trình:** 12 bước Application Integration (Linthicum, 1999) trong tài liệu *System Integration and Architecture, Lesson 5*. Các mục ghi *"đề xuất"* là phần mở rộng của nhóm, không phải nội dung sách.

---

## 1. Tổng quan dự án

**Bối cảnh.** Một trường đại học quy mô vừa (khoảng 10.000 sinh viên) có ba hệ thống do ba đơn vị vận hành riêng: Phòng Đào tạo (Academic System), Phòng Kế hoạch – Tài chính (Finance System) và đơn vị CNTT hoặc Công tác sinh viên (Notification System). Đợt đăng ký học phần diễn ra tập trung trong vài ngày nên tải tăng đột biến.

**Vấn đề khi các hệ thống độc lập.**
* Finance chờ Đào tạo xuất file Excel/CSV rồi nhập tay để tính học phí, dẫn tới trễ và sai sót.
* Sinh viên đăng ký xong nhưng không biết phải đóng bao nhiêu, đến khi nào.
* Đăng ký bị hủy hoặc thay đổi nhưng khoản thu không được điều chỉnh, dữ liệu lệch giữa hai hệ thống.
* Không ai truy vết được một đăng ký đã "đi" đến đâu.

**Mục tiêu.** Xây dựng hồ sơ phân tích và thiết kế theo đúng 12 bước Application Integration, kèm một luồng tích hợp chạy được ở mức demo: khoản học phí được tạo tự động, đúng, không trùng; sinh viên được báo ngay; hệ thống nào lỗi cũng không làm mất dữ liệu.

**Phạm vi triển khai.**
* Một luồng xuyên suốt cho sự kiện đăng ký học phần thành công, cộng luồng hủy đăng ký như ngoại lệ chính.
* Trao đổi dữ liệu giữa ba hệ thống, có biến đổi schema.
* Xử lý lỗi, thử lại, chống trùng khoản thu, theo dõi giao dịch đầu cuối.

**Ngoài phạm vi.** Thanh toán thực qua ngân hàng, xếp thời khóa biểu, quản lý điểm, giao diện hoàn chỉnh, SSO thật, gửi SMS/email thật (dùng kênh mô phỏng hoặc sandbox), miễn giảm và học bổng.

**Đối tượng và các bên tham gia.** Sinh viên; cán bộ Phòng Đào tạo; cán bộ Phòng Tài chính; quản trị tích hợp (giám sát luồng, xử lý message lỗi).

**Giá trị mang lại.** Giảm thao tác thủ công, nhất quán dữ liệu, thông báo kịp thời, truy vết được toàn bộ giao dịch.

---

## 2. Phân tích nghiệp vụ

### 2.1. Tác nhân và vai trò

| Tác nhân | Vai trò |
| :--- | :--- |
| Sinh viên | Đăng ký, hủy học phần; nhận thông báo học phí |
| Cán bộ Đào tạo | Cấu hình học phần, điều kiện đăng ký |
| Cán bộ Tài chính | Cấu hình đơn giá, xem và quản lý khoản thu |
| Quản trị tích hợp | Giám sát luồng, xử lý message lỗi trong DLQ |

### 2.2. Quy trình tổng thể

1. Sinh viên đăng ký một hoặc nhiều học phần.
2. Academic kiểm tra điều kiện (tiên quyết, sĩ số, trùng lịch tối thiểu), ghi nhận đăng ký và phát sự kiện `RegistrationConfirmed`.
3. Integration Layer nhận sự kiện, kiểm tra schema, biến đổi sang định dạng Finance và ghi nhật ký giao dịch.
4. Finance tra đơn giá, tính học phí, tạo hoặc cập nhật khoản phải thu (`UNPAID`) và phát `ReceivableCreated`.
5. Notification nhận sự kiện, xác định người nhận, tạo và gửi thông báo, ghi `SENT` hoặc `FAILED`.
6. Toàn bộ trạng thái được ghi theo `transactionId` để tra cứu đầu cuối.

### 2.3. Quy tắc nghiệp vụ *(đề xuất, giá trị số là giả định để demo)*

| Mã | Quy tắc |
| :--- | :--- |
| BR-01 | Học phí = số tín chỉ × đơn giá tín chỉ; đơn giá phụ thuộc loại học phần (lý thuyết/thực hành) |
| BR-02 | Mỗi sinh viên trong một học kỳ chỉ có một khoản thu, nhận diện bằng khóa `studentId + semester` |
| BR-03 | Đăng ký lại hoặc thay đổi làm cập nhật khoản thu hiện có, không tạo khoản mới |
| BR-04 | Hủy đăng ký khi khoản thu chưa thanh toán thì điều chỉnh khoản thu; đã thanh toán thì đánh dấu cần xử lý thủ công |
| BR-05 | Chỉ gửi thông báo khi khoản thu đã tạo hoặc cập nhật thành công |
| BR-06 | Học phần không có đơn giá là lỗi nghiệp vụ: không tạo khoản thu, chuyển vào DLQ |

### 2.4. Tình huống ngoại lệ

Finance không phản hồi; sự kiện bị gửi trùng; học phần thiếu đơn giá; Notification lỗi nhưng khoản thu đã tạo; sinh viên thiếu thông tin liên hệ; payload sai schema.

---

## 3. Yêu cầu hệ thống

| Nhóm | Yêu cầu |
| :--- | :--- |
| **Chức năng** | FR-01 Academic nhận và kiểm tra đăng ký; FR-02 Academic phát sự kiện; FR-03 Finance tính học phí và tạo khoản thu; FR-04 Notification tạo và gửi thông báo; FR-05 trang tra cứu trạng thái giao dịch; FR-06 xử lý hủy đăng ký |
| **Phi chức năng** | NFR-01 thời gian xử lý tích hợp dưới 1 giây ở tải bình thường; NFR-02 chịu được 100–500 đăng ký đồng thời khi demo; NFR-03 không mất sự kiện khi một hệ thống tạm ngừng |
| **Tích hợp** | IR-01 giao tiếp bất đồng bộ qua broker; IR-02 hợp đồng dữ liệu (schema có phiên bản); IR-03 có bước biến đổi dữ liệu; IR-04 mọi thông điệp mang `transactionId` |
| **Dữ liệu** | DR-01 mỗi hệ thống có CSDL riêng; DR-02 có enterprise metadata model; DR-03 khoản thu có khóa duy nhất chống trùng |
| **Bảo mật và phân quyền** | SR-01 xác thực giữa các dịch vụ bằng API key hoặc token; SR-02 phân quyền theo vai trò; SR-03 không ghi dữ liệu cá nhân nhạy cảm vào log |
| **Giám sát và xử lý lỗi** | MR-01 retry có giới hạn; MR-02 DLQ; MR-03 nhật ký tập trung theo `transactionId`; MR-04 cảnh báo khi lỗi vượt ngưỡng |

---

## 4. Phạm vi tích hợp

* **Academic System.** Tiếp nhận đăng ký; kiểm tra điều kiện; ghi nhận kết quả; ghi sự kiện vào bảng outbox cùng giao dịch rồi phát `RegistrationConfirmed` / `RegistrationCancelled`.
* **Finance System.** Tiếp nhận dữ liệu đăng ký; tra đơn giá theo quy tắc; tạo hoặc cập nhật khoản phải thu; quản lý trạng thái (`UNPAID`, `CANCELLED`, `PAID` giả lập); phát `ReceivableCreated` / `ReceivableUpdated`.
* **Notification System.** Tiếp nhận sự kiện khoản thu; xác định người nhận; tạo nội dung theo mẫu; gửi qua kênh mô phỏng; ghi `SENT` hoặc `FAILED`.

**Tránh trùng lặp:** Notification không tự tính lại học phí; Finance không kiểm tra lại điều kiện đăng ký.

**Mẫu thông điệp *(đề xuất)*:**

```json
{
  "eventId": "evt-0001",
  "transactionId": "trx-20261126-0001",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T09:30:00Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      { "courseId": "IT101", "credits": 3, "type": "THEORY" },
      { "courseId": "IT102", "credits": 2, "type": "PRACTICE" }
    ]
  }
}
```

---

## 5. Kiến trúc và công nghệ

| Phương án | Ưu | Nhược | Nhận xét |
| :--- | :--- | :--- | :--- |
| Point-to-Point | Đơn giản nhất | Coupling cao, khó biến đổi và giám sát tập trung | Khả thi với 3 hệ thống nhưng khó chứng minh "tích hợp" |
| API đồng bộ | Dễ hiểu, dễ demo | Đích down thì luồng đứng | Chỉ dùng cho tra cứu trạng thái |
| Event-driven + Message Broker | Tách rời, chịu lỗi, khớp Step 5 (business events) | Phức tạp hơn một chút | **Chọn** |
| Middleware / Integration Layer | Biến đổi, định tuyến tập trung (Step 6–8) | Có thể thành điểm lỗi duy nhất | Dùng một lớp nhỏ chứa transformation, routing, nhật ký |

**Quyết định:** Integration Layer + Message Broker. Các hệ thống phát và nhận sự kiện qua broker; Integration Layer lo biến đổi schema và ghi nhật ký giao dịch. Đánh đổi: thêm một thành phần phải vận hành, đổi lại có khả năng chịu lỗi và không mất sự kiện.

**Stack đề xuất:** Python (FastAPI) cho các dịch vụ; RabbitMQ làm broker; PostgreSQL hoặc SQLite cho từng hệ thống; Docker Compose chạy cả bộ bằng một lệnh; Swagger/Postman và một trang tra cứu nhỏ để demo. Không dùng Kafka hay Kubernetes vì quá nặng cho phạm vi BTL.

---

## 6. Ánh xạ 12 bước vào dự án

Tên bước giữ nguyên theo sách. Cột công việc và sản phẩm là đề xuất áp dụng.

| # | Bước (theo sách) | Công việc và quyết định | Công cụ / mô hình | Sản phẩm | Kiểm chứng bằng demo |
| :---: | :--- | :--- | :--- | :--- | :--- |
| 1 | Understanding the Enterprise and Problem Domain | Thu thập yêu cầu từ quy chế học phí; chốt bối cảnh, vấn đề, phạm vi | Bảng yêu cầu, stakeholder map | Tài liệu bài toán và yêu cầu | Mỗi yêu cầu có mã và truy vết đến test case |
| 2 | Making Sense of the Data | Nhận diện dữ liệu 3 hệ thống; lập danh mục; dựng enterprise metadata model; chốt thực thể chung và khóa liên kết | ERD, từ điển dữ liệu | Metadata model, danh mục dữ liệu | CSDL khớp từ điển dữ liệu |
| 3 | Making Sense of the Processes | Mô hình hóa quy trình đăng ký, tạo khoản thu, thông báo, hủy; chốt quy tắc nghiệp vụ | UML Activity / BPMN | Sơ đồ quy trình, tài liệu quy tắc | Luồng demo chạy đúng thứ tự sơ đồ |
| 4 | Identifying Application Interfaces | Lập interface directory; chốt hệ thống nguồn và đích | Bảng interface, OpenAPI | Interface directory, đặc tả API | Swagger từng dịch vụ gọi được |
| 5 | Identifying the Business Events | Xác định `RegistrationConfirmed`, `RegistrationCancelled`, `ReceivableCreated`/`Updated`, `NotificationSent`/`Failed`; chốt sự kiện bất đồng bộ | Event catalog | Danh mục sự kiện | Message đi qua broker đúng chuỗi |
| 6 | Identifying the Schema and Content Transformation Scenarios | Định nghĩa biến đổi: đăng ký → dữ liệu tính phí; khoản thu → nội dung thông báo | Bảng mapping, JSON Schema | Đặc tả transformation | Cùng đầu vào cho đầu ra đúng; test schema sai |
| 7 | Mapping Information Movement | Vẽ luồng từng trường dữ liệu từ nguồn đến đích, nơi lưu, bảo mật, sự kiện kích hoạt | DFD, sequence diagram | Sơ đồ luồng dữ liệu, sơ đồ trình tự | Truy vết một `transactionId` qua 3 hệ thống |
| 8 | Applying Technology | So sánh phương án, chọn stack, dựng thử luồng đơn giản | Bảng so sánh, Docker Compose | Tài liệu công nghệ, sơ đồ kiến trúc và thành phần | Cả hệ thống lên bằng một lệnh |
| 9 | Testing, Testing, and Testing | Chiến lược kiểm thử; chốt retry, DLQ, idempotency | Pytest/Postman | Test plan, kết quả kiểm thử | Mỗi kịch bản pass/fail có log |
| 10 | Considering Performance | Đặt mục tiêu dưới 1 giây; thử 100 và 500 đăng ký đồng thời | Locust/k6 hoặc script | Báo cáo hiệu năng | Biểu đồ thời gian phản hồi theo tải |
| 11 | Defining the Value | Ước lượng hard money (giảm nhập tay, giảm sai sót) và soft money (sinh viên được báo ngay) | Bảng trước/sau tích hợp | Báo cáo giá trị | Số liệu demo đối chiếu quy trình thủ công |
| 12 | Creating Maintenance Procedures | Ai quản lý broker, bảo mật, giám sát; quy trình xử lý message lỗi; phương án khôi phục | Runbook, dashboard log | Tài liệu giám sát và bảo trì | Xử lý được một message trong DLQ theo runbook |

**Chuỗi liên kết giữa các bước.** Bước 1 cung cấp yêu cầu cho Bước 2 và 3 (dữ liệu và quy trình). Hai bước này là đầu vào để xác định interface và sự kiện (Bước 4, 5). Từ đó suy ra biến đổi dữ liệu và luồng thông tin (Bước 6, 7). Toàn bộ phân tích trước là cơ sở chọn công nghệ ở Bước 8. Bước 9 và 10 kiểm chứng kết quả; Bước 11 và 12 chốt giá trị và vận hành. Ví dụ cụ thể: danh mục sự kiện ở Bước 5 quyết định các queue ở Bước 8; bảng mapping ở Bước 6 trở thành test case ở Bước 9.

---

## 7. Sản phẩm bàn giao

| # | Sản phẩm | Nội dung tối thiểu |
| :---: | :--- | :--- |
| 1 | Hồ sơ phân tích và thiết kế theo 12 bước | Mỗi bước một mục: mục tiêu, việc đã làm, quyết định, sản phẩm, liên kết sang bước sau |
| 2 | Sơ đồ kiến trúc tổng thể | 3 hệ thống, Integration Layer, broker, CSDL; giải thích lý do chọn event-driven |
| 3 | Sơ đồ thành phần | Các service, queue, publisher, consumer, cổng API |
| 4 | Sơ đồ luồng dữ liệu | Trường dữ liệu đi từ đâu đến đâu, nơi lưu, điểm biến đổi |
| 5 | Sơ đồ trình tự | Ít nhất 3 kịch bản: thành công, hủy đăng ký, Finance lỗi và retry |
| 6 | Mô hình dữ liệu và schema thông điệp | ERD từng hệ thống, metadata model chung, JSON Schema từng sự kiện |
| 7 | Đặc tả API và sự kiện | OpenAPI từng service; danh mục sự kiện (tên, nguồn, nơi nhận, payload, ví dụ) |
| 8 | Tài liệu quy tắc nghiệp vụ | Mỗi quy tắc có mã, điều kiện, kết quả, ngoại lệ |
| 9 | Ma trận truy vết | Yêu cầu → quy tắc/thiết kế → API/sự kiện → test case |
| 10 | Kịch bản kiểm thử | Mã, mục tiêu, dữ liệu vào, bước thực hiện, kết quả mong đợi |
| 11 | Kết quả kiểm thử | Bảng pass/fail, log hoặc ảnh chụp, lỗi phát hiện và cách sửa |
| 12 | Minh chứng demo | Video hoặc ảnh chụp từng bước, mã nguồn, README chạy bằng một lệnh |
| 13 | Phương án giám sát và bảo trì | Runbook xử lý DLQ, phân công, chỉ số theo dõi, khôi phục sự cố; kèm báo cáo giá trị và hiệu năng |

---

## 8. Thiết kế demo

### 8.1. Luồng demo

1. Sinh viên `SV001` đăng ký 2 học phần (3 tín chỉ lý thuyết, 2 tín chỉ thực hành).
2. Academic kiểm tra điều kiện, lưu đăng ký và ghi sự kiện vào outbox cùng giao dịch, rồi đẩy lên broker.
3. Integration Layer kiểm tra schema, biến đổi dữ liệu, ghi nhật ký.
4. Finance tính học phí, tạo khoản `UNPAID`, phát `ReceivableCreated`.
5. Notification tạo và gửi thông báo qua kênh mô phỏng, ghi trạng thái.
6. Trang tra cứu hiển thị trạng thái từng chặng theo `transactionId`.

### 8.2. Các vấn đề kỹ thuật phải làm rõ

| Vấn đề | Giải pháp |
| :--- | :--- |
| Dữ liệu đầu vào | JSON đăng ký gồm `studentId`, `semester`, danh sách `courseId` |
| Dữ liệu trao đổi | Sự kiện có `eventId`, `transactionId`, `type`, `version`, `timestamp`, `payload` |
| Cơ chế kích hoạt | Academic phát sự kiện sau khi lưu thành công; hệ thống sau tiêu thụ từ queue riêng |
| Hệ thống không phản hồi | Message nằm lại trong queue; consumer thử lại với độ trễ tăng dần (ví dụ 3 lần); vẫn lỗi thì chuyển DLQ và cảnh báo |
| Chống trùng khoản thu | Khóa duy nhất `studentId + semester`; consumer idempotent (lưu `eventId` đã xử lý, gặp lại thì bỏ qua) |
| Phân loại lỗi | Lỗi tạm thời thì retry; lỗi nghiệp vụ như thiếu đơn giá thì vào DLQ ngay, không retry |
| Theo dõi đầu cuối | `transactionId` sinh ở Academic, đi theo mọi sự kiện và log; bảng giao dịch ghi trạng thái từng chặng |
| Không mất sự kiện | Outbox ở Academic để tránh trường hợp lưu đăng ký xong nhưng chưa phát được sự kiện |

### 8.3. Kịch bản kiểm thử

| Mã | Loại | Kịch bản | Kết quả mong đợi |
| :--- | :--- | :--- | :--- |
| TC-01 | Thành công | Đăng ký hợp lệ 1 học phần | Khoản thu đúng số tiền; thông báo `SENT` |
| TC-02 | Thành công | Đăng ký nhiều học phần | Tổng học phí đúng theo loại tín chỉ |
| TC-03 | Thành công | Hủy đăng ký khi chưa thanh toán | Khoản thu được điều chỉnh; thông báo cập nhật |
| TC-04 | Thành công | Tra cứu theo `transactionId` | Thấy đủ các chặng và trạng thái |
| TC-05 | Thất bại | Tắt Finance rồi bật lại | Đăng ký vẫn thành công; khoản thu được tạo sau khi Finance chạy lại |
| TC-06 | Thất bại | Gửi trùng cùng một sự kiện | Chỉ có một khoản thu |
| TC-07 | Thất bại | Học phần thiếu đơn giá | Sự kiện vào DLQ; không gửi thông báo |
| TC-08 | Thất bại | Notification lỗi | Khoản thu vẫn đúng; thông báo `FAILED` rồi được thử lại |
| TC-09 | Thất bại | Payload sai schema | Bị từ chối ở Integration Layer và có log |
| TC-10 | Hiệu năng | 100 rồi 500 đăng ký đồng thời | Ghi nhận thời gian xử lý, so với mục tiêu dưới 1 giây |

---

## 9. Phân công nhóm và kế hoạch

Bảng dưới giả định nhóm 4 người; điều chỉnh theo số thành viên thực tế.

| Vai trò | Phụ trách chính |
| :--- | :--- |
| Trưởng nhóm / BA | Bước 1, 3, 11; tổng hợp hồ sơ và ma trận truy vết |
| Data / Interface | Bước 2, 4, 6, 7; schema và đặc tả API |
| Dev tích hợp | Bước 5, 8; Integration Layer và broker |
| Dev hệ thống + QA | Ba service, Bước 9, 10, 12 |

Mỗi bước có một người chịu trách nhiệm chính và một người rà soát. Kế hoạch gợi ý theo đường găng: phân tích (Bước 1–7) → chọn và dựng công nghệ (Bước 8) → cài đặt và kiểm thử (Bước 9–10) → giá trị, bảo trì và hoàn thiện hồ sơ (Bước 11–12).

---

## 10. Tự đánh giá và quản lý phạm vi

| Tiêu chí | Đánh giá |
| :--- | :--- |
| Đúng 12 bước | Tốt: tên và thứ tự lấy nguyên từ sách. Sách không nêu đầu ra từng bước nên cột sản phẩm là đề xuất của nhóm |
| Tính thực tế | Tốt, sát quy trình trường đại học |
| Độ sâu nghiệp vụ | Đủ ở mức BTL; quy tắc học phí còn đơn giản |
| Kiến trúc | Hợp lý: event-driven giải quyết đúng bài toán lỗi và trùng lặp |
| Khả thi và demo | Khả thi nếu giữ một luồng chính; Docker Compose giúp demo ổn định |
| Kiểm thử | 10 kịch bản gắn với các quyết định thiết kế |
| Liên kết hồ sơ và demo | Tốt nếu cập nhật ma trận truy vết xuyên suốt |

**Nguy cơ phình phạm vi và cách giới hạn.**
* Làm giao diện đẹp: chỉ làm trang tra cứu tối thiểu.
* Làm thanh toán thật: chỉ giả lập đổi trạng thái.
* Dùng Kafka hoặc Kubernetes: giữ RabbitMQ và Docker Compose.
* Mở rộng sang miễn giảm, học bổng, rút học phần: đưa vào mục hướng phát triển.

---

## 11. Ghi chú về nguồn

* **Theo tài liệu:** tên và thứ tự 12 bước, nội dung chính từng bước (*System Integration and Architecture, Lesson 5*, theo Linthicum 1999).
* **Đề xuất của nhóm:** bối cảnh trường, quy tắc nghiệp vụ và số liệu giả định, kiến trúc event-driven + RabbitMQ, stack công nghệ, sản phẩm bàn giao, kịch bản demo và kiểm thử, phân công nhóm.
* Slide của giảng viên dùng vòng đời 7 giai đoạn (*Requirements, Feasibility, System Architecture, Management Plan, Systems Design, Implementation, Evaluation*). Có thể dùng như lớp quản lý dự án bao ngoài, nhưng hồ sơ này bám 12 bước của sách theo quyết định của nhóm.