# Hồ sơ phân tích & thiết kế – Bước 1–3

**Đề tài (BTL Chủ đề 09):** Vận dụng quy trình 12 bước Application Integration (Linthicum, 1999) vào dự án tích hợp **Academic – Finance – Notification** cho quy trình *Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên*.



## Bước 1 – Understanding the Enterprise and Problem Domain

### 1.1. Tài liệu bài toán

**Bối cảnh tổ chức:** trường đại học quy mô vừa, khoảng 10.000 sinh viên; ba hệ thống do ba đơn vị vận hành riêng; đăng ký học phần tập trung vài ngày nên tải tăng đột biến.

**Hiện trạng AS-IS**

| Hệ thống | Đơn vị vận hành | Chức năng hiện trạng | Hạn chế liên quan tích hợp |
|---|---|---|---|
| Academic System | Phòng Đào tạo | Quản lý học phần, nhận và ghi nhận đăng ký | Chuyển dữ liệu sang Tài chính bằng cách xuất Excel/CSV |
| Finance System | Phòng Kế hoạch – Tài chính | Quản lý đơn giá, tính học phí, khoản thu | Chờ file, nhập tay; không tự biết đăng ký bị hủy hoặc thay đổi |
| Notification System | Đơn vị CNTT / Công tác sinh viên | Gửi thông báo | Không nhận tín hiệu tự động khi có khoản thu |

```mermaid
flowchart LR
    SV[Sinh viên] -->|Đăng ký, hủy| A[Academic System]
    A -->|Xuất Excel hoặc CSV| CB[Cán bộ chuyển file thủ công]
    CB -->|Nhập tay| F[Finance System]
    F -.->|Không có luồng tự động| N[Notification System]
    N -.->|Thông báo trễ hoặc thiếu| SV
```

**Pain points và mục tiêu**

| Mã | Pain point | Hệ quả | Mục tiêu tương ứng | Yêu cầu | Giá trị kỳ vọng và cách đo khi demo |
|---|---|---|---|---|---|
| PP-01 | Finance chờ file rồi nhập tay | Trễ, sai sót | G-01: Khoản học phí tạo tự động, đúng, không trùng | FR-03, IR-01, IR-03, DR-03 | 0 thao tác nhập tay; 100% khoản thu trong bộ test đúng công thức; 0 khoản trùng |
| PP-02 | Sinh viên không biết số tiền và hạn đóng | Bị động, tăng yêu cầu hỗ trợ | G-02: Sinh viên được báo ngay | FR-04, NFR-01 | Thông báo có số tiền và hạn nộp, gửi tự động sau khi có khoản thu |
| PP-03 | Hủy hoặc thay đổi đăng ký không điều chỉnh khoản thu | Dữ liệu lệch | G-03: Dữ liệu hai hệ thống nhất quán | FR-06 | Khoản thu khớp danh sách học phần đang đăng ký, trừ trường hợp chờ xử lý thủ công |
| PP-04 | Không truy vết được đăng ký | Khó xử lý khiếu nại và lỗi | G-04: Theo dõi giao dịch đầu cuối | FR-05, IR-04, MR-03 | Tra một `transactionId` thấy đủ các chặng |
| PP-05 | Phụ thuộc thao tác thủ công khi một bên gián đoạn | Sót dữ liệu | G-05: Hệ thống nào lỗi cũng không mất dữ liệu | NFR-03, MR-01, MR-02 | Dừng Finance rồi bật lại: số sự kiện được xử lý hoặc nằm trong DLQ bằng số sự kiện đã phát |

### 1.2. Stakeholder map

| ID | Tác nhân / bên liên quan | Vai trò | Mối quan tâm | Ảnh hưởng | Quan tâm |
|---|---|---|---|---|---|
| S01 | Sinh viên | Đăng ký, hủy học phần; nhận thông báo học phí | Đúng số tiền, đúng hạn, báo kịp thời, bảo vệ dữ liệu | Thấp | Cao |
| S02 | Cán bộ Đào tạo | Cấu hình học phần, điều kiện đăng ký | Kiểm tra đúng điều kiện, chịu tải đợt cao điểm | Cao | Cao |
| S03 | Cán bộ Tài chính | Cấu hình đơn giá, xem và quản lý khoản thu | Đúng tiền, không trùng, xử lý trường hợp đã đóng | Cao | Cao |
| S04 | Quản trị tích hợp | Giám sát luồng, xử lý message lỗi trong DLQ | Truy vết, cảnh báo, phát lại an toàn | Cao | Cao |
| S05 | Đơn vị CNTT / Công tác sinh viên | Vận hành Notification System | Gửi đúng người, quản lý mẫu và liên hệ | Trung bình | Cao |
| S06 | Lãnh đạo Phòng Đào tạo và Phòng KH–TC | Chủ sở hữu quy trình và dữ liệu | Quy chế, trách nhiệm dữ liệu | Cao | Trung bình |
| S07 | Ban Giám hiệu | Phê duyệt chính sách | Hiệu quả, rủi ro | Cao | Thấp |
| S08 | Giảng viên hướng dẫn / hội đồng chấm BTL | Đánh giá hồ sơ và demo | Đúng 12 bước, truy vết, demo chạy được | Cao | Cao |

```mermaid
quadrantChart
    title Ma trận Power/Interest
    x-axis "Quan tâm thấp" --> "Quan tâm cao"
    y-axis "Ảnh hưởng thấp" --> "Ảnh hưởng cao"
    quadrant-1 "Cộng tác chặt"
    quadrant-2 "Giữ hài lòng"
    quadrant-4 "Cập nhật"
    S01: [0.85, 0.18]
    S02: [0.90, 0.78]
    S03: [0.76, 0.86]
    S04: [0.64, 0.70]
    S05: [0.70, 0.42]
    S06: [0.40, 0.76]
    S07: [0.18, 0.84]
    S08: [0.92, 0.93]
```

| Chiến lược | Bên liên quan | Cách tham gia |
|---|---|---|
| Cộng tác chặt | S02, S03, S04, S08 | Cùng rà soát yêu cầu, quy tắc và kịch bản demo |
| Giữ hài lòng | S06, S07 | Báo cáo quyết định ảnh hưởng quy chế, trách nhiệm dữ liệu và rủi ro |
| Cập nhật | S01, S05 | S01 nhận thông tin qua thông báo; S05 được tham vấn về mẫu và dữ liệu liên hệ |

### 1.3. Bảng yêu cầu có mã

MoSCoW: M = Must, S = Should. Tham số `CFG-xx` và quyết định `BL-xx` nằm ở mục *Quyết định nền tảng & tham số đã chốt*.

**Chức năng (FR)**

| Mã | Mô tả | MoSCoW | Nguồn / bên liên quan | Tiêu chí chấp nhận | Test case dự kiến |
|---|---|---|---|---|---|
| FR-01 | Academic nhận và kiểm tra đăng ký | M | Sinh viên, Cán bộ Đào tạo | 100% yêu cầu đạt BR-10 được ghi `CONFIRMED`; 100% yêu cầu vi phạm tiên quyết, sĩ số hoặc trùng lịch bị từ chối kèm lý do, 0 bản ghi đăng ký thay đổi, 0 sự kiện phát ra | TC-01, TC-02 |
| FR-02 | Academic phát sự kiện | M | Phòng Đào tạo | Mỗi giao dịch đăng ký hoặc hủy thành công có đúng 1 bản ghi `Outbox` cùng transaction, loại tương ứng `RegistrationConfirmed` hoặc `RegistrationCancelled`; giao dịch rollback có 0 bản ghi | TC-01, TC-04 |
| FR-03 | Finance tính học phí và tạo khoản thu | M | Cán bộ Tài chính | SV001 đăng ký 3 TC `THEORY` và 2 TC `PRACTICE` cho đúng 2.800.000 VND, `UNPAID`; thay đổi giữ đúng 1 `Receivable`; mỗi lần tạo hoặc cập nhật phát `ReceivableCreated` sau khi lưu | TC-01, TC-03 |
| FR-04 | Notification tạo và gửi thông báo | M | Sinh viên, CNTT / CTSV | Mỗi `ReceivableCreated` có đúng 1 bản ghi `Notification` chứa số tiền, học kỳ, hạn nộp, thời điểm cập nhật; sau lần gửi, `status` là `SENT` hoặc `FAILED` | TC-01, TC-08 |
| FR-05 | Trang tra cứu trạng thái giao dịch | S | Quản trị tích hợp | Nhập `transactionId` hiển thị 100% bản ghi `TransactionLog` của giao dịch theo thứ tự `loggedAt`, mỗi dòng có `step`, `result` và mã lỗi nếu lỗi | TC-01, TC-10 |
| FR-06 | Xử lý hủy đăng ký | M | Sinh viên, Cán bộ Tài chính | Chưa thanh toán: `totalAmount` bằng tổng snapshot còn lại, snapshot rỗng thì 0 và `CANCELLED`; đã thanh toán: tiền và `PAID` không đổi, `needsManualReview` = `true` | TC-04, TC-05 |
| FR-07 | Cấu hình học phần, điều kiện đăng ký và đơn giá | S | Cán bộ Đào tạo, Cán bộ Tài chính | Đúng vai trò tạo hoặc sửa được học phần, điều kiện, đơn giá qua API hoặc dữ liệu seed; lần kiểm tra hoặc tính mới kế tiếp dùng giá trị mới | TC-02, TC-07 |
| FR-08 | Xem và phát lại message trong DLQ | S | Quản trị tích hợp | 100% message trong DLQ xem được lý do lỗi; phát lại message nguyên bản giữ `eventId`, `transactionId`, có log `REPLAYED`, 0 khoản thu trùng, 0 lần ghi đè bằng dữ liệu cũ | TC-06, TC-07 |

**Phi chức năng (NFR)**

| Mã | Mô tả | MoSCoW | Nguồn / bên liên quan | Tiêu chí chấp nhận | Test case dự kiến |
|---|---|---|---|---|---|
| NFR-01 | Xử lý tích hợp < 1 giây ở tải bình thường | S | Sinh viên, Đào tạo | p95 < 1 giây với tải CFG-07, đo theo CFG-08 | TC-10 |
| NFR-02 | Chịu 100–500 đăng ký đồng thời khi demo | S | Phòng Đào tạo | Ở hai mức của CFG-09: 100% sự kiện được xử lý hoặc nằm trong DLQ; 0 khoản thu trùng; 0 học phần vượt sĩ số; có báo cáo thời gian xử lý | TC-10 |
| NFR-03 | Không mất sự kiện khi một hệ thống tạm ngừng | M | Cả ba đơn vị | Tắt Finance hoặc Notification rồi bật lại: số sự kiện đã phát bằng số đã xử lý cộng số trong DLQ; 0 sự kiện mất | TC-06, TC-08 |

**Tích hợp (IR)**

| Mã | Mô tả | MoSCoW | Nguồn / bên liên quan | Tiêu chí chấp nhận | Test case dự kiến |
|---|---|---|---|---|---|
| IR-01 | Bất đồng bộ qua broker | M | Kiến trúc đã chốt | Khi Finance tắt, Academic vẫn xác nhận 100% đăng ký hợp lệ; 100% sự kiện nghiệp vụ giữa ba hệ thống đi qua RabbitMQ | TC-01, TC-06 |
| IR-02 | Hợp đồng dữ liệu (schema có phiên bản) | M | Quản trị tích hợp | 100% thông điệp có `version`; 100% message sai schema hoặc phiên bản không hỗ trợ vào DLQ, 0 tới Finance | TC-09 |
| IR-03 | Có bước biến đổi dữ liệu | M | Quản trị tích hợp, Tài chính | 100% dữ liệu đăng ký Finance nhận ở định dạng đích; mỗi sự kiện chuyển tiếp có log `TRANSFORMED` | TC-01, TC-09 |
| IR-04 | Mọi thông điệp mang `transactionId` | M | Quản trị tích hợp | 100% sự kiện, kể cả phát sinh, có `transactionId` không đổi trong giao dịch; 100% message thiếu trường này bị loại | TC-01, TC-09 |

**Dữ liệu (DR)**

| Mã | Mô tả | MoSCoW | Nguồn / bên liên quan | Tiêu chí chấp nhận | Test case dự kiến |
|---|---|---|---|---|---|
| DR-01 | Mỗi hệ thống có CSDL riêng | M | Cả ba đơn vị | Tài khoản CSDL của mỗi dịch vụ chỉ truy cập CSDL của mình; mọi phép thử truy cập chéo bị từ chối | TC-10 |
| DR-02 | Có enterprise metadata model | M | Nhóm phân tích | 100% tên trường trong ERD khớp từ điển dữ liệu; 100% khái niệm chung có ánh xạ; dữ liệu luồng demo tuân theo định dạng đã chốt | TC-01 |
| DR-03 | Khoản thu có khóa duy nhất chống trùng | M | Cán bộ Tài chính | Có ràng buộc unique `studentId + semester`; gửi lặp và xử lý song song vẫn đúng 1 bản ghi | TC-03, TC-10 |

**Bảo mật (SR)**

| Mã | Mô tả | MoSCoW | Nguồn / bên liên quan | Tiêu chí chấp nhận | Test case dự kiến |
|---|---|---|---|---|---|
| SR-01 | Xác thực giữa dịch vụ bằng API key/token | M | Đơn vị CNTT | 100% lời gọi thiếu hoặc sai API key/token bị từ chối; broker từ chối kết nối ẩn danh; 0 khóa bí mật trong mã nguồn | TC-10 |
| SR-02 | Phân quyền theo vai trò | S | Các đơn vị | 100% phép thử sai vai trò bị từ chối: sinh viên chỉ thao tác dữ liệu của mình; Đào tạo cấu hình học phần; Tài chính cấu hình đơn giá và quản lý khoản thu; Quản trị tích hợp phát lại DLQ | TC-10 |
| SR-03 | Không ghi dữ liệu cá nhân nhạy cảm vào log | M | Sinh viên, Đơn vị CNTT | Quét log sau bộ test: 0 lần xuất hiện họ tên, email, số điện thoại, nội dung thông báo | TC-09, TC-10 |

**Giám sát và lỗi (MR)**

| Mã | Mô tả | MoSCoW | Nguồn / bên liên quan | Tiêu chí chấp nhận | Test case dự kiến |
|---|---|---|---|---|---|
| MR-01 | Retry có giới hạn | M | Quản trị tích hợp | Lỗi `TRANSIENT`: số lần thử lại và khoảng chờ đúng CFG-04; lỗi `BUSINESS`: 0 lần retry | TC-06, TC-08 |
| MR-02 | DLQ | M | Quản trị tích hợp | 100% message hết lượt retry hoặc lỗi `BUSINESS` nằm trong DLQ kèm lý do; 0 message bị xóa không dấu vết | TC-06, TC-07, TC-08, TC-09 |
| MR-03 | Nhật ký tập trung theo `transactionId` | M | Quản trị tích hợp | 100% chặng của bốn thành phần trong một giao dịch demo tra được tại một nơi theo `transactionId` | TC-01, TC-10 |
| MR-04 | Cảnh báo khi lỗi vượt ngưỡng | S | Quản trị tích hợp | Khi đạt ngưỡng CFG-05, cảnh báo hiển thị trong thời hạn CFG-05 ở 100% lần thử | TC-06 |

**Danh mục test case dự kiến** (mức kịch bản)

| TC | Tên | Kịch bản và kết quả mong đợi |
|---|---|---|
| TC-01 | Luồng thành công đầu cuối | SV001 đăng ký IT101, IT102. Mong đợi: `Receivable` 2.800.000 `UNPAID` có `dueDate`; `Notification` `SENT`; tra `transactionId` thấy đủ chặng |
| TC-02 | Điều kiện đăng ký | Lần lượt vi phạm tiên quyết, sĩ số, trùng lịch; một yêu cầu nhiều học phần có một học phần sai. Đổi cấu hình rồi kiểm tra lại. Mong đợi: từ chối trọn gói, không có sự kiện |
| TC-03 | Chống trùng và thứ tự | (a) Gửi lại cùng `eventId`; (b) đăng ký thêm IT103: tổng 4.300.000 trên cùng bản ghi; (c) gửi sự kiện cũ đến muộn: bị bỏ qua |
| TC-04 | Hủy khi chưa thanh toán | Hủy một phần: 3.000.000; hủy hết: 0, `CANCELLED`; đăng ký lại dùng cùng bản ghi. Kiểm tra giữ `unitPrice` cũ cho học phần không đổi khi đơn giá đã sửa; hủy đến trước khi có khoản thu |
| TC-05 | Thay đổi khi đã thanh toán | Giả lập `PAID`; (a) hủy, (b) đăng ký thêm. Mong đợi: tiền và trạng thái không đổi, bật cờ thủ công, không gửi thông báo điều chỉnh |
| TC-06 | Finance không phản hồi | Tắt Finance: (a) bật lại trong thời gian retry thì tự xử lý; (b) quá lượt thì vào DLQ, có cảnh báo, phát lại thành công. Không mất sự kiện |
| TC-07 | Thiếu đơn giá | Vô hiệu đơn giá `PRACTICE` rồi đăng ký. Mong đợi: không tạo hoặc sửa khoản thu, không thông báo, DLQ ngay; cấu hình rồi phát lại thành công |
| TC-08 | Lỗi Notification và thiếu liên hệ | (a) Sandbox lỗi tạm thời hoặc dịch vụ tắt: retry, phục hồi hoặc DLQ; (b) thiếu email: `FAILED`, DLQ ngay; sửa tại Academic, nạp lại liên hệ rồi phát lại. Khoản thu giữ nguyên |
| TC-09 | Payload sai hợp đồng | Thiếu trường, sai kiểu, sai phiên bản, thiếu `transactionId`. Mong đợi: DLQ ngay, không tới Finance, log không có dữ liệu cá nhân |
| TC-10 | Phi chức năng và bảo mật | (a) Độ trễ tải bình thường; (b) 100 và 500 đăng ký đồng thời; (c) sai API key, sai vai trò; (d) quét log; (e) kiểm tra quyền CSDL và tra cứu giao dịch |

### 1.4. Phạm vi, ràng buộc, rủi ro phình phạm vi

| Trong phạm vi | Ngoài phạm vi |
|---|---|
| Luồng đăng ký học phần thành công, xuyên suốt ba hệ thống | Thanh toán thật qua ngân hàng (trạng thái `PAID` chỉ giả lập) |
| Luồng hủy đăng ký | Xếp thời khóa biểu (chỉ kiểm tra trùng lịch tối thiểu trên dữ liệu mẫu) |
| Trao đổi dữ liệu giữa ba hệ thống có biến đổi schema | Quản lý điểm (điều kiện tiên quyết dùng dữ liệu mẫu đã hoàn thành) |
| Xử lý lỗi, retry, chống trùng khoản thu | Giao diện hoàn chỉnh (FR-05 chỉ cần trang tra cứu đơn giản) |
| Theo dõi giao dịch đầu cuối | SSO thật; gửi SMS/email thật (dùng sandbox); miễn giảm và học bổng |

**Ràng buộc:** stack đã chốt (event-driven, RabbitMQ, Integration Layer, Python FastAPI, Docker Compose); mỗi hệ thống một CSDL; thông báo chỉ qua kênh mô phỏng; chỉ dùng dữ liệu giả lập (BL-08); tuân theo thứ tự 12 bước.

| Mã | Rủi ro phình phạm vi | Dấu hiệu | Biện pháp |
|---|---|---|---|
| R-01 | Mở rộng sang thanh toán, công nợ, hoàn phí | Yêu cầu đối soát ngân hàng | Chỉ giả lập `PAID`; trường hợp đã đóng chỉ đánh dấu xử lý thủ công |
| R-02 | Làm hệ thống đăng ký học phần đầy đủ | Thêm lớp học phần, đợt đăng ký, thời khóa biểu | Mỗi học phần một lớp trong một học kỳ; lịch là mã ca mẫu |
| R-03 | Thêm miễn giảm, học bổng | Công thức vượt BR-01 | Loại khỏi phạm vi; ghi vào hướng phát triển |
| R-04 | Đầu tư quá mức cho giao diện, SSO | Thiết kế nhiều màn hình | API key/token và vai trò giả lập |
| R-05 | Thêm công cụ giám sát hoặc công nghệ mới | Đề xuất nền tảng ngoài stack | Dùng nhật ký tập trung và cảnh báo đơn giản trong stack đã chốt |


## Bước 2 – Making Sense of the Data

### 2.1. Danh mục dữ liệu và System of Record

**Danh mục dữ liệu**

| Hệ thống lưu | Thực thể | Thuộc tính chính | Nguồn gốc |
|---|---|---|---|
| Academic | `Student` | `studentId`, `fullName`, `email`, `phone` | Hồ sơ sinh viên (bộ dữ liệu demo) |
| Academic | `Course` | `courseId`, `credits`, `courseType`, `capacity`, `scheduleSlot` | Cán bộ Đào tạo cấu hình |
| Academic | `CoursePrerequisite` | `courseId`, `prerequisiteCourseId` | Cán bộ Đào tạo cấu hình |
| Academic | `CompletedCourse` | `studentId`, `courseId` | Nạp sẵn, chỉ đọc |
| Academic | `Registration`, `RegistrationItem` | `studentId`, `semester`, `courseId`, `status` | Thao tác của sinh viên |
| Academic | `Outbox` | `eventId`, `transactionId`, `type`, `payload`, `publishStatus` | Sinh cùng giao dịch đăng ký hoặc hủy |
| Finance | `TuitionRate` | `semester`, `courseType`, `unitPrice` | Cán bộ Tài chính cấu hình |
| Finance | `Receivable`, `ReceivableItem` | `studentId`, `semester`, `totalAmount`, `status` | Tính từ sự kiện đăng ký và đơn giá |
| Notification | `Template` | `templateCode`, `subject`, `body` | Cấu hình |
| Notification | `RecipientContact` | `studentId`, `fullName`, `email`, `phone` | Nạp theo lô từ `Student` |
| Notification | `Notification` | `transactionId`, `studentId`, `status` | Sinh từ sự kiện khoản thu |
| Integration Layer | `TransactionLog` | `transactionId`, `eventId`, `step`, `result`, `errorCategory` | Mọi chặng xử lý ghi nhận |
| Finance, Notification | `ProcessedEvent` | `consumerName`, `eventId`, `outcome` | Consumer ghi khi áp dụng sự kiện |

**System of Record & Data Owner**

| Thực thể | System of record | Data owner (đơn vị) | Hướng đồng bộ |
|---|---|---|---|
| `Student` | Academic | Phòng Đào tạo | Academic → Notification (bản sao liên hệ, theo lô) |
| `Course`, `CoursePrerequisite`, `CompletedCourse` | Academic | Phòng Đào tạo | `courseId`, `credits`, `courseType` đi theo sự kiện đăng ký tới Finance |
| `Registration`, `RegistrationItem` | Academic | Phòng Đào tạo | Academic → Finance qua sự kiện |
| `Outbox` | Academic | Phòng Đào tạo; Quản trị tích hợp giám sát | Academic → broker |
| `TuitionRate`, `ReceivableItem` | Finance | Phòng Kế hoạch – Tài chính | Không đồng bộ ra ngoài |
| `Receivable` | Finance | Phòng Kế hoạch – Tài chính | Finance → Notification qua sự kiện |
| `RecipientContact` | Academic (dữ liệu gốc `Student`) | Phòng Đào tạo sở hữu nội dung; Đơn vị CNTT / CTSV quản lý bản sao | Một chiều Academic → Notification |
| `Template`, `Notification` | Notification | Đơn vị CNTT / Công tác sinh viên | Kết quả gửi → nhật ký tập trung |
| `TransactionLog` | Integration Layer | Quản trị tích hợp | Nhận bản ghi từ mọi hệ thống |
| `ProcessedEvent` | Consumer tương ứng | Đơn vị sở hữu consumer | Không đồng bộ |

### 2.2. ERD từng hệ thống

**Academic System**

```mermaid
erDiagram
    direction LR
    Student ||--o{ Registration : "đăng ký"
    Registration ||--|{ RegistrationItem : "gồm"
    Course ||--o{ RegistrationItem : "được chọn"
    Course ||--o{ CoursePrerequisite : "yêu cầu"
    Student ||--o{ CompletedCourse : "đã hoàn thành"
    Course ||--o{ CompletedCourse : "tham chiếu"
    Student {
        string studentId PK
        string fullName
        string email
        string phone
    }
    Course {
        string courseId PK
        string courseName
        int credits
        string courseType
        int capacity
        string scheduleSlot
    }
    CoursePrerequisite {
        string courseId PK, FK
        string prerequisiteCourseId PK, FK
    }
    CompletedCourse {
        string studentId PK, FK
        string courseId PK, FK
    }
    Registration {
        uuid registrationId PK
        string studentId FK
        string semester
        string status
        datetime createdAt
        datetime updatedAt
    }
    RegistrationItem {
        uuid registrationItemId PK
        uuid registrationId FK
        string courseId FK
        int credits
        string courseType
        string status
        datetime registeredAt
        datetime cancelledAt
    }
    Outbox {
        string eventId PK
        string transactionId
        string type
        string version
        datetime timestamp
        json payload
        string publishStatus
        datetime publishedAt
        int attemptCount
    }
```

Ràng buộc: `Registration` duy nhất theo (`studentId`, `semester`); `RegistrationItem` duy nhất theo (`registrationId`, `courseId`). `Outbox` được ghi cùng một database transaction với thay đổi đăng ký.

**Finance System**

```mermaid
erDiagram
    direction LR
    Receivable ||--o{ ReceivableItem : "gồm"
    TuitionRate ||--o{ ReceivableItem : "áp dụng"
    TuitionRate {
        uuid tuitionRateId PK
        string semester
        string courseType
        int unitPrice
        string currency
        boolean active
    }
    Receivable {
        uuid receivableId PK
        string studentId
        string semester
        int totalAmount
        string currency
        string status
        date dueDate
        boolean needsManualReview
        string manualReviewReason
        datetime lastEventAt
        datetime createdAt
        datetime updatedAt
    }
    ReceivableItem {
        uuid receivableItemId PK
        uuid receivableId FK
        uuid tuitionRateId FK
        string courseId
        int credits
        string courseType
        int unitPrice
        int amount
    }
    ProcessedEvent {
        string consumerName PK
        string eventId PK
        string transactionId
        string outcome
        boolean resultPublished
        datetime processedAt
    }
```

Ràng buộc: `Receivable` **duy nhất theo (`studentId`, `semester`)** (DR-03); `ReceivableItem` duy nhất theo (`receivableId`, `courseId`); `TuitionRate` duy nhất theo (`semester`, `courseType`).

**Notification System**

```mermaid
erDiagram
    direction LR
    Template ||--o{ Notification : "dùng cho"
    RecipientContact |o--o{ Notification : "nhận"
    Template {
        uuid templateId PK
        string templateCode UK
        string subject
        string body
        boolean active
    }
    RecipientContact {
        uuid contactId PK
        string studentId UK
        string fullName
        string email
        string phone
        datetime updatedAt
    }
    Notification {
        uuid notificationId PK
        string transactionId
        string sourceEventId UK
        string studentId
        string semester
        uuid templateId FK
        uuid contactId FK
        string channel
        string content
        string status
        string failureReason
        int attemptCount
        datetime createdAt
        datetime sentAt
    }
    ProcessedEvent {
        string consumerName PK
        string eventId PK
        string transactionId
        string outcome
        boolean resultPublished
        datetime processedAt
    }
```

**Integration Layer**

```mermaid
erDiagram
    direction LR
    TransactionLog {
        uuid logId PK
        string transactionId
        string eventId
        string type
        string sourceSystem
        string step
        string result
        string errorCategory
        string errorCode
        string message
        int attemptCount
        datetime loggedAt
    }
```

`TransactionLog` chỉ ghi thêm (append-only). Nếu Integration Layer cần tự chống trùng, nó dùng cùng mẫu `ProcessedEvent`; khóa `consumerName + eventId`.

### 2.3. Từ điển dữ liệu

Cột *Bắt buộc*: Y = bắt buộc, N = không bắt buộc, C = bắt buộc có điều kiện. Cột *Nhạy cảm*: Y = không được ghi vào log (SR-03). `studentId` là mã định danh nội bộ, được ghi vào log (BL-11).

**Academic System**

| Tên trường | Kiểu | Độ dài / định dạng | Bắt buộc | Ràng buộc | Ý nghĩa | Hệ thống sở hữu | Nhạy cảm |
|---|---|---|---|---|---|---|---|
| `Student.studentId` | string | ≤10, `^SV[0-9]{3,8}$` | Y | PK | Mã sinh viên | Academic | N |
| `Student.fullName` | string | ≤100 | Y | Không rỗng | Họ tên | Academic | Y |
| `Student.email` | string | ≤254, định dạng email | N | Hợp lệ nếu có | Email | Academic | Y |
| `Student.phone` | string | ≤15 | N | Chỉ chữ số và dấu + | Số điện thoại | Academic | Y |
| `Course.courseId` | string | ≤10, `^[A-Z]{2,4}[0-9]{3}$` | Y | PK | Mã học phần | Academic | N |
| `Course.courseName` | string | ≤150 | Y | Không rỗng | Tên học phần | Academic | N |
| `Course.credits` | int | 1–10 | Y | > 0 | Số tín chỉ | Academic | N |
| `Course.courseType` | enum | `THEORY`, `PRACTICE` | Y | Thuộc danh sách enum | Loại học phần | Academic | N |
| `Course.capacity` | int | ≥ 0 | Y | Số item `CONFIRMED` mỗi học kỳ ≤ `capacity` | Sĩ số tối đa | Academic | N |
| `Course.scheduleSlot` | string | ≤20 | Y | Mã ca mẫu | Kiểm tra trùng lịch tối thiểu | Academic | N |
| `CoursePrerequisite.courseId`, `.prerequisiteCourseId` | string | như `courseId` | Y | PK ghép, hai giá trị khác nhau | Quan hệ tiên quyết | Academic | N |
| `CompletedCourse.studentId`, `.courseId` | string | như khóa gốc | Y | PK ghép | Học phần đã hoàn thành | Academic | N |
| `Registration.registrationId` | uuid | 36 | Y | PK | Định danh đăng ký | Academic | N |
| `Registration.studentId` | string | ≤10 | Y | FK `Student` | Sinh viên | Academic | N |
| `Registration.semester` | string | `^[0-9]{4}-[1-3]$` | Y | UK cùng `studentId` | Học kỳ | Academic | N |
| `Registration.status` | enum | `CONFIRMED`, `CANCELLED` | Y | Theo bảng trạng thái | Trạng thái đăng ký | Academic | N |
| `Registration.createdAt`, `.updatedAt` | datetime | ISO-8601 UTC | Y | `updatedAt` ≥ `createdAt` | Thời điểm | Academic | N |
| `RegistrationItem.registrationItemId` | uuid | 36 | Y | PK | Định danh dòng | Academic | N |
| `RegistrationItem.registrationId`, `.courseId` | uuid, string | 36; ≤10 | Y | FK; UK ghép | Đăng ký và học phần | Academic | N |
| `RegistrationItem.credits`, `.courseType` | int, enum | như `Course` | Y | Snapshot khi đăng ký | Dữ liệu tính phí | Academic | N |
| `RegistrationItem.status` | enum | `CONFIRMED`, `CANCELLED` | Y | Theo bảng trạng thái | Trạng thái dòng | Academic | N |
| `RegistrationItem.registeredAt`, `.cancelledAt` | datetime | ISO-8601 UTC | Y; C | `cancelledAt` bắt buộc khi `CANCELLED` | Thời điểm | Academic | N |
| `Outbox.eventId` | string | ≤64 | Y | PK, duy nhất toàn hệ thống | Định danh sự kiện | Academic | N |
| `Outbox.transactionId` | string | ≤64, `trx-YYYYMMDD-NNNN` | Y | Có index | Định danh giao dịch | Academic | N |
| `Outbox.type`, `.version` | string | ≤50; ≤10 | Y | `version` = `1.0` | Loại và phiên bản sự kiện | Academic | N |
| `Outbox.timestamp` | datetime | ISO-8601 UTC | Y | Tăng dần theo `studentId + semester` | Thời điểm xảy ra sự kiện | Academic | N |
| `Outbox.payload` | json | JSON object | Y | Không chứa liên hệ cá nhân | Nội dung sự kiện | Academic | N |
| `Outbox.publishStatus` | enum | `PENDING`, `PUBLISHED` | Y | Trạng thái kỹ thuật | Đã phát lên broker chưa | Academic | N |
| `Outbox.publishedAt`, `.attemptCount` | datetime, int | ISO-8601; ≥ 0 | C; Y | `publishedAt` có khi `PUBLISHED` | Theo dõi phát sự kiện | Academic | N |

**Finance System**

| Tên trường | Kiểu | Độ dài / định dạng | Bắt buộc | Ràng buộc | Ý nghĩa | Hệ thống sở hữu | Nhạy cảm |
|---|---|---|---|---|---|---|---|
| `TuitionRate.tuitionRateId` | uuid | 36 | Y | PK | Định danh đơn giá | Finance | N |
| `TuitionRate.semester`, `.courseType` | string, enum | như Academic | Y | UK ghép | Phạm vi áp dụng | Finance | N |
| `TuitionRate.unitPrice` | int | VND | Y | > 0 | Đơn giá một tín chỉ | Finance | N |
| `TuitionRate.currency` | string | 3 | Y | `VND` | Tiền tệ | Finance | N |
| `TuitionRate.active` | boolean | `true`, `false` | Y | Chỉ bản ghi `true` được áp dụng | Còn hiệu lực | Finance | N |
| `Receivable.receivableId` | uuid | 36 | Y | PK | Định danh khoản thu | Finance | N |
| `Receivable.studentId`, `.semester` | string | như Academic | Y | **UK ghép** | Khóa nghiệp vụ | Finance | N |
| `Receivable.totalAmount` | int | VND | Y | ≥ 0; bằng tổng `ReceivableItem.amount` | Số phải thu | Finance | N |
| `Receivable.currency` | string | 3 | Y | `VND` | Tiền tệ | Finance | N |
| `Receivable.status` | enum | `UNPAID`, `CANCELLED`, `PAID` | Y | `PAID` chỉ giả lập | Trạng thái khoản thu | Finance | N |
| `Receivable.dueDate` | date | `YYYY-MM-DD` | Y | BR-12 | Hạn nộp | Finance | N |
| `Receivable.needsManualReview` | boolean | `true`, `false` | Y | Mặc định `false` | Cần xử lý thủ công | Finance | N |
| `Receivable.manualReviewReason` | string | ≤255 | C | Bắt buộc khi cờ là `true` | Lý do | Finance | N |
| `Receivable.lastEventAt` | datetime | ISO-8601 UTC | Y | Dùng cho BR-09 | Thời điểm sự kiện mới nhất đã xét | Finance | N |
| `Receivable.createdAt`, `.updatedAt` | datetime | ISO-8601 UTC | Y | `updatedAt` ≥ `createdAt` | Thời điểm | Finance | N |
| `ReceivableItem.receivableItemId`, `.receivableId`, `.tuitionRateId` | uuid | 36 | Y | PK; FK; FK | Khóa của dòng | Finance | N |
| `ReceivableItem.courseId` | string | ≤10 | Y | UK cùng `receivableId` | Tham chiếu học phần | Finance | N |
| `ReceivableItem.credits`, `.courseType` | int, enum | như Academic | Y | Snapshot từ sự kiện | Căn cứ tính | Finance | N |
| `ReceivableItem.unitPrice` | int | VND | Y | Snapshot (BR-11) | Đơn giá đã áp dụng | Finance | N |
| `ReceivableItem.amount` | int | VND | Y | = `credits` × `unitPrice` | Thành tiền | Finance | N |

**Notification System**

| Tên trường | Kiểu | Độ dài / định dạng | Bắt buộc | Ràng buộc | Ý nghĩa | Hệ thống sở hữu | Nhạy cảm |
|---|---|---|---|---|---|---|---|
| `Template.templateId` | uuid | 36 | Y | PK | Định danh mẫu | Notification | N |
| `Template.templateCode` | string | ≤50 | Y | UK | Mã mẫu | Notification | N |
| `Template.subject`, `.body` | string | ≤200; ≤2000 | Y | Có biến số tiền, học kỳ, hạn nộp, thời điểm cập nhật | Nội dung mẫu | Notification | N |
| `Template.active` | boolean | `true`, `false` | Y | Chỉ mẫu `true` được dùng | Đang dùng | Notification | N |
| `RecipientContact.contactId` | uuid | 36 | Y | PK | Định danh liên hệ | Notification | N |
| `RecipientContact.studentId` | string | ≤10 | Y | UK | Sinh viên | Notification | N |
| `RecipientContact.fullName` | string | ≤100 | Y | Không rỗng | Họ tên | Notification | Y |
| `RecipientContact.email` | string | ≤254 | N | Bắt buộc hợp lệ để gửi (BR-13) | Email | Notification | Y |
| `RecipientContact.phone` | string | ≤15 | N | Chỉ chữ số và dấu + | Số điện thoại | Notification | Y |
| `RecipientContact.updatedAt` | datetime | ISO-8601 UTC | Y | Cập nhật mỗi lần nạp | Lần cập nhật | Notification | N |
| `Notification.notificationId` | uuid | 36 | Y | PK | Định danh thông báo | Notification | N |
| `Notification.transactionId` | string | ≤64 | Y | Index | Truy vết | Notification | N |
| `Notification.sourceEventId` | string | ≤64 | Y | UK, bằng `eventId` nguồn | Chống gửi trùng | Notification | N |
| `Notification.studentId`, `.semester` | string | như Academic | Y | Theo DQ-02 | Đối tượng và học kỳ | Notification | N |
| `Notification.templateId`, `.contactId` | uuid | 36 | Y; C | FK; `contactId` rỗng nếu không có bản ghi liên hệ | Mẫu và người nhận | Notification | N |
| `Notification.channel` | enum | `EMAIL_SANDBOX` | Y | Theo CFG-06 | Kênh mô phỏng | Notification | N |
| `Notification.content` | string | ≤2000 | Y | Dựng từ `Template` | Nội dung đã dựng | Notification | Y |
| `Notification.status` | enum | `SENT`, `FAILED` | C | Để trống trước khi lần gửi đầu trả kết quả | Kết quả gửi | Notification | N |
| `Notification.failureReason` | string | ≤255 | C | Bắt buộc khi `FAILED`; không chứa liên hệ | Lý do lỗi | Notification | N |
| `Notification.attemptCount` | int | ≥ 0 | Y | Giới hạn theo MR-01 | Số lần thử | Notification | N |
| `Notification.createdAt`, `.sentAt` | datetime | ISO-8601 UTC | Y; C | `sentAt` có khi `SENT` | Thời điểm | Notification | N |

**Integration Layer và dữ liệu chung**

| Tên trường | Kiểu | Độ dài / định dạng | Bắt buộc | Ràng buộc | Ý nghĩa | Hệ thống sở hữu | Nhạy cảm |
|---|---|---|---|---|---|---|---|
| `TransactionLog.logId` | uuid | 36 | Y | PK | Định danh dòng log | Integration | N |
| `TransactionLog.transactionId` | string | ≤64 | Y | Index; nếu thiếu trong message lỗi, dùng giá trị `UNKNOWN` | Khóa tra cứu | Integration | N |
| `TransactionLog.eventId` | string | ≤64 | C | Rỗng nếu không đọc được | Sự kiện liên quan | Integration | N |
| `TransactionLog.type` | string | ≤50 | C | Có khi đọc được thông điệp | Loại sự kiện | Integration | N |
| `TransactionLog.sourceSystem` | enum | `ACADEMIC`, `INTEGRATION`, `FINANCE`, `NOTIFICATION` | Y | Thuộc danh sách enum | Nơi ghi nhận | Integration | N |
| `TransactionLog.step` | string | ≤40 | Y | Ví dụ `PUBLISHED`, `VALIDATED`, `TRANSFORMED`, `ROUTED`, `RECEIVABLE_APPLIED`, `NOTIFICATION_RESULT`, `RETRY`, `DEAD_LETTERED`, `REPLAYED` | Chặng xử lý | Integration | N |
| `TransactionLog.result` | enum | `SUCCESS`, `FAILURE`, `SKIPPED` | Y | Thuộc danh sách enum | Kết quả chặng | Integration | N |
| `TransactionLog.errorCategory` | enum | `TRANSIENT`, `BUSINESS` | C | Bắt buộc khi `FAILURE` | Loại lỗi | Integration | N |
| `TransactionLog.errorCode`, `.message` | string | ≤50; ≤500 | C | **Không chứa trường nhạy cảm** | Chi tiết lỗi | Integration | N |
| `TransactionLog.attemptCount` | int | ≥ 0 | Y | Tăng theo mỗi lần xử lý | Lần thử | Integration | N |
| `TransactionLog.loggedAt` | datetime | ISO-8601 UTC | Y | Không sửa sau khi ghi | Thời điểm ghi | Integration | N |
| `ProcessedEvent.consumerName`, `.eventId` | string | ≤50; ≤64 | Y | PK ghép | Khóa idempotency | Consumer | N |
| `ProcessedEvent.transactionId` | string | ≤64 | Y | Bằng giá trị của sự kiện | Truy vết | Consumer | N |
| `ProcessedEvent.outcome` | enum | `APPLIED`, `SKIPPED_STALE`, `MANUAL_REVIEW` | Y | Sự kiện bị lỗi khi đang áp dụng (thiếu đơn giá, lỗi gửi, thiếu liên hệ) không tạo bản ghi này, bảo đảm phát lại được | Kết quả xử lý | Consumer | N |
| `ProcessedEvent.resultPublished` | boolean | `true`, `false` | Y | `true` khi không còn sự kiện kết quả chờ phát | Theo dõi việc phát sự kiện kết quả (GAP-09) | Consumer | N |
| `ProcessedEvent.processedAt` | datetime | ISO-8601 UTC | Y | Ghi một lần | Thời điểm | Consumer | N |

### 2.4. Enterprise Metadata Model

**Thực thể chung (canonical)**

| Khái niệm chung | Hệ thống chủ | Academic | Finance | Notification | Integration |
|---|---|---|---|---|---|
| Sinh viên | Academic | `Student.studentId` | `Receivable.studentId` | `RecipientContact.studentId`, `Notification.studentId` | `payload.studentId` |
| Học kỳ | Academic | `Registration.semester` | `Receivable.semester`, `TuitionRate.semester` | `Notification.semester` | `payload.semester` |
| Học phần | Academic | `Course.courseId` | `ReceivableItem.courseId` | — | `payload.courses[].courseId` |
| Số tín chỉ | Academic | `RegistrationItem.credits` | `ReceivableItem.credits` | — | `payload.courses[].credits` |
| Loại học phần | Academic | `Course.courseType`, `RegistrationItem.courseType` | `ReceivableItem.courseType`, `TuitionRate.courseType` | — | `payload.courses[].type` |
| Khoản thu | Finance | — | `Receivable` | Tham chiếu qua `studentId + semester` | Chuyển tiếp |
| Thông báo | Notification | — | — | `Notification` | Chỉ ghi kết quả |
| Giao dịch | Khởi tạo tại Academic | `Outbox.transactionId` | `ProcessedEvent.transactionId` | `Notification.transactionId` | `TransactionLog.transactionId` |
| Sự kiện | Hệ thống phát | `Outbox.eventId` | `ProcessedEvent.eventId` | `Notification.sourceEventId` | `TransactionLog.eventId` |

Khóa sinh viên có tên thống nhất `studentId` ở mọi hệ thống: `Student.studentId` ↔ `Receivable.studentId` ↔ `Notification.studentId`.

```mermaid
flowchart LR
    S["Student<br/>studentId"] --> R["Registration<br/>studentId + semester"]
    R -->|sự kiện đăng ký| E["Event<br/>eventId, transactionId"]
    E --> RC["Receivable<br/>studentId + semester"]
    RC -->|sự kiện khoản thu| E2["Event mới<br/>eventId mới, cùng transactionId"]
    E2 --> N["Notification<br/>sourceEventId, transactionId"]
    E --> L["TransactionLog<br/>transactionId"]
    E2 --> L
```

**Ba khóa liên kết**

| Khóa | Mục đích nhận diện | Phạm vi duy nhất | Sinh bởi | Công dụng | Không dùng để |
|---|---|---|---|---|---|
| `studentId + semester` | Khoản thu nào? | Một `Receivable` | Dữ liệu nghiệp vụ | Chống trùng khoản thu (BR-02, DR-03) | Chống xử lý lặp một sự kiện |
| `transactionId` | Yêu cầu này đã đi đến đâu? | Một giao dịch đăng ký hoặc hủy; xuất hiện ở nhiều sự kiện | Academic | Truy vết đầu cuối (IR-04, FR-05, MR-03) | Làm khóa chống trùng |
| `eventId` | Sự kiện này đã xử lý chưa? | Một sự kiện | Hệ thống phát sự kiện | Idempotency (BR-08) | Gom các chặng của một giao dịch |

Ví dụ: một sinh viên đăng ký lúc 09:30 rồi đăng ký thêm lúc 10:00 tạo ra hai `transactionId` khác nhau, nhưng vẫn cập nhật **một** `Receivable`.

**Quy ước đặt tên và định dạng**

| Đối tượng | Quy ước |
|---|---|
| Thực thể, sự kiện | PascalCase, số ít: `Receivable`, `RegistrationConfirmed` |
| Thuộc tính | camelCase: `studentId`, `totalAmount` |
| Enum | UPPER_SNAKE_CASE: `UNPAID`, `EMAIL_SANDBOX` |
| Ngày giờ | ISO-8601, UTC, hậu tố `Z`; giao diện đổi sang UTC+07:00. Ngày: `YYYY-MM-DD` |
| Học kỳ | `YYYY-N`: `YYYY` là năm bắt đầu năm học, `N` ∈ {1, 2, 3} là học kỳ trong năm; `2026-1` là học kỳ 1 của năm học 2026–2027 (BL-09) |
| Tiền | Số nguyên, đơn vị VND, không dùng số thực |
| Mã mẫu | `SV001`, `IT101`, `evt-0001`, `trx-20261126-0001` |
| Ánh xạ tên | `payload.courses[].type` ↔ `courseType`. Trường `type` ở phần bao ngoài thông điệp là loại sự kiện |

**Quy tắc chất lượng dữ liệu**

| Mã | Chiều chất lượng | Quy tắc | Chỉ số đo | Ngưỡng đạt | Nơi kiểm tra | Khi vi phạm |
|---|---|---|---|---|---|---|
| DQ-01 | Đầy đủ | Thông điệp có `eventId`, `transactionId`, `type`, `version`, `timestamp`, `payload` | % thông điệp được chuyển tiếp có đủ trường | 100% | Integration Layer | DLQ ngay |
| DQ-02 | Hợp lệ | `studentId`, `semester`, `courseId`, enum, ngày giờ đúng định dạng; `credits` > 0 | Số bản ghi sai định dạng được chấp nhận | 0 | Academic, Integration Layer | Từ chối hoặc DLQ |
| DQ-03 | Duy nhất | `eventId` duy nhất; `studentId + semester` duy nhất; không lặp `courseId` trong một snapshot | Số khoản thu trùng; số sự kiện bị áp dụng hai lần | 0; 0 | Ràng buộc CSDL, consumer | Bỏ qua bản trùng; snapshot lặp học phần vào DLQ |
| DQ-04 | Nhất quán | `totalAmount` = Σ `amount`; `amount` = `credits` × `unitPrice` | Số khoản thu lệch tổng | 0 | Finance | Rollback, ghi lỗi |
| DQ-05 | Nhất quán tham chiếu | Học phần tính phí tìm được đơn giá theo `semester + courseType` | Số dòng khoản thu thiếu đơn giá | 0 | Finance | BR-06 |
| DQ-06 | Kịp thời | Sự kiện cũ hơn `lastEventAt` không ghi đè | Số lần dữ liệu cũ ghi đè | 0 | Finance | BR-09 |
| DQ-07 | Kịp thời | Khoản thu được lưu trong ngưỡng ở tải bình thường | p95 độ trễ theo CFG-08 | < 1 giây | Nhật ký tập trung | Ghi nhận không đạt NFR-01 |
| DQ-08 | Bảo mật | Log và thông báo lỗi không chứa trường nhạy cảm | Số lần xuất hiện khi quét log | 0 | Mọi hệ thống | Loại bỏ trước khi ghi |

### 2.5. Phân tích sai lệch dữ liệu & quyết định xử lý

| Mã | Sai lệch phát hiện | Rủi ro | Quyết định đã chốt | Nội dung áp dụng |
|---|---|---|---|---|
| GAP-01 | Thông điệp dùng `courses[].type`, mô hình dùng `courseType`; `type` ở phần bao ngoài là loại sự kiện | Ánh xạ nhầm | Giữ nguyên mẫu thông điệp; ánh xạ `payload.courses[].type` ↔ `courseType` | Dữ liệu |
| GAP-02 | BR-01 định giá theo loại học phần; BR-06 phát biểu theo học phần | Hiểu sai điều kiện lỗi | "Học phần không có đơn giá" là không có `TuitionRate` hiệu lực cho `semester + courseType` của học phần (BL-02) | Quy tắc nghiệp vụ |
| GAP-03 | Cấu trúc `courses` không tự biểu thị phạm vi toàn bộ hay phần thay đổi | Tính thiếu hoặc cộng lặp | `courses` là snapshot toàn bộ học phần đang đăng ký (BL-15) | Dữ liệu, quy trình |
| GAP-04 | Liên hệ gốc nằm ở Academic, Notification dùng CSDL riêng | Liên hệ cũ hoặc thiếu | Academic xuất, Notification nạp theo lô trước mỗi đợt đăng ký, ghi đè theo `studentId`. Khi thiếu hoặc sai: sửa tại Academic, nạp lại bản ghi rồi phát lại (BL-12) | Dữ liệu, quy trình |
| GAP-05 | Mẫu thông điệp không có hạn nộp | Sinh viên không biết hạn đóng | Finance sở hữu và tính `Receivable.dueDate` (BR-12, CFG-03) | Quy tắc nghiệp vụ |
| GAP-06 | BR-04 chỉ nêu hủy sau thanh toán | Sửa khoản đã đóng khi đăng ký thêm | Mọi thay đổi sau `PAID` chuyển xử lý thủ công (BR-07) | Quy tắc nghiệp vụ |
| GAP-07 | Sự kiện đến sai thứ tự do retry hoặc phát lại | Snapshot cũ ghi đè dữ liệu mới | So sánh `timestamp` với `lastEventAt` (BR-09, BL-16) | Quy tắc nghiệp vụ |
| GAP-08 | Sự kiện hủy đến trước khi khoản thu tồn tại | Sự kiện cũ tạo lại khoản thu đã hủy | Finance tạo bản ghi theo snapshot; snapshot rỗng thì `CANCELLED`, tổng 0, lưu `lastEventAt` | Quy trình, trạng thái |
| GAP-09 | Finance lưu khoản thu và phát sự kiện kết quả là hai thao tác tách rời | Mất thông báo | Finance lưu khoản thu và `ProcessedEvent` trong một transaction; chỉ ack message vào sau khi broker xác nhận `ReceivableCreated`. Sự kiện kết quả chưa phát được consumer phát lại khi nhận lại message, không tính lại học phí; `eventId` kết quả suy ra cố định từ `eventId` nguồn (BL-17) | Quy trình |
| GAP-10 | `credits`, `courseType` hiện diện ở cả Academic và Finance | Lệch khi cấu hình đổi | Academic là system of record; Finance lưu snapshot từ sự kiện và không sửa dữ liệu học vụ | Dữ liệu |
| GAP-11 | Sự kiện khoản thu cũ được phát lại muộn ở Notification | Sinh viên nhận số tiền lỗi thời | Quản trị tích hợp tra `TransactionLog` trước khi phát lại; không phát lại khi cùng `studentId + semester` đã có thông báo `SENT` cho lần cập nhật mới hơn. Mọi thông báo ghi thời điểm cập nhật số tiền (BL-19) | Quy trình |


## Bước 3 – Making Sense of the Processes

### 3.1. P1 – Đăng ký thành công → tạo khoản thu → thông báo

```mermaid
sequenceDiagram
    actor SV as Sinh viên
    participant A as Academic
    participant I as Integration Layer
    participant F as Finance
    participant N as Notification
    SV->>A: Đăng ký một hoặc nhiều học phần
    A->>A: Kiểm tra tiên quyết, sĩ số, trùng lịch (BR-10)
    alt Không đạt điều kiện
        A-->>SV: Từ chối kèm lý do, không phát sự kiện
    else Đạt điều kiện
        A->>A: Ghi Registration và Outbox trong một transaction
        A-->>SV: Xác nhận đăng ký
        A--)I: RegistrationConfirmed (qua broker)
        I->>I: Kiểm tra schema, biến đổi, ghi TransactionLog
        I--)F: Dữ liệu đăng ký theo định dạng Finance
        F->>F: Kiểm tra eventId, tra đơn giá, tính học phí
        F->>F: Tạo hoặc cập nhật Receivable UNPAID
        F--)N: ReceivableCreated (qua broker)
        N->>N: Xác định người nhận, dựng nội dung
        N-->>SV: Gửi qua kênh sandbox
        N->>N: Ghi SENT hoặc FAILED
    end
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Sinh viên; Academic, Integration Layer, Finance, Notification |
| Tiền điều kiện | Sinh viên tồn tại; học phần đã cấu hình; đơn giá của học kỳ đã cấu hình; liên hệ đã nạp vào Notification |
| Hậu điều kiện | Đăng ký `CONFIRMED`; đúng một `Receivable` `UNPAID` cho `studentId + semester`; `Notification` `SENT`; các chặng được ghi theo `transactionId` |
| Luồng chính | (1) Sinh viên gửi yêu cầu. (2) Academic kiểm tra BR-10. (3) Ghi đăng ký và `Outbox`, xác nhận cho sinh viên. (4) Integration Layer kiểm tra, biến đổi, chuyển tiếp. (5) Finance kiểm tra BR-08, BR-09, tính phí, lưu khoản thu, phát `ReceivableCreated`. (6) Notification gửi và ghi kết quả |
| Luồng thay thế | A1: không đạt BR-10 thì từ chối, không phát sự kiện. A2: đã có khoản thu thì cập nhật (BR-03). A3: khoản thu `PAID` thì áp dụng BR-07, không gửi thông báo. A4: lỗi tích hợp theo P3 |

*Sơ đồ ở mức nghiệp vụ. `ReceivableCreated` là sự kiện kết quả cho cả tạo và cập nhật khoản thu (BL-14).*

### 3.2. P2 – Hủy đăng ký

Sự kiện hủy có tên chính thức `RegistrationCancelled`.

```mermaid
sequenceDiagram
    actor SV as Sinh viên
    participant A as Academic
    participant I as Integration Layer
    participant F as Finance
    participant N as Notification
    actor TC as Cán bộ Tài chính
    SV->>A: Yêu cầu hủy một hoặc nhiều học phần
    alt Item không ở trạng thái CONFIRMED
        A-->>SV: Từ chối yêu cầu
    else Item đang CONFIRMED
        A->>A: Hủy item, cập nhật Registration, ghi Outbox
        A-->>SV: Xác nhận hủy
        A--)I: RegistrationCancelled kèm snapshot còn lại
        I->>I: Kiểm tra schema, biến đổi, ghi log
        I--)F: Dữ liệu hủy theo định dạng Finance
        alt Đã thanh toán (PAID)
            F->>F: Giữ tiền và PAID, needsManualReview = true
            F-->>TC: Hiển thị khoản cần xử lý thủ công
        else Chưa thanh toán
            alt Snapshot còn học phần
                F->>F: Tính lại, giữ UNPAID
            else Snapshot rỗng
                F->>F: totalAmount = 0, CANCELLED
            end
            F--)N: ReceivableCreated
            N-->>SV: Gửi thông báo điều chỉnh
            N->>N: Ghi SENT hoặc FAILED
        end
    end
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Sinh viên, Cán bộ Tài chính; Academic, Integration Layer, Finance, Notification |
| Tiền điều kiện | Mọi học phần trong yêu cầu hủy đang `CONFIRMED` |
| Hậu điều kiện | Chưa thanh toán: khoản thu khớp snapshot còn lại (`UNPAID`, hoặc `CANCELLED` với tổng 0). Đã thanh toán: tiền và `PAID` giữ nguyên, `needsManualReview` = `true` |
| Luồng chính | (1) Sinh viên yêu cầu hủy. (2) Academic hủy item, ghi `Outbox`. (3) Integration Layer kiểm tra, biến đổi. (4) Finance kiểm tra BR-08, BR-09, xét trạng thái tại thời điểm xử lý, tính lại theo snapshot (BR-04, BR-11). (5) Phát `ReceivableCreated`; Notification gửi thông báo điều chỉnh |
| Luồng thay thế | A1: có item không ở `CONFIRMED` thì từ chối toàn bộ. A2: khoản thu `PAID` thì đánh dấu thủ công, không gửi thông báo (BR-05, BR-07). A3: khoản thu không tồn tại thì xử lý theo GAP-08. A4: thiếu đơn giá cho dòng cần tính mới thì theo P3-E3 |

### 3.3. P3 – Các nhánh ngoại lệ

**P3-E1: Finance không phản hồi**

```mermaid
flowchart LR
    A[Sự kiện chờ Finance] --> B{Xử lý thành công?}
    B -->|Có| C[Hoàn tất, ack]
    B -->|Lỗi tạm thời| D{Còn lượt retry?}
    D -->|Còn| E[Chờ theo CFG-04<br/>ghi log RETRY] --> B
    D -->|Hết| F[Chuyển DLQ, cảnh báo]
    F --> G[Quản trị khôi phục Finance rồi phát lại] --> A
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Finance, Integration Layer, Quản trị tích hợp |
| Tiền điều kiện | Sự kiện đăng ký hoặc hủy đã ghi vào `Outbox`; Finance không xử lý được |
| Hậu điều kiện | Sự kiện được áp dụng đúng một lần, hoặc nằm trong DLQ kèm lý do; đăng ký ở Academic giữ nguyên |
| Luồng chính | (1) Lần xử lý thất bại. (2) Retry theo CFG-04, ghi `RETRY`. (3) Finance phục hồi, xử lý thành công, ack |
| Luồng thay thế | A1: hết lượt thì vào DLQ, cảnh báo; khôi phục Finance rồi phát lại. A2: Finance đã lưu nhưng mất phản hồi thì lần sau theo P3-E2 |

**P3-E2: Sự kiện gửi trùng**

```mermaid
flowchart LR
    A[Consumer nhận sự kiện] --> B{eventId đã có trong ProcessedEvent?}
    B -->|Chưa| C[Xử lý và lưu ProcessedEvent cùng transaction]
    B -->|Rồi| D{resultPublished?}
    D -->|true| E[Ghi log SKIPPED, ack]
    D -->|false| F[Chỉ phát lại sự kiện kết quả, rồi ack]
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Finance hoặc Notification |
| Tiền điều kiện | Consumer nhận `eventId` đã có trong `ProcessedEvent` |
| Hậu điều kiện | Dữ liệu nghiệp vụ không bị áp dụng lần hai |
| Luồng chính | (1) Tra `ProcessedEvent`. (2) `resultPublished` = `true`: ghi `SKIPPED`, ack |
| Luồng thay thế | A1: `resultPublished` = `false`: phát lại sự kiện kết quả với cùng `eventId` kết quả, đặt `true`, rồi ack. A2: phát thất bại thì không ack, retry theo CFG-04, hết lượt vào DLQ |

**P3-E3: Học phần thiếu đơn giá**

```mermaid
flowchart LR
    A[Finance tra đơn giá cho từng học phần cần tính mới] --> B{Đủ đơn giá?}
    B -->|Đủ| C[Tạo hoặc cập nhật Receivable]
    B -->|Thiếu| D[Không ghi khoản thu mới, không sửa khoản cũ]
    D --> E[DLQ ngay, errorCategory BUSINESS, cảnh báo]
    E --> F[Cán bộ Tài chính cấu hình đơn giá]
    F --> G[Quản trị tích hợp phát lại] --> A
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Finance, Cán bộ Tài chính, Quản trị tích hợp |
| Tiền điều kiện | Sự kiện hợp lệ; một dòng cần tính mới không có đơn giá hiệu lực |
| Hậu điều kiện | Không có thay đổi khoản thu; message trong DLQ; không gửi thông báo |
| Luồng chính | (1) Finance phát hiện thiếu đơn giá. (2) Chuyển DLQ, cảnh báo. (3) Cán bộ Tài chính cấu hình đơn giá. (4) Quản trị tích hợp phát lại |
| Luồng thay thế | A1: đã có khoản thu cũ thì giữ nguyên; trang tra cứu hiển thị giao dịch lỗi cho đến khi phát lại. A2: đã có sự kiện mới hơn được áp dụng thì bản phát lại bị bỏ qua (BR-09) |

**P3-E4: Notification lỗi nhưng khoản thu đã tạo**

```mermaid
flowchart LR
    A[Receivable đã lưu] --> B[Notification gửi] --> C{Gửi được?}
    C -->|Được| D[SENT]
    C -->|Lỗi tạm thời| E[FAILED] --> F{Còn lượt retry?}
    F -->|Còn| B
    F -->|Hết| G[DLQ, cảnh báo; Receivable giữ nguyên]
    G --> H[Quản trị phát lại] --> B
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Notification, Quản trị tích hợp |
| Tiền điều kiện | `Receivable` đã lưu; Notification gửi lỗi tạm thời hoặc dịch vụ ngừng |
| Hậu điều kiện | `Notification` `SENT`, hoặc message nằm trong DLQ; `Receivable` không đổi |
| Luồng chính | (1) Gửi lỗi, ghi `FAILED`. (2) Retry theo CFG-04. (3) Gửi thành công, ghi `SENT`, ghi `ProcessedEvent`, ack |
| Luồng thay thế | A1: hết lượt thì vào DLQ, cảnh báo, phát lại sau khi khắc phục (kiểm tra BL-19). A2: dịch vụ ngừng thì message chờ trong broker |

**P3-E5: Sinh viên thiếu thông tin liên hệ**

```mermaid
flowchart LR
    A[Nhận sự kiện khoản thu] --> B{Có RecipientContact với email hợp lệ?}
    B -->|Có| C[Tiếp tục gửi]
    B -->|Không| D[Notification FAILED, lý do MISSING_CONTACT]
    D --> E[Không retry, DLQ ngay; Receivable giữ nguyên]
    E --> F[Phòng Đào tạo sửa tại Academic]
    F --> H[Đơn vị CNTT hoặc CTSV nạp lại liên hệ]
    H --> G[Quản trị tích hợp phát lại] --> A
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Notification, Phòng Đào tạo, Đơn vị CNTT / CTSV, Quản trị tích hợp |
| Tiền điều kiện | Có sự kiện khoản thu; không có `RecipientContact` với email hợp lệ |
| Hậu điều kiện | `Notification` `FAILED` lý do `MISSING_CONTACT`; message trong DLQ; `Receivable` không đổi |
| Luồng chính | (1) Ghi `FAILED`, chuyển DLQ. (2) Sửa liên hệ tại Academic. (3) Nạp lại vào Notification. (4) Phát lại; dùng lại bản ghi `Notification` theo `sourceEventId`, gửi và ghi `SENT` |
| Luồng thay thế | A1: liên hệ vẫn thiếu thì giữ `FAILED`, vào DLQ. A2: đã có thông báo mới hơn `SENT` thì không phát lại (BL-19) |

**P3-E6: Payload sai schema**

```mermaid
flowchart LR
    A[Integration Layer nhận message] --> B{Đúng schema và version được hỗ trợ?}
    B -->|Đúng| C[Biến đổi và chuyển tiếp]
    B -->|Sai| D[Ghi log đã loại dữ liệu nhạy cảm]
    D --> E[DLQ ngay, cảnh báo; không tới Finance]
    E --> F[Sửa hệ thống nguồn; phát sự kiện đúng hoặc phát lại sau khi consumer hỗ trợ]
```

| Mục | Đặc tả |
|---|---|
| Tác nhân | Integration Layer, Quản trị tích hợp, đội hệ thống nguồn |
| Tiền điều kiện | Integration Layer nhận message sai schema hoặc phiên bản không hỗ trợ |
| Hậu điều kiện | Message trong DLQ; không tới Finance; log không chứa trường nhạy cảm |
| Luồng chính | (1) Phát hiện sai hợp đồng. (2) Ghi log, chuyển DLQ, cảnh báo. (3) Sửa hệ thống nguồn |
| Luồng thay thế | A1: nội dung sai từ nguồn thì Academic phát sự kiện đã sửa với `eventId` mới, giữ `transactionId` và `timestamp` nghiệp vụ gốc. A2: consumer chưa hỗ trợ phiên bản thì phát lại message nguyên bản sau khi hỗ trợ. Không sửa nội dung message trong DLQ |

### 3.4. Quy tắc nghiệp vụ

BR-01…BR-13 là bộ quy tắc chuẩn của dự án.

| Mã | Quy tắc | Điều kiện | Kết quả | Ngoại lệ | Hệ thống chịu trách nhiệm | Yêu cầu liên quan | TC |
|---|---|---|---|---|---|---|---|
| BR-01 | Công thức học phí | Tính học phí cho học phần đang đăng ký | Học phí = số tín chỉ × đơn giá tín chỉ; đơn giá phụ thuộc loại học phần; tổng là tổng các dòng | Thiếu đơn giá: BR-06 | Finance | FR-03, FR-07, IR-03 | TC-01 |
| BR-02 | Một khoản thu mỗi học kỳ | Có sự kiện đăng ký của sinh viên trong học kỳ | Chỉ một khoản thu theo `studentId + semester` | Tạo song song: ràng buộc unique chặn, bên thua đọc lại rồi cập nhật | Finance | FR-03, NFR-02, DR-03 | TC-03, TC-10 |
| BR-03 | Cập nhật, không tạo mới | Đã có khoản thu; đăng ký lại hoặc thay đổi | Cập nhật khoản hiện có, kể cả khoản `CANCELLED` | Khoản `PAID`: BR-07 | Finance | FR-03, FR-06, DR-03 | TC-03, TC-04 |
| BR-04 | Hủy đăng ký | Hủy đăng ký | Chưa thanh toán: điều chỉnh khoản thu (hủy hết thì `CANCELLED`). Đã thanh toán: đánh dấu cần xử lý thủ công | Khoản thu không tồn tại: GAP-08 | Finance (Academic ghi nhận hủy) | FR-06 | TC-04, TC-05 |
| BR-05 | Điều kiện gửi thông báo | Khoản thu đã tạo hoặc cập nhật và lưu thành công | Mới được gửi thông báo | Lỗi hoặc chỉ đánh dấu thủ công: không gửi | Finance phát; Notification gửi | FR-04 | TC-01, TC-05, TC-07 |
| BR-06 | Thiếu đơn giá | Không có đơn giá hiệu lực cho học phần cần tính | Lỗi nghiệp vụ: không tạo khoản thu, chuyển DLQ ngay | Khoản cũ nếu có được giữ nguyên | Finance, Integration Layer | FR-07, FR-08, MR-02 | TC-07 |
| BR-07 | Thay đổi sau thanh toán | Khoản thu `PAID` nhận thay đổi đăng ký bất kỳ | Không đổi tiền, dòng, trạng thái; bật `needsManualReview`, ghi lý do | Thu bổ sung hoặc hoàn trả: Phòng KH–TC xử lý ngoài hệ thống | Finance | FR-06 | TC-05 |
| BR-08 | Idempotency | Consumer nhận `eventId` đã xử lý | Không áp dụng lại; ghi `SKIPPED` | `resultPublished` = false: phát lại kết quả | Finance, Notification | FR-08, NFR-03, DR-03 | TC-03 |
| BR-09 | Sự kiện cũ | `timestamp` nhỏ hơn `lastEventAt` của khoản thu | Không áp dụng, ghi `SKIPPED_STALE` | Bằng nhau nhưng khác `eventId`: đưa vào DLQ để kiểm tra | Finance | FR-03, FR-08 | TC-03 |
| BR-10 | Điều kiện đăng ký | Sinh viên gửi yêu cầu đăng ký | Phải đạt tiên quyết, còn sĩ số, không trùng `scheduleSlot`; chấp nhận hoặc từ chối trọn gói; giữ chỗ nguyên tử | Từ chối không phải lỗi tích hợp, không vào DLQ | Academic | FR-01, FR-02, FR-07, NFR-02 | TC-02 |
| BR-11 | Giữ đơn giá đã áp dụng | Cập nhật khoản thu đã có | Dòng còn nguyên giữ `unitPrice`; dòng mới (gồm đăng ký lại sau hủy) lấy đơn giá hiệu lực | Không hồi tố; điều chỉnh đặc biệt do Phòng KH–TC xử lý ngoài hệ thống | Finance | FR-03, FR-07 | TC-04 |
| BR-12 | Hạn nộp | Tạo khoản thu hoặc kích hoạt lại khoản `CANCELLED` | `dueDate` = ngày tạo hoặc kích hoạt + số ngày theo CFG-03; cập nhật khác không đổi hạn | Khoản `PAID`: giữ hạn đã lưu | Finance | FR-03 | TC-01 |
| BR-13 | Thiếu liên hệ | Không có email hợp lệ khi gửi | Ghi `FAILED`, không retry, DLQ ngay; không hoàn tác khoản thu | Sửa tại Academic, nạp lại liên hệ rồi phát lại | Notification | FR-04 | TC-08 |

**Ví dụ tính học phí.** Học kỳ `2026-1`, sinh viên `SV001`; đơn giá theo CFG-01 (`THEORY` 500.000 VND/tín chỉ) và CFG-02 (`PRACTICE` 650.000 VND/tín chỉ); `IT103` là học phần lý thuyết 3 tín chỉ.

| Bước | Giao dịch | Snapshot sau giao dịch | Phép tính (VND) | `totalAmount` | `status` | Số bản ghi `Receivable` |
|---|---|---|---|---|---|---|
| 1 | Đăng ký `IT101`, `IT102` | IT101 (3 LT), IT102 (2 TH) | 3 × 500.000 + 2 × 650.000 = 1.500.000 + 1.300.000 | **2.800.000** | `UNPAID` | 1 (tạo mới) |
| 2 | Đăng ký thêm `IT103` | IT101, IT102, IT103 (3 LT) | 2.800.000 + 3 × 500.000 | **4.300.000** | `UNPAID` | 1 (cập nhật) |
| 3 | Hủy `IT102` | IT101, IT103 | 4.300.000 − 1.300.000 | **3.000.000** | `UNPAID` | 1 |
| 4 | Hủy hết | Rỗng | 0 | **0** | `CANCELLED` | 1 |
| 5 | Đăng ký lại `IT101` | IT101 | 3 × 500.000 | **1.500.000** | `UNPAID` | 1 (kích hoạt lại) |

Nhánh BR-04: nếu sau bước 2 khoản thu được giả lập `PAID` rồi sinh viên hủy `IT102`, thì `totalAmount` giữ 4.300.000, `status` giữ `PAID`, `needsManualReview` = `true`.

### 3.5. Bảng trạng thái

Yêu cầu bị từ chối không tạo trạng thái đăng ký.

Các chuyển trạng thái giữ nguyên trạng thái (tự chuyển) không vẽ trong sơ đồ; xem bảng bên dưới.

**Registration** (`RegistrationItem` dùng cùng tập trạng thái; `Registration` là `CONFIRMED` khi còn ít nhất một item `CONFIRMED`)

```mermaid
stateDiagram-v2
    direction LR
    [*] --> CONFIRMED: đạt điều kiện
    CONFIRMED --> CANCELLED: hủy hết
    CANCELLED --> CONFIRMED: đăng ký lại, đạt điều kiện
```

**Receivable**

```mermaid
stateDiagram-v2
    direction LR
    [*] --> UNPAID: snapshot có học phần
    [*] --> CANCELLED: hủy đến trước, snapshot rỗng
    UNPAID --> CANCELLED: hủy hết
    CANCELLED --> UNPAID: đăng ký lại
    UNPAID --> PAID: giả lập thanh toán
```

**Notification**

```mermaid
stateDiagram-v2
    direction LR
    [*] --> SENT: gửi thành công
    [*] --> FAILED: gửi lỗi hoặc thiếu liên hệ
    FAILED --> SENT: retry hoặc phát lại thành công
```

| Đối tượng | Từ | Đến | Điều kiện | Bên thực hiện |
|---|---|---|---|---|
| Registration | (khởi tạo) | `CONFIRMED` | Đạt BR-10 | Academic |
| Registration | `CONFIRMED` | `CONFIRMED` | Thêm, hoặc hủy một phần | Academic |
| Registration | `CONFIRMED` | `CANCELLED` | Không còn item `CONFIRMED` | Academic |
| Registration | `CANCELLED` | `CONFIRMED` | Đăng ký lại, đạt BR-10 | Academic |
| Receivable | (khởi tạo) | `UNPAID` | Snapshot có học phần, đủ đơn giá | Finance |
| Receivable | (khởi tạo) | `CANCELLED` | Snapshot rỗng (GAP-08) | Finance |
| Receivable | `UNPAID` | `UNPAID` | Snapshot thay đổi, còn học phần | Finance |
| Receivable | `UNPAID` | `CANCELLED` | Snapshot rỗng | Finance |
| Receivable | `CANCELLED` | `UNPAID` | Đăng ký lại (cùng bản ghi) | Finance |
| Receivable | `UNPAID` | `PAID` | Thao tác ghi nhận thanh toán mô phỏng | Cán bộ Tài chính |
| Receivable | `PAID` | `PAID` | Có thay đổi: bật cờ thủ công | Finance |
| Notification | (khởi tạo) | `SENT` / `FAILED` | Kết quả lần gửi đầu | Notification |
| Notification | `FAILED` | `FAILED` / `SENT` | Retry hoặc phát lại | Notification |

**Không hợp lệ:** `PAID` → `UNPAID` hoặc `CANCELLED` trong luồng tự động; `CANCELLED` → `PAID`; `SENT` → `FAILED`.

### 3.6. Ngoại lệ → xử lý nghiệp vụ → phân loại lỗi

| Mã | Tình huống | Xử lý nghiệp vụ | Phân loại | Retry | DLQ | Tác động dữ liệu | Người xử lý | TC |
|---|---|---|---|---|---|---|---|---|
| E1 | Finance không phản hồi | Giữ sự kiện, thử lại | `TRANSIENT` | Theo CFG-04 | Khi hết lượt | Đăng ký giữ nguyên; khoản thu chờ | Quản trị tích hợp | TC-06 |
| E2 | Sự kiện trùng | Bỏ qua, hoặc phát lại kết quả còn thiếu | Không phải lỗi | Chỉ khi phát kết quả lỗi | Không do trùng; có khi phát kết quả hết lượt | Không tính lại | Tự động | TC-03 |
| E3 | Thiếu đơn giá | Không tạo hoặc sửa khoản thu | `BUSINESS` | Không | Ngay | Giữ nguyên khoản cũ nếu có | Cán bộ Tài chính, Quản trị tích hợp | TC-07 |
| E4 | Notification lỗi tạm thời | Ghi `FAILED`, thử lại | `TRANSIENT` | Theo CFG-04 | Khi hết lượt | Khoản thu giữ nguyên | Quản trị tích hợp | TC-08 |
| E5 | Thiếu thông tin liên hệ | Ghi `FAILED` | `BUSINESS` | Không | Ngay | Khoản thu giữ nguyên | Đào tạo, CNTT / CTSV, Quản trị tích hợp | TC-08 |
| E6 | Payload sai schema | Chặn tại Integration Layer | `BUSINESS` (hợp đồng dữ liệu) | Không | Ngay | Không tới Finance | Quản trị tích hợp, đội hệ thống nguồn | TC-09 |


## Ma trận truy vết (Bước 1–3)

Quy ước: dấu "—" nghĩa là không có liên kết riêng (yêu cầu kỹ thuật hoặc xuyên suốt). Quy trình `P3-E1…E6` tương ứng ngoại lệ E1…E6.

### Theo yêu cầu

| Yêu cầu | Quy tắc | Thực thể dữ liệu | Quy trình | Test case | BL / CFG |
|---|---|---|---|---|---|
| FR-01 | BR-10 | Student, Course, CoursePrerequisite, CompletedCourse, Registration, RegistrationItem | P1 | TC-01, TC-02 | BL-06, BL-07, BL-08 |
| FR-02 | BR-10 | Registration, Outbox | P1, P2 | TC-01, TC-04 | BL-13, BL-15, BL-16 |
| FR-03 | BR-01, BR-02, BR-03, BR-09, BR-11, BR-12 | TuitionRate, Receivable, ReceivableItem | P1 | TC-01, TC-03 | BL-01, BL-02, BL-03, BL-04, BL-14, BL-15, BL-17, CFG-01, CFG-02, CFG-03 |
| FR-04 | BR-05, BR-13 | Notification, Template, RecipientContact | P1, P3-E4, P3-E5 | TC-01, TC-08 | BL-04, BL-12, BL-14, BL-18, BL-19, CFG-03, CFG-06 |
| FR-05 | — | TransactionLog | P1, P3 | TC-01, TC-10 | — |
| FR-06 | BR-03, BR-04, BR-07 | Registration, RegistrationItem, Outbox, Receivable, ReceivableItem | P2 | TC-04, TC-05 | BL-01, BL-05, BL-06, BL-07, BL-13 |
| FR-07 | BR-01, BR-06, BR-10, BR-11 | Course, CoursePrerequisite, TuitionRate | P1, P3-E3 | TC-02, TC-07 | BL-02, BL-03, CFG-01, CFG-02 |
| FR-08 | BR-06, BR-08, BR-09 | TransactionLog, ProcessedEvent | P3-E1, P3-E3, P3-E4, P3-E5 | TC-06, TC-07 | BL-16, BL-19 |
| NFR-01 | — | Outbox, TransactionLog | P1 | TC-10 | CFG-07, CFG-08 |
| NFR-02 | BR-02, BR-10 | RegistrationItem, Outbox, Receivable | P1 | TC-10 | CFG-09 |
| NFR-03 | BR-08 | Outbox, ProcessedEvent | P3-E1, P3-E4 | TC-06, TC-08 | BL-17 |
| IR-01 | — | Outbox | P1, P3-E1 | TC-01, TC-06 | — |
| IR-02 | — | Outbox, TransactionLog | P3-E6 | TC-09 | BL-10 |
| IR-03 | BR-01 | TransactionLog, ReceivableItem | P1, P3-E6 | TC-01, TC-09 | — |
| IR-04 | — | Outbox, ProcessedEvent, Notification, TransactionLog | P1, P2, P3-E6 | TC-01, TC-09 | — |
| DR-01 | — | Mọi thực thể nghiệp vụ | P1, P2 | TC-10 | BL-12 |
| DR-02 | — | Student, Course, Registration, Receivable, Notification | P1 | TC-01 | BL-09, BL-10 |
| DR-03 | BR-02, BR-03, BR-08 | Receivable, ProcessedEvent | P1, P3-E2 | TC-03, TC-10 | BL-09 |
| SR-01 | — | — | P1, P2 | TC-10 | — |
| SR-02 | — | — | P1, P2, P3 | TC-10 | — |
| SR-03 | — | Student, RecipientContact, Notification, TransactionLog | P1, P3-E5, P3-E6 | TC-09, TC-10 | BL-11 |
| MR-01 | — | TransactionLog, Notification | P3-E1, P3-E4 | TC-06, TC-08 | CFG-04 |
| MR-02 | BR-06 | TransactionLog | P3-E1, P3-E3, P3-E4, P3-E5, P3-E6 | TC-06, TC-07, TC-08, TC-09 | — |
| MR-03 | — | TransactionLog | P1, P2, P3 | TC-01, TC-10 | BL-11 |
| MR-04 | — | TransactionLog | P3-E1 | TC-06 | CFG-05 |

### Theo test case (chiều ngược)

| Test case | Yêu cầu được kiểm chứng | Quy tắc được kiểm chứng |
|---|---|---|
| TC-01 | FR-01, FR-02, FR-03, FR-04, FR-05, IR-01, IR-03, IR-04, DR-02, MR-03 | BR-01, BR-05, BR-12 |
| TC-02 | FR-01, FR-07 | BR-10 |
| TC-03 | FR-03, DR-03 | BR-02, BR-03, BR-08, BR-09 |
| TC-04 | FR-02, FR-06 | BR-03, BR-04, BR-11 |
| TC-05 | FR-06 | BR-04, BR-05, BR-07 |
| TC-06 | FR-08, NFR-03, IR-01, MR-01, MR-02, MR-04 | — |
| TC-07 | FR-07, FR-08, MR-02 | BR-05, BR-06 |
| TC-08 | FR-04, NFR-03, MR-01, MR-02 | BR-13 |
| TC-09 | IR-02, IR-03, IR-04, SR-03, MR-02 | — |
| TC-10 | FR-05, NFR-01, NFR-02, DR-01, DR-03, SR-01, SR-02, SR-03, MR-03 | BR-02 |

## Quyết định nền tảng & tham số đã chốt

### Quyết định nghiệp vụ và dữ liệu đã chốt

| Mã | Nội dung quyết định | Lý do | Phạm vi áp dụng | Quy tắc / yêu cầu liên quan |
|---|---|---|---|---|
| BL-01 | BR-01…BR-06 là quy tắc học phí chuẩn của dự án | Một căn cứ tính phí thống nhất | Toàn dự án | BR-01, BR-02, BR-03, BR-04, BR-05, BR-06, FR-03, FR-06 |
| BL-02 | Đơn giá xác định theo `semester + courseType`; không có đơn giá riêng theo học phần, ngành hoặc khóa | Khớp BR-01, cấu hình đơn giản | Finance | BR-01, BR-06, FR-03, FR-07 |
| BL-03 | Đơn giá mới không hồi tố cho dòng đã tính | Số tiền đã thông báo ổn định, kiểm toán được | Finance | BR-11, FR-03, FR-07 |
| BL-04 | Hạn nộp được đặt khi tạo hoặc kích hoạt lại khoản thu; cập nhật khác giữ nguyên hạn | Sinh viên có một mốc hạn rõ ràng | Finance | BR-12, FR-03, FR-04 |
| BL-05 | Mọi thay đổi sau `PAID` được đánh dấu thủ công, không gửi thông báo tự động; thu bổ sung hoặc hoàn trả do Phòng KH–TC xử lý ngoài hệ thống; vẫn một khoản thu mỗi học kỳ | Không tự sửa số tiền đã thanh toán | Finance | BR-02, BR-05, BR-07, FR-06 |
| BL-06 | Yêu cầu đăng ký hoặc hủy nhiều học phần được chấp nhận hoặc từ chối trọn gói | Kết quả rõ ràng, tránh trạng thái nửa vời | Academic | BR-10, FR-01, FR-06 |
| BL-07 | Đợt đăng ký mở trong suốt kịch bản demo; quản lý thời hạn đăng ký và hủy nằm ngoài phạm vi | Tập trung vào luồng tích hợp | Academic | BR-04, BR-10, FR-01, FR-06 |
| BL-08 | Mỗi học phần có một lớp mỗi học kỳ; trùng lịch là trùng `scheduleSlot`; học phần đã hoàn thành được nạp sẵn; dữ liệu giả lập với quy mô khoảng 10.000 sinh viên | Đủ kiểm tra điều kiện mà không phình phạm vi | Academic, dữ liệu demo | BR-10, FR-01 |
| BL-09 | Học kỳ `YYYY-N`: `YYYY` là năm bắt đầu năm học, `N` ∈ {1, 2, 3} là học kỳ trong năm | Một cách hiểu khóa liên kết ở mọi hệ thống | Toàn dự án | BR-02, DR-02, DR-03 |
| BL-10 | Mã sinh viên theo mẫu `^SV[0-9]{3,8}$` | Kiểm tra hợp lệ thống nhất | Toàn dự án | BR-02, DR-02, IR-02 |
| BL-11 | `studentId` được ghi vào log vì là mã định danh nội bộ, không thuộc nhóm dữ liệu cá nhân nhạy cảm của dự án; họ tên, email, số điện thoại và nội dung thông báo không được ghi | Vừa truy vết được, vừa bảo vệ dữ liệu liên hệ | Mọi log | SR-03, MR-03 |
| BL-12 | Academic là nguồn gốc dữ liệu liên hệ; nạp một chiều theo lô vào Notification trước đợt đăng ký; sửa tại nguồn rồi nạp lại bản ghi | Một nguồn đúng, giữ CSDL tách riêng | Academic, Notification | BR-13, FR-04, DR-01 |
| BL-13 | Sự kiện hủy đăng ký có tên `RegistrationCancelled` | Phân biệt rõ hai giao dịch nghiệp vụ | Academic, Integration Layer, Finance | BR-04, FR-02, FR-06 |
| BL-14 | `ReceivableCreated` là sự kiện kết quả khi khoản thu được tạo, cập nhật, kích hoạt lại hoặc chuyển `CANCELLED`; không phát khi chỉ đánh dấu thủ công | Một hợp đồng kết quả cho Notification | Finance, Notification | BR-05, FR-03, FR-04 |
| BL-15 | `courses` là snapshot toàn bộ học phần đang đăng ký; snapshot rỗng khi hủy hết | Tính lại được, không cộng dồn sai | Academic, Finance | BR-01, BR-03, BR-04, FR-02, FR-03 |
| BL-16 | `timestamp` là thời điểm nghiệp vụ do Academic sinh, chính xác đến mili giây, tăng dần theo `studentId + semester` trên mọi instance; sự kiện đính chính giữ thời điểm gốc | Làm căn cứ xét thứ tự | Academic, Finance | BR-09, FR-02, FR-08 |
| BL-17 | Finance chỉ ack message sau khi lưu khoản thu cùng `ProcessedEvent` và phát xong sự kiện kết quả; `eventId` kết quả suy ra cố định từ `eventId` nguồn; nội dung phát lại lấy từ trạng thái khoản thu hiện hành | Không mất sự kiện, không tính lặp | Finance | BR-05, BR-08, FR-03, NFR-03 |
| BL-18 | Thiếu liên hệ là không có `RecipientContact` với email hợp lệ | Kênh demo là email mô phỏng | Notification | BR-13, FR-04 |
| BL-19 | Không phát lại sự kiện khoản thu khi đã có thông báo `SENT` cho lần cập nhật mới hơn; mọi thông báo ghi thời điểm cập nhật số tiền | Tránh thông tin lỗi thời | Notification, Quản trị tích hợp | BR-05, FR-04, FR-08 |

### Tham số cấu hình mặc định của hệ thống demo

Đây là giá trị cấu hình, thay đổi được mà không đổi quy tắc nghiệp vụ.

| Mã | Tham số | Giá trị mặc định | Quy tắc / yêu cầu liên quan |
|---|---|---|---|
| CFG-01 | Đơn giá `THEORY` | 500.000 VND/tín chỉ | BR-01, FR-03, FR-07 |
| CFG-02 | Đơn giá `PRACTICE` | 650.000 VND/tín chỉ | BR-01, FR-03, FR-07 |
| CFG-03 | Hạn nộp | Ngày tạo hoặc kích hoạt lại khoản thu (giờ UTC+07:00) + 15 ngày | BR-12, FR-03, FR-04 |
| CFG-04 | Retry | Sau lần xử lý đầu, tối đa 3 lần thử lại; chờ lần lượt 5, 30, 120 giây | MR-01 |
| CFG-05 | Cảnh báo | Từ 5 lần xử lý thất bại trong cửa sổ 5 phút, hoặc mỗi message mới vào DLQ; hiển thị trong 1 phút | MR-04 |
| CFG-06 | Kênh thông báo | `EMAIL_SANDBOX` | BR-13, FR-04 |
| CFG-07 | Tải bình thường | Tối đa 10 sự kiện đăng ký mỗi giây | NFR-01 |
| CFG-08 | Cách đo p95 | Chạy 60 giây ở 10 sự kiện/giây; đo từ `timestamp` của sự kiện đến `loggedAt` của bước `RECEIVABLE_APPLIED`, đồng hồ các dịch vụ dùng chung nguồn; không gồm thời gian gửi thông báo | NFR-01 |
| CFG-09 | Mức đồng thời kiểm thử | 100 và 500 yêu cầu đăng ký đồng thời | NFR-02 |

## Ghi chú nguồn

- Tên và thứ tự Bước 1–3 (*Understanding the Enterprise and Problem Domain*, *Making Sense of the Data*, *Making Sense of the Processes*) theo Linthicum (1999), trong *System Integration and Architecture*, Lesson 5.
- Toàn bộ nội dung và sản phẩm triển khai trong hồ sơ là thiết kế của nhóm cho đề tài BTL Chủ đề 09.
