# PROMPT: Thực hiện Bước 1–3 của quy trình 12 bước Application Integration

## 1. Vai trò

Bạn là một **Business Analyst kiêm Solution/Integration Architect** có kinh nghiệm triển khai dự án tích hợp hệ thống trong lĩnh vực giáo dục đại học. Bạn thành thạo mô hình hóa dữ liệu (ERD, metadata), mô hình hóa quy trình (UML Activity/BPMN) và viết tài liệu yêu cầu có truy vết.

## 2. Bối cảnh dự án

**Đề tài (BTL Chủ đề 09):** Vận dụng quy trình 12 bước Application Integration (Linthicum, 1999 – *System Integration and Architecture*, Lesson 5) vào dự án tích hợp **Academic – Finance – Notification** cho quy trình:

> **Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên**

**Tổ chức:** Trường đại học quy mô vừa (~10.000 sinh viên), ba hệ thống do ba đơn vị vận hành riêng:

| Hệ thống | Đơn vị vận hành |
|---|---|
| Academic System | Phòng Đào tạo |
| Finance System | Phòng Kế hoạch – Tài chính |
| Notification System | Đơn vị CNTT / Công tác sinh viên |

Đợt đăng ký học phần diễn ra tập trung vài ngày nên tải tăng đột biến.

**Vấn đề khi các hệ thống độc lập:**
- Finance chờ Đào tạo xuất Excel/CSV rồi nhập tay để tính học phí → trễ, sai sót.
- Sinh viên đăng ký xong không biết phải đóng bao nhiêu, đến khi nào.
- Đăng ký bị hủy/thay đổi nhưng khoản thu không được điều chỉnh → dữ liệu lệch.
- Không ai truy vết được một đăng ký đã "đi" đến đâu.

**Mục tiêu:** Hồ sơ phân tích & thiết kế theo đúng 12 bước, kèm luồng tích hợp chạy được ở mức demo: khoản học phí tạo tự động, đúng, không trùng; sinh viên được báo ngay; hệ thống nào lỗi cũng không mất dữ liệu.

**Phạm vi:**
- Trong phạm vi: một luồng xuyên suốt cho đăng ký học phần thành công + luồng hủy đăng ký (ngoại lệ chính); trao đổi dữ liệu giữa 3 hệ thống có biến đổi schema; xử lý lỗi, retry, chống trùng khoản thu, theo dõi giao dịch đầu cuối.
- Ngoài phạm vi: thanh toán thật qua ngân hàng, xếp thời khóa biểu, quản lý điểm, giao diện hoàn chỉnh, SSO thật, gửi SMS/email thật (dùng kênh mô phỏng/sandbox), miễn giảm & học bổng.

**Tác nhân:**

| Tác nhân | Vai trò |
|---|---|
| Sinh viên | Đăng ký, hủy học phần; nhận thông báo học phí |
| Cán bộ Đào tạo | Cấu hình học phần, điều kiện đăng ký |
| Cán bộ Tài chính | Cấu hình đơn giá, xem và quản lý khoản thu |
| Quản trị tích hợp | Giám sát luồng, xử lý message lỗi trong DLQ |

**Quy trình tổng thể:**
1. Sinh viên đăng ký một hoặc nhiều học phần.
2. Academic kiểm tra điều kiện (tiên quyết, sĩ số, trùng lịch tối thiểu), ghi nhận đăng ký, phát sự kiện `RegistrationConfirmed`.
3. Integration Layer nhận sự kiện, kiểm tra schema, biến đổi sang định dạng Finance, ghi nhật ký giao dịch.
4. Finance tra đơn giá, tính học phí, tạo/cập nhật khoản phải thu (`UNPAID`), phát `ReceivableCreated`.
5. Notification nhận sự kiện, xác định người nhận, tạo và gửi thông báo, ghi `SENT`/`FAILED`.
6. Toàn bộ trạng thái ghi theo `transactionId` để tra cứu đầu cuối.

**Quy tắc nghiệp vụ (đề xuất, giá trị số là giả định để demo):**

| Mã | Quy tắc |
|---|---|
| BR-01 | Học phí = số tín chỉ × đơn giá tín chỉ; đơn giá phụ thuộc loại học phần (lý thuyết/thực hành) |
| BR-02 | Mỗi sinh viên trong một học kỳ chỉ có một khoản thu, nhận diện bằng khóa `studentId + semester` |
| BR-03 | Đăng ký lại/thay đổi làm cập nhật khoản thu hiện có, không tạo khoản mới |
| BR-04 | Hủy đăng ký khi chưa thanh toán → điều chỉnh khoản thu; đã thanh toán → đánh dấu cần xử lý thủ công |
| BR-05 | Chỉ gửi thông báo khi khoản thu đã tạo/cập nhật thành công |
| BR-06 | Học phần không có đơn giá là lỗi nghiệp vụ: không tạo khoản thu, chuyển vào DLQ |

**Tình huống ngoại lệ:** Finance không phản hồi; sự kiện gửi trùng; học phần thiếu đơn giá; Notification lỗi nhưng khoản thu đã tạo; sinh viên thiếu thông tin liên hệ; payload sai schema.

**Yêu cầu hệ thống (đã có mã):**

| Nhóm | Yêu cầu |
|---|---|
| Chức năng | FR-01 Academic nhận & kiểm tra đăng ký; FR-02 Academic phát sự kiện; FR-03 Finance tính học phí & tạo khoản thu; FR-04 Notification tạo & gửi thông báo; FR-05 trang tra cứu trạng thái giao dịch; FR-06 xử lý hủy đăng ký |
| Phi chức năng | NFR-01 xử lý tích hợp < 1 giây ở tải bình thường; NFR-02 chịu 100–500 đăng ký đồng thời khi demo; NFR-03 không mất sự kiện khi một hệ thống tạm ngừng |
| Tích hợp | IR-01 bất đồng bộ qua broker; IR-02 hợp đồng dữ liệu (schema có phiên bản); IR-03 có bước biến đổi dữ liệu; IR-04 mọi thông điệp mang `transactionId` |
| Dữ liệu | DR-01 mỗi hệ thống có CSDL riêng; DR-02 có enterprise metadata model; DR-03 khoản thu có khóa duy nhất chống trùng |
| Bảo mật | SR-01 xác thực giữa dịch vụ bằng API key/token; SR-02 phân quyền theo vai trò; SR-03 không ghi dữ liệu cá nhân nhạy cảm vào log |
| Giám sát & lỗi | MR-01 retry có giới hạn; MR-02 DLQ; MR-03 nhật ký tập trung theo `transactionId`; MR-04 cảnh báo khi lỗi vượt ngưỡng |

**Định hướng kiến trúc đã chốt (để các bước đầu thiết kế nhất quán):** Event-driven + Message Broker (RabbitMQ) + một Integration Layer nhỏ (transformation, routing, nhật ký); outbox ở Academic; consumer idempotent (lưu `eventId` đã xử lý); stack Python FastAPI, SQLite/PostgreSQL, Docker Compose.

**Mẫu thông điệp (đề xuất):**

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
      {"courseId": "IT101", "credits": 3, "type": "THEORY"},
      {"courseId": "IT102", "credits": 2, "type": "PRACTICE"}
    ]
  }
}
```

## 3. Nhiệm vụ

Chỉ thực hiện **3 bước đầu** của quy trình 12 bước (tên bước giữ nguyên tiếng Anh theo sách). **Không** làm các Bước 4–12 (chỉ nhắc ngắn ở mục "liên kết sang bước sau").

### Bước 1 – Understanding the Enterprise and Problem Domain
**Việc cần làm:** thu thập và chốt yêu cầu từ quy chế học phí; chốt bối cảnh, vấn đề, phạm vi/ngoài phạm vi.

**Sản phẩm cần viết:**
1. Tài liệu bài toán: bối cảnh tổ chức, mô tả 3 hệ thống hiện trạng (AS-IS), pain points, mục tiêu, giá trị kỳ vọng.
2. **Stakeholder map**: bảng tác nhân/bên liên quan (vai trò, mối quan tâm, mức ảnh hưởng, mức quan tâm) + 1 sơ đồ (Mermaid hoặc bảng ma trận Power/Interest).
3. **Bảng yêu cầu có mã** (FR, NFR, IR, DR, SR, MR): mỗi dòng gồm *Mã – Mô tả – Mức ưu tiên (MoSCoW) – Nguồn/Bên liên quan – Tiêu chí chấp nhận – Test case dự kiến (TC-xx)*. Có thể bổ sung yêu cầu còn thiếu nhưng phải gắn nhãn **[Đề xuất bổ sung]**.
4. Phạm vi / ngoài phạm vi / giả định / ràng buộc / rủi ro phình phạm vi.

### Bước 2 – Making Sense of the Data
**Việc cần làm:** nhận diện dữ liệu của 3 hệ thống; lập danh mục dữ liệu; dựng enterprise metadata model; chốt thực thể chung và khóa liên kết (`studentId + semester`, `transactionId`, `eventId`).

**Sản phẩm cần viết:**
1. **Danh mục dữ liệu** theo từng hệ thống (Academic, Finance, Notification, Integration Layer): thực thể, thuộc tính chính, chủ sở hữu dữ liệu (data owner), nguồn gốc.
2. **ERD từng hệ thống** (Mermaid `erDiagram`), gồm tối thiểu: Student, Course, Registration/RegistrationItem, Outbox (Academic); Tuition rate, Receivable, ReceivableItem (Finance); Notification, Template, Recipient contact (Notification); Transaction log, Processed event (Integration/chung).
3. **Từ điển dữ liệu**: Tên trường – Kiểu – Độ dài/định dạng – Bắt buộc – Ràng buộc – Ý nghĩa – Hệ thống sở hữu – Dữ liệu nhạy cảm (Y/N, liên hệ SR-03).
4. **Enterprise Metadata Model**: thực thể chung và ánh xạ khái niệm tương đương giữa các hệ thống (ví dụ `Student.id` ↔ `Receivable.studentId`), khóa liên kết, quy ước đặt tên, quy ước định dạng (ngày giờ ISO-8601, mã học kỳ…), quy tắc chất lượng dữ liệu.
5. Phân tích **khoảng trống/xung đột dữ liệu** giữa các hệ thống và cách giải quyết.

### Bước 3 – Making Sense of the Processes
**Việc cần làm:** mô hình hóa quy trình đăng ký, tạo khoản thu, thông báo, hủy đăng ký; chốt quy tắc nghiệp vụ.

**Sản phẩm cần viết:**
1. **Sơ đồ quy trình** (Mermaid `flowchart` có swimlane/subgraph hoặc `sequenceDiagram`, kèm mô tả bằng lời) cho tối thiểu:
   - P1: Đăng ký học phần thành công → tạo khoản thu → thông báo.
   - P2: Hủy đăng ký (nhánh chưa thanh toán / đã thanh toán – BR-04).
   - P3: Các nhánh ngoại lệ: Finance không phản hồi, sự kiện trùng, thiếu đơn giá, Notification lỗi, thiếu thông tin liên hệ, payload sai schema.
2. **Tài liệu quy tắc nghiệp vụ**: mỗi quy tắc (BR-01…BR-06, có thể bổ sung BR-07+ gắn nhãn **[Đề xuất bổ sung]**) gồm *Mã – Điều kiện – Kết quả – Ngoại lệ – Hệ thống chịu trách nhiệm – Yêu cầu liên quan – Test case dự kiến*. Kèm **ví dụ tính học phí** có số liệu giả định (ví dụ 3 TC lý thuyết + 2 TC thực hành với đơn giá giả định ghi rõ).
3. **Bảng trạng thái (state)** của Registration, Receivable (`UNPAID`, `CANCELLED`, `PAID` giả lập), Notification (`SENT`, `FAILED`) và các chuyển trạng thái hợp lệ.
4. Bảng **tình huống ngoại lệ → cách xử lý nghiệp vụ → phân loại lỗi** (lỗi tạm thời: retry; lỗi nghiệp vụ: DLQ ngay).

## 4. Ràng buộc quan trọng

1. **Phân biệt nguồn:** Với mỗi nội dung, gắn nhãn rõ **[Theo sách]** (tên/thứ tự 12 bước, nội dung chính từng bước) hay **[Đề xuất của nhóm]** (bối cảnh trường, quy tắc nghiệp vụ, số liệu giả định, kiến trúc, sản phẩm bàn giao…). Sách không nêu đầu ra từng bước nên phần sản phẩm là đề xuất của nhóm.
2. **Nhất quán tuyệt đối** với dữ liệu ở mục 2: không đổi tên mã yêu cầu, quy tắc, sự kiện, trạng thái, khóa; không đưa thêm công nghệ ngoài stack đã chốt.
3. **Không lấn sang bước sau:** Không viết OpenAPI (Bước 4), event catalog chi tiết (Bước 5), JSON Schema/mapping (Bước 6), DFD/sequence kỹ thuật (Bước 7)... Chỉ dùng tên sự kiện ở mức cần thiết để mô tả quy trình và đánh dấu "chuyển sang Bước X".
4. **Truy vết:** Mọi yêu cầu → quy tắc nghiệp vụ → thực thể dữ liệu → quy trình → test case (TC-01…TC-10) phải có liên kết. Cuối tài liệu có **ma trận truy vết sơ bộ** (Bước 1–3).
5. **Giá trị số là giả định** – ghi rõ "giả định để demo".
6. **Không bịa** thông tin về trường thật. Nếu thiếu dữ kiện, nêu **giả định** và đưa vào mục "Câu hỏi cần xác nhận".
7. Phạm vi vừa đủ cho BTL: ưu tiên rõ ràng, khả thi demo, tránh phình phạm vi.

## 5. Định dạng đầu ra

- Viết bằng **tiếng Việt**, giữ nguyên thuật ngữ tiếng Anh chuẩn (outbox, DLQ, idempotency, event-driven…).
- Xuất ra **một file Markdown (.md)** với cấu trúc:

```
# Hồ sơ phân tích & thiết kế – Bước 1–3
## Bước 1 – Understanding the Enterprise and Problem Domain
   ### Mục tiêu | Việc đã làm | Quyết định | Sản phẩm | Liên kết sang bước sau
## Bước 2 – Making Sense of the Data
   ### (cùng 5 tiểu mục trên)
## Bước 3 – Making Sense of the Processes
   ### (cùng 5 tiểu mục trên)
## Ma trận truy vết sơ bộ (Bước 1–3)
## Giả định & câu hỏi cần xác nhận
## Ghi chú nguồn ([Theo sách] vs [Đề xuất của nhóm])
```

- Mỗi bước phải có đủ 5 tiểu mục: **mục tiêu, việc đã làm, quyết định, sản phẩm, liên kết sang bước sau**.
- Dùng **bảng Markdown** cho danh mục, từ điển dữ liệu, yêu cầu, quy tắc; dùng **khối Mermaid** cho sơ đồ (stakeholder, ERD, quy trình).
- Văn phong học thuật, súc tích; ưu tiên bảng và danh sách hơn văn xuôi dài.

## 6. Tiêu chí tự kiểm tra trước khi trả lời

- [ ] Đủ 3 bước, đúng tên và thứ tự theo sách; mỗi bước đủ 5 tiểu mục.
- [ ] Mọi mã (FR/NFR/IR/DR/SR/MR, BR, TC) khớp với đề bài, không mâu thuẫn.
- [ ] ERD, từ điển dữ liệu và metadata model dùng cùng tên trường; khóa `studentId + semester`, `transactionId`, `eventId` được giải thích rõ.
- [ ] Sơ đồ quy trình bao phủ luồng thành công, hủy đăng ký và đủ 6 tình huống ngoại lệ.
- [ ] Mọi yêu cầu có tiêu chí chấp nhận và liên kết test case.
- [ ] Có ma trận truy vết, danh sách giả định và nhãn nguồn.
- [ ] Không làm trước nội dung của Bước 4–12.

## 7. Cách làm việc

Nếu cần làm dài, hãy chia thành 3 phần theo thứ tự **Bước 1 → Bước 2 → Bước 3**; sau mỗi phần tóm tắt các quyết định đã chốt để phần sau bám theo, rồi hoàn thiện ma trận truy vết ở cuối. Bắt đầu ngay, không hỏi lại trừ khi thiếu dữ kiện thật sự bắt buộc.
