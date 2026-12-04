# Hồ sơ phân tích & thiết kế – Bước 4–6

**Đề tài (BTL Chủ đề 09):** Vận dụng quy trình 12 bước Application Integration (Linthicum, 1999) vào dự án tích hợp **Academic – Finance – Notification** cho quy trình *Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên*.

## Bước 4 – Identifying Application Interfaces

### 4.1. Interface Directory

| Mã | Tên | Loại | Nguồn (provider) | Đích (consumer) | Mục đích nghiệp vụ | Quy trình / FR | Xác thực (SR-01) | Dữ liệu vào / ra | Mức quan trọng |
|---|---|---|---|---|---|---|---|---|---|
| IF-01 | API đăng ký và hủy học phần | REST đồng bộ | Academic | Sinh viên | Nhận yêu cầu đăng ký, hủy; kiểm tra BR-10; ghi `Outbox` | P1, P2; FR-01, FR-02, FR-06 | JWT `STUDENT`; `X-API-Key` dịch vụ | Vào: `Student`, `Course`, `Registration`. Ra: `Registration`, `RegistrationItem`, `Outbox` | Cao |
| IF-02 | Phát `RegistrationConfirmed`, `RegistrationCancelled` | Publish sự kiện | Academic (outbox relay) | Broker (`academic.events`) | Đưa sự kiện đăng ký ra khỏi Academic không mất, không phụ thuộc Finance | P1, P2; FR-02, IR-01, NFR-03 | AMQP user `academic` | Vào: `Outbox`. Ra: EV-01, EV-02 | Cao |
| IF-03 | Nhận sự kiện đăng ký và hủy | Consume sự kiện | Broker (`il.registration.in`) | Integration Layer | Kiểm tra schema, biến đổi, định tuyến sang Finance | P1, P2; IR-02, IR-03 | AMQP user `integration` | Vào: EV-01, EV-02. Ra: `TransactionLog` | Cao |
| IF-04 | Chuyển tiếp dữ liệu đăng ký theo định dạng Finance | Publish sự kiện | Integration Layer | Broker (`integration.out`) | Giao dữ liệu đã biến đổi (TF-01, TF-02) cho Finance | P1, P2; IR-03 | AMQP user `integration` | Vào: EV-01, EV-02. Ra: dữ liệu đăng ký định dạng Finance | Cao |
| IF-05 | Nhận dữ liệu đăng ký | Consume sự kiện | Broker (`finance.registration.in`) | Finance | Tính học phí, tạo hoặc cập nhật khoản thu | P1, P2; FR-03, FR-06 | AMQP user `finance` | Vào: dữ liệu đăng ký định dạng Finance. Ra: `Receivable`, `ReceivableItem`, `ProcessedEvent` | Cao |
| IF-06 | Phát `ReceivableCreated` | Publish sự kiện | Finance | Broker (`finance.events`) | Báo khoản thu đã tạo, cập nhật, kích hoạt lại hoặc chuyển `CANCELLED` (BL-14) | P1; FR-03, FR-04 | AMQP user `finance` | Vào: `Receivable`. Ra: EV-03 | Cao |
| IF-07 | Nhận `ReceivableCreated` và chuyển tiếp theo định dạng Notification | Consume + Publish | Broker (`il.receivable.in`) | Integration Layer → Broker (`integration.out`) | Biến đổi TF-03, định tuyến sang Notification | P1; IR-03 | AMQP user `integration` | Vào: EV-03. Ra: dữ liệu thông báo định dạng Notification | Cao |
| IF-08 | Nhận dữ liệu khoản thu | Consume sự kiện | Broker (`notification.receivable.in`) | Notification | Tạo `Notification`, hiển thị nội dung theo mẫu, gửi | P1; FR-04 | AMQP user `notification` | Vào: dữ liệu thông báo. Ra: `Notification`, `ProcessedEvent` | Cao |
| IF-09 | Phát `NotificationSent`, `NotificationFailed` | Publish sự kiện | Notification | Broker (`notification.events`) | Báo kết quả gửi để hoàn tất theo dõi giao dịch | P1, P3-E4, P3-E5; FR-04, MR-03 | AMQP user `notification` | Vào: `Notification`. Ra: EV-04, EV-05 | Trung bình |
| IF-10 | Ghi nhận chặng giao dịch và kết quả thông báo | Publish + Consume sự kiện | Academic, Finance, Notification | Integration Layer (`il.log.in`, `il.notification.result.in`) | Tập trung nhật ký theo `transactionId` | P1, P2, P3; MR-03, FR-05 | AMQP user từng hệ thống | Vào: EV-04, EV-05, EV-06. Ra: `TransactionLog` | Cao |
| IF-11 | API tra cứu giao dịch và trang tra cứu | REST đồng bộ | Integration Layer | Quản trị tích hợp | Tra `transactionId`, xem trạng thái tổng hợp, chặng và cảnh báo | FR-05, MR-03, MR-04 | JWT `INTEGRATION_ADMIN` | Vào: `transactionId`. Ra: `TransactionLog` | Trung bình |
| IF-12 | API đơn giá, khoản thu, giả lập thanh toán | REST đồng bộ | Finance | Cán bộ Tài chính, sinh viên (chỉ khoản của mình) | Cấu hình đơn giá, xem khoản thu, giả lập `PAID` | FR-07, BR-07 | JWT `FINANCE_STAFF`; `STUDENT` đọc dữ liệu của mình | Vào: `TuitionRate`, `Receivable`. Ra: `TuitionRate`, `Receivable`, `ReceivableItem` | Trung bình |
| IF-13 | API cấu hình học phần, nạp sinh viên, xuất liên hệ | REST đồng bộ | Academic | Cán bộ Đào tạo, seed | Cấu hình `Course`, nạp `Student`, xuất liên hệ theo lô (BL-12) | FR-07, BL-08, BL-12 | JWT `ACADEMIC_STAFF`; `X-API-Key` dịch vụ | Vào: `Course`, `Student`. Ra: `Student` (liên hệ) | Trung bình |
| IF-14 | API nạp liên hệ và xem thông báo | REST đồng bộ | Notification | Seed, quản trị tích hợp | Nạp `RecipientContact` theo lô, xem `Notification` | FR-04, BL-12, BR-13 | JWT `ACADEMIC_STAFF` hoặc `X-API-Key` (nạp); JWT `INTEGRATION_ADMIN` (xem) | Vào: `RecipientContact`. Ra: `Notification` | Trung bình |
| IF-15 | API xem và phát lại message DLQ | REST đồng bộ | Integration Layer | Quản trị tích hợp | Xem lý do lỗi, phát lại nguyên bản (FR-08) | P3; FR-08, MR-02 | JWT `INTEGRATION_ADMIN` | Vào: tên DLQ, số lượng. Ra: message kèm header lý do | Trung bình |
| IF-16 | Kênh email sandbox | SMTP | Notification | Mailpit | Gửi thông báo mô phỏng (CFG-06) | P1; FR-04 | Mạng nội bộ `si-net`, không xác thực | Vào: nội dung theo mẫu. Ra: email trong hộp thư thử | Thấp |

Hạ tầng broker (RabbitMQ) là phương tiện của IF-02…IF-10, không có giao diện nghiệp vụ riêng. Tài khoản AMQP mỗi hệ thống chỉ có quyền trên exchange và queue của mình (SR-01).

### 4.2. Hệ thống nguồn và đích theo từng thao tác nghiệp vụ

| Thao tác | Nguồn | Đích | Phương thức | Giao diện |
|---|---|---|---|---|
| Sinh viên gửi yêu cầu đăng ký | Sinh viên | Academic | Đồng bộ (REST) | IF-01 |
| Sinh viên gửi yêu cầu hủy | Sinh viên | Academic | Đồng bộ (REST) | IF-01 |
| Phát sự kiện đăng ký, hủy | Academic | Integration Layer | Bất đồng bộ (sự kiện) | IF-02, IF-03 |
| Biến đổi và chuyển tiếp dữ liệu đăng ký | Integration Layer | Finance | Bất đồng bộ (sự kiện) | IF-04, IF-05 |
| Tạo hoặc cập nhật khoản thu | Finance | Finance (CSDL riêng) | Nội bộ, trong một transaction | IF-05 |
| Phát kết quả khoản thu | Finance | Integration Layer | Bất đồng bộ (sự kiện) | IF-06, IF-07 |
| Biến đổi và chuyển tiếp dữ liệu thông báo | Integration Layer | Notification | Bất đồng bộ (sự kiện) | IF-07, IF-08 |
| Gửi thông báo | Notification | Mailpit | Giao thức SMTP | IF-16 |
| Phát kết quả gửi | Notification | Integration Layer | Bất đồng bộ (sự kiện) | IF-09, IF-10 |
| Ghi chặng giao dịch | Academic, Finance, Notification | Integration Layer | Bất đồng bộ (sự kiện) | IF-10 |
| Tra cứu trạng thái giao dịch | Quản trị tích hợp | Integration Layer | Đồng bộ (REST) | IF-11 |
| Xem, phát lại DLQ | Quản trị tích hợp | Integration Layer | Đồng bộ (REST) | IF-15 |
| Cấu hình đơn giá, giả lập thanh toán | Cán bộ Tài chính | Finance | Đồng bộ (REST) | IF-12 |
| Cấu hình học phần, nạp dữ liệu nguồn | Cán bộ Đào tạo, seed | Academic | Đồng bộ (REST) | IF-13 |
| Nạp liên hệ | Seed, quản trị | Notification | Đồng bộ (REST) | IF-14 |

Chỉ các thao tác **tra cứu và cấu hình** dùng API đồng bộ. Toàn bộ luồng nghiệp vụ chính từ đăng ký đến thông báo chạy bằng sự kiện bất đồng bộ, nên Academic xác nhận đăng ký mà không chờ Finance hay Notification (IR-01).

### 4.3. Đặc tả OpenAPI 3.0

Mỗi service một đặc tả, được kiểm tra hợp lệ bằng `openapi-spec-validator`. Vai trò theo SR-02; mọi thao tác có `X-API-Key` dịch vụ là đường thay thế cho JWT. `transactionId` trả trong header `X-Transaction-Id` và trong body (IR-04).

#### 4.3.1. Academic

```yaml
openapi: 3.0.3
info:
  title: Academic System API
  version: 1.0.0
  description: Đăng ký, hủy học phần và cấu hình dữ liệu nguồn. Mỗi giao dịch thành công ghi `Outbox` cùng transaction (FR-02).
  contact:
    name: Nhóm THHT – BTL Chủ đề 09
servers:
- url: http://localhost:8001
  description: Docker Compose (demo)
tags:
- name: Đăng ký
- name: Cấu hình
- name: Vận hành
paths:
  /health:
    get:
      summary: Kiểm tra sống
      operationId: getHealth
      tags:
      - Vận hành
      security: []
      responses:
        '200':
          description: Dịch vụ sẵn sàng
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    example: ok
  /registrations:
    post:
      summary: Đăng ký học phần
      operationId: postRegistrations
      description: 'IF-01. Đăng ký học phần. Vai trò: STUDENT (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-01
      tags:
      - Đăng ký
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/RegistrationRequest'
            example:
              studentId: SV001
              semester: 2026-1
              courseIds:
              - IT101
              - IT102
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '201':
          description: Đăng ký được chấp nhận; trả snapshot học phần đang đăng ký (BL-15)
          headers:
            X-Transaction-Id:
              $ref: '#/components/headers/X-Transaction-Id'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/RegistrationResult'
              example:
                transactionId: trx-20261126-a1b2c3
                eventId: evt-9f3a1c20
                status: CONFIRMED
                studentId: SV001
                semester: 2026-1
                courses:
                - courseId: IT101
                  credits: 3
                  type: THEORY
                - courseId: IT102
                  credits: 2
                  type: PRACTICE
        '409':
          description: 'Từ chối trọn gói theo BR-10 (`REJECTED` kèm `reasons`: `STUDENT_NOT_FOUND`, `COURSE_NOT_FOUND:<courseId>`, `ALREADY_REGISTERED:<courseId>`,
            `PREREQUISITE_NOT_MET:<courseId>:<tiênQuyết>`, `SCHEDULE_CONFLICT:<courseId>:<họcPhầnTrùng>`, `CAPACITY_FULL:<courseId>`)'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
              example:
                detail:
                  code: REJECTED
                  reasons:
                  - PREREQUISITE_NOT_MET:IT201:IT101
        '422':
          description: Sai định dạng `studentId` hoặc `semester` (`INVALID_FORMAT`) hoặc thiếu trường
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
  /registrations/cancel:
    post:
      summary: Hủy học phần đã đăng ký
      operationId: postRegistrationsCancel
      description: 'IF-01. Hủy học phần đã đăng ký. Vai trò: STUDENT (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-01
      tags:
      - Đăng ký
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/RegistrationRequest'
            example:
              studentId: SV001
              semester: 2026-1
              courseIds:
              - IT102
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Hủy được chấp nhận; trả snapshot còn lại (rỗng khi hủy hết)
          headers:
            X-Transaction-Id:
              $ref: '#/components/headers/X-Transaction-Id'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/RegistrationResult'
              example:
                transactionId: trx-20261126-d4e5f6
                eventId: evt-0b7c44de
                status: CONFIRMED
                studentId: SV001
                semester: 2026-1
                courses:
                - courseId: IT101
                  credits: 3
                  type: THEORY
        '409':
          description: 'Từ chối trọn gói: `NOT_CONFIRMED:<courseId>` (`REJECTED`)'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '422':
          description: Sai định dạng
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
  /courses:
    post:
      summary: Tạo hoặc sửa học phần
      operationId: postCourses
      description: 'IF-13. Tạo hoặc sửa học phần. Vai trò: ACADEMIC_STAFF (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-13
      tags:
      - Cấu hình
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/CourseIn'
            example:
              courseId: IT101
              courseName: Nhập môn lập trình
              credits: 3
              courseType: THEORY
              capacity: 100
              scheduleSlot: T2-S1
              prerequisites: []
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '201':
          description: Đã lưu
          content:
            application/json:
              schema:
                type: object
                properties:
                  courseId:
                    type: string
              example:
                courseId: IT101
        '422':
          description: Sai dữ liệu
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
  /students/bulk:
    post:
      summary: Nạp sinh viên và học phần đã hoàn thành theo lô
      operationId: postStudentsBulk
      description: 'IF-13. Nạp sinh viên và học phần đã hoàn thành theo lô. Vai trò: ACADEMIC_STAFF (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-13
      tags:
      - Cấu hình
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: array
              items:
                $ref: '#/components/schemas/StudentIn'
            example:
            - studentId: SV001
              fullName: Sinh viên 001
              email: sv001@sandbox.local
              phone: 0900000001
              completedCourses: []
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '201':
          description: Đã lưu
          content:
            application/json:
              schema:
                type: object
                properties:
                  count:
                    type: integer
              example:
                count: 1000
        '422':
          description: Sai dữ liệu
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
  /contacts/export:
    get:
      summary: Xuất liên hệ theo lô để nạp vào Notification
      operationId: getContactsExport
      description: 'IF-13. Xuất liên hệ theo lô để nạp vào Notification. Vai trò: ACADEMIC_STAFF (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-13
      tags:
      - Cấu hình
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: 'Danh sách liên hệ (dữ liệu cá nhân: chỉ truyền giữa dịch vụ, không ghi log; SR-03)'
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Contact'
              example:
              - studentId: SV001
                fullName: Sinh viên 001
                email: sv001@sandbox.local
                phone: 0900000001
components:
  securitySchemes:
    BearerJWT:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: JWT HS256 mang claim `role` (STUDENT, ACADEMIC_STAFF, FINANCE_STAFF, INTEGRATION_ADMIN) và `sub` (studentId hoặc tên người
        dùng). SR-01, SR-02.
    ServiceApiKey:
      type: apiKey
      in: header
      name: X-API-Key
      description: Khóa dịch vụ cho lời gọi giữa các thành phần (seed, Integration Layer). Quyền tương đương mọi vai trò nghiệp vụ. SR-01.
  headers:
    X-Transaction-Id:
      description: Mã giao dịch xuyên suốt (IR-04); client có thể gửi `X-Transaction-Id` để tương quan, hệ thống trả lại cùng giá trị.
      schema:
        type: string
        pattern: ^trx-[0-9]{8}-[0-9a-z]{4,}$
  schemas:
    Error:
      type: object
      required:
      - detail
      properties:
        detail:
          oneOf:
          - type: string
            description: Mã lỗi chuẩn hóa
            example: FORBIDDEN
          - type: object
            required:
            - code
            - reasons
            properties:
              code:
                type: string
                example: REJECTED
              reasons:
                type: array
                items:
                  type: string
                example:
                - PREREQUISITE_NOT_MET:IT201:IT101
    RegistrationRequest:
      type: object
      required:
      - studentId
      - semester
      - courseIds
      properties:
        studentId: &id001
          type: string
          pattern: ^SV[0-9]{3,8}$
          example: SV001
        semester: &id002
          type: string
          pattern: ^[0-9]{4}-[123]$
          example: 2026-1
        courseIds:
          type: array
          minItems: 1
          items:
            type: string
          example:
          - IT101
          - IT102
    RegistrationResult:
      type: object
      required:
      - transactionId
      - eventId
      - studentId
      - semester
      - courses
      properties:
        transactionId:
          type: string
        eventId:
          type: string
        status:
          type: string
          example: CONFIRMED
        studentId: *id001
        semester: *id002
        courses:
          type: array
          items:
            type: object
            required:
            - courseId
            - credits
            - type
            properties:
              courseId:
                type: string
                example: IT101
              credits:
                type: integer
                minimum: 1
                example: 3
              type:
                type: string
                enum:
                - THEORY
                - PRACTICE
                example: THEORY
    CourseIn:
      type: object
      required:
      - courseId
      - courseName
      - credits
      - courseType
      - capacity
      - scheduleSlot
      properties:
        courseId:
          type: string
        courseName:
          type: string
        credits:
          type: integer
          minimum: 1
        courseType:
          type: string
          enum:
          - THEORY
          - PRACTICE
        capacity:
          type: integer
          minimum: 1
        scheduleSlot:
          type: string
          example: T2-S1
        prerequisites:
          type: array
          items:
            type: string
    StudentIn:
      type: object
      required:
      - studentId
      - fullName
      properties:
        studentId: *id001
        fullName:
          type: string
        email:
          type: string
          nullable: true
        phone:
          type: string
          nullable: true
        completedCourses:
          type: array
          items:
            type: string
    Contact:
      type: object
      properties:
        studentId: *id001
        fullName:
          type: string
        email:
          type: string
          nullable: true
        phone:
          type: string
          nullable: true
```

#### 4.3.2. Finance

```yaml
openapi: 3.0.3
info:
  title: Finance System API
  version: 1.0.0
  description: Đơn giá tín chỉ, khoản thu và giả lập thanh toán. Khoản thu được tạo bởi sự kiện (EV-01, EV-02), không có API tạo trực tiếp.
  contact:
    name: Nhóm THHT – BTL Chủ đề 09
servers:
- url: http://localhost:8002
  description: Docker Compose (demo)
tags:
- name: Đơn giá
- name: Khoản thu
- name: Vận hành
paths:
  /health:
    get:
      summary: Kiểm tra sống
      operationId: getHealth
      tags:
      - Vận hành
      security: []
      responses:
        '200':
          description: Dịch vụ sẵn sàng
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    example: ok
  /rates:
    post:
      summary: Tạo hoặc sửa đơn giá theo học kỳ và loại học phần
      operationId: postRates
      description: 'IF-12. Tạo hoặc sửa đơn giá theo học kỳ và loại học phần. Vai trò: FINANCE_STAFF (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-12
      tags:
      - Đơn giá
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/Rate'
            example:
              semester: 2026-1
              courseType: PRACTICE
              unitPrice: 650000
              active: true
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '201':
          description: Đã lưu
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Rate'
              example:
                semester: 2026-1
                courseType: THEORY
                unitPrice: 500000
                active: true
        '422':
          description: Sai dữ liệu
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
    get:
      summary: Liệt kê đơn giá
      operationId: getRates
      description: 'IF-12. Liệt kê đơn giá. Vai trò: FINANCE_STAFF (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-12
      tags:
      - Đơn giá
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Danh sách đơn giá
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Rate'
              example:
              - semester: 2026-1
                courseType: THEORY
                unitPrice: 500000
                active: true
  /receivables:
    get:
      summary: Xem khoản thu của sinh viên
      operationId: getReceivables
      description: 'IF-12. Xem khoản thu của sinh viên. Vai trò: FINANCE_STAFF, STUDENT (chỉ của mình) (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-12
      tags:
      - Khoản thu
      parameters:
      - name: studentId
        in: query
        required: true
        description: Mã sinh viên
        schema:
          type: string
          pattern: ^SV[0-9]{3,8}$
        example: SV001
      - name: semester
        in: query
        required: false
        description: Học kỳ
        schema:
          type: string
          pattern: ^[0-9]{4}-[123]$
        example: 2026-1
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Danh sách khoản thu
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Receivable'
              example:
              - receivableId: b7e1c2d4-5a10-4c7e-9a3f-2f6d8e0a1b11
                studentId: SV001
                semester: 2026-1
                totalAmount: 2800000
                currency: VND
                status: UNPAID
                dueDate: '2026-12-11'
                needsManualReview: false
                manualReviewReason: null
                items:
                - courseId: IT101
                  credits: 3
                  courseType: THEORY
                  unitPrice: 500000
                  amount: 1500000
                - courseId: IT102
                  credits: 2
                  courseType: PRACTICE
                  unitPrice: 650000
                  amount: 1300000
  /receivables/{student_id}/{semester}/pay:
    post:
      summary: Giả lập thanh toán khoản thu
      operationId: postReceivablesStudentIdSemesterPay
      description: 'IF-12. Giả lập thanh toán khoản thu. Vai trò: FINANCE_STAFF (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-12
      tags:
      - Khoản thu
      parameters:
      - name: student_id
        in: path
        required: true
        description: Mã sinh viên
        schema:
          type: string
          pattern: ^SV[0-9]{3,8}$
        example: SV001
      - name: semester
        in: path
        required: true
        description: Học kỳ
        schema:
          type: string
          pattern: ^[0-9]{4}-[123]$
        example: 2026-1
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Khoản thu chuyển `UNPAID` → `PAID`
          content:
            application/json:
              schema:
                type: object
                properties:
                  studentId: &id002
                    type: string
                    pattern: ^SV[0-9]{3,8}$
                    example: SV001
                  semester: &id001
                    type: string
                    pattern: ^[0-9]{4}-[123]$
                    example: 2026-1
                  status:
                    type: string
                    example: PAID
              example:
                studentId: SV001
                semester: 2026-1
                status: PAID
        '404':
          description: '`RECEIVABLE_NOT_FOUND`'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '409':
          description: '`NOT_UNPAID`: khoản thu không ở trạng thái `UNPAID`'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
components:
  securitySchemes:
    BearerJWT:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: JWT HS256 mang claim `role` (STUDENT, ACADEMIC_STAFF, FINANCE_STAFF, INTEGRATION_ADMIN) và `sub` (studentId hoặc tên người
        dùng). SR-01, SR-02.
    ServiceApiKey:
      type: apiKey
      in: header
      name: X-API-Key
      description: Khóa dịch vụ cho lời gọi giữa các thành phần (seed, Integration Layer). Quyền tương đương mọi vai trò nghiệp vụ. SR-01.
  headers:
    X-Transaction-Id:
      description: Mã giao dịch xuyên suốt (IR-04); client có thể gửi `X-Transaction-Id` để tương quan, hệ thống trả lại cùng giá trị.
      schema:
        type: string
        pattern: ^trx-[0-9]{8}-[0-9a-z]{4,}$
  schemas:
    Error:
      type: object
      required:
      - detail
      properties:
        detail:
          oneOf:
          - type: string
            description: Mã lỗi chuẩn hóa
            example: FORBIDDEN
          - type: object
            required:
            - code
            - reasons
            properties:
              code:
                type: string
                example: REJECTED
              reasons:
                type: array
                items:
                  type: string
                example:
                - PREREQUISITE_NOT_MET:IT201:IT101
    Rate:
      type: object
      required:
      - semester
      - courseType
      - unitPrice
      properties:
        semester: *id001
        courseType:
          type: string
          enum:
          - THEORY
          - PRACTICE
        unitPrice:
          type: integer
          minimum: 1
          description: VND mỗi tín chỉ (CFG-01, CFG-02)
        active:
          type: boolean
          default: true
    Receivable:
      type: object
      properties:
        receivableId:
          type: string
        studentId: *id002
        semester: *id001
        totalAmount:
          type: integer
          minimum: 0
        currency:
          type: string
          enum:
          - VND
        status:
          type: string
          enum:
          - UNPAID
          - PAID
          - CANCELLED
        dueDate:
          type: string
          format: date
        needsManualReview:
          type: boolean
        manualReviewReason:
          type: string
          nullable: true
        items:
          type: array
          items:
            type: object
            properties:
              courseId:
                type: string
                example: IT101
              credits:
                type: integer
                example: 3
              courseType:
                type: string
                enum:
                - THEORY
                - PRACTICE
              unitPrice:
                type: integer
                example: 500000
              amount:
                type: integer
                example: 1500000
```

#### 4.3.3. Notification

```yaml
openapi: 3.0.3
info:
  title: Notification System API
  version: 1.0.0
  description: Nạp liên hệ và xem thông báo. Thông báo được tạo bởi sự kiện khoản thu (EV-03), gửi qua kênh `EMAIL_SANDBOX` (CFG-06).
  contact:
    name: Nhóm THHT – BTL Chủ đề 09
servers:
- url: http://localhost:8003
  description: Docker Compose (demo)
tags:
- name: Liên hệ
- name: Thông báo
- name: Vận hành
paths:
  /health:
    get:
      summary: Kiểm tra sống
      operationId: getHealth
      tags:
      - Vận hành
      security: []
      responses:
        '200':
          description: Dịch vụ sẵn sàng
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    example: ok
  /contacts/bulk:
    post:
      summary: Nạp liên hệ theo lô (ghi đè theo studentId)
      operationId: postContactsBulk
      description: 'IF-14. Nạp liên hệ theo lô (ghi đè theo studentId). Vai trò: ACADEMIC_STAFF (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-14
      tags:
      - Liên hệ
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: array
              items:
                $ref: '#/components/schemas/Contact'
            example:
            - studentId: SV001
              fullName: Sinh viên 001
              email: sv001@sandbox.local
              phone: 0900000001
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '201':
          description: Đã nạp
          content:
            application/json:
              schema:
                type: object
                properties:
                  count:
                    type: integer
              example:
                count: 1000
        '422':
          description: Sai dữ liệu
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
  /notifications:
    get:
      summary: Xem thông báo của sinh viên
      operationId: getNotifications
      description: 'IF-14. Xem thông báo của sinh viên. Vai trò: INTEGRATION_ADMIN (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-14
      tags:
      - Thông báo
      parameters:
      - name: studentId
        in: query
        required: true
        description: Mã sinh viên
        schema:
          type: string
          pattern: ^SV[0-9]{3,8}$
        example: SV001
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Danh sách thông báo (không gồm nội dung)
          content:
            application/json:
              schema:
                type: array
                items:
                  $ref: '#/components/schemas/Notification'
              example:
              - notificationId: ntf-5c1e0d9a
                transactionId: trx-20261126-a1b2c3
                semester: 2026-1
                status: SENT
                failureReason: null
                attemptCount: 1
components:
  securitySchemes:
    BearerJWT:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: JWT HS256 mang claim `role` (STUDENT, ACADEMIC_STAFF, FINANCE_STAFF, INTEGRATION_ADMIN) và `sub` (studentId hoặc tên người
        dùng). SR-01, SR-02.
    ServiceApiKey:
      type: apiKey
      in: header
      name: X-API-Key
      description: Khóa dịch vụ cho lời gọi giữa các thành phần (seed, Integration Layer). Quyền tương đương mọi vai trò nghiệp vụ. SR-01.
  headers:
    X-Transaction-Id:
      description: Mã giao dịch xuyên suốt (IR-04); client có thể gửi `X-Transaction-Id` để tương quan, hệ thống trả lại cùng giá trị.
      schema:
        type: string
        pattern: ^trx-[0-9]{8}-[0-9a-z]{4,}$
  schemas:
    Error:
      type: object
      required:
      - detail
      properties:
        detail:
          oneOf:
          - type: string
            description: Mã lỗi chuẩn hóa
            example: FORBIDDEN
          - type: object
            required:
            - code
            - reasons
            properties:
              code:
                type: string
                example: REJECTED
              reasons:
                type: array
                items:
                  type: string
                example:
                - PREREQUISITE_NOT_MET:IT201:IT101
    Contact:
      type: object
      required:
      - studentId
      properties:
        studentId:
          type: string
          pattern: ^SV[0-9]{3,8}$
          example: SV001
        fullName:
          type: string
          nullable: true
        email:
          type: string
          nullable: true
        phone:
          type: string
          nullable: true
    Notification:
      type: object
      properties:
        notificationId:
          type: string
        transactionId:
          type: string
        semester:
          type: string
          pattern: ^[0-9]{4}-[123]$
          example: 2026-1
        status:
          type: string
          enum:
          - PENDING
          - SENT
          - FAILED
        failureReason:
          type: string
          nullable: true
          example: MISSING_CONTACT
        attemptCount:
          type: integer
```

#### 4.3.4. Integration Layer

```yaml
openapi: 3.0.3
info:
  title: Integration Layer API
  version: 1.0.0
  description: Trang tra cứu giao dịch (FR-05), cảnh báo (MR-04) và quản trị DLQ (FR-08, MR-02). Luồng nghiệp vụ chính chạy bằng sự kiện, không
    qua các API này (IR-01).
  contact:
    name: Nhóm THHT – BTL Chủ đề 09
servers:
- url: http://localhost:8004
  description: Docker Compose (demo)
tags:
- name: Tra cứu
- name: Cảnh báo
- name: DLQ
- name: Vận hành
paths:
  /health:
    get:
      summary: Kiểm tra sống
      operationId: getHealth
      tags:
      - Vận hành
      security: []
      responses:
        '200':
          description: Dịch vụ sẵn sàng
          content:
            application/json:
              schema:
                type: object
                properties:
                  status:
                    type: string
                    example: ok
  /:
    get:
      summary: Trang tra cứu trạng thái giao dịch
      operationId: get
      description: IF-11. Trang HTML tĩnh; dữ liệu lấy qua `/transactions/{transactionId}` với token do người dùng nhập.
      x-interface: IF-11
      tags:
      - Tra cứu
      security: []
      responses:
        '200':
          description: HTML
          content:
            text/html:
              schema:
                type: string
  /transactions/{transaction_id}:
    get:
      summary: Tra cứu mọi chặng của một giao dịch
      operationId: getTransactionsTransactionId
      description: 'IF-11. Tra cứu mọi chặng của một giao dịch. Vai trò: INTEGRATION_ADMIN (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-11
      tags:
      - Tra cứu
      parameters:
      - name: transaction_id
        in: path
        required: true
        description: Mã giao dịch
        schema:
          type: string
          pattern: ^trx-[0-9]{8}-[0-9a-z]{4,}$
        example: trx-20261126-a1b2c3
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Trạng thái tổng hợp và các chặng theo thứ tự thời gian
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/TransactionView'
              example:
                transactionId: trx-20261126-a1b2c3
                status: NOTIFIED
                steps:
                - loggedAt: '2026-11-26T02:30:00.120Z'
                  sourceSystem: integration
                  step: VALIDATED
                  result: OK
                  eventId: evt-9f3a1c20
                  errorCode: null
                  attemptCount: 0
        '404':
          description: '`TRANSACTION_NOT_FOUND`'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
  /alerts:
    get:
      summary: Cảnh báo đang hiển thị
      operationId: getAlerts
      description: 'IF-11. Cảnh báo đang hiển thị. Vai trò: INTEGRATION_ADMIN (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-11
      tags:
      - Cảnh báo
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Cảnh báo theo CFG-05
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Alerts'
              example:
                alerts:
                - code: NEW_DLQ_MESSAGE
                  count: 1
                  displaySeconds: 60
  /dlq:
    get:
      summary: Tóm tắt số message trong các DLQ
      operationId: getDlq
      description: 'IF-15. Tóm tắt số message trong các DLQ. Vai trò: INTEGRATION_ADMIN (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-15
      tags:
      - DLQ
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Số message mỗi DLQ
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
                  properties:
                    queue:
                      type: string
                    messages:
                      type: integer
              example:
              - queue: finance.registration.in.dlq
                messages: 1
  /dlq/{queue}:
    get:
      summary: Xem message trong một DLQ (không lấy khỏi hàng đợi)
      operationId: getDlqQueue
      description: 'IF-15. Xem message trong một DLQ (không lấy khỏi hàng đợi). Vai trò: INTEGRATION_ADMIN (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-15
      tags:
      - DLQ
      parameters:
      - name: queue
        in: path
        required: true
        description: Tên DLQ
        schema:
          type: string
        example: finance.registration.in.dlq
      - name: limit
        in: query
        schema:
          type: integer
          default: 20
          minimum: 1
          maximum: 100
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Message kèm header lý do (`x-attempt`, `x-error-category`, `x-error-code`)
          content:
            application/json:
              schema:
                type: array
                items:
                  type: object
        '404':
          description: '`UNKNOWN_DLQ`'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
  /dlq/replay:
    post:
      summary: Phát lại message từ DLQ về queue chính
      operationId: postDlqReplay
      description: 'IF-15. Phát lại message từ DLQ về queue chính. Vai trò: INTEGRATION_ADMIN (hoặc `X-API-Key` dịch vụ).'
      security:
      - BearerJWT: []
      - ServiceApiKey: []
      x-interface: IF-15
      tags:
      - DLQ
      requestBody:
        required: true
        content:
          application/json:
            schema:
              $ref: '#/components/schemas/ReplayRequest'
            example:
              queue: finance.registration.in.dlq
              count: 1
      responses:
        '401':
          description: Thiếu hoặc sai token/API key (`UNAUTHENTICATED`, `INVALID_TOKEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '403':
          description: Sai vai trò hoặc truy cập dữ liệu của người khác (`FORBIDDEN`)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '500':
          description: Lỗi nội bộ
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '503':
          description: Phụ thuộc chưa sẵn sàng (CSDL hoặc broker)
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
        '200':
          description: Số message đã phát lại nguyên bản; ghi chặng `REPLAYED`
          content:
            application/json:
              schema:
                type: object
                properties:
                  replayed:
                    type: integer
              example:
                replayed: 1
        '404':
          description: '`UNKNOWN_DLQ`'
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/Error'
components:
  securitySchemes:
    BearerJWT:
      type: http
      scheme: bearer
      bearerFormat: JWT
      description: JWT HS256 mang claim `role` (STUDENT, ACADEMIC_STAFF, FINANCE_STAFF, INTEGRATION_ADMIN) và `sub` (studentId hoặc tên người
        dùng). SR-01, SR-02.
    ServiceApiKey:
      type: apiKey
      in: header
      name: X-API-Key
      description: Khóa dịch vụ cho lời gọi giữa các thành phần (seed, Integration Layer). Quyền tương đương mọi vai trò nghiệp vụ. SR-01.
  headers:
    X-Transaction-Id:
      description: Mã giao dịch xuyên suốt (IR-04); client có thể gửi `X-Transaction-Id` để tương quan, hệ thống trả lại cùng giá trị.
      schema:
        type: string
        pattern: ^trx-[0-9]{8}-[0-9a-z]{4,}$
  schemas:
    Error:
      type: object
      required:
      - detail
      properties:
        detail:
          oneOf:
          - type: string
            description: Mã lỗi chuẩn hóa
            example: FORBIDDEN
          - type: object
            required:
            - code
            - reasons
            properties:
              code:
                type: string
                example: REJECTED
              reasons:
                type: array
                items:
                  type: string
                example:
                - PREREQUISITE_NOT_MET:IT201:IT101
    TransactionView:
      type: object
      properties:
        transactionId:
          type: string
        status:
          type: string
          enum:
          - ACCEPTED
          - APPLIED
          - NOTIFIED
          - NOTIFICATION_FAILED
          - MANUAL_REVIEW
          - IN_DLQ
          - UNKNOWN
        steps:
          type: array
          items:
            $ref: '#/components/schemas/Step'
    Step:
      type: object
      properties:
        loggedAt:
          type: string
          format: date-time
        sourceSystem:
          type: string
          example: integration
        step:
          type: string
          example: VALIDATED
        result:
          type: string
          enum:
          - OK
          - ERROR
          - SKIPPED
        eventId:
          type: string
        errorCode:
          type: string
          nullable: true
        attemptCount:
          type: integer
    Alerts:
      type: object
      properties:
        alerts:
          type: array
          items:
            type: object
            properties:
              code:
                type: string
                enum:
                - NEW_DLQ_MESSAGE
                - FAILURE_THRESHOLD
              count:
                type: integer
              windowSeconds:
                type: integer
              displaySeconds:
                type: integer
    ReplayRequest:
      type: object
      required:
      - queue
      properties:
        queue:
          type: string
          example: finance.registration.in.dlq
        count:
          type: integer
          minimum: 1
          default: 1
```

### 4.4. Quy ước chung của API

| Hạng mục | Quy ước |
|---|---|
| Định dạng dữ liệu | JSON UTF-8, `Content-Type: application/json`; thời điểm theo ISO 8601 UTC kết thúc bằng `Z`; ngày `YYYY-MM-DD`; tiền là số nguyên VND |
| Định dạng lỗi | `{"detail": "<MÃ_LỖI>"}`; riêng từ chối nghiệp vụ: `{"detail": {"code": "REJECTED", "reasons": ["..."]}}` |
| Mã trạng thái | `200` thành công; `201` tạo mới hoặc chấp nhận đăng ký; `401` thiếu hoặc sai xác thực; `403` sai vai trò hoặc dữ liệu của người khác; `404` không tìm thấy; `409` vi phạm quy tắc nghiệp vụ (BR-10, thanh toán sai trạng thái); `422` sai định dạng dữ liệu; `500` lỗi nội bộ; `503` phụ thuộc chưa sẵn sàng |
| Mã lỗi chuẩn hóa | `UNAUTHENTICATED`, `INVALID_TOKEN`, `FORBIDDEN`, `INVALID_FORMAT`, `REJECTED`, `RECEIVABLE_NOT_FOUND`, `NOT_UNPAID`, `TRANSACTION_NOT_FOUND`, `UNKNOWN_DLQ` |
| Phân trang | Chỉ áp dụng cho `GET /dlq/{queue}` bằng tham số `limit` (mặc định 20, tối đa 100). Các danh sách khác nhỏ theo `studentId` nên không phân trang |
| Versioning | Phiên bản trong `info.version` (`1.0.0`); thay đổi phá vỡ tương thích đặt tiền tố đường dẫn `/v2/...` song song với đường dẫn hiện tại. Sự kiện có versioning riêng ở 5.4 và 6.4 |
| Header | `Authorization: Bearer <JWT>` hoặc `X-API-Key: <khóa dịch vụ>` (SR-01); `X-Transaction-Id` trả về ở mọi phản hồi của IF-01 (IR-04) |
| Idempotency | Yêu cầu đăng ký và hủy idempotent theo trạng thái: đăng ký lại học phần đã `CONFIRMED` bị từ chối `ALREADY_REGISTERED`, hủy lại học phần không `CONFIRMED` bị từ chối `NOT_CONFIRMED`, nên gửi lặp không tạo thêm `Outbox`. Tính idempotent của luồng sự kiện do `eventId` bảo đảm (5.4) |
| Dữ liệu cá nhân | Họ tên, email, số điện thoại chỉ xuất hiện trong body của IF-13, IF-14, không xuất hiện trong log, `TransactionLog` hay payload sự kiện (SR-03, BL-11) |
| Thời gian chờ | HTTP 3 giây, câu lệnh CSDL 2.000 ms (CFG-13) |

## Bước 5 – Identifying the Business Events

### 5.1. Event Catalog

| Mã | Tên sự kiện | Mô tả nghiệp vụ | Nguồn phát | Nơi nhận | Trigger | Loại | Đồng bộ / bất đồng bộ | Điều kiện phát | Phiên bản | BR / FR liên quan |
|---|---|---|---|---|---|---|---|---|---|---|
| EV-01 | `RegistrationConfirmed` | Sinh viên đăng ký thành công; mang snapshot đầy đủ học phần đang đăng ký (BL-15) | Academic | Integration Layer → Finance | Giao dịch đăng ký đạt BR-10 | Nghiệp vụ | Bất đồng bộ | `Outbox` được ghi cùng transaction, relay phát sau commit | 1.0 | BR-01, BR-02, BR-10; FR-01, FR-02, FR-03 |
| EV-02 | `RegistrationCancelled` | Sinh viên hủy một phần hoặc toàn bộ; mang snapshot còn lại, rỗng khi hủy hết (BL-13, BL-15) | Academic | Integration Layer → Finance | Giao dịch hủy đạt điều kiện | Nghiệp vụ | Bất đồng bộ | Như EV-01 | 1.0 | BR-03, BR-04, BR-07; FR-02, FR-06 |
| EV-03 | `ReceivableCreated` | Kết quả khoản thu khi tạo, cập nhật, kích hoạt lại hoặc chuyển `CANCELLED` (BL-14). Thay cho `ReceivableUpdated`: dự án dùng một hợp đồng kết quả với `changeType` | Finance | Integration Layer → Notification | Khoản thu lưu thành công và đổi số tiền hoặc trạng thái | Nghiệp vụ | Bất đồng bộ | Khoản thu và `ProcessedEvent` đã lưu. Không phát khi khoản `PAID` chỉ đánh dấu thủ công, khi bỏ qua do trùng hoặc cũ | 1.0 | BR-03, BR-05, BR-12; FR-03, FR-04 |
| EV-04 | `NotificationSent` | Thông báo đã gửi thành công qua kênh `EMAIL_SANDBOX` | Notification | Integration Layer | SMTP chấp nhận thư | Nghiệp vụ | Bất đồng bộ | `Notification.status` = `SENT` đã lưu | 1.0 | BR-05; FR-04 |
| EV-05 | `NotificationFailed` | Thông báo không gửi được, kèm `failureReason` | Notification | Integration Layer | Lỗi nghiệp vụ (`MISSING_CONTACT`, BR-13) hoặc hết lượt retry | Nghiệp vụ | Bất đồng bộ | `Notification.status` = `FAILED` đã lưu | 1.0 | BR-13; FR-04, FR-08 |
| EV-06 | `StepLogged` | Ghi một chặng xử lý vào `TransactionLog` | Academic, Finance, Notification | Integration Layer | Mỗi chặng của luồng có ghi ở Bước 7.4 | Kỹ thuật | Bất đồng bộ | Luôn phát; lỗi phát log không làm hỏng luồng nghiệp vụ | 1.0 | IR-04, MR-03; FR-05 |

Sự kiện kỹ thuật **có** trong dự án: EV-06 (`StepLogged`). Dự án **không có** sự kiện riêng cho DLQ hay lỗi nghiệp vụ: Integration Layer, Finance và Notification tự ghi chặng `RETRY`, `DLQ`, `REJECTED` vào `TransactionLog` khi xử lý message lỗi, và message lỗi nằm trong DLQ cùng header `x-attempt`, `x-error-category`, `x-error-code` (MR-02, FR-08). Dự án **không có** `ReceivableUpdated`: BL-14 quy định `ReceivableCreated` là sự kiện kết quả chung.

### 5.2. Chi tiết từng sự kiện

**Envelope chuẩn của mọi sự kiện**

| Trường | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `eventId` | string, `^evt-[0-9A-Za-z_-]+$` | Có | Định danh duy nhất của sự kiện; khóa idempotency (BR-08) |
| `transactionId` | string, `^trx-[0-9]{8}-[0-9a-z]{4,}$` | Có | Mã giao dịch xuyên suốt, không đổi từ đăng ký đến thông báo (IR-04) |
| `type` | string | Có | Tên sự kiện |
| `version` | string `"1.0"` | Có | Phiên bản hợp đồng (IR-02) |
| `timestamp` | string, ISO 8601 UTC `Z` | Có | Thời điểm nghiệp vụ, chính xác đến mili giây (BL-16) |
| `payload` | object | Có | Dữ liệu sự kiện |

#### EV-01 – `RegistrationConfirmed`

- **Nguồn → đích:** Academic → Integration Layer (IF-02, IF-03) → Finance (IF-04, IF-05)
- **Trigger:** Giao dịch đăng ký đạt BR-10 được commit
- **Điều kiện phát:** Mỗi giao dịch thành công có đúng một `Outbox` ghi cùng transaction (FR-02); `timestamp` tăng dần theo `studentId + semester` (BL-16)

| Trường payload | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `studentId` | string, `^SV[0-9]{3,8}$` | Có | Mã sinh viên (BL-10) |
| `semester` | string, `^[0-9]{4}-[123]$` | Có | Học kỳ (BL-09) |
| `courses` | array, ≥ 1 phần tử, không trùng | Có | Snapshot toàn bộ học phần đang đăng ký (BL-15) |
| `courses[].courseId` | string | Có | Mã học phần |
| `courses[].credits` | integer ≥ 1 | Có | Số tín chỉ |
| `courses[].type` | string `THEORY` / `PRACTICE` | Có | Loại học phần, căn cứ đơn giá (BR-01) |

**Ví dụ JSON hoàn chỉnh**

```json
{
  "eventId": "evt-9f3a1c20",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      {
        "courseId": "IT101",
        "credits": 3,
        "type": "THEORY"
      },
      {
        "courseId": "IT102",
        "credits": 2,
        "type": "PRACTICE"
      }
    ]
  }
}
```

**Hành vi consumer**

- **Thành công:** Finance tính lại khoản thu từ snapshot, tạo hoặc cập nhật theo BR-02, BR-03; phát EV-03.
- **Lỗi tạm thời (`TRANSIENT`):** Retry 3 lần theo CFG-04 (5, 30, 120 giây); hết lượt vào DLQ `RETRY_EXHAUSTED`.
- **Lỗi nghiệp vụ (`BUSINESS`):** Thiếu đơn giá: DLQ ngay `MISSING_RATE` (BR-06). Sai schema tại Integration Layer: DLQ ngay `SCHEMA_INVALID` hoặc `UNSUPPORTED_VERSION`.

#### EV-02 – `RegistrationCancelled`

- **Nguồn → đích:** Academic → Integration Layer (IF-02, IF-03) → Finance (IF-04, IF-05)
- **Trigger:** Giao dịch hủy đạt điều kiện được commit
- **Điều kiện phát:** Như EV-01; `courses` là snapshot còn lại sau khi hủy, rỗng khi hủy hết (BL-13, BL-15)

| Trường payload | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `studentId` | string, `^SV[0-9]{3,8}$` | Có | Mã sinh viên |
| `semester` | string, `^[0-9]{4}-[123]$` | Có | Học kỳ |
| `courses` | array, ≥ 0 phần tử, không trùng | Có | Snapshot học phần còn lại; rỗng khi hủy hết |
| `courses[].courseId` | string | Có | Mã học phần |
| `courses[].credits` | integer ≥ 1 | Có | Số tín chỉ |
| `courses[].type` | string `THEORY` / `PRACTICE` | Có | Loại học phần |

**Ví dụ JSON hoàn chỉnh**

```json
{
  "eventId": "evt-0b7c44de",
  "transactionId": "trx-20261127-d4e5f6",
  "type": "RegistrationCancelled",
  "version": "1.0",
  "timestamp": "2026-11-27T03:00:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      {
        "courseId": "IT101",
        "credits": 3,
        "type": "THEORY"
      }
    ]
  }
}
```

**Hành vi consumer**

- **Thành công:** Finance điều chỉnh khoản thu (BR-04): chưa thanh toán thì tính lại, rỗng thì `CANCELLED`; đã `PAID` thì đánh dấu thủ công (BR-07), không phát EV-03.
- **Lỗi tạm thời (`TRANSIENT`):** Như EV-01.
- **Lỗi nghiệp vụ (`BUSINESS`):** Như EV-01.

#### EV-03 – `ReceivableCreated`

- **Nguồn → đích:** Finance → Integration Layer (IF-06, IF-07) → Notification (IF-08)
- **Trigger:** Khoản thu được lưu thành công và đổi số tiền hoặc trạng thái
- **Điều kiện phát:** `eventId` kết quả = `eventId` nguồn + `-R` (BL-17); phát sau khi lưu khoản thu cùng `ProcessedEvent`

| Trường payload | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `receivableId` | string | Có | Định danh khoản thu |
| `studentId` | string, `^SV[0-9]{3,8}$` | Có | Mã sinh viên |
| `semester` | string, `^[0-9]{4}-[123]$` | Có | Học kỳ |
| `totalAmount` | integer ≥ 0 | Có | Tổng tiền VND (BR-01) |
| `currency` | string `VND` | Có | Tiền tệ |
| `status` | string `UNPAID` / `CANCELLED` / `PAID` | Có | Trạng thái khoản thu |
| `dueDate` | string `YYYY-MM-DD` | Có | Hạn nộp (BR-12, CFG-03) |
| `updatedAt` | string ISO 8601 UTC | Có | Thời điểm cập nhật số tiền (= `lastEventAt`, TF-04, BL-19) |
| `changeType` | string `CREATED` / `UPDATED` / `REACTIVATED` / `CANCELLED` | Có | Loại thay đổi, chọn mẫu thông báo (TF-03) |

**Ví dụ JSON hoàn chỉnh**

```json
{
  "eventId": "evt-9f3a1c20-R",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "ReceivableCreated",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.431Z",
  "payload": {
    "receivableId": "b7e1c2d4-5a10-4c7e-9a3f-2f6d8e0a1b11",
    "studentId": "SV001",
    "semester": "2026-1",
    "totalAmount": 2800000,
    "currency": "VND",
    "status": "UNPAID",
    "dueDate": "2026-12-11",
    "updatedAt": "2026-11-26T02:30:00.000Z",
    "changeType": "CREATED"
  }
}
```

**Hành vi consumer**

- **Thành công:** Notification tạo `Notification` mới theo `sourceEventId`, gửi theo mẫu `changeType`; phát EV-04 hoặc EV-05.
- **Lỗi tạm thời (`TRANSIENT`):** Retry 3 lần theo CFG-04; hết lượt vào DLQ `RETRY_EXHAUSTED`, khoản thu vẫn đúng.
- **Lỗi nghiệp vụ (`BUSINESS`):** Thiếu liên hệ (BR-13): `FAILED`, DLQ ngay `MISSING_CONTACT`, không hoàn tác khoản thu.

#### EV-04 – `NotificationSent`

- **Nguồn → đích:** Notification → Integration Layer (IF-09, IF-10)
- **Trigger:** Thông báo gửi thành công
- **Điều kiện phát:** `eventId` = `eventId` của EV-03 + `-N`

| Trường payload | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `notificationId` | string | Có | Định danh thông báo |
| `studentId` | string, `^SV[0-9]{3,8}$` | Có | Mã sinh viên |
| `semester` | string, `^[0-9]{4}-[123]$` | Có | Học kỳ |
| `status` | string `SENT` | Có | Trạng thái |
| `attemptCount` | integer ≥ 0 | Có | Số lần thử gửi |
| `sentAt` | string ISO 8601 UTC | Có | Thời điểm gửi |

**Ví dụ JSON hoàn chỉnh**

```json
{
  "eventId": "evt-9f3a1c20-R-N",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "NotificationSent",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.902Z",
  "payload": {
    "notificationId": "5c1e0d9a-7b44-4f0e-8a21-0c9d3e5f7a62",
    "studentId": "SV001",
    "semester": "2026-1",
    "status": "SENT",
    "attemptCount": 1,
    "sentAt": "2026-11-26T02:30:00.902Z"
  }
}
```

**Hành vi consumer**

- **Thành công:** Integration Layer ghi chặng `NOTIFICATION_SENT`; trạng thái giao dịch thành `NOTIFIED`.
- **Lỗi tạm thời (`TRANSIENT`):** Retry 3 lần theo CFG-04.
- **Lỗi nghiệp vụ (`BUSINESS`):** Sai schema: DLQ ngay.

#### EV-05 – `NotificationFailed`

- **Nguồn → đích:** Notification → Integration Layer (IF-09, IF-10)
- **Trigger:** Thông báo gửi lỗi
- **Điều kiện phát:** `eventId` = `eventId` của EV-03 + `-N`

| Trường payload | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `notificationId` | string | Có | Định danh thông báo |
| `studentId` | string, `^SV[0-9]{3,8}$` | Có | Mã sinh viên |
| `semester` | string, `^[0-9]{4}-[123]$` | Có | Học kỳ |
| `status` | string `FAILED` | Có | Trạng thái |
| `failureReason` | string, không rỗng | Có | Lý do, ví dụ `MISSING_CONTACT`, `RETRY_EXHAUSTED` |
| `attemptCount` | integer ≥ 0 | Có | Số lần thử gửi |

**Ví dụ JSON hoàn chỉnh**

```json
{
  "eventId": "evt-77aa10ce-R-N",
  "transactionId": "trx-20261128-778899",
  "type": "NotificationFailed",
  "version": "1.0",
  "timestamp": "2026-11-28T04:10:00.250Z",
  "payload": {
    "notificationId": "9d2f4b61-3c18-4e75-b0a9-6a1e8c2d5f03",
    "studentId": "SV009",
    "semester": "2026-1",
    "status": "FAILED",
    "failureReason": "MISSING_CONTACT",
    "attemptCount": 1
  }
}
```

**Hành vi consumer**

- **Thành công:** Integration Layer ghi chặng `NOTIFICATION_FAILED`; cảnh báo theo CFG-05 nếu vượt ngưỡng.
- **Lỗi tạm thời (`TRANSIENT`):** Retry 3 lần theo CFG-04.
- **Lỗi nghiệp vụ (`BUSINESS`):** Sai schema: DLQ ngay.

#### EV-06 – `StepLogged`

- **Nguồn → đích:** Academic, Finance, Notification → Integration Layer (IF-10, `integration.log`)
- **Trigger:** Mỗi chặng xử lý có ghi nhật ký
- **Điều kiện phát:** `eventId` = `{eventId nguồn}-L-{step}-{attempt}` nên phát lặp không tạo bản ghi trùng; không retry

| Trường payload | Kiểu | Bắt buộc | Ý nghĩa |
|---|---|---|---|
| `sourceSystem` | string | Có | Hệ thống ghi (`academic`, `integration`, `finance`, `notification`) |
| `sourceEventId` | string | Có | `eventId` của sự kiện nghiệp vụ liên quan |
| `sourceType` | string | Không | `type` của sự kiện nghiệp vụ |
| `step` | string | Có | Chặng (danh mục ở Bước 7.4) |
| `result` | string `OK` / `ERROR` / `SKIPPED` | Có | Kết quả chặng |
| `errorCategory` | string `TRANSIENT` / `BUSINESS` | Không | Phân loại lỗi |
| `errorCode` | string | Không | Mã lỗi |
| `attemptCount` | integer ≥ 0 | Không | Số lần thử |
| `loggedAt` | string ISO 8601 UTC | Có | Thời điểm ghi |

**Ví dụ JSON hoàn chỉnh**

```json
{
  "eventId": "evt-9f3a1c20-L-RECEIVABLE_APPLIED-0",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "StepLogged",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.402Z",
  "payload": {
    "sourceSystem": "finance",
    "sourceEventId": "evt-9f3a1c20",
    "sourceType": "RegistrationConfirmed",
    "step": "RECEIVABLE_APPLIED",
    "result": "OK",
    "attemptCount": 0,
    "loggedAt": "2026-11-26T02:30:00.402Z"
  }
}
```

**Hành vi consumer**

- **Thành công:** Integration Layer ghi một dòng `TransactionLog`; không chứa họ tên, email, số điện thoại, nội dung thông báo (SR-03).
- **Lỗi tạm thời (`TRANSIENT`):** Không retry: lỗi hợp đồng vào log kỹ thuật, không chặn luồng nghiệp vụ.
- **Lỗi nghiệp vụ (`BUSINESS`):** Không có.

### 5.3. Bản đồ sự kiện → hàng đợi (topology)

| Exchange | Loại | Routing key | Queue | Consumer | Queue retry | DLQ | TTL retry (CFG-04) |
|---|---|---|---|---|---|---|---|
| `academic.events` | topic | `registration.confirmed`, `registration.cancelled` | `il.registration.in` | Integration Layer | `il.registration.in.retry.1/2/3` | `il.registration.in.dlq` | 5 s / 30 s / 120 s |
| `integration.out` | topic | `finance.registration` | `finance.registration.in` | Finance | `finance.registration.in.retry.1/2/3` | `finance.registration.in.dlq` | 5 s / 30 s / 120 s |
| `finance.events` | topic | `receivable.created` | `il.receivable.in` | Integration Layer | `il.receivable.in.retry.1/2/3` | `il.receivable.in.dlq` | 5 s / 30 s / 120 s |
| `integration.out` | topic | `notification.receivable` | `notification.receivable.in` | Notification | `notification.receivable.in.retry.1/2/3` | `notification.receivable.in.dlq` | 5 s / 30 s / 120 s |
| `notification.events` | topic | `notification.sent`, `notification.failed` | `il.notification.result.in` | Integration Layer | `il.notification.result.in.retry.1/2/3` | `il.notification.result.in.dlq` | 5 s / 30 s / 120 s |
| `integration.log` | direct | `transaction.step` | `il.log.in` | Integration Layer | Không | Không | — |

Queue chính và DLQ là quorum queue bền vững; message `persistent`, publisher confirms bật. Queue retry có TTL cố định theo CFG-04 và dead-letter trở lại queue chính khi hết TTL.

```mermaid
flowchart LR
  A[Academic<br/>Outbox relay] -->|registration.confirmed<br/>registration.cancelled| X1((academic.events))
  X1 --> Q1[il.registration.in]
  Q1 --> IL1[Integration Layer<br/>validate, TF-01 / TF-02]
  IL1 -->|finance.registration| X2((integration.out))
  X2 --> Q2[finance.registration.in]
  Q2 --> F[Finance<br/>tính khoản thu]
  F -->|receivable.created| X3((finance.events))
  X3 --> Q3[il.receivable.in]
  Q3 --> IL2[Integration Layer<br/>validate, TF-03]
  IL2 -->|notification.receivable| X2
  X2 --> Q4[notification.receivable.in]
  Q4 --> N[Notification<br/>gửi email sandbox]
  N -->|notification.sent<br/>notification.failed| X4((notification.events))
  X4 --> Q5[il.notification.result.in]
  Q5 --> IL3[Integration Layer<br/>ghi TransactionLog]
  A -.->|transaction.step| X5((integration.log))
  F -.-> X5
  N -.-> X5
  X5 --> Q6[il.log.in]
  Q6 --> IL3
  Q1 -. lỗi .-> D1[retry 1, 2, 3 rồi DLQ]
  Q2 -. lỗi .-> D1
  Q4 -. lỗi .-> D1
```

Nhánh hủy: `RegistrationCancelled` đi cùng đường với `RegistrationConfirmed` (routing key `registration.cancelled` vào cùng queue `il.registration.in`); Finance phát `ReceivableCreated` với `changeType` = `UPDATED` hoặc `CANCELLED` khi khoản chưa thanh toán, không phát gì khi khoản đã `PAID`.

### 5.4. Quy ước sự kiện

| Hạng mục | Quy ước |
|---|---|
| Đặt tên sự kiện | `PascalCase`, dạng *Đối tượng + Hành động ở quá khứ* (`RegistrationConfirmed`); routing key `chữ.thường.dấu.chấm` (`registration.confirmed`); queue `<hệ thống>.<nội dung>.in`, retry `.retry.N`, DLQ `.dlq` |
| Versioning | `version` dạng `MAJOR.MINOR`; chi tiết tương thích ở 6.4. Mọi sự kiện hiện tại là `1.0` |
| Thứ tự | Không bảo đảm thứ tự toàn cục. Thứ tự theo `studentId + semester` được xét bằng `timestamp` (BL-16): Finance bỏ qua sự kiện cũ hơn `lastEventAt` (`SKIPPED_STALE`, BR-09); bằng nhau nhưng khác `eventId` thì DLQ `STALE_CONFLICT` |
| Trùng lặp | Giao nhận *at-least-once*; khóa idempotency là `consumerName + eventId` lưu trong `ProcessedEvent`; sự kiện trùng ghi `SKIPPED`, không áp dụng lại (BR-08). Nếu `resultPublished` = false thì phát lại sự kiện kết quả (BL-17) |
| Tương quan | `transactionId` sinh một lần tại Academic và giữ nguyên ở mọi sự kiện phát sinh (IR-04); `eventId` nguồn dạng `evt-<8 hex>`; `eventId` kết quả suy ra cố định: Finance `<eventId>-R`, Notification `<eventId>-N`; `StepLogged` `{eventId}-L-{step}-{attempt}` |
| Phân loại lỗi | **`TRANSIENT`** (CSDL, broker, SMTP tạm lỗi): retry 3 lần chờ 5, 30, 120 giây rồi DLQ `RETRY_EXHAUSTED`. **`BUSINESS`** (`SCHEMA_INVALID`, `UNSUPPORTED_VERSION`, `BAD_JSON`, `MISSING_RATE`, `MISSING_CONTACT`, `STALE_CONFLICT`): DLQ ngay, không retry |
| Header lỗi | Message vào DLQ mang `x-attempt`, `x-error-category`, `x-error-code`; nội dung giữ nguyên bản để phát lại (FR-08) |
| Xác nhận | Consumer chỉ `ack` sau khi lưu thay đổi và phát xong sự kiện kết quả; chưa xong thì không `ack` (BL-17) |

## Bước 6 – Identifying the Schema and Content Transformation Scenarios

### 6.1. Danh mục kịch bản biến đổi

| Mã | Tên | Nguồn → đích | Điểm thực hiện | Loại biến đổi | Sự kiện kích hoạt | Quy tắc BR |
|---|---|---|---|---|---|---|
| TF-01 | Đăng ký → dữ liệu tính phí | Schema Academic (EV-01) → định dạng Finance | Integration Layer | Schema, định dạng | EV-01 | BR-01, BR-02 |
| TF-02 | Hủy đăng ký → dữ liệu điều chỉnh khoản thu | Schema Academic (EV-02) → định dạng Finance | Integration Layer | Schema, định dạng | EV-02 | BR-03, BR-04, BR-07 |
| TF-03 | Khoản thu → nội dung thông báo | Schema Finance (EV-03) → định dạng Notification | Integration Layer | Schema, nội dung (chọn mẫu theo `changeType`), làm giàu | EV-03 | BR-05, BR-12 |
| TF-04 | Ánh xạ tên trường và trạng thái giữa các hệ thống | Toàn luồng | Integration Layer và Finance | Schema, định dạng | EV-01, EV-02, EV-03 | BR-01, BR-09 |

Làm giàu của TF-03: `templateCode` suy từ `changeType`. Tiền được tính ở Finance (BR-01), Integration Layer **không tính lại**; nội dung email (họ tên, số tiền định dạng `2.800.000`) do Notification hiển thị từ mẫu và `RecipientContact`, nên họ tên và email không đi qua Integration Layer (SR-03).

### 6.2. Bảng mapping trường dữ liệu

#### TF-01 – `RegistrationConfirmed` → dữ liệu tính phí (Finance)

| Trường nguồn | Kiểu nguồn | Quy tắc | Trường đích | Kiểu đích | Khi thiếu / sai | Ghi chú |
|---|---|---|---|---|---|---|
| `eventId` | string | Copy | `eventId` | string | Sai schema: DLQ `SCHEMA_INVALID` | Giữ nguyên để idempotency (BR-08) |
| `transactionId` | string | Copy | `transactionId` | string | Như trên | IR-04 |
| `type` | string | Copy | `type` | string | Như trên | `RegistrationConfirmed` |
| `version` | string | Copy | `version` | string | `UNSUPPORTED_VERSION` | 6.4 |
| `timestamp` | string | Copy | `timestamp` | string | `SCHEMA_INVALID` | Căn cứ BR-09 |
| — | — | Mặc định `CONFIRMED` | `payload.changeKind` | string | — | Suy từ `type` |
| `payload.studentId` | string | Copy | `payload.studentId` | string | `SCHEMA_INVALID` | BL-10 |
| `payload.semester` | string | Copy | `payload.semester` | string | `SCHEMA_INVALID` | BL-09 |
| `payload.courses[]` | array | Ánh xạ từng phần tử | `payload.items[]` | array | `SCHEMA_INVALID` nếu rỗng | Snapshot đầy đủ (BL-15) |
| `courses[].courseId` | string | Copy | `items[].courseId` | string | `SCHEMA_INVALID` | |
| `courses[].credits` | integer | Copy, kiểm tra ≥ 1 | `items[].credits` | integer | `SCHEMA_INVALID` | Không ép kiểu từ chuỗi |
| `courses[].type` | string | Đổi tên (TF-04) | `items[].courseType` | string | `SCHEMA_INVALID` nếu ngoài enum | Finance tra đơn giá theo `semester + courseType` (BL-02) |

#### TF-02 – `RegistrationCancelled` → dữ liệu điều chỉnh khoản thu (Finance)

| Trường nguồn | Kiểu nguồn | Quy tắc | Trường đích | Kiểu đích | Khi thiếu / sai | Ghi chú |
|---|---|---|---|---|---|---|
| `eventId`, `transactionId`, `type`, `version`, `timestamp` | string | Copy | cùng tên | string | Như TF-01 | |
| — | — | Mặc định `CANCELLED` | `payload.changeKind` | string | — | Suy từ `type` |
| `payload.studentId`, `payload.semester` | string | Copy | cùng tên | string | `SCHEMA_INVALID` | |
| `payload.courses[]` | array (≥ 0) | Ánh xạ từng phần tử | `payload.items[]` | array (≥ 0) | `SCHEMA_INVALID` | Rỗng khi hủy hết: Finance chuyển `CANCELLED`, `totalAmount` = 0 (BR-04) |
| `courses[].type` | string | Đổi tên (TF-04) | `items[].courseType` | string | `SCHEMA_INVALID` | Các trường còn lại như TF-01 |

#### TF-03 – `ReceivableCreated` → dữ liệu thông báo (Notification)

| Trường nguồn | Kiểu nguồn | Quy tắc | Trường đích | Kiểu đích | Khi thiếu / sai | Ghi chú |
|---|---|---|---|---|---|---|
| `eventId`, `transactionId`, `type`, `version`, `timestamp` | string | Copy | cùng tên | string | `SCHEMA_INVALID` | `eventId` kết thúc `-R` |
| `payload.studentId`, `payload.semester` | string | Copy | cùng tên | string | `SCHEMA_INVALID` | Họ tên, email do Notification tra từ `RecipientContact` |
| `payload.changeType` | string | Tra cứu: `CREATED`→`RECEIVABLE_CREATED`, `UPDATED`→`RECEIVABLE_UPDATED`, `REACTIVATED`→`RECEIVABLE_REACTIVATED`, `CANCELLED`→`RECEIVABLE_CANCELLED` | `payload.templateCode` | string | Giá trị lạ: `SCHEMA_INVALID` | Mẫu nội dung ở Notification (BR-05) |
| `payload.totalAmount` | integer | Đổi tên (TF-04), không tính lại | `payload.amountVnd` | integer | `SCHEMA_INVALID` nếu âm | Đúng bằng tổng ở Finance (BR-01) |
| `payload.currency` | string | Copy | `payload.currency` | string | `SCHEMA_INVALID` | Luôn `VND` |
| `payload.dueDate` | string | Copy | `payload.dueDate` | string | `SCHEMA_INVALID` | `YYYY-MM-DD` (BR-12) |
| `payload.updatedAt` | string | Đổi tên (TF-04) | `payload.amountUpdatedAt` | string | `SCHEMA_INVALID` | Căn cứ BL-19 |
| `payload.status` | string | Đổi tên (TF-04) | `payload.receivableStatus` | string | `SCHEMA_INVALID` | |
| `payload.receivableId` | string | Loại bỏ | — | — | — | Notification đối chiếu theo `studentId + semester` và `eventId` |

#### TF-04 – Ánh xạ tên trường và trạng thái

| Khái niệm | Academic | Finance (lưu) | Sự kiện EV-03 | Notification | Quy tắc |
|---|---|---|---|---|---|
| Loại học phần | `courses[].type` | `items[].courseType` | — | — | Đổi tên tại TF-01, TF-02 |
| Thời điểm cập nhật số tiền | — | `Receivable.lastEventAt` | `payload.updatedAt` | `amountUpdatedAt` | Finance đặt `updatedAt` = `lastEventAt` khi phát EV-03; Integration Layer đổi tên tại TF-03 |
| Tổng tiền | — | `Receivable.totalAmount` | `payload.totalAmount` | `amountVnd` | Chỉ đổi tên, không tính lại |
| Trạng thái khoản thu | — | `Receivable.status` | `payload.status` | `receivableStatus` | Giá trị `UNPAID`, `PAID`, `CANCELLED` giữ nguyên |
| Kiểu thay đổi | `type` (`RegistrationConfirmed` / `RegistrationCancelled`) | — | `payload.changeType` | `templateCode` | `RegistrationConfirmed`→`changeKind` `CONFIRMED`; `RegistrationCancelled`→`CANCELLED`; `changeType`→`templateCode` |

Quy tắc tính học phí (BR-01) ở Finance: `amount` của mỗi dòng = `credits × unitPrice`; `totalAmount` = tổng `amount` các dòng. Toàn bộ là số nguyên VND, đơn giá nguyên VND nên **không có làm tròn** (CFG-01, CFG-02). Ví dụ: 3 × 500.000 + 2 × 650.000 = 2.800.000 VND.

### 6.3. JSON Schema (draft 2020-12) cho từng sự kiện

Schema nằm ở thư mục `schemas/` của dự án, tên `<Sự kiện>-1.0.json`, được Integration Layer nạp khi dùng lần đầu. Mỗi sự kiện có schema cho **định dạng nguồn** (envelope và payload); EV-01, EV-02, EV-03 có thêm schema **định dạng đích** sau biến đổi.

#### 6.3.1. EV-01 – `RegistrationConfirmed` (định dạng nguồn)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:RegistrationConfirmed:1.0",
  "title": "RegistrationConfirmed 1.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "RegistrationConfirmed"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "studentId",
        "semester",
        "courses"
      ],
      "properties": {
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "courses": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "courseId",
              "credits",
              "type"
            ],
            "properties": {
              "courseId": {
                "type": "string",
                "pattern": "^[A-Z]{2,4}[0-9]{3}$"
              },
              "credits": {
                "type": "integer",
                "minimum": 1
              },
              "type": {
                "type": "string",
                "enum": [
                  "THEORY",
                  "PRACTICE"
                ]
              }
            }
          }
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-9f3a1c20",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      {
        "courseId": "IT101",
        "credits": 3,
        "type": "THEORY"
      },
      {
        "courseId": "IT102",
        "credits": 2,
        "type": "PRACTICE"
      }
    ]
  }
}
```

**Ví dụ không hợp lệ:** `payload.courses[0].credits` là chuỗi thay vì số nguyên → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-9f3a1c20",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      {
        "courseId": "IT101",
        "credits": "3",
        "type": "THEORY"
      },
      {
        "courseId": "IT102",
        "credits": 2,
        "type": "PRACTICE"
      }
    ]
  }
}
```

#### 6.3.2. EV-02 – `RegistrationCancelled` (định dạng nguồn)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:RegistrationCancelled:1.0",
  "title": "RegistrationCancelled 1.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "RegistrationCancelled"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "studentId",
        "semester",
        "courses"
      ],
      "properties": {
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "courses": {
          "type": "array",
          "minItems": 0,
          "uniqueItems": true,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "courseId",
              "credits",
              "type"
            ],
            "properties": {
              "courseId": {
                "type": "string",
                "pattern": "^[A-Z]{2,4}[0-9]{3}$"
              },
              "credits": {
                "type": "integer",
                "minimum": 1
              },
              "type": {
                "type": "string",
                "enum": [
                  "THEORY",
                  "PRACTICE"
                ]
              }
            }
          }
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-0b7c44de",
  "transactionId": "trx-20261127-d4e5f6",
  "type": "RegistrationCancelled",
  "version": "1.0",
  "timestamp": "2026-11-27T03:00:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      {
        "courseId": "IT101",
        "credits": 3,
        "type": "THEORY"
      }
    ]
  }
}
```

**Ví dụ không hợp lệ:** `semester` có `N` = 4 ngoài {1, 2, 3} → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-0b7c44de",
  "transactionId": "trx-20261127-d4e5f6",
  "type": "RegistrationCancelled",
  "version": "1.0",
  "timestamp": "2026-11-27T03:00:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-4",
    "courses": [
      {
        "courseId": "IT101",
        "credits": 3,
        "type": "THEORY"
      }
    ]
  }
}
```

#### 6.3.3. EV-03 – `ReceivableCreated` (định dạng nguồn)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:ReceivableCreated:1.0",
  "title": "ReceivableCreated 1.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "ReceivableCreated"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "receivableId",
        "studentId",
        "semester",
        "totalAmount",
        "currency",
        "status",
        "dueDate",
        "updatedAt",
        "changeType"
      ],
      "properties": {
        "receivableId": {
          "type": "string",
          "minLength": 1
        },
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "totalAmount": {
          "type": "integer",
          "minimum": 0
        },
        "currency": {
          "const": "VND"
        },
        "status": {
          "type": "string",
          "enum": [
            "UNPAID",
            "CANCELLED",
            "PAID"
          ]
        },
        "dueDate": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
        },
        "updatedAt": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
        },
        "changeType": {
          "type": "string",
          "enum": [
            "CREATED",
            "UPDATED",
            "REACTIVATED",
            "CANCELLED"
          ]
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-9f3a1c20-R",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "ReceivableCreated",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.431Z",
  "payload": {
    "receivableId": "b7e1c2d4-5a10-4c7e-9a3f-2f6d8e0a1b11",
    "studentId": "SV001",
    "semester": "2026-1",
    "totalAmount": 2800000,
    "currency": "VND",
    "status": "UNPAID",
    "dueDate": "2026-12-11",
    "updatedAt": "2026-11-26T02:30:00.000Z",
    "changeType": "CREATED"
  }
}
```

**Ví dụ không hợp lệ:** `changeType` ngoài enum → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-9f3a1c20-R",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "ReceivableCreated",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.431Z",
  "payload": {
    "receivableId": "b7e1c2d4-5a10-4c7e-9a3f-2f6d8e0a1b11",
    "studentId": "SV001",
    "semester": "2026-1",
    "totalAmount": 2800000,
    "currency": "VND",
    "status": "UNPAID",
    "dueDate": "2026-12-11",
    "updatedAt": "2026-11-26T02:30:00.000Z",
    "changeType": "REOPENED"
  }
}
```

#### 6.3.4. EV-04 – `NotificationSent`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:NotificationSent:1.0",
  "title": "NotificationSent 1.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "NotificationSent"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "notificationId",
        "studentId",
        "semester",
        "status",
        "attemptCount",
        "sentAt"
      ],
      "properties": {
        "notificationId": {
          "type": "string",
          "minLength": 1
        },
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "status": {
          "const": "SENT"
        },
        "attemptCount": {
          "type": "integer",
          "minimum": 0
        },
        "sentAt": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-9f3a1c20-R-N",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "NotificationSent",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.902Z",
  "payload": {
    "notificationId": "5c1e0d9a-7b44-4f0e-8a21-0c9d3e5f7a62",
    "studentId": "SV001",
    "semester": "2026-1",
    "status": "SENT",
    "attemptCount": 1,
    "sentAt": "2026-11-26T02:30:00.902Z"
  }
}
```

**Ví dụ không hợp lệ:** `status` phải là `SENT` → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-9f3a1c20-R-N",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "NotificationSent",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.902Z",
  "payload": {
    "notificationId": "5c1e0d9a-7b44-4f0e-8a21-0c9d3e5f7a62",
    "studentId": "SV001",
    "semester": "2026-1",
    "status": "FAILED",
    "attemptCount": 1,
    "sentAt": "2026-11-26T02:30:00.902Z"
  }
}
```

#### 6.3.5. EV-05 – `NotificationFailed`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:NotificationFailed:1.0",
  "title": "NotificationFailed 1.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "NotificationFailed"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "notificationId",
        "studentId",
        "semester",
        "status",
        "failureReason",
        "attemptCount"
      ],
      "properties": {
        "notificationId": {
          "type": "string",
          "minLength": 1
        },
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "status": {
          "const": "FAILED"
        },
        "failureReason": {
          "type": "string",
          "minLength": 1
        },
        "attemptCount": {
          "type": "integer",
          "minimum": 0
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-77aa10ce-R-N",
  "transactionId": "trx-20261128-778899",
  "type": "NotificationFailed",
  "version": "1.0",
  "timestamp": "2026-11-28T04:10:00.250Z",
  "payload": {
    "notificationId": "9d2f4b61-3c18-4e75-b0a9-6a1e8c2d5f03",
    "studentId": "SV009",
    "semester": "2026-1",
    "status": "FAILED",
    "failureReason": "MISSING_CONTACT",
    "attemptCount": 1
  }
}
```

**Ví dụ không hợp lệ:** thiếu `failureReason` → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-77aa10ce-R-N",
  "transactionId": "trx-20261128-778899",
  "type": "NotificationFailed",
  "version": "1.0",
  "timestamp": "2026-11-28T04:10:00.250Z",
  "payload": {
    "notificationId": "9d2f4b61-3c18-4e75-b0a9-6a1e8c2d5f03",
    "studentId": "SV009",
    "semester": "2026-1",
    "status": "FAILED",
    "attemptCount": 1
  }
}
```

#### 6.3.6. EV-06 – `StepLogged`

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:StepLogged:1.0",
  "title": "StepLogged 1.0",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "StepLogged"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "sourceSystem",
        "sourceEventId",
        "step",
        "result",
        "loggedAt"
      ],
      "properties": {
        "sourceSystem": {
          "type": "string"
        },
        "sourceEventId": {
          "type": "string"
        },
        "sourceType": {
          "type": "string"
        },
        "step": {
          "type": "string"
        },
        "result": {
          "type": "string",
          "enum": [
            "OK",
            "ERROR",
            "SKIPPED"
          ]
        },
        "errorCategory": {
          "type": "string",
          "enum": [
            "TRANSIENT",
            "BUSINESS"
          ]
        },
        "errorCode": {
          "type": "string"
        },
        "attemptCount": {
          "type": "integer",
          "minimum": 0
        },
        "loggedAt": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-9f3a1c20-L-RECEIVABLE_APPLIED-0",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "StepLogged",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.402Z",
  "payload": {
    "sourceSystem": "finance",
    "sourceEventId": "evt-9f3a1c20",
    "sourceType": "RegistrationConfirmed",
    "step": "RECEIVABLE_APPLIED",
    "result": "OK",
    "attemptCount": 0,
    "loggedAt": "2026-11-26T02:30:00.402Z"
  }
}
```

**Ví dụ không hợp lệ:** `result` ngoài enum {OK, ERROR, SKIPPED} → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-9f3a1c20-L-RECEIVABLE_APPLIED-0",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "StepLogged",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.402Z",
  "payload": {
    "sourceSystem": "finance",
    "sourceEventId": "evt-9f3a1c20",
    "sourceType": "RegistrationConfirmed",
    "step": "RECEIVABLE_APPLIED",
    "result": "DONE",
    "attemptCount": 0,
    "loggedAt": "2026-11-26T02:30:00.402Z"
  }
}
```

#### 6.3.7. EV-01 sau TF-01 (định dạng đích Finance)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:target:FinanceRegistrationConfirmed:1.0",
  "title": "FinanceRegistrationConfirmed 1.0 (định dạng đích)",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "RegistrationConfirmed"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "studentId",
        "semester",
        "changeKind",
        "items"
      ],
      "properties": {
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "changeKind": {
          "const": "CONFIRMED"
        },
        "items": {
          "type": "array",
          "minItems": 1,
          "uniqueItems": true,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "courseId",
              "credits",
              "courseType"
            ],
            "properties": {
              "courseId": {
                "type": "string",
                "pattern": "^[A-Z]{2,4}[0-9]{3}$"
              },
              "credits": {
                "type": "integer",
                "minimum": 1
              },
              "courseType": {
                "type": "string",
                "enum": [
                  "THEORY",
                  "PRACTICE"
                ]
              }
            }
          }
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-9f3a1c20",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "changeKind": "CONFIRMED",
    "items": [
      {
        "courseId": "IT101",
        "credits": 3,
        "courseType": "THEORY"
      },
      {
        "courseId": "IT102",
        "credits": 2,
        "courseType": "PRACTICE"
      }
    ]
  }
}
```

**Ví dụ không hợp lệ:** `changeKind` phải là `CONFIRMED` → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-9f3a1c20",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "changeKind": "CANCELLED",
    "items": [
      {
        "courseId": "IT101",
        "credits": 3,
        "courseType": "THEORY"
      },
      {
        "courseId": "IT102",
        "credits": 2,
        "courseType": "PRACTICE"
      }
    ]
  }
}
```

#### 6.3.8. EV-02 sau TF-02 (định dạng đích Finance)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:target:FinanceRegistrationCancelled:1.0",
  "title": "FinanceRegistrationCancelled 1.0 (định dạng đích)",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "RegistrationCancelled"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "studentId",
        "semester",
        "changeKind",
        "items"
      ],
      "properties": {
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "changeKind": {
          "const": "CANCELLED"
        },
        "items": {
          "type": "array",
          "minItems": 0,
          "uniqueItems": true,
          "items": {
            "type": "object",
            "additionalProperties": false,
            "required": [
              "courseId",
              "credits",
              "courseType"
            ],
            "properties": {
              "courseId": {
                "type": "string",
                "pattern": "^[A-Z]{2,4}[0-9]{3}$"
              },
              "credits": {
                "type": "integer",
                "minimum": 1
              },
              "courseType": {
                "type": "string",
                "enum": [
                  "THEORY",
                  "PRACTICE"
                ]
              }
            }
          }
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-0b7c44de",
  "transactionId": "trx-20261127-d4e5f6",
  "type": "RegistrationCancelled",
  "version": "1.0",
  "timestamp": "2026-11-27T03:00:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "changeKind": "CANCELLED",
    "items": [
      {
        "courseId": "IT101",
        "credits": 3,
        "courseType": "THEORY"
      }
    ]
  }
}
```

**Ví dụ không hợp lệ:** `courseType` ngoài enum → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-0b7c44de",
  "transactionId": "trx-20261127-d4e5f6",
  "type": "RegistrationCancelled",
  "version": "1.0",
  "timestamp": "2026-11-27T03:00:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "changeKind": "CANCELLED",
    "items": [
      {
        "courseId": "IT101",
        "credits": 3,
        "courseType": "LAB"
      }
    ]
  }
}
```

#### 6.3.9. EV-03 sau TF-03 (định dạng đích Notification)

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "$id": "urn:thht:target:NotificationReceivable:1.0",
  "title": "NotificationReceivable 1.0 (định dạng đích)",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "eventId",
    "transactionId",
    "type",
    "version",
    "timestamp",
    "payload"
  ],
  "properties": {
    "eventId": {
      "type": "string",
      "pattern": "^evt-[0-9A-Za-z_-]+$"
    },
    "transactionId": {
      "type": "string",
      "pattern": "^trx-[0-9]{8}-[0-9a-z]{4,}$"
    },
    "type": {
      "const": "ReceivableCreated"
    },
    "version": {
      "const": "1.0"
    },
    "timestamp": {
      "type": "string",
      "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
    },
    "payload": {
      "type": "object",
      "additionalProperties": false,
      "required": [
        "studentId",
        "semester",
        "templateCode",
        "amountVnd",
        "currency",
        "dueDate",
        "amountUpdatedAt",
        "receivableStatus"
      ],
      "properties": {
        "studentId": {
          "type": "string",
          "pattern": "^SV[0-9]{3,8}$"
        },
        "semester": {
          "type": "string",
          "pattern": "^[0-9]{4}-[123]$"
        },
        "templateCode": {
          "type": "string",
          "enum": [
            "RECEIVABLE_CREATED",
            "RECEIVABLE_UPDATED",
            "RECEIVABLE_REACTIVATED",
            "RECEIVABLE_CANCELLED"
          ]
        },
        "amountVnd": {
          "type": "integer",
          "minimum": 0
        },
        "currency": {
          "const": "VND"
        },
        "dueDate": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}$"
        },
        "amountUpdatedAt": {
          "type": "string",
          "pattern": "^[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\\.[0-9]{1,6})?Z$"
        },
        "receivableStatus": {
          "type": "string",
          "enum": [
            "UNPAID",
            "CANCELLED",
            "PAID"
          ]
        }
      }
    }
  }
}
```

**Ví dụ hợp lệ**

```json
{
  "eventId": "evt-9f3a1c20-R",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "ReceivableCreated",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.431Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "templateCode": "RECEIVABLE_CREATED",
    "amountVnd": 2800000,
    "currency": "VND",
    "dueDate": "2026-12-11",
    "amountUpdatedAt": "2026-11-26T02:30:00.000Z",
    "receivableStatus": "UNPAID"
  }
}
```

**Ví dụ không hợp lệ:** `amountVnd` âm → `SCHEMA_INVALID`.

```json
{
  "eventId": "evt-9f3a1c20-R",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "ReceivableCreated",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.431Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "templateCode": "RECEIVABLE_CREATED",
    "amountVnd": -1,
    "currency": "VND",
    "dueDate": "2026-12-11",
    "amountUpdatedAt": "2026-11-26T02:30:00.000Z",
    "receivableStatus": "UNPAID"
  }
}
```

**Envelope chung.** Integration Layer kiểm tra trước hết envelope: có đủ sáu trường, `type` khớp `^[A-Z][A-Za-z]+$`, `version` khớp `^[0-9]+\.[0-9]+$`; sau đó chọn schema theo cặp `type` và `version` rồi kiểm tra payload (`schemas/envelope-1.0.json`).

### 6.4. Đặc tả transformation

**Thứ tự xử lý tại Integration Layer** (mỗi message):

1. Đọc JSON; không đọc được: DLQ `BAD_JSON` (`BUSINESS`).
2. Kiểm tra envelope và chọn schema theo `type` + `version`; phiên bản không hỗ trợ: DLQ `UNSUPPORTED_VERSION`; sai schema: DLQ `SCHEMA_INVALID`. Ghi chặng `REJECTED` cùng `DLQ`.
3. Ghi chặng `VALIDATED`.
4. Biến đổi theo TF-01, TF-02 hoặc TF-03; ghi chặng `TRANSFORMED`.
5. Định tuyến: publish tới `integration.out` với routing key `finance.registration` hoặc `notification.receivable`; chờ publisher confirm; ghi chặng `FORWARDED`.
6. `ack` message nguồn. Lỗi hạ tầng ở bước 3–5 là `TRANSIENT`: retry theo CFG-04.

**Message sai schema.** Không biến đổi, không chuyển tiếp; chuyển DLQ ngay (không retry) kèm `x-error-category` = `BUSINESS`, `x-error-code`, nội dung nguyên bản. Log và `TransactionLog` chỉ chứa `transactionId`, `eventId` (nếu đọc được), `type`, `errorCode` và **đường dẫn** trường lỗi (ví dụ `payload.semester`), **không** chứa giá trị của trường (SR-03).

**Chính sách version schema**

| Quy tắc | Nội dung |
|---|---|
| Dạng phiên bản | `MAJOR.MINOR` trong envelope `version` |
| Tương thích ngược (nâng `MINOR`) | Chỉ thêm trường **tùy chọn** hoặc mở rộng enum ở phía producer; consumer cũ vẫn xử lý được bản mới. Schema `MINOR` mới cho phép trường mới; không đổi tên hay xóa trường |
| Tương thích xuôi | Consumer chỉ tin các trường đã biết ở `MAJOR` của mình; schema đặt `additionalProperties: false`, vì vậy producer **không** được thêm trường trước khi Integration Layer nạp schema mới |
| Thay đổi phá vỡ (nâng `MAJOR`) | Đổi tên, xóa, đổi kiểu hoặc thêm trường bắt buộc |
| Chạy song song hai version | Integration Layer nạp đồng thời schema `1.x` và `2.x`; định tuyến theo `version`; dùng biến đổi riêng cho từng `MAJOR` để đưa về định dạng đích đang chạy ở Finance, Notification. Thời gian song song: tối thiểu hết thời gian sống của message tồn trong queue và DLQ |
| Quy tắc nâng version | (1) Thêm schema mới vào `schemas/`; (2) triển khai Integration Layer biết cả hai version; (3) chuyển producer sang version mới; (4) khi queue và DLQ không còn message version cũ, gỡ schema cũ. `version` không hỗ trợ bị từ chối `UNSUPPORTED_VERSION` |

**Ví dụ trước và sau biến đổi** (dữ liệu demo SV001, học kỳ `2026-1`)

*TF-01* – trước:

```json
{
  "eventId": "evt-9f3a1c20",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      {
        "courseId": "IT101",
        "credits": 3,
        "type": "THEORY"
      },
      {
        "courseId": "IT102",
        "credits": 2,
        "type": "PRACTICE"
      }
    ]
  }
}
```

Sau:

```json
{
  "eventId": "evt-9f3a1c20",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "RegistrationConfirmed",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "changeKind": "CONFIRMED",
    "items": [
      {
        "courseId": "IT101",
        "credits": 3,
        "courseType": "THEORY"
      },
      {
        "courseId": "IT102",
        "credits": 2,
        "courseType": "PRACTICE"
      }
    ]
  }
}
```

*TF-02 (hủy IT102, còn IT101)* – trước:

```json
{
  "eventId": "evt-0b7c44de",
  "transactionId": "trx-20261127-d4e5f6",
  "type": "RegistrationCancelled",
  "version": "1.0",
  "timestamp": "2026-11-27T03:00:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "courses": [
      {
        "courseId": "IT101",
        "credits": 3,
        "type": "THEORY"
      }
    ]
  }
}
```

Sau:

```json
{
  "eventId": "evt-0b7c44de",
  "transactionId": "trx-20261127-d4e5f6",
  "type": "RegistrationCancelled",
  "version": "1.0",
  "timestamp": "2026-11-27T03:00:00.000Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "changeKind": "CANCELLED",
    "items": [
      {
        "courseId": "IT101",
        "credits": 3,
        "courseType": "THEORY"
      }
    ]
  }
}
```

*TF-03 (khoản thu mới 2.800.000 VND)* – trước:

```json
{
  "eventId": "evt-9f3a1c20-R",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "ReceivableCreated",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.431Z",
  "payload": {
    "receivableId": "b7e1c2d4-5a10-4c7e-9a3f-2f6d8e0a1b11",
    "studentId": "SV001",
    "semester": "2026-1",
    "totalAmount": 2800000,
    "currency": "VND",
    "status": "UNPAID",
    "dueDate": "2026-12-11",
    "updatedAt": "2026-11-26T02:30:00.000Z",
    "changeType": "CREATED"
  }
}
```

Sau:

```json
{
  "eventId": "evt-9f3a1c20-R",
  "transactionId": "trx-20261126-a1b2c3",
  "type": "ReceivableCreated",
  "version": "1.0",
  "timestamp": "2026-11-26T02:30:00.431Z",
  "payload": {
    "studentId": "SV001",
    "semester": "2026-1",
    "templateCode": "RECEIVABLE_CREATED",
    "amountVnd": 2800000,
    "currency": "VND",
    "dueDate": "2026-12-11",
    "amountUpdatedAt": "2026-11-26T02:30:00.000Z",
    "receivableStatus": "UNPAID"
  }
}
```

TF-04 áp dụng trong ba ví dụ trên: `type` → `courseType`, `totalAmount` → `amountVnd`, `updatedAt` → `amountUpdatedAt`, `status` → `receivableStatus`, `changeType` → `templateCode`.

### 6.5. Ma trận kiểm thử schema và biến đổi

| Mã | Kịch bản | Đầu vào | Đầu ra mong đợi | TC liên quan |
|---|---|---|---|---|
| TS-01 | TF-01 đúng | EV-01 SV001 `2026-1`, IT101 (3 LT), IT102 (2 TH) | `changeKind` `CONFIRMED`, 2 dòng `items`; Finance tạo khoản 2.800.000 VND `UNPAID` | TC-01 |
| TS-02 | TF-01 với snapshot thêm học phần | EV-01 có IT101, IT102, IT103 | Khoản thu cập nhật thành 4.300.000 VND, một bản ghi | TC-03 |
| TS-03 | TF-02 hủy một phần | EV-02 còn IT101, IT103 | `changeKind` `CANCELLED`; khoản thu 3.000.000 VND | TC-04 |
| TS-04 | TF-02 hủy hết | EV-02 `courses` rỗng | `items` rỗng; khoản thu 0 VND, `CANCELLED` | TC-04 |
| TS-05 | TF-02 khi khoản `PAID` | EV-02 sau khi giả lập `PAID` | Số tiền, trạng thái giữ nguyên; `needsManualReview` = true; không có EV-03 | TC-05 |
| TS-06 | TF-03 mỗi `changeType` | EV-03 lần lượt `CREATED`, `UPDATED`, `REACTIVATED`, `CANCELLED` | `templateCode` tương ứng; `amountVnd` bằng `totalAmount` | TC-01, TC-04 |
| TS-07 | TF-04 đổi tên trường | EV-01, EV-03 | `type`→`courseType`, `totalAmount`→`amountVnd`, `updatedAt`→`amountUpdatedAt` | TC-01 |
| TS-08 | Thiếu trường bắt buộc | EV-01 không có `payload.courses` | DLQ `SCHEMA_INVALID`; không tới Finance | TC-09 |
| TS-09 | Sai kiểu | `credits` là chuỗi `"3"` | DLQ `SCHEMA_INVALID` | TC-09 |
| TS-10 | Sai mẫu `semester` | `2026-4` | DLQ `SCHEMA_INVALID` | TC-09 |
| TS-11 | Phiên bản không hỗ trợ | `version` = `2.0` | DLQ `UNSUPPORTED_VERSION` | TC-09 |
| TS-12 | Không phải JSON | Chuỗi không đọc được | DLQ `BAD_JSON` | TC-09 |
| TS-13 | Trường thừa chứa dữ liệu cá nhân | `payload.email` | DLQ `SCHEMA_INVALID`; log không chứa giá trị email (SR-03) | TC-09 |
| TS-14 | Thiếu đơn giá | EV-01 có học phần `PRACTICE`, đơn giá không hiệu lực | DLQ `MISSING_RATE`, không retry; không khoản thu, không thông báo; sau khi bổ sung đơn giá và phát lại, khoản thu 2.800.000 VND | TC-07 |
| TS-15 | Đầu ra biến đổi đạt schema đích | Mọi ví dụ TF-01…TF-03 | Hợp lệ theo `FinanceRegistration*`, `NotificationReceivable` | TC-01, TC-09 |
| TS-16 | Sự kiện trùng `eventId` | EV-01 gửi lại | `SKIPPED`, một khoản thu | TC-03 |

## Ma trận truy vết (Bước 4–6)

| FR / IR / BR | Giao diện | Sự kiện | Biến đổi | Kiểm thử schema | TC |
|---|---|---|---|---|---|
| FR-01, BR-10 | IF-01 | — | — | — | TC-01, TC-02 |
| FR-02, IR-01 | IF-01, IF-02 | EV-01, EV-02 | — | — | TC-01, TC-04, TC-06 |
| FR-03, BR-01, BR-02, BR-03 | IF-04, IF-05, IF-06 | EV-01, EV-03 | TF-01, TF-04 | TS-01, TS-02, TS-07, TS-16 | TC-01, TC-03 |
| FR-06, BR-04, BR-07 | IF-01, IF-05, IF-12 | EV-02 | TF-02 | TS-03, TS-04, TS-05 | TC-04, TC-05 |
| FR-04, BR-05, BR-13 | IF-07, IF-08, IF-09, IF-16 | EV-03, EV-04, EV-05 | TF-03 | TS-06 | TC-01, TC-08 |
| FR-05, MR-03 | IF-10, IF-11 | EV-04, EV-05, EV-06 | — | — | TC-01, TC-10 |
| FR-07, BR-06 | IF-12, IF-13 | — | — | TS-14 | TC-02, TC-07 |
| FR-08, MR-02 | IF-15 | EV-01, EV-03 | — | TS-14 | TC-06, TC-07 |
| IR-02 | IF-03, IF-07, IF-10 | EV-01…EV-06 | — | TS-08…TS-13 | TC-09 |
| IR-03 | IF-03, IF-04, IF-07 | EV-01, EV-02, EV-03 | TF-01, TF-02, TF-03, TF-04 | TS-01…TS-07, TS-15 | TC-01, TC-09 |
| IR-04 | IF-01…IF-10 | EV-01…EV-06 | TF-01, TF-02, TF-03 | TS-15 | TC-01, TC-09 |
| BR-08, BR-09, NFR-03 | IF-05, IF-08 | EV-01, EV-03 | — | TS-16 | TC-03, TC-06 |
| MR-01, MR-04, BR-06 | IF-03, IF-05, IF-08, IF-10 | EV-01, EV-03, EV-06 | — | TS-14 | TC-06, TC-07, TC-08 |
| SR-01, SR-02 | IF-01, IF-11…IF-15 | — | — | — | TC-10 |
| SR-03 | IF-10, IF-11 | EV-06 | — | TS-13 | TC-09, TC-10 |
| DR-03, BR-02 | IF-05 | EV-01 | — | TS-02, TS-16 | TC-03, TC-10 |

## Tham số bổ sung (CFG-xx mới, nếu có)

Bước 4–6 không định nghĩa thêm tham số ngoài CFG-01…CFG-09 của Bước 1–3. Các tham số triển khai CFG-10…CFG-14 được quy định ở hồ sơ Bước 7–8.

## Ghi chú nguồn

- Tên và thứ tự Bước 4–6 (*Identifying Application Interfaces*, *Identifying the Business Events*, *Identifying the Schema and Content Transformation Scenarios*) theo Linthicum (1999), trong *System Integration and Architecture*, Lesson 5.
- Toàn bộ nội dung và sản phẩm trong hồ sơ là thiết kế của nhóm cho đề tài BTL Chủ đề 09.
