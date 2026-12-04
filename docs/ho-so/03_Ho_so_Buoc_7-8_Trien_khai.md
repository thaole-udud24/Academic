# Hồ sơ phân tích & thiết kế – Bước 7–8

**Đề tài (BTL Chủ đề 09):** Vận dụng quy trình 12 bước Application Integration (Linthicum, 1999) vào dự án tích hợp **Academic – Finance – Notification** cho quy trình *Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên*.

## Mã tham chiếu dùng trong Bước 7–8

Các mã `IF-xx`, `EV-xx`, `TF-xx` được định nghĩa đầy đủ ở hồ sơ Bước 4–6; bảng dưới tóm tắt để đọc Bước 7–8 độc lập.

**Giao diện tích hợp (`IF-xx`)**

| Mã | Giao diện | Loại | Nguồn → đích | Xác thực |
|---|---|---|---|---|
| IF-01 | API đăng ký và hủy học phần | REST | Sinh viên → Academic | JWT vai trò `STUDENT` |
| IF-02 | Phát `RegistrationConfirmed` / `RegistrationCancelled` | Publish | Academic (outbox relay) → broker | AMQP user `academic` |
| IF-03 | Nhận sự kiện đăng ký và hủy | Consume | Broker → Integration Layer | AMQP user `integration` |
| IF-04 | Chuyển tiếp dữ liệu đăng ký theo định dạng Finance | Publish | Integration Layer → broker | AMQP user `integration` |
| IF-05 | Nhận dữ liệu đăng ký | Consume | Broker → Finance | AMQP user `finance` |
| IF-06 | Phát `ReceivableCreated` | Publish | Finance → broker | AMQP user `finance` |
| IF-07 | Nhận `ReceivableCreated`, chuyển tiếp theo định dạng Notification | Consume + Publish | Broker → Integration Layer → broker | AMQP user `integration` |
| IF-08 | Nhận dữ liệu khoản thu | Consume | Broker → Notification | AMQP user `notification` |
| IF-09 | Phát `NotificationSent` / `NotificationFailed` | Publish | Notification → broker | AMQP user `notification` |
| IF-10 | Ghi nhận chặng giao dịch (`StepLogged`) và kết quả thông báo | Publish + Consume | Academic, Finance, Notification → Integration Layer | AMQP; `X-API-Key` cho IF-11 |
| IF-11 | API tra cứu giao dịch (FR-05) | REST | Quản trị tích hợp → Integration Layer | JWT `INTEGRATION_ADMIN` |
| IF-12 | API cấu hình đơn giá, giả lập thanh toán, xem khoản thu | REST | Cán bộ Tài chính → Finance | JWT `FINANCE_STAFF` |
| IF-13 | API cấu hình học phần và xuất liên hệ theo lô | REST | Cán bộ Đào tạo, seed → Academic | JWT `ACADEMIC_STAFF`, `X-API-Key` dịch vụ |
| IF-14 | Nạp liên hệ theo lô | REST | Seed / Quản trị → Notification | `X-API-Key` dịch vụ |
| IF-15 | Xem và phát lại message DLQ (FR-08) | REST | Quản trị tích hợp → Integration Layer | JWT `INTEGRATION_ADMIN` |
| IF-16 | Kênh email sandbox | SMTP | Notification → Mailpit | Mạng nội bộ |

**Sự kiện (`EV-xx`) và biến đổi (`TF-xx`)**

| Mã | Tên | Nguồn → đích | Ghi chú |
|---|---|---|---|
| EV-01 | `RegistrationConfirmed` | Academic → Integration Layer → Finance | Snapshot đầy đủ học phần đang đăng ký (BL-15) |
| EV-02 | `RegistrationCancelled` | Academic → Integration Layer → Finance | Snapshot còn lại, rỗng khi hủy hết (BL-13, BL-15) |
| EV-03 | `ReceivableCreated` | Finance → Integration Layer → Notification | Sự kiện kết quả cho tạo, cập nhật, kích hoạt lại, chuyển `CANCELLED` (BL-14) |
| EV-04 | `NotificationSent` | Notification → Integration Layer | Kết quả gửi thành công |
| EV-05 | `NotificationFailed` | Notification → Integration Layer | Kết quả gửi lỗi, kèm `failureReason` |
| EV-06 | `StepLogged` | Academic, Finance → Integration Layer | Sự kiện kỹ thuật ghi chặng vào `TransactionLog` |
| TF-01 | Đăng ký → dữ liệu tính phí | EV-01 → định dạng Finance | Tại Integration Layer |
| TF-02 | Hủy đăng ký → dữ liệu điều chỉnh khoản thu | EV-02 → định dạng Finance | Tại Integration Layer |
| TF-03 | Khoản thu → dữ liệu thông báo | EV-03 → định dạng Notification | Tại Integration Layer |
| TF-04 | Ánh xạ tên trường và trạng thái giữa các hệ thống | Toàn luồng | `type` ↔ `courseType`, `status`, `updatedAt` ↔ `lastEventAt` |

**Hàng đợi (topology)**

| Exchange (loại) | Routing key | Queue chính | Consumer | Retry | DLQ |
|---|---|---|---|---|---|
| `academic.events` (topic) | `registration.confirmed`, `registration.cancelled` | `il.registration.in` | Integration Layer | `.retry.1/2/3` | `il.registration.in.dlq` |
| `integration.out` (topic) | `finance.registration` | `finance.registration.in` | Finance | `.retry.1/2/3` | `finance.registration.in.dlq` |
| `finance.events` (topic) | `receivable.created` | `il.receivable.in` | Integration Layer | `.retry.1/2/3` | `il.receivable.in.dlq` |
| `integration.out` (topic) | `notification.receivable` | `notification.receivable.in` | Notification | `.retry.1/2/3` | `notification.receivable.in.dlq` |
| `notification.events` (topic) | `notification.sent`, `notification.failed` | `il.notification.result.in` | Integration Layer | `.retry.1/2/3` | `il.notification.result.in.dlq` |
| `integration.log` (direct) | `transaction.step` | `il.log.in` | Integration Layer | — | — |

Hàng đợi retry `.retry.1`, `.retry.2`, `.retry.3` có TTL lần lượt 5.000, 30.000, 120.000 ms theo CFG-04 và trả message về queue chính khi hết TTL.

**Danh mục chặng `TransactionLog.step`**

| Step | Hệ thống ghi | Ý nghĩa |
|---|---|---|
| `OUTBOX_WRITTEN` | Academic | Ghi `Outbox` cùng transaction đăng ký hoặc hủy |
| `PUBLISHED` | Academic | Relay phát lên broker và nhận xác nhận |
| `VALIDATED` | Integration Layer | Đạt kiểm tra schema và phiên bản |
| `TRANSFORMED` | Integration Layer | Biến đổi xong (TF-01…TF-03) |
| `FORWARDED` | Integration Layer | Chuyển tiếp sang hệ thống đích |
| `RECEIVABLE_APPLIED` | Finance | Lưu khoản thu và `ProcessedEvent` thành công |
| `RESULT_PUBLISHED` | Finance | Phát `ReceivableCreated` được broker xác nhận |
| `NOTIFICATION_SENT` / `NOTIFICATION_FAILED` | Notification, qua EV-04, EV-05 | Kết quả gửi |
| `RETRY`, `DLQ`, `REJECTED` | Hệ thống xử lý | Thử lại, chuyển DLQ, từ chối do sai hợp đồng |
| `SKIPPED`, `SKIPPED_STALE`, `REPLAYED` | Consumer, Integration Layer | Bỏ qua do trùng (BR-08), bỏ qua do cũ (BR-09), phát lại (FR-08) |

## Bước 7 – Mapping Information Movement

### 7.1. Sơ đồ luồng dữ liệu (DFD)

**DFD mức 0 (context)**

```mermaid
flowchart LR
    SV[/"Sinh viên"/]
    DT[/"Cán bộ Đào tạo"/]
    TC[/"Cán bộ Tài chính"/]
    QT[/"Quản trị tích hợp"/]
    MAIL[/"Kênh email sandbox"/]
    A["Academic System"]
    IL["Integration Layer"]
    B[("Message Broker RabbitMQ")]
    F["Finance System"]
    N["Notification System"]
    SV -->|"DF-01 yêu cầu đăng ký, hủy"| A
    A -->|"DF-02 xác nhận hoặc từ chối"| SV
    DT -->|"DF-03 cấu hình học phần"| A
    TC -->|"DF-04 cấu hình đơn giá, giả lập thanh toán"| F
    A -->|"DF-05 RegistrationConfirmed, RegistrationCancelled"| B
    B -->|"DF-06 sự kiện đăng ký"| IL
    IL -->|"DF-07 dữ liệu theo định dạng Finance"| B
    B -->|"DF-08 dữ liệu đăng ký"| F
    F -->|"DF-09 ReceivableCreated"| B
    B -->|"DF-10 sự kiện khoản thu"| IL
    IL -->|"DF-11 dữ liệu theo định dạng Notification"| B
    B -->|"DF-12 dữ liệu khoản thu"| N
    N -->|"DF-13 email thông báo"| MAIL
    N -->|"DF-14 NotificationSent, NotificationFailed"| B
    A -->|"DF-15 StepLogged"| B
    F -->|"DF-16 StepLogged"| B
    B -->|"DF-17 kết quả thông báo, StepLogged"| IL
    QT -->|"DF-18 tra cứu transactionId, phát lại DLQ"| IL
    IL -->|"DF-19 chặng giao dịch, message DLQ"| QT
    A -->|"DF-20 liên hệ sinh viên theo lô"| N
```

**DFD mức 1**

```mermaid
flowchart TB
    SV[/"Sinh viên"/]
    QT[/"Quản trị tích hợp"/]
    MAIL[/"Email sandbox"/]
    subgraph ACAD["Academic"]
        PR01(["PR-01 Kiểm tra điều kiện, ghi đăng ký và Outbox"])
        PR02(["PR-02 Outbox relay phát sự kiện"])
        DS01[("DS-01 CSDL Academic")]
        DS02[("DS-02 Outbox")]
    end
    subgraph BROKER["RabbitMQ"]
        DS08[("DS-08 Queue chính và retry")]
        DS09[("DS-09 DLQ")]
    end
    subgraph INTG["Integration Layer"]
        PR03(["PR-03 Kiểm tra schema và phiên bản"])
        PR04(["PR-04 Biến đổi TF-01, TF-02 và chuyển tiếp"])
        PR08(["PR-08 Biến đổi TF-03 và chuyển tiếp"])
        PR11(["PR-11 Ghi TransactionLog"])
        PR12(["PR-12 Tra cứu giao dịch"])
        PR13(["PR-13 Xem và phát lại DLQ"])
        DS07[("DS-07 TransactionLog")]
    end
    subgraph FIN["Finance"]
        PR05(["PR-05 Kiểm tra trùng và sự kiện cũ"])
        PR06(["PR-06 Tính học phí, lưu khoản thu"])
        PR07(["PR-07 Phát ReceivableCreated"])
        DS03[("DS-03 CSDL Finance")]
        DS04[("DS-04 ProcessedEvent Finance")]
    end
    subgraph NOTI["Notification"]
        PR09(["PR-09 Xác định người nhận, dựng nội dung, gửi"])
        PR10(["PR-10 Ghi kết quả, phát NotificationSent hoặc NotificationFailed"])
        DS05[("DS-05 CSDL Notification")]
        DS06[("DS-06 ProcessedEvent Notification")]
    end
    SV -->|"DF-01"| PR01
    PR01 -->|"DF-21 Registration, RegistrationItem"| DS01
    PR01 -->|"DF-22 Outbox cùng transaction"| DS02
    DS02 -->|"DF-23 bản ghi PENDING"| PR02
    PR02 -->|"DF-05 EV-01, EV-02"| DS08
    DS08 -->|"DF-06"| PR03
    PR03 -->|"DF-24 sai schema"| DS09
    PR03 -->|"DF-25 hợp lệ"| PR04
    PR04 -->|"DF-07"| DS08
    DS08 -->|"DF-08"| PR05
    PR05 -->|"DF-26 tra eventId"| DS04
    PR05 -->|"DF-27 sự kiện cần áp dụng"| PR06
    PR06 -->|"DF-28 Receivable, ReceivableItem, TuitionRate"| DS03
    PR06 -->|"DF-29 ghi ProcessedEvent cùng transaction"| DS04
    PR06 -->|"DF-30 kết quả cần phát"| PR07
    PR07 -->|"DF-09 EV-03"| DS08
    DS08 -->|"DF-10"| PR08
    PR08 -->|"DF-11"| DS08
    DS08 -->|"DF-12"| PR09
    PR09 -->|"DF-31 tra RecipientContact, Template"| DS05
    PR09 -->|"DF-13"| MAIL
    PR09 -->|"DF-32 kết quả gửi"| PR10
    PR10 -->|"DF-33 Notification, ProcessedEvent"| DS05
    PR10 -->|"DF-34 ProcessedEvent"| DS06
    PR10 -->|"DF-14 EV-04, EV-05"| DS08
    PR02 -->|"DF-15 StepLogged"| DS08
    PR07 -->|"DF-16 StepLogged"| DS08
    DS08 -->|"DF-17"| PR11
    PR11 -->|"DF-35 bản ghi chặng"| DS07
    QT -->|"DF-18"| PR12
    DS07 -->|"DF-36 chặng giao dịch"| PR12
    PR12 -->|"DF-19"| QT
    QT -->|"DF-37 yêu cầu phát lại"| PR13
    DS09 -->|"DF-38 message DLQ"| PR13
    PR13 -->|"DF-39 message nguyên bản"| DS08
    PR05 -->|"DF-40 lỗi BUSINESS, hết lượt retry"| DS09
```

**Danh mục tiến trình, kho dữ liệu và luồng**

| Mã | Loại | Tên | Hệ thống | Thực thể (Bước 2) | Giao diện / sự kiện | Yêu cầu, quy tắc |
|---|---|---|---|---|---|---|
| PR-01 | Tiến trình | Kiểm tra điều kiện, ghi đăng ký và `Outbox` | Academic | `Registration`, `RegistrationItem`, `Outbox` | IF-01 | FR-01, FR-02, FR-06, BR-10 |
| PR-02 | Tiến trình | Outbox relay phát sự kiện | Academic | `Outbox` | IF-02, EV-01, EV-02, EV-06 | FR-02, IR-01, NFR-03 |
| PR-03 | Tiến trình | Kiểm tra schema và phiên bản | Integration Layer | `TransactionLog` | IF-03 | IR-02, IR-04, DQ-01, DQ-02 |
| PR-04 | Tiến trình | Biến đổi TF-01, TF-02 và chuyển tiếp | Integration Layer | `TransactionLog` | IF-04 | IR-03, BR-01 |
| PR-05 | Tiến trình | Kiểm tra trùng và sự kiện cũ | Finance | `ProcessedEvent`, `Receivable` | IF-05 | BR-08, BR-09, DQ-03, DQ-06 |
| PR-06 | Tiến trình | Tính học phí, lưu khoản thu | Finance | `TuitionRate`, `Receivable`, `ReceivableItem` | IF-05 | FR-03, FR-06, BR-01…BR-04, BR-06, BR-07, BR-11, BR-12 |
| PR-07 | Tiến trình | Phát `ReceivableCreated` | Finance | `ProcessedEvent` | IF-06, EV-03 | BR-05, BL-14, BL-17 |
| PR-08 | Tiến trình | Biến đổi TF-03 và chuyển tiếp | Integration Layer | `TransactionLog` | IF-07 | IR-03 |
| PR-09 | Tiến trình | Xác định người nhận, dựng nội dung, gửi | Notification | `RecipientContact`, `Template`, `Notification` | IF-08, IF-16 | FR-04, BR-05, BR-13 |
| PR-10 | Tiến trình | Ghi kết quả, phát `NotificationSent` / `NotificationFailed` | Notification | `Notification`, `ProcessedEvent` | IF-09, EV-04, EV-05 | FR-04, BR-08 |
| PR-11 | Tiến trình | Ghi `TransactionLog` | Integration Layer | `TransactionLog` | IF-10, EV-04…EV-06 | MR-03, IR-04 |
| PR-12 | Tiến trình | Tra cứu giao dịch | Integration Layer | `TransactionLog` | IF-11 | FR-05 |
| PR-13 | Tiến trình | Xem và phát lại DLQ | Integration Layer | `TransactionLog` | IF-15 | FR-08, MR-02 |
| DS-01 | Kho | CSDL Academic | Academic | `Student`, `Course`, `CoursePrerequisite`, `CompletedCourse`, `Registration`, `RegistrationItem` | — | DR-01 |
| DS-02 | Kho | `Outbox` | Academic | `Outbox` | — | FR-02, NFR-03 |
| DS-03 | Kho | CSDL Finance | Finance | `TuitionRate`, `Receivable`, `ReceivableItem` | — | DR-01, DR-03 |
| DS-04 | Kho | `ProcessedEvent` (Finance) | Finance | `ProcessedEvent` | — | BR-08 |
| DS-05 | Kho | CSDL Notification | Notification | `Template`, `RecipientContact`, `Notification` | — | DR-01 |
| DS-06 | Kho | `ProcessedEvent` (Notification) | Notification | `ProcessedEvent` | — | BR-08 |
| DS-07 | Kho | `TransactionLog` | Integration Layer | `TransactionLog` | — | MR-03, FR-05 |
| DS-08 | Kho | Queue chính và retry của RabbitMQ | Broker | — | Topology ở mục *Mã tham chiếu* | IR-01, MR-01 |
| DS-09 | Kho | DLQ của RabbitMQ | Broker | — | — | MR-02, FR-08 |

| DF | Từ → đến | Nội dung | Sự kiện / IF | Test case |
|---|---|---|---|---|
| DF-01 | Sinh viên → PR-01 | `studentId`, `semester`, danh sách `courseId` | IF-01 | TC-01, TC-02 |
| DF-02 | PR-01 → Sinh viên | Xác nhận hoặc từ chối kèm lý do | IF-01 | TC-02 |
| DF-03 | Cán bộ Đào tạo → Academic | `Course`, `CoursePrerequisite` | IF-13 | TC-02 |
| DF-04 | Cán bộ Tài chính → Finance | `TuitionRate`, thao tác `PAID` giả lập | IF-12 | TC-05, TC-07 |
| DF-05 | PR-02 → broker | Envelope và payload `RegistrationConfirmed`, `RegistrationCancelled` | IF-02, EV-01, EV-02 | TC-01, TC-04 |
| DF-06 | Broker → PR-03 | Cùng nội dung DF-05 | IF-03 | TC-01, TC-09 |
| DF-07 | PR-04 → broker | Dữ liệu định dạng Finance | IF-04, TF-01, TF-02 | TC-01, TC-04 |
| DF-08 | Broker → PR-05 | Cùng nội dung DF-07 | IF-05 | TC-01, TC-06 |
| DF-09 | PR-07 → broker | Envelope và payload `ReceivableCreated` | IF-06, EV-03 | TC-01 |
| DF-10 | Broker → PR-08 | Cùng nội dung DF-09 | IF-07 | TC-01 |
| DF-11 | PR-08 → broker | Dữ liệu định dạng Notification | IF-07, TF-03 | TC-01 |
| DF-12 | Broker → PR-09 | Cùng nội dung DF-11 | IF-08 | TC-01, TC-08 |
| DF-13 | PR-09 → email sandbox | Thư thông báo | IF-16 | TC-01 |
| DF-14 | PR-10 → broker | Kết quả gửi | IF-09, EV-04, EV-05 | TC-01, TC-08 |
| DF-15 | PR-02 → broker | `StepLogged` của Academic | IF-10, EV-06 | TC-01 |
| DF-16 | PR-07 → broker | `StepLogged` của Finance | IF-10, EV-06 | TC-01 |
| DF-17 | Broker → PR-11 | `StepLogged`, `NotificationSent`, `NotificationFailed` | IF-10 | TC-01, TC-10 |
| DF-18 | Quản trị → PR-12, PR-13 | `transactionId`, yêu cầu phát lại | IF-11, IF-15 | TC-01, TC-06 |
| DF-19 | PR-12 → Quản trị | Danh sách chặng theo `loggedAt` | IF-11 | TC-01 |
| DF-20 | Academic → Notification | `studentId`, `fullName`, `email`, `phone` theo lô | IF-13, IF-14 | TC-08 |
| DF-21 | PR-01 → DS-01 | `Registration`, `RegistrationItem` | — | TC-01 |
| DF-22 | PR-01 → DS-02 | `Outbox` cùng transaction | — | TC-01 |
| DF-23 | DS-02 → PR-02 | Bản ghi `publishStatus` = `PENDING` | — | TC-06 |
| DF-24 | PR-03 → DS-09 | Message sai schema | — | TC-09 |
| DF-25 | PR-03 → PR-04 | Message đã kiểm tra | — | TC-01 |
| DF-26 | PR-05 → DS-04 | Tra `consumerName + eventId` | — | TC-03 |
| DF-27 | PR-05 → PR-06 | Sự kiện chưa áp dụng và không cũ | — | TC-03 |
| DF-28 | PR-06 → DS-03 | `Receivable`, `ReceivableItem` | — | TC-01, TC-04 |
| DF-29 | PR-06 → DS-04 | `ProcessedEvent` cùng transaction | — | TC-03 |
| DF-30 | PR-06 → PR-07 | Kết quả cần phát | — | TC-01 |
| DF-31 | PR-09 → DS-05 | Tra `RecipientContact`, `Template` | — | TC-08 |
| DF-32 | PR-09 → PR-10 | Kết quả lần gửi | — | TC-08 |
| DF-33 | PR-10 → DS-05 | `Notification` | — | TC-01 |
| DF-34 | PR-10 → DS-06 | `ProcessedEvent` | — | TC-03 |
| DF-35 | PR-11 → DS-07 | Bản ghi `TransactionLog` | — | TC-01 |
| DF-36 | DS-07 → PR-12 | Các chặng theo `transactionId` | — | TC-01 |
| DF-37 | Quản trị → PR-13 | Chọn message DLQ cần phát lại | IF-15 | TC-06, TC-07 |
| DF-38 | DS-09 → PR-13 | Message DLQ kèm lý do | IF-15 | TC-07 |
| DF-39 | PR-13 → DS-08 | Message nguyên bản giữ `eventId`, `transactionId` | IF-15 | TC-06, TC-07 |
| DF-40 | PR-05 → DS-09 | Message lỗi `BUSINESS` hoặc hết lượt retry | — | TC-07, TC-08 |

### 7.2. Bảng luồng đi từng trường dữ liệu (field-level lineage)

Mức nhạy cảm: **N** = nhạy cảm (họ tên, email, số điện thoại, nội dung thông báo), không bao giờ ghi vào log (BL-11); **K** = không nhạy cảm. Bảo mật truyền: *AMQP-auth* = người dùng AMQP riêng của từng dịch vụ theo SR-01 trong mạng nội bộ `si-net` (AMQPS bật bằng CFG-10); *REST-auth* = `X-API-Key` hoặc JWT theo vai trò (SR-02).

| Mã | Trường | Nguồn gốc | Điểm biến đổi | Đích | Nơi lưu | Sự kiện / IF | Bảo mật truyền | Nhạy cảm và log | DQ |
|---|---|---|---|---|---|---|---|---|---|
| FL-01 | `eventId` | Academic, `Outbox.eventId` | TF-04: giữ nguyên qua Integration Layer | Finance `ProcessedEvent.eventId`; Notification `Notification.sourceEventId`; Integration `TransactionLog.eventId` | `Outbox`, `ProcessedEvent`, `Notification`, `TransactionLog` | EV-01…EV-05, IF-02…IF-09 | AMQP-auth | K, được ghi | DQ-01, DQ-03 |
| FL-02 | `transactionId` | Academic, `Outbox.transactionId` | Không đổi | Mọi hệ thống: `ProcessedEvent`, `Notification`, `TransactionLog` | Như FL-01 | Mọi sự kiện, IF-11 | AMQP-auth, REST-auth | K, được ghi | DQ-01 |
| FL-03 | `type` (loại sự kiện) | Hệ thống phát | Không đổi | `TransactionLog.type` | `Outbox.type`, `TransactionLog` | EV-01…EV-06 | AMQP-auth | K, được ghi | DQ-01 |
| FL-04 | `version` | Hệ thống phát | Kiểm tra tại PR-03 | `Outbox.version`, quyết định chọn schema | `Outbox`, `TransactionLog` | EV-01…EV-06 | AMQP-auth | K, được ghi | DQ-01, DQ-02 |
| FL-05 | `timestamp` | Academic, `Outbox.timestamp` | TF-04: `timestamp` → `lastEventAt` khi áp dụng | Finance `Receivable.lastEventAt` | `Outbox`, `Receivable` | EV-01, EV-02 | AMQP-auth | K, được ghi | DQ-02, DQ-06 |
| FL-06 | `studentId` | Academic, `Student.studentId` | Không đổi (BL-10) | `Registration`, `Receivable.studentId`, `RecipientContact.studentId`, `Notification.studentId` | DS-01, DS-03, DS-05 | EV-01…EV-05, IF-01 | AMQP-auth, REST-auth | K, được ghi (BL-11) | DQ-02, DQ-03 |
| FL-07 | `semester` | Academic, `Registration.semester` | Không đổi (BL-09) | `Receivable.semester`, `TuitionRate.semester`, `Notification.semester` | DS-01, DS-03, DS-05 | EV-01…EV-05 | AMQP-auth | K, được ghi | DQ-02, DQ-03 |
| FL-08 | `courses[].courseId` | Academic, `Course.courseId` qua `RegistrationItem` | TF-01, TF-02: giữ nguyên | Finance `ReceivableItem.courseId` | DS-03 | EV-01, EV-02 | AMQP-auth | K, được ghi | DQ-02, DQ-03 |
| FL-09 | `courses[].credits` | Academic, `RegistrationItem.credits` | TF-01, TF-02: giữ nguyên (số nguyên dương) | Finance `ReceivableItem.credits` | DS-03 | EV-01, EV-02 | AMQP-auth | K, được ghi | DQ-02, DQ-04 |
| FL-10 | `courses[].type` ↔ `courseType` | Academic, `RegistrationItem.courseType` | TF-04: `type` → `courseType` | Finance `ReceivableItem.courseType`, khóa tra `TuitionRate` | DS-03 | EV-01, EV-02 | AMQP-auth | K, được ghi | DQ-02, DQ-05 |
| FL-11 | `unitPrice` | Finance, `TuitionRate.unitPrice` (CFG-01, CFG-02) | TF-01: tra theo `semester + courseType` tại Finance | `ReceivableItem.unitPrice` (giữ theo BR-11) | DS-03 | IF-12 | REST-auth | K, được ghi | DQ-05 |
| FL-12 | `amount` | Finance, tính `credits × unitPrice` | BR-01 | `ReceivableItem.amount` | DS-03 | — | — | K, được ghi | DQ-04 |
| FL-13 | `totalAmount` | Finance, Σ `amount` | BR-01 | `Receivable.totalAmount`; payload EV-03 | DS-03 | EV-03 | AMQP-auth | K, được ghi | DQ-04 |
| FL-14 | `currency` | Finance, hằng `VND` | Không đổi | `Receivable.currency`; payload EV-03 | DS-03 | EV-03 | AMQP-auth | K, được ghi | DQ-02 |
| FL-15 | `status` (khoản thu) | Finance, `Receivable.status` | TF-04: `UNPAID`, `CANCELLED`, `PAID` giữ nguyên tên | Payload EV-03; `Notification` dựng nội dung | DS-03 | EV-03 | AMQP-auth | K, được ghi | DQ-02 |
| FL-16 | `dueDate` | Finance, tạo theo BR-12 và CFG-03 | TF-03: định dạng `YYYY-MM-DD` | Payload EV-03; nội dung thông báo | DS-03 | EV-03 | AMQP-auth | K, được ghi | DQ-02 |
| FL-17 | `updatedAt` (thời điểm cập nhật số tiền) | Finance, `Receivable.lastEventAt` | TF-04: `lastEventAt` → `updatedAt` | Payload EV-03; nội dung thông báo (BL-19) | DS-03 | EV-03 | AMQP-auth | K, được ghi | DQ-06 |
| FL-18 | `receivableId` | Finance, `Receivable.receivableId` | Không đổi | Payload EV-03 | DS-03 | EV-03 | AMQP-auth | K, được ghi | DQ-03 |
| FL-19 | `changeType` | Finance, suy ra từ thay đổi khoản thu (`CREATED`, `UPDATED`, `REACTIVATED`, `CANCELLED`) | TF-03 chọn mẫu thông báo | Payload EV-03; `Template.templateCode` | DS-05 | EV-03 | AMQP-auth | K, được ghi | DQ-02 |
| FL-20 | `needsManualReview`, `manualReviewReason` | Finance, BR-07 | Không rời Finance | `Receivable` | DS-03 | — | — | K, được ghi | DQ-02 |
| FL-21 | `fullName`, `email`, `phone` | Academic, `Student` | Nạp theo lô, ghi đè theo `studentId` (BL-12) | Notification `RecipientContact` | DS-05 | DF-20, IF-13, IF-14 | REST-auth | **N**, không ghi log | DQ-08 |
| FL-22 | `content` (nội dung thông báo) | Notification, dựng từ `Template` và payload EV-03 | TF-03 | `Notification.content`; thư gửi qua IF-16 | DS-05 | IF-08, IF-16 | Mạng nội bộ | **N**, không ghi log | DQ-08 |
| FL-23 | `Notification.status` | Notification | Không đổi (`SENT`, `FAILED`) | Payload EV-04, EV-05; `TransactionLog.result` | DS-05, DS-07 | EV-04, EV-05 | AMQP-auth | K, được ghi | DQ-02 |
| FL-24 | `failureReason`, `errorCode`, `errorCategory` | Hệ thống gặp lỗi (ví dụ `MISSING_CONTACT`) | Không chứa dữ liệu nhạy cảm | `Notification.failureReason`, `TransactionLog` | DS-05, DS-07 | EV-05, IF-10 | AMQP-auth | K, được ghi sau khi loại trường nhạy cảm | DQ-08 |
| FL-25 | `attemptCount` | Consumer, header retry | Tăng 1 mỗi lần retry | `Notification.attemptCount`, `TransactionLog.attemptCount` | DS-05, DS-07 | MR-01 | AMQP-auth | K, được ghi | DQ-02 |
| FL-26 | `sentAt` | Notification | ISO-8601 UTC | `Notification.sentAt`; payload EV-04 | DS-05 | EV-04 | AMQP-auth | K, được ghi | DQ-02 |
| FL-27 | `notificationId` | Notification | Không đổi | Payload EV-04, EV-05 | DS-05 | EV-04, EV-05 | AMQP-auth | K, được ghi | DQ-03 |
| FL-28 | `consumerName`, `outcome`, `resultPublished` | Consumer | Ghi cùng transaction nghiệp vụ | `ProcessedEvent` | DS-04, DS-06 | BR-08, BL-17 | — | K, được ghi | DQ-03 |
| FL-29 | `step`, `result`, `loggedAt`, `sourceSystem` | Hệ thống ghi chặng | Danh mục chặng ở mục *Mã tham chiếu* | `TransactionLog` | DS-07 | EV-06, IF-10 | AMQP-auth | K, được ghi | DQ-07 |
| FL-30 | `publishStatus`, `publishedAt`, `attemptCount` (outbox) | Academic relay | Cập nhật sau khi broker xác nhận | `Outbox` | DS-02 | IF-02 | AMQP-auth | K, được ghi | DQ-02 |

Khóa liên kết: `studentId + semester` (FL-06, FL-07) nhận diện khoản thu; `transactionId` (FL-02) gom các chặng; `eventId` (FL-01) chống xử lý lặp. Ba khóa không thay thế nhau (Bước 2, mục *Ba khóa liên kết*).

### 7.3. Sơ đồ trình tự

Quy ước chung: mọi lỗi `TRANSIENT` được consumer chuyển sang `<queue>.retry.1/2/3` rồi ack message gốc; lỗi `BUSINESS` và hết lượt retry được chuyển sang `<queue>.dlq` kèm header `x-error-category`, `x-error-code`, `x-attempt`. Dữ liệu ví dụ: `SV001`, học kỳ `2026-1`, `IT101` (3 tín chỉ `THEORY`), `IT102` (2 tín chỉ `PRACTICE`), đơn giá CFG-01, CFG-02.

#### S-01 – Đăng ký thành công → khoản thu → thông báo `SENT`

Tiền điều kiện: sinh viên, học phần, đơn giá `2026-1` đã cấu hình; liên hệ đã nạp vào Notification. Test case: TC-01, TC-02.

```mermaid
sequenceDiagram
    actor SV as Sinh viên
    participant A as Academic API
    participant R as Outbox Relay
    participant B as RabbitMQ
    participant I as Integration Layer
    participant F as Finance
    participant N as Notification
    participant M as Email sandbox
    SV->>A: POST /registrations (IF-01) SV001, 2026-1, IT101, IT102
    A->>A: BR-10 đạt, ghi Registration và Outbox trong một transaction
    A-->>SV: 201 CONFIRMED kèm transactionId
    R->>A: Đọc Outbox PENDING bằng SKIP LOCKED
    R->>B: RegistrationConfirmed, key registration.confirmed (EV-01)
    B-->>R: publisher confirm
    R->>A: Outbox PUBLISHED
    R--)B: StepLogged OUTBOX_WRITTEN, PUBLISHED (EV-06)
    B->>I: il.registration.in (IF-03)
    I->>I: VALIDATED, TF-01 TRANSFORMED
    I->>B: finance.registration, FORWARDED (IF-04)
    B->>F: finance.registration.in (IF-05)
    F->>F: eventId chưa có, timestamp không cũ, tra đơn giá
    F->>F: Một transaction: Receivable UNPAID 2.800.000, dueDate, ProcessedEvent
    F->>B: ReceivableCreated, key receivable.created (EV-03)
    B-->>F: publisher confirm
    F->>F: resultPublished = true
    F--)B: StepLogged RECEIVABLE_APPLIED, RESULT_PUBLISHED
    F-->>B: ack finance.registration.in
    B->>I: il.receivable.in (IF-07)
    I->>I: TF-03 TRANSFORMED
    I->>B: notification.receivable, FORWARDED
    B->>N: notification.receivable.in (IF-08)
    N->>N: Tra RecipientContact và Template, dựng nội dung
    N->>M: Gửi thư (IF-16)
    N->>N: Notification SENT cùng ProcessedEvent
    N->>B: NotificationSent (EV-04)
    N-->>B: ack notification.receivable.in
    B->>I: il.notification.result.in
    I->>I: TransactionLog NOTIFICATION_SENT
```

Hậu điều kiện: `Registration` `CONFIRMED`; đúng một `Receivable` `UNPAID` 2.800.000 VND cho `SV001 + 2026-1` (3 × 500.000 + 2 × 650.000); `Notification` `SENT`; `TransactionLog` có đủ các chặng của `transactionId`.

#### S-02 – Hủy đăng ký

Tiền điều kiện: mọi học phần trong yêu cầu hủy đang `CONFIRMED`; khoản thu đã tồn tại. Test case: TC-04 (chưa thanh toán), TC-05 (đã thanh toán). Bước đi của sự kiện giống S-01; sơ đồ nhấn mạnh phần khác biệt.

```mermaid
sequenceDiagram
    actor SV as Sinh viên
    participant A as Academic API
    participant R as Outbox Relay
    participant B as RabbitMQ
    participant I as Integration Layer
    participant F as Finance
    participant N as Notification
    actor TC as Cán bộ Tài chính
    SV->>A: POST /registrations/cancel (IF-01) SV001, 2026-1, IT102
    alt Có item không ở trạng thái CONFIRMED
        A-->>SV: 409 từ chối trọn gói, không có Outbox
    else Mọi item đang CONFIRMED
        A->>A: Hủy item, cập nhật Registration, ghi Outbox trong một transaction
        A-->>SV: 200 đã hủy kèm transactionId
        R->>B: RegistrationCancelled, key registration.cancelled (EV-02) kèm snapshot còn lại
        B->>I: il.registration.in
        I->>I: VALIDATED, TF-02 TRANSFORMED
        I->>B: finance.registration, FORWARDED
        B->>F: finance.registration.in
        F->>F: Kiểm tra BR-08, BR-09 rồi đọc trạng thái Receivable
        alt Receivable là PAID
            F->>F: Giữ tiền và PAID, needsManualReview = true, ghi lý do
            F--)B: StepLogged RECEIVABLE_APPLIED, không phát ReceivableCreated
            F-->>TC: Khoản cần xử lý thủ công hiển thị trên IF-12
            Note over F,N: BR-05, BR-07: không gửi thông báo
        else Receivable là UNPAID
            alt Snapshot còn học phần
                F->>F: Tính lại theo snapshot, giữ unitPrice dòng cũ (BR-11), UNPAID
            else Snapshot rỗng
                F->>F: totalAmount = 0, CANCELLED
            end
            F->>B: ReceivableCreated, changeType UPDATED hoặc CANCELLED
            B->>I: il.receivable.in
            I->>B: notification.receivable, TF-03
            B->>N: notification.receivable.in
            N->>N: Dựng thông báo điều chỉnh, gửi, ghi SENT hoặc FAILED
        end
        F-->>B: ack finance.registration.in
    end
```

Hậu điều kiện: chưa thanh toán, khoản thu khớp snapshot còn lại (hủy `IT102` từ 4.300.000 còn 3.000.000, hủy hết còn 0 và `CANCELLED`), sinh viên nhận thông báo điều chỉnh; đã thanh toán, tiền và `PAID` giữ nguyên, `needsManualReview` = `true`, không có thông báo.

#### S-03 – Finance không phản hồi → giữ sự kiện → retry → khôi phục

Tiền điều kiện: sự kiện đã vào `finance.registration.in` hoặc Finance đang xử lý. Test case: TC-06.

```mermaid
sequenceDiagram
    participant A as Academic API
    participant B as RabbitMQ
    participant I as Integration Layer
    participant F as Finance
    actor QT as Quản trị tích hợp
    Note over F: Nhánh a - Finance ngừng
    A->>B: Academic vẫn xác nhận đăng ký, sự kiện tiếp tục được phát
    B->>I: il.registration.in
    I->>B: finance.registration, FORWARDED
    Note over B: Message ở trạng thái Ready trong finance.registration.in, không mất sự kiện
    F->>B: Finance khởi động lại, consumer nhận message
    F->>F: Áp dụng bình thường, RECEIVABLE_APPLIED, ack
    Note over F: Nhánh b - Finance chạy nhưng lỗi tạm thời
    B->>F: finance.registration.in
    F->>F: Lỗi TRANSIENT (hết thời gian CSDL hoặc broker)
    F->>B: Gửi vào retry.1 (5 giây), ghi RETRY attempt 1, ack bản gốc
    B->>F: Hết TTL, message quay lại finance.registration.in
    F->>F: Vẫn lỗi, retry.2 (30 giây) rồi retry.3 (120 giây)
    F->>B: Hết 3 lần thử lại, gửi vào finance.registration.in.dlq, ghi DLQ
    B-->>QT: Cảnh báo (CFG-05)
    QT->>I: Khôi phục Finance rồi POST /dlq/replay (IF-15)
    I->>B: Phát lại message nguyên bản, giữ eventId và transactionId, ghi REPLAYED
    B->>F: finance.registration.in
    F->>F: Áp dụng đúng một lần, RECEIVABLE_APPLIED
```

Hậu điều kiện: số sự kiện đã phát bằng số đã xử lý cộng số trong DLQ (NFR-03); retry đúng 3 lần với khoảng chờ 5, 30, 120 giây (MR-01, CFG-04); có cảnh báo khi vào DLQ (MR-04); đăng ký ở Academic không bị ảnh hưởng (IR-01).

#### S-04 – Sự kiện gửi trùng và sự kiện cũ

Tiền điều kiện: `eventId` đã có trong `ProcessedEvent` của Finance, hoặc sự kiện có `timestamp` nhỏ hơn `lastEventAt`. Test case: TC-03.

```mermaid
sequenceDiagram
    participant R as Outbox Relay
    participant B as RabbitMQ
    participant F as Finance
    participant I as Integration Layer
    R->>B: Phát lại evt-0001 (relay mất điện sau khi phát, trước khi đánh dấu PUBLISHED)
    B->>F: finance.registration.in, eventId evt-0001
    F->>F: Tra ProcessedEvent theo finance + evt-0001
    alt Đã có và resultPublished = true
        F--)B: StepLogged SKIPPED
        F-->>B: ack, không tạo Receivable mới
    else Đã có và resultPublished = false
        F->>B: Chỉ phát lại ReceivableCreated với eventId evt-0001-R
        F->>F: resultPublished = true, ack
    else Chưa có nhưng timestamp nhỏ hơn lastEventAt
        F--)B: StepLogged SKIPPED_STALE
        F-->>B: ack, không ghi đè dữ liệu mới
    else Chưa có và timestamp bằng lastEventAt nhưng khác eventId
        F->>B: Chuyển DLQ để kiểm tra (BR-09), errorCategory BUSINESS
    end
    Note over F,I: Khóa duy nhất studentId + semester chặn tạo trùng kể cả khi xử lý song song (BR-02)
```

Hậu điều kiện: chỉ có một `Receivable` cho `SV001 + 2026-1`; không có dữ liệu cũ ghi đè dữ liệu mới; log có `SKIPPED` hoặc `SKIPPED_STALE`.

#### S-05 – Payload sai schema và học phần thiếu đơn giá

Tiền điều kiện: (a) message có thiếu trường, sai kiểu, sai phiên bản hoặc thiếu `transactionId`; (b) không có `TuitionRate` hiệu lực cho `2026-1 + PRACTICE`. Test case: TC-09 (a), TC-07 (b).

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant I as Integration Layer
    participant F as Finance
    participant N as Notification
    actor TC as Cán bộ Tài chính
    actor QT as Quản trị tích hợp
    Note over I: Nhánh a - sai hợp đồng dữ liệu
    B->>I: il.registration.in
    I->>I: Kiểm tra JSON Schema và version thất bại
    I->>B: Gửi il.registration.in.dlq (BUSINESS, errorCode SCHEMA_INVALID), log REJECTED đã loại dữ liệu nhạy cảm
    B-->>QT: Cảnh báo, không có gì tới Finance
    Note over F: Nhánh b - thiếu đơn giá
    B->>F: finance.registration.in
    F->>F: Tra TuitionRate 2026-1 PRACTICE không có
    F->>B: Gửi finance.registration.in.dlq ngay (BUSINESS, errorCode MISSING_RATE), không retry
    F->>F: Không ghi, không sửa Receivable
    B-->>QT: Cảnh báo
    Note over N: Không có ReceivableCreated nên Notification không gửi gì (BR-05)
    TC->>F: Cấu hình TuitionRate PRACTICE (IF-12)
    QT->>I: POST /dlq/replay (IF-15)
    I->>B: Phát lại nguyên bản, ghi REPLAYED
    B->>F: finance.registration.in
    F->>F: Áp dụng thành công, RECEIVABLE_APPLIED
```

Hậu điều kiện: nhánh a, message nằm trong DLQ, không tới Finance, log không có họ tên, email, số điện thoại (SR-03); nhánh b, `Receivable` không đổi, không có thông báo, phát lại sau khi cấu hình đơn giá thành công.

#### S-06 – Notification lỗi, khoản thu giữ nguyên

Tiền điều kiện: `Receivable` đã lưu và `ReceivableCreated` đã phát. Test case: TC-08.

```mermaid
sequenceDiagram
    participant B as RabbitMQ
    participant N as Notification
    participant M as Email sandbox
    participant I as Integration Layer
    actor QT as Quản trị tích hợp
    B->>N: notification.receivable.in
    alt Không có RecipientContact với email hợp lệ
        N->>N: Notification FAILED, failureReason MISSING_CONTACT
        N->>B: NotificationFailed (EV-05), gửi notification.receivable.in.dlq ngay, BUSINESS
        QT->>N: Sửa tại Academic, nạp lại liên hệ (IF-13, IF-14)
        QT->>I: POST /dlq/replay, kiểm tra BL-19 trước khi phát lại
        I->>B: Phát lại nguyên bản
        B->>N: Dùng lại Notification theo sourceEventId, gửi, ghi SENT
    else Có liên hệ
        N->>M: Gửi thư
        alt Sandbox lỗi tạm thời hoặc dịch vụ ngừng
            M-->>N: Lỗi
            N->>N: Notification FAILED, attemptCount tăng
            N->>B: retry.1 (5 giây), rồi retry.2 (30 giây), retry.3 (120 giây)
            N->>M: Gửi lại thành công
            N->>N: Notification SENT, ProcessedEvent
            N->>B: NotificationSent (EV-04)
        else Hết lượt retry
            N->>B: Gửi notification.receivable.in.dlq, cảnh báo
        end
    end
    Note over N: Receivable ở Finance giữ nguyên trong mọi nhánh
```

Hậu điều kiện: khoản thu không đổi; `Notification` `FAILED` rồi `SENT` sau khi phục hồi hoặc phát lại; message nằm trong DLQ khi hết lượt hoặc lỗi `BUSINESS`.

### 7.4. Cơ chế outbox và theo dõi đầu cuối

**Sơ đồ outbox**

```mermaid
sequenceDiagram
    participant API as Academic API
    participant DB as CSDL Academic
    participant R as Outbox Relay
    participant B as RabbitMQ
    API->>DB: BEGIN
    API->>DB: Ghi Registration và RegistrationItem
    API->>DB: Ghi Outbox publishStatus PENDING
    API->>DB: COMMIT
    loop Mỗi OUTBOX_POLL_MS (CFG-11)
        R->>DB: SELECT PENDING ORDER BY timestamp LIMIT OUTBOX_BATCH FOR UPDATE SKIP LOCKED
        R->>B: Publish persistent, mandatory, chờ publisher confirm
        alt Broker xác nhận
            R->>DB: UPDATE publishStatus PUBLISHED, publishedAt
        else Broker lỗi hoặc hết thời gian chờ (CFG-13)
            R->>DB: attemptCount tăng, giữ PENDING, chờ chu kỳ sau
        end
    end
    Note over API,R: Relay lỗi sau khi phát và trước khi cập nhật thì lần sau phát lại cùng eventId, consumer bỏ qua nhờ ProcessedEvent (S-04)
```

Quy tắc outbox: `Outbox` luôn ghi cùng transaction với `Registration` (FR-02); rollback thì không có bản ghi; thứ tự phát theo `timestamp` tăng dần trong cùng `studentId + semester` (BL-16); relay có thể chạy nhiều instance nhờ `SKIP LOCKED`; khi broker ngừng, API Academic vẫn xác nhận đăng ký (IR-01).

**Quy tắc sinh và lan truyền `transactionId` và `eventId`**

| Quy tắc | Nội dung |
|---|---|
| Sinh `transactionId` | Academic sinh theo mẫu `trx-YYYYMMDD-NNNN` trong cùng transaction đăng ký hoặc hủy; mỗi lần đăng ký hoặc hủy là một giao dịch mới |
| Sinh `eventId` | Hệ thống phát sinh: Academic `evt-NNNN`; Finance và Notification suy ra từ `eventId` nguồn (BL-17) |
| `eventId` kết quả Finance | `<eventId nguồn>-R`, ví dụ `evt-0001-R` |
| `eventId` kết quả Notification | `<eventId nguồn>-N`, ví dụ `evt-0001-N` |
| Integration Layer | Giữ nguyên `eventId`, `transactionId`, `timestamp`; chỉ đổi cấu trúc `payload` (TF-01…TF-04) |
| HTTP | Header `X-Transaction-Id` ở IF-01 trả về `transactionId`; IF-11 nhận `transactionId` ở đường dẫn |
| Log | Mọi dòng log có `transactionId`, `eventId`, `step`; không có họ tên, email, số điện thoại, nội dung thông báo (SR-03, BL-11) |
| Thiếu `transactionId` | Từ chối ở PR-03, DLQ ngay (IR-04) |
| Phát lại | Giữ nguyên `eventId`, `transactionId`; ghi `REPLAYED` (FR-08) |

**Mô hình bảng giao dịch phục vụ trang tra cứu (FR-05)**

Dùng `TransactionLog` (Bước 2): chỉ ghi thêm; chỉ mục `(transactionId, loggedAt)`; cột `step`, `result` (`OK`, `ERROR`, `SKIPPED`), `errorCategory` (`TRANSIENT`, `BUSINESS`), `errorCode`, `attemptCount`. Trạng thái tổng hợp của giao dịch suy ra từ chặng mới nhất:

| Trạng thái hiển thị | Điều kiện |
|---|---|
| `ACCEPTED` | Có `OUTBOX_WRITTEN`, chưa có `RECEIVABLE_APPLIED` |
| `APPLIED` | Có `RECEIVABLE_APPLIED`, chưa có kết quả thông báo |
| `NOTIFIED` | Có `NOTIFICATION_SENT` |
| `NOTIFICATION_FAILED` | Có `NOTIFICATION_FAILED`, chưa có `NOTIFICATION_SENT` |
| `IN_DLQ` | Có `DLQ` hoặc `REJECTED`, chưa có `REPLAYED` |
| `MANUAL_REVIEW` | `RECEIVABLE_APPLIED` có `result` = `SKIPPED` do BR-07 |

Trang tra cứu (IF-11) nhận `transactionId`, hiển thị toàn bộ dòng theo `loggedAt` tăng dần với `step`, `sourceSystem`, `result`, `errorCode` (nếu lỗi) và trạng thái tổng hợp.

**Ví dụ truy vết trọn vẹn một `transactionId`**

Giao dịch `trx-20261126-0001`: `SV001` đăng ký `IT101` (3 tín chỉ `THEORY`) và `IT102` (2 tín chỉ `PRACTICE`) học kỳ `2026-1`, `eventId` nguồn `evt-0001`, `timestamp` `2026-11-26T09:30:00Z`. Khoản thu tạo ngày 2026-11-26 (UTC+07:00) nên `dueDate` = 2026-12-11 (CFG-03). Cột thời điểm là giá trị minh họa cho định dạng hiển thị.

| # | `loggedAt` (UTC) | Hệ thống | `step` | `result` | `eventId` | Dữ liệu chính |
|---|---|---|---|---|---|---|
| 1 | 2026-11-26T09:30:00.000Z | Academic | `OUTBOX_WRITTEN` | OK | evt-0001 | `Registration` `CONFIRMED`, 2 item |
| 2 | 2026-11-26T09:30:00.210Z | Academic | `PUBLISHED` | OK | evt-0001 | EV-01 được broker xác nhận |
| 3 | 2026-11-26T09:30:00.235Z | Integration Layer | `VALIDATED` | OK | evt-0001 | schema `1.0` |
| 4 | 2026-11-26T09:30:00.242Z | Integration Layer | `TRANSFORMED` | OK | evt-0001 | TF-01 |
| 5 | 2026-11-26T09:30:00.250Z | Integration Layer | `FORWARDED` | OK | evt-0001 | `finance.registration` |
| 6 | 2026-11-26T09:30:00.410Z | Finance | `RECEIVABLE_APPLIED` | OK | evt-0001 | `totalAmount` 2.800.000, `UNPAID` |
| 7 | 2026-11-26T09:30:00.425Z | Finance | `RESULT_PUBLISHED` | OK | evt-0001-R | EV-03, `changeType` `CREATED` |
| 8 | 2026-11-26T09:30:00.452Z | Integration Layer | `TRANSFORMED` | OK | evt-0001-R | TF-03 |
| 9 | 2026-11-26T09:30:00.460Z | Integration Layer | `FORWARDED` | OK | evt-0001-R | `notification.receivable` |
| 10 | 2026-11-26T09:30:00.690Z | Notification | `NOTIFICATION_SENT` | OK | evt-0001-N | `Notification` `SENT`, kênh `EMAIL_SANDBOX` |

Độ trễ đo theo CFG-08: dòng 6 trừ `timestamp` gốc = 410 ms, nhỏ hơn 1 giây (NFR-01). Ba hệ thống cùng xuất hiện dưới một `transactionId`, và không dòng nào chứa họ tên, email hay số điện thoại.

### 7.5. Bảng luồng dữ liệu tổng hợp theo sự kiện

| Sự kiện | Nguồn | Hàng đợi (consumer) | Dữ liệu ghi nhận khi xử lý | Trạng thái giao dịch sau khi xử lý |
|---|---|---|---|---|
| EV-01 `RegistrationConfirmed` | Academic (relay) | `il.registration.in` (Integration Layer) rồi `finance.registration.in` (Finance) | `Outbox` `PUBLISHED`; `TransactionLog`; `Receivable`, `ReceivableItem`, `ProcessedEvent` | `APPLIED` |
| EV-02 `RegistrationCancelled` | Academic (relay) | `il.registration.in` rồi `finance.registration.in` | Như EV-01; khoản `PAID` chỉ bật `needsManualReview` | `APPLIED` hoặc `MANUAL_REVIEW` |
| EV-03 `ReceivableCreated` | Finance | `il.receivable.in` (Integration Layer) rồi `notification.receivable.in` (Notification) | `ProcessedEvent` `resultPublished` = true; `Notification`; `ProcessedEvent` Notification | `APPLIED`, rồi `NOTIFIED` hoặc `NOTIFICATION_FAILED` |
| EV-04 `NotificationSent` | Notification | `il.notification.result.in` (Integration Layer) | `TransactionLog` `NOTIFICATION_SENT` | `NOTIFIED` |
| EV-05 `NotificationFailed` | Notification | `il.notification.result.in` | `TransactionLog` `NOTIFICATION_FAILED`, `errorCode` | `NOTIFICATION_FAILED` hoặc `IN_DLQ` |
| EV-06 `StepLogged` | Academic, Finance | `il.log.in` (Integration Layer) | `TransactionLog` theo danh mục chặng | Cập nhật theo chặng mới nhất |

## Bước 8 – Applying Technology

### 8.1. So sánh phương án kiến trúc

Thang điểm 1–5 (5 là đáp ứng tốt nhất; với "độ phức tạp vận hành", 5 là đơn giản nhất). Điểm có trọng số = Σ (trọng số × điểm) / 100.

| Tiêu chí | Yêu cầu | Trọng số | Point-to-Point | API đồng bộ | Event-driven + Broker | Middleware / Integration Layer | **Lai: Event-driven + Broker + Integration Layer** |
|---|---|---|---|---|---|---|---|
| Chịu lỗi, không mất sự kiện | NFR-03 | 20 | 2 | 1 | 5 | 2 | **5** |
| Tách rời, giao tiếp bất đồng bộ | IR-01 | 15 | 2 | 1 | 5 | 2 | **5** |
| Giám sát tập trung theo `transactionId` | MR-03 | 10 | 1 | 2 | 3 | 5 | **5** |
| Hợp đồng dữ liệu và biến đổi | IR-02, IR-03 | 10 | 2 | 2 | 3 | 5 | **5** |
| Hiệu năng và chịu tải | NFR-01, NFR-02 | 10 | 4 | 3 | 4 | 3 | **4** |
| Độ phức tạp vận hành | Phạm vi BTL | 15 | 5 | 5 | 3 | 3 | **3** |
| Khả thi demo bằng Docker Compose | Mục tiêu demo | 20 | 4 | 5 | 4 | 4 | **4** |
| **Điểm có trọng số** | | 100 | 2,95 | 2,80 | 4,00 | 3,25 | **4,40** |

**Kết luận:** chọn phương án lai (4,40). Academic, Finance, Notification phát và nhận sự kiện qua RabbitMQ; Integration Layer đặt giữa các hệ thống để kiểm tra schema, biến đổi, định tuyến và ghi nhật ký tập trung.

| Phương án | Lý do loại hoặc giới hạn dùng |
|---|---|
| Point-to-Point | Mỗi cặp hệ thống một kết nối riêng, biến đổi và giám sát nằm rải rác; không đáp ứng MR-03 và IR-03 |
| API đồng bộ | Đích ngừng thì luồng đứng, vi phạm NFR-03 và IR-01; chỉ dùng cho tra cứu (IF-11) và cấu hình (IF-12, IF-13) |
| Event-driven + Broker không có Integration Layer | Không có điểm tập trung kiểm tra hợp đồng và biến đổi (IR-02, IR-03), log rời rạc |
| Middleware / Integration Layer đồng bộ | Đích ngừng thì luồng đứng; Integration Layer thành điểm lỗi duy nhất |

**Đánh đổi:** thêm hai thành phần phải vận hành (broker và Integration Layer). Rủi ro điểm lỗi duy nhất ở Integration Layer được giảm bằng việc nó không giữ trạng thái nghiệp vụ, có thể chạy nhiều instance và nhận message qua queue bền vững.

### 8.2. Lựa chọn công nghệ

| Thành phần | Công nghệ và phiên bản | Lý do | Yêu cầu | Phương án bị loại |
|---|---|---|---|---|
| Ngôn ngữ, runtime | Python 3.12 | Một ngôn ngữ cho cả bốn dịch vụ, thư viện AMQP và kiểm tra schema đầy đủ | — | Java, Node.js: tăng chi phí học và cấu hình cho nhóm |
| Web framework | FastAPI 0.115, Uvicorn 0.30 | Sinh OpenAPI và Swagger tự động (Bước 4), validate bằng Pydantic | FR-05, FR-07, IF-01…IF-15 | Flask: không sinh OpenAPI sẵn |
| Message broker | RabbitMQ 3.13 (management) | Queue bền vững, publisher confirm, TTL và dead-letter cho retry và DLQ, quorum queue | IR-01, NFR-03, MR-01, MR-02 | **Kafka**: cụm nhiều thành phần, nặng cho phạm vi BTL; không có retry theo độ trễ sẵn |
| Thư viện AMQP | aio-pika 9.4 | Bất đồng bộ, publisher confirm, kết nối tự phục hồi | IR-01, NFR-02 | pika đồng bộ: khó chịu tải 500 đồng thời |
| CSDL | PostgreSQL 16, một instance, bốn database và bốn role riêng | Ràng buộc unique, `SELECT … FOR UPDATE SKIP LOCKED` cho outbox, giao dịch ACID | DR-01, DR-03, FR-02 | SQLite: không chịu ghi đồng thời, khó tách quyền; cụm Postgres riêng mỗi hệ thống: tốn tài nguyên demo |
| ORM, truy cập dữ liệu | SQLAlchemy 2.0 (async), psycopg 3.2 | Giao dịch tường minh, ánh xạ ERD | DR-01 | Django ORM: kéo theo framework thứ hai |
| Khởi tạo lược đồ | SQLAlchemy `create_all` khi khởi động dịch vụ | Tạo bảng theo ERD Bước 2 từ mô hình ORM, đủ cho môi trường demo một phiên bản lược đồ | DR-02 | Alembic: cần khi có nhiều phiên bản lược đồ, ngoài phạm vi demo |
| Kiểm tra schema | jsonschema 4.23 (draft 2020-12) và Pydantic 2.9 | Dùng đúng JSON Schema của từng sự kiện tại Integration Layer | IR-02, DQ-01, DQ-02 | Chỉ dùng Pydantic: không kiểm tra được phiên bản schema độc lập |
| Xác thực | PyJWT 2.9 (HS256) cho vai trò; `X-API-Key` cho dịch vụ | API key/token, vai trò giả lập, không SSO thật | SR-01, SR-02 | OAuth2/SSO thật: ngoài phạm vi |
| Log, truy vết | structlog 24 (JSON), bảng `TransactionLog` | Log có cấu trúc, gắn `transactionId`, bộ lọc loại trường nhạy cảm | MR-03, SR-03 | ELK, Jaeger: thêm nền tảng ngoài stack (R-05) |
| Kênh thông báo | Mailpit v1.21 (SMTP sandbox) | Nhận thư mô phỏng, có giao diện xem thư | CFG-06, FR-04 | SMTP, SMS thật: ngoài phạm vi |
| Kiểm thử | pytest 8, pytest-asyncio, httpx, aiosqlite | Chạy mã consumer, retry, DLQ thật trên broker giả (`tests/harness.py`) và SQLite; không cần Docker | TC-01…TC-09 | testcontainers với RabbitMQ, PostgreSQL thật: chưa thực hiện; TC-10 (tải) chưa có |
| Đóng gói, chạy | Docker Engine 27, Docker Compose v2 | Cả hệ thống lên bằng một lệnh | Mục tiêu demo | **Kubernetes**: bộ điều phối cụm vượt xa nhu cầu một máy demo |

### 8.3. Sơ đồ kiến trúc tổng thể

```mermaid
flowchart LR
    subgraph CLIENT["Vùng người dùng"]
        SV["Sinh viên"]
        STAFF["Cán bộ Đào tạo, Tài chính"]
        ADM["Quản trị tích hợp"]
    end
    subgraph APP["Vùng dịch vụ (mạng si-net)"]
        A["Academic API :8001"]
        R["Academic Outbox Relay"]
        I["Integration Layer :8004"]
        F["Finance :8002"]
        N["Notification :8003"]
    end
    subgraph MSG["Vùng hạ tầng"]
        B[("RabbitMQ :5672")]
        PG[("PostgreSQL :5432")]
        MAIL["Mailpit :1025"]
    end
    subgraph DBS["Database trong PostgreSQL"]
        DA[("academic")]
        DF[("finance")]
        DN[("notification")]
        DI[("integration")]
    end
    SV -->|"IF-01 REST, JWT"| A
    STAFF -->|"IF-12, IF-13 REST, JWT"| A
    STAFF -->|"IF-12 REST, JWT"| F
    ADM -->|"IF-11, IF-15 REST, JWT"| I
    A --- DA
    R --- DA
    F --- DF
    N --- DN
    I --- DI
    DA & DF & DN & DI --- PG
    R -->|"IF-02 EV-01, EV-02"| B
    B -->|"IF-03"| I
    I -->|"IF-04 TF-01, TF-02"| B
    B -->|"IF-05"| F
    F -->|"IF-06 EV-03"| B
    B -->|"IF-07 TF-03"| I
    I -->|"IF-07"| B
    B -->|"IF-08"| N
    N -->|"IF-09 EV-04, EV-05"| B
    A & F -->|"IF-10 EV-06"| B
    N -->|"IF-16 SMTP"| MAIL
```

**Lý do chọn event-driven.** Đăng ký học phần diễn ra tập trung trong vài ngày, nên tải tăng đột biến và Finance hoặc Notification có thể chậm hoặc ngừng. Giao tiếp qua queue bền vững giúp Academic tiếp tục xác nhận đăng ký khi đích ngừng, sự kiện chờ trong queue (NFR-03, IR-01); retry và DLQ cho phép phân loại lỗi tạm thời và lỗi nghiệp vụ (MR-01, MR-02); outbox bảo đảm không có đăng ký nào lưu xong mà thiếu sự kiện (FR-02). Integration Layer gom kiểm tra schema, biến đổi và nhật ký vào một chỗ (IR-02, IR-03, MR-03).

**Ranh giới tin cậy.** Chỉ các cổng 8001–8004, 15672 và 8025 được publish ra máy chủ để demo; PostgreSQL và cổng AMQP chỉ truy cập được trong `si-net`. Mỗi dịch vụ có một role PostgreSQL và một user AMQP riêng với quyền tối thiểu (SR-01, DR-01).

### 8.4. Sơ đồ thành phần

```mermaid
flowchart TB
    subgraph ACAD["academic (API và relay)"]
        A1["api: routers IF-01, IF-13"]
        A2["service: BR-10, giữ chỗ nguyên tử"]
        A3["repository: Registration, Outbox"]
        A4["outbox_relay: PR-02, IF-02"]
        A5["step_logger: EV-06"]
    end
    subgraph INTG["integration"]
        I1["consumer: il.registration.in IF-03"]
        I2["validator: JSON Schema, PR-03"]
        I3["transformer: TF-01 đến TF-04"]
        I4["router và publisher: IF-04, IF-07"]
        I5["consumer: il.receivable.in IF-07"]
        I6["consumer: il.notification.result.in, il.log.in"]
        I7["log_repository: TransactionLog"]
        I8["api: IF-11 tra cứu, IF-15 DLQ"]
    end
    subgraph FIN["finance"]
        F1["consumer: finance.registration.in IF-05"]
        F2["idempotency: ProcessedEvent, BR-08, BR-09"]
        F3["tuition: BR-01, BR-03, BR-04, BR-06, BR-07, BR-11, BR-12"]
        F4["repository: Receivable, TuitionRate"]
        F5["publisher: EV-03, EV-06 IF-06"]
        F6["api: IF-12"]
    end
    subgraph NOTI["notification"]
        N1["consumer: notification.receivable.in IF-08"]
        N2["recipient_resolver: RecipientContact, BR-13"]
        N3["renderer: Template"]
        N4["sender: EMAIL_SANDBOX IF-16"]
        N5["publisher: EV-04, EV-05 IF-09"]
        N6["api: IF-14 nạp liên hệ"]
    end
    subgraph MQ["RabbitMQ"]
        Q1[["il.registration.in"]]
        Q2[["finance.registration.in"]]
        Q3[["il.receivable.in"]]
        Q4[["notification.receivable.in"]]
        Q5[["il.notification.result.in"]]
        Q6[["il.log.in"]]
        DLQ[["*.dlq và *.retry.1/2/3"]]
    end
    A1 --> A2 --> A3
    A3 --> A4
    A4 -->|"EV-01, EV-02"| Q1
    A5 -->|"EV-06"| Q6
    Q1 --> I1 --> I2 --> I3 --> I4
    I4 -->|"IF-04"| Q2
    Q2 --> F1 --> F2 --> F3 --> F4
    F3 --> F5
    F5 -->|"EV-03"| Q3
    F5 -->|"EV-06"| Q6
    Q3 --> I5 --> I3
    I4 -->|"IF-07"| Q4
    Q4 --> N1 --> N2 --> N3 --> N4
    N4 --> N5
    N5 -->|"EV-04, EV-05"| Q5
    Q5 --> I6
    Q6 --> I6
    I6 --> I7
    I8 --> I7
    I1 -.->|"lỗi"| DLQ
    F1 -.->|"lỗi"| DLQ
    N1 -.->|"lỗi"| DLQ
    I8 -.->|"phát lại"| DLQ
```

| Thành phần | Trách nhiệm | Giao diện / sự kiện | Yêu cầu |
|---|---|---|---|
| `academic/api` | Nhận đăng ký, hủy, cấu hình học phần, xuất liên hệ | IF-01, IF-13 | FR-01, FR-06, FR-07 |
| `academic/outbox_relay` | Phát `Outbox` `PENDING` lên broker | IF-02, EV-01, EV-02 | FR-02, NFR-03 |
| `integration/validator` | Kiểm tra `version`, JSON Schema, `transactionId` | IF-03 | IR-02, IR-04 |
| `integration/transformer` | Thực hiện TF-01…TF-04 | IF-04, IF-07 | IR-03 |
| `integration/api` | Tra cứu giao dịch, xem và phát lại DLQ | IF-11, IF-15 | FR-05, FR-08 |
| `finance/idempotency` | Tra `ProcessedEvent`, so `timestamp` với `lastEventAt` | IF-05 | BR-08, BR-09 |
| `finance/tuition` | Tính học phí, cập nhật khoản thu, đặt hạn nộp | IF-05, IF-06 | FR-03, FR-06 |
| `notification/recipient_resolver` | Tra liên hệ, phát hiện thiếu email | IF-08 | FR-04, BR-13 |
| `notification/sender` | Gửi thư qua `EMAIL_SANDBOX` | IF-16 | FR-04, CFG-06 |

### 8.5. Sơ đồ triển khai và đặc tả Docker Compose

```mermaid
flowchart TB
    subgraph HOST["Máy chủ demo (Docker Engine 27)"]
        subgraph NET["Mạng bridge si-net"]
            PG["postgres :5432 (nội bộ)"]
            RMQ["rabbitmq :5672 nội bộ, :15672 publish"]
            INIT["broker-init (chạy một lần)"]
            MAIL["mailpit :1025 nội bộ, :8025 publish"]
            ACA["academic-api :8001"]
            REL["academic-relay"]
            INT["integration-svc :8004"]
            FIN["finance-svc :8002"]
            NOT["notification-svc :8003"]
            SEED["seed (chạy một lần)"]
        end
        V1[("volume pgdata")]
        V2[("volume rabbitmqdata")]
    end
    PG --- V1
    RMQ --- V2
    RMQ --> INIT
    INIT --> ACA & INT & FIN & NOT
    PG --> ACA & INT & FIN & NOT
    ACA --> REL
    ACA & FIN & NOT & INT --> SEED
```

| Container | Image / build | Cổng ra máy chủ | Volume | Biến môi trường chính (CFG) | Healthcheck | Khởi động sau |
|---|---|---|---|---|---|---|
| `postgres` | `postgres:16-alpine` | — | `pgdata`, `init.sh` | `DB_PASSWORD_*` | `pg_isready` | — |
| `rabbitmq` | `rabbitmq:3.13-management-alpine` | 15672 | `rabbitmqdata` | `RABBITMQ_ADMIN_PASSWORD` | `rabbitmq-diagnostics -q ping` | — |
| `broker-init` | `./infra/broker-init` | — | `topology.json` | `AMQP_PASSWORD_*` | Thoát mã 0 | `rabbitmq` healthy |
| `mailpit` | `axllent/mailpit:v1.21` | 8025 | — | — | — | — |
| `academic-api` | `./services/academic` | 8001 | — | `PREFETCH`, `DB_STATEMENT_TIMEOUT_MS` (CFG-12, CFG-13) | `GET /health` | `postgres` healthy, `broker-init` hoàn tất |
| `academic-relay` | `./services/academic` | — | — | `OUTBOX_POLL_MS`, `OUTBOX_BATCH` (CFG-11), `AMQP_CONFIRM_TIMEOUT_S` | — | `academic-api` healthy |
| `integration-svc` | `./services/integration` | 8004 | — | `ALERT_*` (CFG-05), `RETRY_*` (CFG-04) | `GET /health` | `postgres` healthy, `broker-init` hoàn tất |
| `finance-svc` | `./services/finance` | 8002 | — | `DUE_DAYS` (CFG-03), `RETRY_*` | `GET /health` | `postgres` healthy, `broker-init` hoàn tất |
| `notification-svc` | `./services/notification` | 8003 | — | `NOTIFY_CHANNEL` (CFG-06), `RETRY_*` | `GET /health` | `postgres` healthy, `broker-init` hoàn tất, `mailpit` |
| `seed` | `./scripts/seed` | — | — | `SEED_RATE_THEORY` (CFG-01), `SEED_RATE_PRACTICE` (CFG-02), `SEED_SEMESTER` | Thoát mã 0 | Cả bốn dịch vụ healthy |

**Biến cấu hình bí mật** (sinh bởi `scripts/init-env.sh` vào `.env`, không đưa vào mã nguồn theo SR-01): `POSTGRES_PASSWORD`, `DB_PASSWORD_ACADEMIC`, `DB_PASSWORD_FINANCE`, `DB_PASSWORD_NOTIFICATION`, `DB_PASSWORD_INTEGRATION`, `RABBITMQ_ADMIN_PASSWORD`, `AMQP_PASSWORD_ACADEMIC`, `AMQP_PASSWORD_INTEGRATION`, `AMQP_PASSWORD_FINANCE`, `AMQP_PASSWORD_NOTIFICATION`, `JWT_SECRET`, `API_KEY_SERVICE`.

**`docker-compose.yml`**

```yaml
name: si-tuition

x-service-env: &service-env
  AMQP_HOST: rabbitmq
  AMQP_PORT: "5672"
  AMQP_TLS: ${AMQP_TLS:-false}
  PREFETCH: ${PREFETCH:-20}
  RETRY_MAX: ${RETRY_MAX:-3}
  RETRY_DELAYS_MS: ${RETRY_DELAYS_MS:-5000,30000,120000}
  HTTP_TIMEOUT_S: ${HTTP_TIMEOUT_S:-3}
  DB_STATEMENT_TIMEOUT_MS: ${DB_STATEMENT_TIMEOUT_MS:-2000}
  AMQP_CONFIRM_TIMEOUT_S: ${AMQP_CONFIRM_TIMEOUT_S:-5}
  SHUTDOWN_GRACE_S: ${SHUTDOWN_GRACE_S:-30}
  JWT_SECRET: ${JWT_SECRET:?run make init-env}
  API_KEY_SERVICE: ${API_KEY_SERVICE:?run make init-env}
  TZ: UTC

x-healthcheck-http: &hc-http
  interval: 10s
  timeout: 3s
  retries: 6
  start_period: 15s

services:
  postgres:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD:?run make init-env}
      DB_PASSWORD_ACADEMIC: ${DB_PASSWORD_ACADEMIC:?run make init-env}
      DB_PASSWORD_FINANCE: ${DB_PASSWORD_FINANCE:?run make init-env}
      DB_PASSWORD_NOTIFICATION: ${DB_PASSWORD_NOTIFICATION:?run make init-env}
      DB_PASSWORD_INTEGRATION: ${DB_PASSWORD_INTEGRATION:?run make init-env}
    volumes:
      - pgdata:/var/lib/postgresql/data
      - ./infra/postgres/init.sh:/docker-entrypoint-initdb.d/init.sh:ro
    networks: [si-net]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
      timeout: 3s
      retries: 10

  rabbitmq:
    image: rabbitmq:3.13-management-alpine
    hostname: rabbitmq
    environment:
      RABBITMQ_DEFAULT_USER: admin
      RABBITMQ_DEFAULT_PASS: ${RABBITMQ_ADMIN_PASSWORD:?run make init-env}
    ports:
      - "15672:15672"
    volumes:
      - rabbitmqdata:/var/lib/rabbitmq
    networks: [si-net]
    healthcheck:
      test: ["CMD", "rabbitmq-diagnostics", "-q", "ping"]
      interval: 10s
      timeout: 5s
      retries: 10
      start_period: 20s

  broker-init:
    build: ./infra/broker-init
    restart: "no"
    environment:
      RABBITMQ_API: http://rabbitmq:15672/api
      RABBITMQ_ADMIN_USER: admin
      RABBITMQ_ADMIN_PASSWORD: ${RABBITMQ_ADMIN_PASSWORD:?run make init-env}
      AMQP_PASSWORD_ACADEMIC: ${AMQP_PASSWORD_ACADEMIC:?run make init-env}
      AMQP_PASSWORD_INTEGRATION: ${AMQP_PASSWORD_INTEGRATION:?run make init-env}
      AMQP_PASSWORD_FINANCE: ${AMQP_PASSWORD_FINANCE:?run make init-env}
      AMQP_PASSWORD_NOTIFICATION: ${AMQP_PASSWORD_NOTIFICATION:?run make init-env}
    volumes:
      - ./infra/rabbitmq/topology.json:/app/topology.json:ro
    depends_on:
      rabbitmq:
        condition: service_healthy
    networks: [si-net]

  mailpit:
    image: axllent/mailpit:v1.21
    ports:
      - "8025:8025"
    networks: [si-net]

  academic-api:
    build:
      context: .
      dockerfile: services/academic/Dockerfile
    command: ["uvicorn", "academic_app.main:app", "--host", "0.0.0.0", "--port", "8001"]
    environment:
      <<: *service-env
      SERVICE_NAME: academic
      DATABASE_URL: postgresql+psycopg://academic:${DB_PASSWORD_ACADEMIC}@postgres:5432/academic
      AMQP_USER: academic
      AMQP_PASSWORD: ${AMQP_PASSWORD_ACADEMIC}
    ports:
      - "8001:8001"
    depends_on:
      postgres:
        condition: service_healthy
      broker-init:
        condition: service_completed_successfully
    networks: [si-net]
    healthcheck:
      <<: *hc-http
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://localhost:8001/health')"]
    stop_grace_period: 35s

  academic-relay:
    build:
      context: .
      dockerfile: services/academic/Dockerfile
    command: ["python", "-m", "academic_app.outbox_relay"]
    environment:
      <<: *service-env
      SERVICE_NAME: academic-relay
      DATABASE_URL: postgresql+psycopg://academic:${DB_PASSWORD_ACADEMIC}@postgres:5432/academic
      AMQP_USER: academic
      AMQP_PASSWORD: ${AMQP_PASSWORD_ACADEMIC}
      OUTBOX_POLL_MS: ${OUTBOX_POLL_MS:-200}
      OUTBOX_BATCH: ${OUTBOX_BATCH:-100}
    depends_on:
      academic-api:
        condition: service_healthy
    networks: [si-net]
    stop_grace_period: 35s

  integration-svc:
    build:
      context: .
      dockerfile: services/integration/Dockerfile
    command: ["uvicorn", "integration_app.main:app", "--host", "0.0.0.0", "--port", "8004"]
    environment:
      <<: *service-env
      SERVICE_NAME: integration
      DATABASE_URL: postgresql+psycopg://integration:${DB_PASSWORD_INTEGRATION}@postgres:5432/integration
      AMQP_USER: integration
      AMQP_PASSWORD: ${AMQP_PASSWORD_INTEGRATION}
      ALERT_FAIL_THRESHOLD: ${ALERT_FAIL_THRESHOLD:-5}
      ALERT_WINDOW_S: ${ALERT_WINDOW_S:-300}
      ALERT_DISPLAY_S: ${ALERT_DISPLAY_S:-60}
    ports:
      - "8004:8004"
    depends_on:
      postgres:
        condition: service_healthy
      broker-init:
        condition: service_completed_successfully
    networks: [si-net]
    healthcheck:
      <<: *hc-http
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://localhost:8004/health')"]
    stop_grace_period: 35s

  finance-svc:
    build:
      context: .
      dockerfile: services/finance/Dockerfile
    command: ["uvicorn", "finance_app.main:app", "--host", "0.0.0.0", "--port", "8002"]
    environment:
      <<: *service-env
      SERVICE_NAME: finance
      DATABASE_URL: postgresql+psycopg://finance:${DB_PASSWORD_FINANCE}@postgres:5432/finance
      AMQP_USER: finance
      AMQP_PASSWORD: ${AMQP_PASSWORD_FINANCE}
      DUE_DAYS: ${DUE_DAYS:-15}
    ports:
      - "8002:8002"
    depends_on:
      postgres:
        condition: service_healthy
      broker-init:
        condition: service_completed_successfully
    networks: [si-net]
    healthcheck:
      <<: *hc-http
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://localhost:8002/health')"]
    stop_grace_period: 35s

  notification-svc:
    build:
      context: .
      dockerfile: services/notification/Dockerfile
    command: ["uvicorn", "notification_app.main:app", "--host", "0.0.0.0", "--port", "8003"]
    environment:
      <<: *service-env
      SERVICE_NAME: notification
      DATABASE_URL: postgresql+psycopg://notification:${DB_PASSWORD_NOTIFICATION}@postgres:5432/notification
      AMQP_USER: notification
      AMQP_PASSWORD: ${AMQP_PASSWORD_NOTIFICATION}
      NOTIFY_CHANNEL: ${NOTIFY_CHANNEL:-EMAIL_SANDBOX}
      SMTP_HOST: mailpit
      SMTP_PORT: "1025"
    ports:
      - "8003:8003"
    depends_on:
      postgres:
        condition: service_healthy
      broker-init:
        condition: service_completed_successfully
      mailpit:
        condition: service_started
    networks: [si-net]
    healthcheck:
      <<: *hc-http
      test: ["CMD", "python", "-c", "import urllib.request;urllib.request.urlopen('http://localhost:8003/health')"]
    stop_grace_period: 35s

  seed:
    build: ./scripts/seed
    restart: "no"
    environment:
      ACADEMIC_URL: http://academic-api:8001
      FINANCE_URL: http://finance-svc:8002
      NOTIFICATION_URL: http://notification-svc:8003
      API_KEY_SERVICE: ${API_KEY_SERVICE:?run make init-env}
      SEED_RATE_THEORY: ${SEED_RATE_THEORY:-500000}
      SEED_RATE_PRACTICE: ${SEED_RATE_PRACTICE:-650000}
      SEED_SEMESTER: ${SEED_SEMESTER:-2026-1}
    depends_on:
      academic-api:
        condition: service_healthy
      finance-svc:
        condition: service_healthy
      notification-svc:
        condition: service_healthy
      integration-svc:
        condition: service_healthy
    networks: [si-net]

networks:
  si-net:
    driver: bridge

volumes:
  pgdata:
  rabbitmqdata:
```

**Cấu hình RabbitMQ (`infra/rabbitmq/topology.json`)** theo topology ở mục *Mã tham chiếu*: 5 exchange, 26 queue (5 queue chính có retry và DLQ, `il.log.in` không retry), 6 binding, 4 user với quyền tối thiểu. Queue chính và DLQ là quorum queue; queue retry là classic queue có `x-message-ttl` và dead-letter về queue chính qua exchange mặc định.

```json
{
  "vhost": "/",
  "exchanges": [
    {"name": "academic.events", "type": "topic", "durable": true},
    {"name": "integration.out", "type": "topic", "durable": true},
    {"name": "finance.events", "type": "topic", "durable": true},
    {"name": "notification.events", "type": "topic", "durable": true},
    {"name": "integration.log", "type": "direct", "durable": true}
  ],
  "queues": [
    {"name": "il.registration.in", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "il.registration.in.retry.1", "durable": true, "args": {"x-message-ttl": 5000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.registration.in"}},
    {"name": "il.registration.in.retry.2", "durable": true, "args": {"x-message-ttl": 30000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.registration.in"}},
    {"name": "il.registration.in.retry.3", "durable": true, "args": {"x-message-ttl": 120000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.registration.in"}},
    {"name": "il.registration.in.dlq", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "finance.registration.in", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "finance.registration.in.retry.1", "durable": true, "args": {"x-message-ttl": 5000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "finance.registration.in"}},
    {"name": "finance.registration.in.retry.2", "durable": true, "args": {"x-message-ttl": 30000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "finance.registration.in"}},
    {"name": "finance.registration.in.retry.3", "durable": true, "args": {"x-message-ttl": 120000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "finance.registration.in"}},
    {"name": "finance.registration.in.dlq", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "il.receivable.in", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "il.receivable.in.retry.1", "durable": true, "args": {"x-message-ttl": 5000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.receivable.in"}},
    {"name": "il.receivable.in.retry.2", "durable": true, "args": {"x-message-ttl": 30000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.receivable.in"}},
    {"name": "il.receivable.in.retry.3", "durable": true, "args": {"x-message-ttl": 120000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.receivable.in"}},
    {"name": "il.receivable.in.dlq", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "notification.receivable.in", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "notification.receivable.in.retry.1", "durable": true, "args": {"x-message-ttl": 5000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "notification.receivable.in"}},
    {"name": "notification.receivable.in.retry.2", "durable": true, "args": {"x-message-ttl": 30000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "notification.receivable.in"}},
    {"name": "notification.receivable.in.retry.3", "durable": true, "args": {"x-message-ttl": 120000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "notification.receivable.in"}},
    {"name": "notification.receivable.in.dlq", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "il.notification.result.in", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "il.notification.result.in.retry.1", "durable": true, "args": {"x-message-ttl": 5000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.notification.result.in"}},
    {"name": "il.notification.result.in.retry.2", "durable": true, "args": {"x-message-ttl": 30000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.notification.result.in"}},
    {"name": "il.notification.result.in.retry.3", "durable": true, "args": {"x-message-ttl": 120000, "x-dead-letter-exchange": "", "x-dead-letter-routing-key": "il.notification.result.in"}},
    {"name": "il.notification.result.in.dlq", "durable": true, "args": {"x-queue-type": "quorum"}},
    {"name": "il.log.in", "durable": true, "args": {"x-queue-type": "quorum"}}
  ],
  "bindings": [
    {"source": "academic.events", "destination": "il.registration.in", "routing_key": "registration.*"},
    {"source": "integration.out", "destination": "finance.registration.in", "routing_key": "finance.registration"},
    {"source": "finance.events", "destination": "il.receivable.in", "routing_key": "receivable.created"},
    {"source": "integration.out", "destination": "notification.receivable.in", "routing_key": "notification.receivable"},
    {"source": "notification.events", "destination": "il.notification.result.in", "routing_key": "notification.*"},
    {"source": "integration.log", "destination": "il.log.in", "routing_key": "transaction.step"}
  ],
  "users": [
    {"name": "academic", "password_env": "AMQP_PASSWORD_ACADEMIC", "configure": "^$", "write": "^(academic\\.events|integration\\.log)$", "read": "^$"},
    {"name": "integration", "password_env": "AMQP_PASSWORD_INTEGRATION", "configure": "^(il|finance|notification)\\..*\\.dlq$", "write": "^(integration\\.out|amq\\.default)$", "read": "^(il\\..*|finance\\..*\\.dlq|notification\\..*\\.dlq)$"},
    {"name": "finance", "password_env": "AMQP_PASSWORD_FINANCE", "configure": "^$", "write": "^(finance\\.events|integration\\.log|amq\\.default)$", "read": "^finance\\..*$"},
    {"name": "notification", "password_env": "AMQP_PASSWORD_NOTIFICATION", "configure": "^$", "write": "^(notification\\.events|integration\\.log|amq\\.default)$", "read": "^notification\\..*$"}
  ]
}
```

**Khởi tạo broker (`infra/broker-init/broker_init.py`)** gọi Management API để áp dụng `topology.json`:

```python
"""infra/broker-init/broker_init.py: tạo user, quyền, exchange, queue, binding từ topology.json."""
import base64
import json
import os
import urllib.parse
import urllib.request

API = os.environ["RABBITMQ_API"]
AUTH = base64.b64encode(
    f"{os.environ['RABBITMQ_ADMIN_USER']}:{os.environ['RABBITMQ_ADMIN_PASSWORD']}".encode()
).decode()
VHOST = urllib.parse.quote("/", safe="")


def call(method: str, path: str, body: dict | None = None) -> None:
    request = urllib.request.Request(
        f"{API}{path}",
        method=method,
        data=json.dumps(body).encode() if body is not None else None,
        headers={"Authorization": f"Basic {AUTH}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()


def main() -> None:
    with open("/app/topology.json", encoding="utf-8") as handle:
        topology = json.load(handle)
    for user in topology["users"]:
        call("PUT", f"/users/{user['name']}",
             {"password": os.environ[user["password_env"]], "tags": ""})
        call("PUT", f"/permissions/{VHOST}/{user['name']}",
             {"configure": user["configure"], "write": user["write"], "read": user["read"]})
    for exchange in topology["exchanges"]:
        call("PUT", f"/exchanges/{VHOST}/{exchange['name']}",
             {"type": exchange["type"], "durable": exchange["durable"]})
    for queue in topology["queues"]:
        call("PUT", f"/queues/{VHOST}/{queue['name']}",
             {"durable": queue["durable"], "auto_delete": False, "arguments": queue["args"]})
    for binding in topology["bindings"]:
        call("POST", f"/bindings/{VHOST}/e/{binding['source']}/q/{binding['destination']}",
             {"routing_key": binding["routing_key"]})
    print("topology applied")


if __name__ == "__main__":
    main()
```

**Khởi tạo PostgreSQL (`infra/postgres/init.sh`)** tạo bốn database, mỗi database một role riêng và thu hồi quyền của `PUBLIC` (DR-01):

```bash
#!/bin/bash
# infra/postgres/init.sh: tạo 4 CSDL, mỗi CSDL một role riêng (DR-01)
set -euo pipefail

create_db() {
  local name="$1" password="$2"
  psql -v ON_ERROR_STOP=1 --username postgres <<SQL
CREATE ROLE ${name} LOGIN PASSWORD '${password}';
CREATE DATABASE ${name} OWNER ${name};
REVOKE ALL ON DATABASE ${name} FROM PUBLIC;
SQL
}

create_db academic     "${DB_PASSWORD_ACADEMIC}"
create_db finance      "${DB_PASSWORD_FINANCE}"
create_db notification "${DB_PASSWORD_NOTIFICATION}"
create_db integration  "${DB_PASSWORD_INTEGRATION}"
```

### 8.6. Cấu trúc dự án và quy ước mã nguồn

```
THHT/
├── docs/   # hồ sơ 12 bước (Bước 1–8)
├── infra/
│   ├── broker-init/
│   │   ├── Dockerfile
│   │   └── broker_init.py
│   ├── postgres/
│   │   └── init.sh
│   └── rabbitmq/
│       └── topology.json
├── schemas/   # JSON Schema 2020-12 (sinh bởi scripts/gen_schemas.py)
│   ├── FinanceRegistrationCancelled-1.0.json
│   ├── FinanceRegistrationConfirmed-1.0.json
│   ├── NotificationFailed-1.0.json
│   ├── NotificationReceivable-1.0.json
│   ├── NotificationSent-1.0.json
│   ├── ReceivableCreated-1.0.json
│   ├── RegistrationCancelled-1.0.json
│   ├── RegistrationConfirmed-1.0.json
│   ├── StepLogged-1.0.json
│   └── envelope-1.0.json
├── scripts/
│   ├── seed/
│   │   ├── Dockerfile
│   │   └── seed.py
│   ├── gen_schemas.py
│   ├── init-env.sh
│   └── make_token.py
├── services/
│   ├── academic/
│   │   ├── academic_app/
│   │   │   ├── __init__.py
│   │   │   ├── main.py
│   │   │   ├── models.py
│   │   │   ├── outbox_relay.py
│   │   │   └── registration_service.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   ├── common/   # envelope, amqp, security, db, logging, lifecycle
│   │   ├── __init__.py
│   │   ├── amqp.py
│   │   ├── db.py
│   │   ├── envelope.py
│   │   ├── lifecycle.py
│   │   ├── logging.py
│   │   └── security.py
│   ├── finance/
│   │   ├── finance_app/
│   │   │   ├── __init__.py
│   │   │   ├── consumer.py
│   │   │   ├── main.py
│   │   │   ├── models.py
│   │   │   ├── repo.py
│   │   │   └── tuition.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   ├── integration/
│   │   ├── integration_app/
│   │   │   ├── __init__.py
│   │   │   ├── consumers.py
│   │   │   ├── dlq.py
│   │   │   ├── logstore.py
│   │   │   ├── main.py
│   │   │   ├── models.py
│   │   │   ├── transformer.py
│   │   │   └── validator.py
│   │   ├── Dockerfile
│   │   └── requirements.txt
│   └── notification/
│       ├── notification_app/
│       │   ├── __init__.py
│       │   ├── consumer.py
│       │   ├── main.py
│       │   ├── models.py
│       │   ├── sender.py
│       │   └── templates.py
│       ├── Dockerfile
│       └── requirements.txt
├── tests/   # 58 test: đơn vị, hợp đồng, TC-01…TC-09, API/bảo mật
│   ├── __init__.py
│   ├── conftest.py
│   ├── harness.py
│   ├── helpers.py
│   ├── test_api_security.py
│   ├── test_tc01_tc02.py
│   ├── test_tc03_tc05.py
│   ├── test_tc06_tc09.py
│   ├── test_unit_contract.py
│   └── test_unit_tuition.py
├── .dockerignore
├── .gitignore
├── Makefile   # init-env, up, down, reset, test
├── README.md   # cách chạy hệ thống và test
├── docker-compose.yml   # 10 dịch vụ
└── pytest.ini
```

| Hạng mục | Quy ước |
|---|---|
| Đặt tên | Python theo PEP 8: module `snake_case`, class `PascalCase`; trường JSON và cột CSDL `camelCase` theo metadata model; enum `UPPER_SNAKE_CASE`; queue `<hệ-thống>.<chủ-đề>.in` |
| Phân tầng | `api` (HTTP, xác thực, vai trò) → `service` hoặc `consumer` (quy tắc nghiệp vụ) → `repo` (SQL). Quy tắc BR-xx chỉ nằm ở tầng nghiệp vụ; tầng `api` không chứa quy tắc |
| Cấu hình | Chỉ đọc từ biến môi trường (CFG-xx); không có giá trị cấu hình hay khóa bí mật trong mã nguồn |
| Giao dịch CSDL | Một giao dịch cho mỗi message: `Receivable` và `ProcessedEvent` cùng giao dịch; `Registration` và `Outbox` cùng giao dịch |
| Xử lý lỗi | Dùng `BusinessError(code)` cho lỗi `BUSINESS` (DLQ ngay) và `TransientError` cho lỗi `TRANSIENT` (retry); lỗi không xác định coi là `TRANSIENT`. Mã lỗi: `SCHEMA_INVALID`, `MISSING_RATE`, `MISSING_CONTACT`, `RETRY_EXHAUSTED` |
| Logging | structlog JSON một dòng; bắt buộc `transactionId`, `eventId`, `step`, `result`; bộ lọc xóa `fullName`, `email`, `phone`, `content` trước khi ghi (SR-03) |
| Phiên bản schema | Tên tệp `<Sự kiện>-<major>.<minor>.json`; thêm trường tùy chọn là nâng minor, đổi hoặc bỏ trường là nâng major |
| Thời gian | UTC, ISO-8601 hậu tố `Z`, độ chính xác mili giây; hiển thị giao diện đổi sang UTC+07:00 |
| Kiểm thử | Test TC-01…TC-09 trong `tests/test_tc01_tc02.py`, `test_tc03_tc05.py`, `test_tc06_tc09.py`; đơn vị cho `tuition`, `transformer`, `validator` trong `test_unit_*.py`; API và bảo mật trong `test_api_security.py` |

### 8.7. Thiết kế chống lỗi và nhất quán dữ liệu ở mức công nghệ

| Rủi ro / lỗi | Cơ chế kỹ thuật | Cấu hình | Yêu cầu / BR |
|---|---|---|---|
| Lưu đăng ký xong nhưng chưa phát được sự kiện | Outbox ghi cùng transaction; relay `FOR UPDATE SKIP LOCKED`, publisher confirm, đánh dấu `PUBLISHED` sau khi broker xác nhận | `OUTBOX_POLL_MS`, `OUTBOX_BATCH`, `AMQP_CONFIRM_TIMEOUT_S` (CFG-11, CFG-13) | FR-02, NFR-03, IR-01 |
| Relay chết sau khi phát, trước khi đánh dấu | Phát lại cùng `eventId`; consumer idempotent bằng `ProcessedEvent` | Khóa `consumerName + eventId` | BR-08, TC-03 |
| Mất message khi broker hoặc consumer khởi động lại | Queue bền vững (quorum), message `PERSISTENT`, ack thủ công sau khi xử lý | `prefetch` 20 (CFG-12) | NFR-03 |
| Xử lý lỗi tạm thời | Retry theo độ trễ tăng dần bằng ba queue TTL, tối đa 3 lần, header `x-attempt` | `RETRY_MAX`=3, `RETRY_DELAYS_MS`=5000,30000,120000 (CFG-04) | MR-01, E1, E4 |
| Lỗi nghiệp vụ hoặc sai hợp đồng | Chuyển ngay `<queue>.dlq` kèm header lý do, không retry | `x-error-category`, `x-error-code` | MR-02, BR-06, BR-13, IR-02 |
| Lỗi liên tục vượt ngưỡng | Đếm lỗi theo cửa sổ trượt và theo số message vào DLQ, hiển thị cảnh báo | 5 lỗi trong 300 giây, hiển thị 60 giây (CFG-05) | MR-04 |
| Tạo trùng khoản thu khi xử lý song song | Ràng buộc unique `(studentId, semester)`; bên thua đọc lại rồi cập nhật | Ràng buộc CSDL | BR-02, DR-03, TC-03, TC-10 |
| Sự kiện đến sai thứ tự | So `timestamp` với `Receivable.lastEventAt`; cũ thì `SKIPPED_STALE` | — | BR-09, BL-16 |
| Lưu khoản thu xong nhưng chưa phát kết quả | `ProcessedEvent.resultPublished`; chỉ ack sau khi broker xác nhận; nhận lại thì chỉ phát lại kết quả | Ack thủ công | BL-17, E2 |
| Đăng ký vượt sĩ số khi đồng thời | Giữ chỗ nguyên tử bằng `UPDATE … WHERE seatsTaken < capacity` trong cùng transaction | Mức cô lập `READ COMMITTED` | BR-10, NFR-02 |
| Lời gọi và truy vấn treo | Timeout HTTP, timeout câu lệnh CSDL, timeout chờ publisher confirm | 3 giây, 2.000 ms, 5 giây (CFG-13) | NFR-01, E1 |
| Dừng dịch vụ giữa chừng | Bắt `SIGTERM`, ngừng nhận message mới, hoàn tất message đang xử lý rồi đóng kết nối; `stop_grace_period` 35 giây | `SHUTDOWN_GRACE_S`=30 (CFG-14) | NFR-03 |
| Truy cập chéo CSDL, gọi không xác thực | Role PostgreSQL riêng và `REVOKE … FROM PUBLIC`; user AMQP riêng; `X-API-Key` và JWT theo vai trò | `.env` sinh ngẫu nhiên | DR-01, SR-01, SR-02 |
| Rò rỉ dữ liệu cá nhân vào log | Bộ lọc log, không đưa họ tên, email, số điện thoại vào payload sự kiện | Bộ lọc `structlog` | SR-03, BL-11 |

### 8.8. Dựng thử luồng đơn giản (walking skeleton)

**Mục tiêu:** một luồng chạy được đầu cuối *đăng ký → khoản thu → thông báo qua kênh mô phỏng* trên toàn bộ thành phần thật khi chạy Docker Compose (broker và CSDL thật), bắt đầu từ nhánh thành công.

**Thành phần tối thiểu**

| Thành phần | Phạm vi trong skeleton | Phạm vi bổ sung ở bước cài đặt đầy đủ |
|---|---|---|
| `postgres`, `rabbitmq`, `broker-init`, `mailpit` | Đầy đủ như 8.5 | — |
| `academic-api`, `academic-relay` | `POST /registrations`, BR-10 cơ bản, outbox, relay | Hủy đăng ký, cấu hình học phần, xuất liên hệ |
| `integration-svc` | Kiểm tra schema EV-01 và EV-03, TF-01, TF-03, `TransactionLog`, `GET /transactions/{id}` | TF-02, `/dlq`, cảnh báo |
| `finance-svc` | Tính học phí BR-01, tạo `Receivable`, `ProcessedEvent`, phát EV-03 | BR-03, BR-04, BR-07, BR-09, BR-11, BR-12 đầy đủ |
| `notification-svc` | Tra liên hệ, dựng thư, gửi Mailpit, ghi `SENT` | Retry, `FAILED`, BR-13 |
| `seed` | `SV001`, `IT101`, `IT102`, đơn giá `2026-1`, liên hệ | Bộ dữ liệu 10.000 sinh viên |

**Lệnh khởi chạy**

```bash
make up                                   # sinh .env, build và chạy toàn bộ bằng một lệnh
docker compose ps                         # mọi dịch vụ healthy, seed và broker-init đã thoát mã 0
TOKEN=$(python scripts/make_token.py --role STUDENT --sub SV001)
curl -i -X POST http://localhost:8001/registrations \
  -H "Authorization: Bearer $TOKEN" -H "Content-Type: application/json" \
  -d '{"studentId":"SV001","semester":"2026-1","courseIds":["IT101","IT102"]}'
ADMIN=$(python scripts/make_token.py --role INTEGRATION_ADMIN --sub admin)
curl -s -H "Authorization: Bearer $ADMIN" http://localhost:8004/transactions/<transactionId>
```

**Dữ liệu mẫu (seed):** `SV001` (email nạp vào `RecipientContact`); `IT101` 3 tín chỉ `THEORY`; `IT102` 2 tín chỉ `PRACTICE`; `TuitionRate` `2026-1`: `THEORY` 500.000, `PRACTICE` 650.000 VND.

**Kết quả mong đợi ở từng chặng**

| Chặng | Kiểm tra | Kết quả mong đợi |
|---|---|---|
| 1. Academic | Phản hồi `POST /registrations` | `201`, `status` `CONFIRMED`, header `X-Transaction-Id` dạng `trx-YYYYMMDD-NNNN` |
| 2. Outbox | Bảng `Outbox` | Một bản ghi `RegistrationConfirmed`, `publishStatus` chuyển `PENDING` → `PUBLISHED` trong vài trăm mili giây |
| 3. Broker | RabbitMQ Management (cổng 15672) | Các queue `*.in` về 0 message, không có message trong `*.dlq` |
| 4. Integration Layer | `TransactionLog` | Có `VALIDATED`, `TRANSFORMED`, `FORWARDED` cho `evt-…` và `evt-…-R` |
| 5. Finance | `GET /receivables?studentId=SV001&semester=2026-1` | Đúng một `Receivable`, `totalAmount` 2.800.000, `status` `UNPAID`, `dueDate` = ngày tạo + 15 ngày |
| 6. Notification | Mailpit (cổng 8025) và bảng `Notification` | Một thư gửi tới email `SV001` nêu số tiền, học kỳ, hạn nộp; `Notification` `SENT` |
| 7. Tra cứu | `GET /transactions/{transactionId}` | Danh sách chặng đủ ba hệ thống theo `loggedAt`, trạng thái tổng hợp `NOTIFIED`; không có họ tên, email, số điện thoại |

**Trạng thái cài đặt:** mã nguồn đầy đủ (`THHT.zip`) đã triển khai cả phạm vi bổ sung ở bảng trên: hủy đăng ký, BR-03, BR-04, BR-07, BR-09, BR-11, BR-12, retry, DLQ, BR-13, cảnh báo, `/dlq`. Seed mặc định 1.000 sinh viên (`SEED_STUDENTS`). Các khối mã dưới đây là tệp thật trong dự án. Docker Compose chưa được chạy thử trên Docker daemon trong môi trường phát triển; test dùng broker giả.

**Tiêu chí hoàn thành skeleton:** (1) `make up` đưa mọi dịch vụ về trạng thái healthy; (2) bảy chặng trên cho kết quả đúng; (3) phát lại cùng một `eventId` không tạo `Receivable` thứ hai; (4) `docker compose stop finance-svc` rồi đăng ký, sau `docker compose start finance-svc` thì `Receivable` được tạo.

**Mã nguồn dùng chung: kết nối, consume, retry, DLQ (`services/common/amqp.py`)**

```python
"""Kết nối AMQP, publisher có xác nhận, consumer có retry theo độ trễ tăng dần và DLQ (MR-01, MR-02)."""
import asyncio
import json
import os

import aio_pika
from aio_pika import DeliveryMode, Message

from common.logging import get_logger

log = get_logger("amqp")
RETRY_MAX = int(os.environ.get("RETRY_MAX", "3"))
PREFETCH = int(os.environ.get("PREFETCH", "20"))
CONFIRM_TIMEOUT_S = float(os.environ.get("AMQP_CONFIRM_TIMEOUT_S", "5"))


class TransientError(Exception):
    """Lỗi tạm thời: retry theo CFG-04."""


class BusinessError(Exception):
    """Lỗi nghiệp vụ hoặc sai hợp đồng: DLQ ngay, không retry."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


async def connect() -> aio_pika.abc.AbstractRobustConnection:
    tls = os.environ.get("AMQP_TLS", "false") == "true"
    port = 5671 if tls else int(os.environ.get("AMQP_PORT", "5672"))
    url = (f"{'amqps' if tls else 'amqp'}://{os.environ['AMQP_USER']}:{os.environ['AMQP_PASSWORD']}"
           f"@{os.environ['AMQP_HOST']}:{port}/")
    for attempt in range(30):
        try:
            return await aio_pika.connect_robust(url)
        except Exception:
            if attempt == 29:
                raise
            await asyncio.sleep(1)
    raise RuntimeError("unreachable")


class Publisher:
    """Publish có publisher confirm; dùng chung một kênh."""

    def __init__(self) -> None:
        self.connection = None
        self.channel = None

    async def start(self) -> None:
        self.connection = await connect()
        self.channel = await self.connection.channel(publisher_confirms=True)

    async def publish(self, exchange: str, routing_key: str, envelope: dict) -> None:
        target = await self.channel.get_exchange(exchange, ensure=False)
        message = Message(json.dumps(envelope).encode(), delivery_mode=DeliveryMode.PERSISTENT,
                          content_type="application/json")
        await asyncio.wait_for(target.publish(message, routing_key=routing_key, mandatory=True),
                               timeout=CONFIRM_TIMEOUT_S)

    async def close(self) -> None:
        if self.connection:
            await self.connection.close()


async def step_logged(publisher, source: str, transaction_id: str, event_id: str, event_type: str, step: str,
                      result: str = "OK", *, error_category: str | None = None, error_code: str | None = None,
                      attempt: int = 0) -> None:
    """Phát StepLogged (EV-06) tới Integration Layer; lỗi ghi log không làm hỏng luồng nghiệp vụ."""
    from common.envelope import fmt_ts, make_envelope, now_utc
    payload = {"sourceSystem": source, "sourceEventId": event_id, "sourceType": event_type, "step": step,
               "result": result, "attemptCount": attempt, "loggedAt": fmt_ts(now_utc())}
    if error_category:
        payload["errorCategory"] = error_category
    if error_code:
        payload["errorCode"] = error_code
    try:
        await publisher.publish("integration.log", "transaction.step",
                                make_envelope("StepLogged", transaction_id, payload,
                                              event_id=f"{event_id}-L-{step}-{attempt}"))
    except Exception as error:  # noqa: BLE001
        log.warning("step_log_failed", step=step, error=type(error).__name__)


class Consumer:
    """Consume một queue: ack thủ công, retry bằng queue TTL, DLQ kèm header lý do."""

    def __init__(self, channel, queue_name: str, handler, *, retry: bool = True, on_retry=None, on_dlq=None):
        self.channel, self.queue_name, self.handler = channel, queue_name, handler
        self.retry, self.on_retry, self.on_dlq = retry, on_retry, on_dlq
        self.tasks: set[asyncio.Task] = set()
        self.queue = None
        self.tag = None

    async def start(self) -> None:
        await self.channel.set_qos(prefetch_count=PREFETCH)
        self.queue = await self.channel.get_queue(self.queue_name, ensure=False)  # queue do broker-init tạo
        self.tag = await self.queue.consume(self._on_message)

    async def _on_message(self, message) -> None:
        task = asyncio.create_task(self.process(message))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)

    async def stop(self, grace_s: float = 30.0) -> None:
        if self.queue is not None and self.tag is not None:
            await self.queue.cancel(self.tag)
        if self.tasks:
            await asyncio.wait(self.tasks, timeout=grace_s)

    async def _republish(self, routing_key: str, message, headers: dict) -> None:
        out = Message(body=message.body, delivery_mode=DeliveryMode.PERSISTENT, content_type="application/json",
                      headers={**(message.headers or {}), **headers})
        # Exchange mặc định, routing key là tên queue; await trả về sau publisher confirm
        await self.channel.default_exchange.publish(out, routing_key=routing_key)

    async def _hook(self, hook, *args) -> None:
        if hook is None:
            return
        try:
            await hook(*args)
        except Exception as error:  # noqa: BLE001
            log.warning("hook_failed", queue=self.queue_name, error=type(error).__name__)

    async def _dead_letter(self, message, envelope, attempt: int, category: str, code: str) -> None:
        await self._republish(f"{self.queue_name}.dlq", message,
                              {"x-error-category": category, "x-error-code": code, "x-attempt": attempt})
        await self._hook(self.on_dlq, envelope, attempt, category, code)

    async def process(self, message) -> None:
        attempt = int((message.headers or {}).get("x-attempt", 0))
        envelope = None
        try:
            try:
                envelope = json.loads(message.body)
            except ValueError:
                await self._dead_letter(message, None, attempt, "BUSINESS", "BAD_JSON")
                await message.ack()
                return
            try:
                await self.handler(envelope)
            except BusinessError as error:
                await self._dead_letter(message, envelope, attempt, "BUSINESS", error.code)
            except Exception as error:  # TransientError và lỗi không xác định được coi là tạm thời
                if not self.retry:
                    log.warning("handler_failed_requeue", queue=self.queue_name, error=type(error).__name__)
                    await asyncio.sleep(1)
                    await message.nack(requeue=True)
                    return
                if attempt < RETRY_MAX:
                    await self._republish(f"{self.queue_name}.retry.{attempt + 1}", message,
                                          {"x-attempt": attempt + 1})
                    await self._hook(self.on_retry, envelope, attempt + 1, type(error).__name__)
                else:
                    await self._dead_letter(message, envelope, attempt, "TRANSIENT", "RETRY_EXHAUSTED")
            await message.ack()  # chỉ ack sau khi xử lý xong hoặc bản retry/DLQ đã được broker xác nhận
        except Exception as error:  # noqa: BLE001
            log.error("process_failed", queue=self.queue_name, error=type(error).__name__)
            await message.nack(requeue=True)
```

**Mã nguồn publisher: outbox relay (`services/academic/academic_app/outbox_relay.py`)**

```python
"""Outbox relay (PR-02): phát bản ghi PENDING lên broker, đánh dấu PUBLISHED sau khi broker xác nhận."""
import asyncio
import os
import signal

from sqlalchemy import select

from common.amqp import Publisher, step_logged
from common.db import make_engine, make_session_factory
from common.envelope import fmt_ts, now_utc
from common.logging import configure, get_logger
from academic_app.models import Outbox

log = get_logger("relay")
POLL_S = int(os.environ.get("OUTBOX_POLL_MS", "200")) / 1000
BATCH = int(os.environ.get("OUTBOX_BATCH", "100"))
ROUTING_KEY = {"RegistrationConfirmed": "registration.confirmed", "RegistrationCancelled": "registration.cancelled"}


async def publish_batch(session_factory, publisher, batch: int = BATCH) -> int:
    async with session_factory() as session, session.begin():
        rows = (await session.execute(select(Outbox).where(Outbox.publishStatus == "PENDING")
                                      .order_by(Outbox.timestamp).limit(batch)
                                      .with_for_update(skip_locked=True))).scalars().all()
        for row in rows:
            envelope = {"eventId": row.eventId, "transactionId": row.transactionId, "type": row.type,
                        "version": row.version, "timestamp": fmt_ts(row.timestamp), "payload": row.payload}
            try:
                await publisher.publish("academic.events", ROUTING_KEY[row.type], envelope)
            except Exception as error:  # noqa: BLE001  giữ PENDING, chu kỳ sau thử lại
                row.attemptCount += 1
                log.warning("publish_failed", eventId=row.eventId, error=type(error).__name__)
                continue
            row.publishStatus, row.publishedAt = "PUBLISHED", now_utc()
            await step_logged(publisher, "academic", row.transactionId, row.eventId, row.type, "OUTBOX_WRITTEN")
            await step_logged(publisher, "academic", row.transactionId, row.eventId, row.type, "PUBLISHED")
        return len(rows)


async def main() -> None:
    configure()
    stop = asyncio.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        asyncio.get_running_loop().add_signal_handler(sig, stop.set)  # dừng êm
    session_factory = make_session_factory(make_engine())
    publisher = Publisher()
    await publisher.start()
    log.info("relay_started")
    while not stop.is_set():
        try:
            sent = await publish_batch(session_factory, publisher)
        except Exception as error:  # noqa: BLE001
            log.error("relay_error", error=type(error).__name__)
            sent = 0
        if sent == 0:
            await asyncio.sleep(POLL_S)
    await publisher.close()


if __name__ == "__main__":
    asyncio.run(main())
```

**Mã nguồn consumer: Finance (`services/finance/finance_app/consumer.py`)**

```python
"""Consumer finance.registration.in (IF-05): PR-05 kiểm tra trùng và cũ, PR-06 tính học phí, PR-07 phát ReceivableCreated."""
import os

from sqlalchemy import select

from common.amqp import BusinessError, TransientError, step_logged
from common.envelope import aware, fmt_ts, make_envelope, now_utc, parse_ts
from finance_app import repo, tuition
from finance_app.models import ProcessedEvent, Receivable, TuitionRate

CONSUMER = "finance"
SOURCE = "finance"


class FinanceHandler:
    def __init__(self, session_factory, publisher) -> None:
        self.sf, self.publisher = session_factory, publisher
        self.due_days = int(os.environ.get("DUE_DAYS", "15"))

    async def _step(self, envelope: dict, step: str, result: str = "OK", **kw) -> None:
        await step_logged(self.publisher, SOURCE, envelope["transactionId"], envelope["eventId"], envelope["type"],
                          step, result, **kw)

    async def handle(self, envelope: dict) -> None:
        event_id, payload = envelope["eventId"], envelope["payload"]
        event_ts = parse_ts(envelope["timestamp"])
        async with self.sf() as session, session.begin():
            processed = await repo.get_processed(session, CONSUMER, event_id)           # BR-08
            if processed is not None:
                needs_result, step = not processed.resultPublished, ("SKIPPED", "SKIPPED")
            else:
                needs_result, step = await self._apply(session, envelope, payload, event_ts)
        if step:
            await self._step(envelope, *step)
        if needs_result:
            await self._publish_result(envelope)

    async def _apply(self, session, envelope: dict, payload: dict, event_ts) -> tuple[bool, tuple | None]:
        """Trả về (cần phát ReceivableCreated, chặng cần ghi). Thay đổi và ProcessedEvent cùng một transaction."""
        event_id, now = envelope["eventId"], now_utc()
        receivable = await repo.get_receivable(session, payload["studentId"], payload["semester"])
        if receivable is not None and event_ts < aware(receivable.lastEventAt):         # BR-09
            session.add(ProcessedEvent(consumerName=CONSUMER, eventId=event_id, transactionId=envelope["transactionId"],
                                       outcome="SKIPPED_STALE", resultPublished=True, processedAt=now))
            return False, ("SKIPPED_STALE", "SKIPPED")
        if receivable is not None and event_ts == aware(receivable.lastEventAt):
            raise BusinessError("STALE_CONFLICT")                                       # BR-09: DLQ để kiểm tra
        rates = await repo.get_rates(session, payload["semester"])
        rate_ids = {r.courseType: r.tuitionRateId for r in (await session.execute(select(TuitionRate).where(
            TuitionRate.semester == payload["semester"]))).scalars().all()}
        state = await repo.load_state(session, receivable)
        try:
            result = tuition.apply_snapshot(state, payload["items"], rates, now, self.due_days)
        except tuition.MissingRate as error:
            raise BusinessError("MISSING_RATE") from error                              # BR-06: DLQ ngay
        if result.manual_review:                                                        # BR-07: chỉ đánh dấu
            receivable.needsManualReview, receivable.manualReviewReason = True, result.state.manualReviewReason
            outcome, step = "MANUAL_REVIEW", ("RECEIVABLE_APPLIED", "SKIPPED")
        else:
            await repo.save_state(session, receivable, payload["studentId"], payload["semester"], result.state,
                                  event_ts, now, rate_ids)
            outcome, step = result.changeType, ("RECEIVABLE_APPLIED", "OK")
        session.add(ProcessedEvent(consumerName=CONSUMER, eventId=event_id, transactionId=envelope["transactionId"],
                                   outcome=outcome, resultPublished=not result.should_notify, processedAt=now))
        return result.should_notify, step

    async def _publish_result(self, envelope: dict) -> None:
        """PR-07: nội dung lấy từ trạng thái hiện hành (BL-17); chỉ đánh dấu resultPublished sau publisher confirm."""
        payload = envelope["payload"]
        async with self.sf() as session, session.begin():
            processed = await repo.get_processed(session, CONSUMER, envelope["eventId"])
            receivable = await repo.get_receivable(session, payload["studentId"], payload["semester"])
            body = {"receivableId": receivable.receivableId, "studentId": receivable.studentId,
                    "semester": receivable.semester, "totalAmount": receivable.totalAmount,
                    "currency": receivable.currency, "status": receivable.status,
                    "dueDate": receivable.dueDate.isoformat(), "updatedAt": fmt_ts(receivable.lastEventAt),
                    "changeType": processed.outcome}
            result_event = make_envelope("ReceivableCreated", envelope["transactionId"], body,
                                         event_id=f"{envelope['eventId']}-R", timestamp=now_utc())
            try:
                await self.publisher.publish("finance.events", "receivable.created", result_event)
            except Exception as error:  # noqa: BLE001
                raise TransientError() from error                                      # không ack: retry rồi phát lại kết quả
            processed.resultPublished = True
        await self._step(result_event, "RESULT_PUBLISHED")

    async def on_retry(self, envelope, attempt: int, error: str) -> None:
        if envelope:
            await self._step(envelope, "RETRY", "ERROR", error_category="TRANSIENT", error_code=error, attempt=attempt)

    async def on_dlq(self, envelope, attempt: int, category: str, code: str) -> None:
        if envelope and "transactionId" in envelope:
            await self._step(envelope, "DLQ", "ERROR", error_category=category, error_code=code, attempt=attempt)
```

**Lệnh quản lý (`Makefile`) và sinh cấu hình (`scripts/init-env.sh`)**

```makefile
.PHONY: init-env up down reset test seed-logs

init-env:
	./scripts/init-env.sh

up: init-env
	docker compose up --build -d
	docker compose ps

down:
	docker compose down

reset:
	docker compose down -v

test:
	pytest -q tests
```

```bash
#!/bin/bash
# scripts/init-env.sh: sinh .env với khóa ngẫu nhiên, không ghi đè nếu đã có
set -euo pipefail
[ -f .env ] && { echo ".env đã tồn tại"; exit 0; }
gen() { openssl rand -hex 16; }
cat > .env <<ENV
POSTGRES_PASSWORD=$(gen)
DB_PASSWORD_ACADEMIC=$(gen)
DB_PASSWORD_FINANCE=$(gen)
DB_PASSWORD_NOTIFICATION=$(gen)
DB_PASSWORD_INTEGRATION=$(gen)
RABBITMQ_ADMIN_PASSWORD=$(gen)
AMQP_PASSWORD_ACADEMIC=$(gen)
AMQP_PASSWORD_INTEGRATION=$(gen)
AMQP_PASSWORD_FINANCE=$(gen)
AMQP_PASSWORD_NOTIFICATION=$(gen)
JWT_SECRET=$(gen)
API_KEY_SERVICE=$(gen)
ENV
chmod 600 .env
echo ".env đã được tạo"
```

### 8.9. Ma trận truy vết công nghệ

| Yêu cầu | Thành phần / công nghệ | Cấu hình | TC |
|---|---|---|---|
| FR-01 | `academic/service`, FastAPI, PostgreSQL | Giữ chỗ nguyên tử | TC-01, TC-02 |
| FR-02 | `Outbox` + `academic/outbox_relay`, aio-pika | CFG-11, CFG-13 | TC-01, TC-04 |
| FR-03 | `finance/tuition`, `finance/consumer`, SQLAlchemy | CFG-01, CFG-02, CFG-03 | TC-01, TC-03 |
| FR-04 | `notification/consumer`, `renderer`, `sender`, Mailpit | CFG-06 | TC-01, TC-08 |
| FR-05 | `integration/api` (IF-11), `TransactionLog` | Chỉ mục `(transactionId, loggedAt)` | TC-01, TC-10 |
| FR-06 | `academic/service` (hủy), `finance/tuition` | — | TC-04, TC-05 |
| FR-07 | `academic/api`, `finance/api`, `seed` | CFG-01, CFG-02 | TC-02, TC-07 |
| FR-08 | `integration/api` (IF-15), RabbitMQ DLQ | Header `x-error-*` | TC-06, TC-07 |
| NFR-01 | Async I/O, aio-pika, ghi `TransactionLog` bất đồng bộ | CFG-07, CFG-08, CFG-12, CFG-13 | TC-10 |
| NFR-02 | Prefetch 20, nhiều consumer, outbox `SKIP LOCKED`, giữ chỗ nguyên tử | CFG-09, CFG-12 | TC-10 |
| NFR-03 | Quorum queue, message persistent, ack thủ công, outbox | CFG-14 | TC-06, TC-08 |
| IR-01 | RabbitMQ 3.13, aio-pika | Topology `topology.json` | TC-01, TC-06 |
| IR-02 | `integration/validator`, jsonschema, thư mục `schemas/` | Tên `<Sự kiện>-<major>.<minor>.json` | TC-09 |
| IR-03 | `integration/transformer` TF-01…TF-04 | — | TC-01, TC-09 |
| IR-04 | `common/envelope`, `validator`, `X-Transaction-Id` | — | TC-01, TC-09 |
| DR-01 | PostgreSQL bốn database, bốn role, `REVOKE … FROM PUBLIC` | `init.sh` | TC-10 |
| DR-02 | `create_all` theo ERD, `schemas/` theo metadata model | — | TC-01 |
| DR-03 | Ràng buộc unique `(studentId, semester)`, `ProcessedEvent` | — | TC-03, TC-10 |
| SR-01 | `X-API-Key`, JWT, user AMQP riêng, `.env` sinh ngẫu nhiên | CFG-10 | TC-10 |
| SR-02 | PyJWT, kiểm tra vai trò ở tầng `api` | `JWT_SECRET` | TC-10 |
| SR-03 | structlog với bộ lọc trường nhạy cảm | — | TC-09, TC-10 |
| MR-01 | `common/amqp` retry ba queue TTL | CFG-04 | TC-06, TC-08 |
| MR-02 | `<queue>.dlq`, header lý do | — | TC-06, TC-07, TC-08, TC-09 |
| MR-03 | `TransactionLog`, EV-06, structlog | — | TC-01, TC-10 |
| MR-04 | Bộ đếm lỗi và hiển thị cảnh báo ở `integration/api` | CFG-05 | TC-06 |

## Ma trận truy vết (Bước 7–8)

| Yêu cầu / quy tắc | Tiến trình, kho, luồng | Trường (FL) | Sơ đồ trình tự | Thành phần (Bước 8) | TC |
|---|---|---|---|---|---|
| FR-01, BR-10 | PR-01, DS-01, DF-01, DF-02, DF-21 | FL-06, FL-07, FL-08, FL-09, FL-10 | S-01 | `academic/api`, `academic/service` | TC-01, TC-02 |
| FR-02, NFR-03 | PR-02, DS-02, DF-05, DF-22, DF-23 | FL-01, FL-02, FL-03, FL-04, FL-05, FL-30 | S-01, S-04 | `academic/outbox_relay` | TC-01, TC-04, TC-06 |
| FR-03, BR-01…BR-03, BR-11, BR-12 | PR-06, DS-03, DF-27, DF-28 | FL-11…FL-19 | S-01 | `finance/tuition`, `finance/repo` | TC-01, TC-03, TC-04 |
| FR-04, BR-05, BR-13 | PR-09, PR-10, DS-05, DF-12, DF-13, DF-31, DF-33 | FL-21, FL-22, FL-23, FL-24, FL-26, FL-27 | S-01, S-06 | `notification/consumer`, `sender` | TC-01, TC-08 |
| FR-05, MR-03 | PR-11, PR-12, DS-07, DF-17, DF-18, DF-19, DF-35, DF-36 | FL-29 | S-01 | `integration/api`, `log_repository` | TC-01, TC-10 |
| FR-06, BR-04, BR-07 | PR-04, PR-06, DF-07, DF-28 | FL-05, FL-08, FL-09, FL-13, FL-15, FL-20 | S-02 | `finance/tuition` | TC-04, TC-05 |
| FR-07, BR-06 | PR-06, DF-03, DF-04 | FL-11 | S-05 | `academic/api`, `finance/api` | TC-02, TC-07 |
| FR-08, MR-02 | PR-13, DS-09, DF-37, DF-38, DF-39, DF-40 | FL-24, FL-25 | S-03, S-05, S-06 | `integration/api` (IF-15) | TC-06, TC-07 |
| IR-01, MR-01 | DS-08, DF-05…DF-14 | FL-01, FL-25 | S-03 | RabbitMQ, `common/amqp` | TC-01, TC-06, TC-08 |
| IR-02, DQ-01, DQ-02 | PR-03, DF-24, DF-25 | FL-03, FL-04 | S-05 | `integration/validator`, `schemas/` | TC-09 |
| IR-03 | PR-04, PR-08, DF-07, DF-11 | FL-10, FL-13, FL-16, FL-17 | S-01, S-02 | `integration/transformer` | TC-01, TC-09 |
| IR-04 | Mọi DF mang envelope | FL-02 | S-01, S-05 | `common/envelope`, `validator` | TC-01, TC-09 |
| BR-08, BR-09, DR-03 | PR-05, DS-04, DS-06, DF-26, DF-29, DF-34 | FL-01, FL-05, FL-28 | S-04 | `finance/consumer` | TC-03 |
| DR-01 | DS-01, DS-03, DS-05, DS-07 | — | — | PostgreSQL, `init.sh` | TC-10 |
| SR-01, SR-02 | DF-01, DF-03, DF-04, DF-18, DF-20 | — | — | `common/security` | TC-10 |
| SR-03, DQ-08 | DF-20, DF-13, DF-35 | FL-21, FL-22, FL-24 | S-05 | `common/logging` | TC-09, TC-10 |
| NFR-01, NFR-02 | DF-05…DF-14, PR-11 | FL-05, FL-29 | S-01 | Toàn bộ dịch vụ | TC-10 |
| MR-04 | DS-09, DF-40 | FL-24 | S-03 | `integration/api` | TC-06 |

## Tham số bổ sung

| Mã | Tham số | Giá trị mặc định | Biến môi trường | Yêu cầu liên quan |
|---|---|---|---|---|
| CFG-10 | Mã hóa kênh AMQP | `false` trong demo (mạng nội bộ `si-net`); `true` dùng AMQPS cổng 5671 | `AMQP_TLS` | SR-01 |
| CFG-11 | Chu kỳ và cỡ lô của outbox relay | 200 ms, 100 bản ghi | `OUTBOX_POLL_MS`, `OUTBOX_BATCH` | FR-02, NFR-02 |
| CFG-12 | Số message tối đa chưa ack cho mỗi consumer | 20 | `PREFETCH` | NFR-01, NFR-02 |
| CFG-13 | Thời gian chờ | HTTP 3 giây; câu lệnh CSDL 2.000 ms; publisher confirm 5 giây | `HTTP_TIMEOUT_S`, `DB_STATEMENT_TIMEOUT_MS`, `AMQP_CONFIRM_TIMEOUT_S` | NFR-01, MR-01 |
| CFG-14 | Thời gian đóng dịch vụ êm | 30 giây (`stop_grace_period` 35 giây) | `SHUTDOWN_GRACE_S` | NFR-03 |

## Ghi chú nguồn

- Tên và thứ tự Bước 7–8 (*Mapping Information Movement*, *Applying Technology*) theo Linthicum (1999), trong *System Integration and Architecture*, Lesson 5.
- Toàn bộ nội dung và sản phẩm triển khai trong hồ sơ là thiết kế của nhóm cho đề tài BTL Chủ đề 09.
