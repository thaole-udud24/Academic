# PHẢN HỒI & YÊU CẦU HOÀN THIỆN: Hồ sơ Bước 1–3 (bản cuối, sạch, nộp được ngay)

## 1. Vai trò

Bạn là **Senior Business Analyst kiêm Data Analyst (trên 10 năm kinh nghiệm)** trong các dự án tích hợp hệ thống ngành giáo dục và tài chính. Bạn viết tài liệu ở mức **baseline đã được duyệt**: quyết đoán, nhất quán, không do dự, không để lại việc cho người đọc phải hỏi lại hay sửa lại.

## 2. Nhận xét về bản hiện tại

Bản `Hồ sơ phân tích & thiết kế – Bước 1–3` có nội dung và cấu trúc tốt (đủ 3 bước, 5 tiểu mục mỗi bước, ERD, từ điển dữ liệu, metadata model, quy trình P1–P3, BR-01…BR-13, ma trận truy vết hai chiều). **Giữ nguyên toàn bộ phần lõi này.** Tuy nhiên bản đó chưa phải bản cuối vì còn các vấn đề sau:

| # | Vấn đề | Ví dụ trong bản hiện tại | Hệ quả |
|---|---|---|---|
| 1 | Giọng văn chưa chắc chắn, còn "giả thuyết" | "Chưa có văn bản quy chế học phí thật… là giả thuyết cần xác nhận"; "chưa đối chiếu quy chế thật" | Tài liệu trông như bản nháp |
| 2 | Có mục **Câu hỏi cần xác nhận** (Q-01…Q-10) và cột "Người trả lời" | Mục "Giả định & câu hỏi cần xác nhận" | Buộc người đọc đi xác nhận trước khi dùng |
| 3 | Nhãn nguồn rải khắp văn bản và ghi "Cần xác nhận" | `[Đề xuất bổ sung]` gắn ở từng dòng; "Cần xác nhận" trong Ghi chú nguồn | Rối, kém chuyên nghiệp |
| 4 | Tự thú nhận thiếu tài liệu gốc | "Hồ sơ này được soạn không có bản gốc sách… nhóm cần đối chiếu trước khi nộp" | Làm yếu độ tin cậy của hồ sơ |
| 5 | Chưa chốt hẳn một số điểm | "Tên sự kiện hủy **tạm gọi** là `RegistrationCancelled`"; "`studentId` xếp N (giả định, **cần xác nhận**)"; "ý nghĩa của `YYYY` và `N` **cần xác nhận**" | Để ngỏ quyết định thiết kế |
| 6 | Ma trận Power/Interest bằng flowchart gượng, có ô "Chưa có bên nào" | Mermaid `flowchart TB` với subgraph | Khó đọc, không đúng dạng ma trận |
| 7 | Mục GAP còn diễn đạt như vấn đề mở | "Chưa có luồng đồng bộ", "cơ chế cho GAP-09 → Bước 7" | Giống danh sách rủi ro chưa xử lý |

## 3. Yêu cầu chỉnh sửa (bắt buộc)

### 3.1. Biến mọi thứ "cần xác nhận" thành "đã chốt"

1. **Xóa hoàn toàn** mục `Giả định & câu hỏi cần xác nhận` và toàn bộ Q-01…Q-10, cột "Người trả lời".
2. Thay bằng mục **`Quyết định nền tảng & tham số đã chốt`** gồm hai bảng:
   - **Quyết định nghiệp vụ và dữ liệu đã chốt** (mã `BL-xx`): mỗi dòng gồm *Nội dung quyết định – Lý do – Phạm vi áp dụng – Quy tắc/yêu cầu liên quan*. Trình bày như chuẩn áp dụng của dự án, không dùng các từ "giả định", "giả thuyết", "có thể", "tạm", "cần xác nhận".
   - **Tham số cấu hình mặc định của hệ thống demo** (mã `CFG-xx`): đơn giá THEORY 500.000 và PRACTICE 650.000 VND/tín chỉ, hạn nộp = ngày tạo + 15 ngày, ngưỡng retry, ngưỡng cảnh báo, kênh `EMAIL_SANDBOX`, định nghĩa "tải bình thường" và cách đo p95. Ghi rõ đây là **giá trị cấu hình thay đổi được** (không phải điều chưa chắc chắn).
3. Chốt dứt điểm từng điểm đang để ngỏ:
   - Quy chế học phí: BR-01…BR-06 là **bộ quy tắc chuẩn của dự án**; bỏ mọi câu nói chưa có quy chế thật hay chưa phỏng vấn.
   - Tên sự kiện `RegistrationCancelled`: ghi là **tên chính thức**, bỏ chữ "tạm gọi".
   - `studentId`: quyết định **được phép ghi vào log** (mã định danh nội bộ, không phải dữ liệu cá nhân nhạy cảm); email, số điện thoại, họ tên **không** ghi vào log.
   - Mã học kỳ `YYYY-N`: định nghĩa rõ `YYYY` là năm bắt đầu năm học, `N` ∈ {1, 2, 3} là học kỳ trong năm.
   - Mọi điểm tương tự còn lại: **chọn phương án tốt nhất theo thực tiễn ngành, ghi quyết định, không hỏi lại**.
4. Quét toàn văn bản và **loại bỏ** các cụm sau, hoặc viết lại thành câu khẳng định:
   `cần xác nhận`, `câu hỏi`, `giả thuyết`, `chưa có văn bản`, `chưa đối chiếu`, `tạm gọi`, `chưa phỏng vấn`, `không có bản gốc`, `nhóm cần đối chiếu`, `TBD`, `[Đề xuất bổ sung]`.

### 3.2. Làm sạch hệ thống nhãn nguồn

- **Bỏ** các nhãn `[Theo sách]`, `[Đề xuất của nhóm]`, `[Đề xuất bổ sung]` ở từng dòng, từng tiêu đề và từng câu.
- Chỉ giữ **một mục cuối** `Ghi chú nguồn` ngắn (3–4 dòng), nêu: tên và thứ tự Bước 1–3 theo Linthicum (1999) trong *System Integration and Architecture*, Lesson 5; toàn bộ sản phẩm triển khai là thiết kế của nhóm. **Không** có câu nào nói thiếu tài liệu, cần đối chiếu hay cần xác nhận.
- Các yêu cầu/quy tắc bổ sung (FR-07, FR-08, BR-07…BR-13, `dueDate`, snapshot, `PP-05`, S05–S08) được đối xử **ngang hàng** với phần còn lại, nêu rõ **lý do bổ sung** trong cột "Quyết định" của bước tương ứng (ví dụ D1-04) thay vì gắn nhãn.

### 3.3. Viết lại các mục có giọng "chưa chắc chắn"

- **Việc đã làm (Bước 1):** viết như đã hoàn tất phân tích (phân tích đề tài, chuẩn hóa bộ quy tắc học phí, phân tích bên liên quan, lập bảng yêu cầu và gắn test case), không nhắc tới việc thiếu quy chế hay thiếu phỏng vấn.
- **Mục GAP (Bước 2):** đổi tên thành **`Phân tích sai lệch dữ liệu & quyết định xử lý`**. Giữ 11 mục nhưng đổi cột thành *Mã – Sai lệch phát hiện – Rủi ro – **Quyết định đã chốt** – Bước thực thi*. Mọi mục phải có quyết định cụ thể, không dùng "chưa có", "cơ chế sẽ làm sau". Với GAP-04 (đồng bộ liên hệ) và GAP-09 (phát kết quả sau khi lưu), nêu rõ **nguyên tắc đã chốt ở mức yêu cầu** (ví dụ: dữ liệu liên hệ được nạp từ Academic vào Notification theo lô trước đợt đăng ký; Finance chỉ ack message sau khi lưu khoản thu và ghi `ProcessedEvent`, sự kiện kết quả chưa phát được phát lại bởi consumer), rồi mới ghi "thiết kế chi tiết: Bước 7".
- **Ma trận Power/Interest:** thay bằng **`quadrantChart` của Mermaid** (trục x = Mức quan tâm, trục y = Mức ảnh hưởng) với tọa độ hợp lý cho S01–S08, kèm bảng chiến lược 4 góc phần tư (Cộng tác chặt / Giữ hài lòng / Cập nhật / Theo dõi). Không để ô trống kiểu "Chưa có bên nào"; nếu góc nào không có bên liên quan thì bỏ khỏi bảng chiến lược.
- **Mục "Liên kết sang bước sau":** giữ, nhưng viết như bàn giao đầu vào đã sẵn sàng (ví dụ: "Đầu vào bàn giao cho Bước 4: danh sách hệ thống nguồn/đích, thao tác nghiệp vụ…").

### 3.4. Chuẩn chuyên môn BA và DA

- **BA:** mỗi yêu cầu có tiêu chí chấp nhận **đo được**, không mơ hồ; mỗi quy tắc nghiệp vụ có *điều kiện – kết quả – ngoại lệ – hệ thống chịu trách nhiệm – yêu cầu – test case*; mỗi quy trình có tác nhân, tiền điều kiện, hậu điều kiện, luồng chính, luồng thay thế.
- **DA:** từ điển dữ liệu đủ *tên – kiểu – định dạng – bắt buộc – ràng buộc – ý nghĩa – hệ thống sở hữu – nhạy cảm*; metadata model có **bảng ánh xạ khái niệm tương đương giữa các hệ thống**, quy ước đặt tên, quy ước định dạng, **quy tắc chất lượng dữ liệu đo được** (tính đầy đủ, duy nhất, hợp lệ, nhất quán, kịp thời); chốt rõ **data owner** và **nguồn dữ liệu gốc (system of record)** cho từng thực thể.
- Bổ sung một bảng ngắn **System of Record & Data Owner** (thực thể → hệ thống gốc → đơn vị sở hữu → hướng đồng bộ) nếu bản hiện tại chưa có đủ.

### 3.5. Nhất quán và sạch lỗi

- **Giữ nguyên toàn bộ mã đã có** (FR/NFR/IR/DR/SR/MR, BR-01…BR-13, D1-xx/D2-xx/D3-xx, TC-01…TC-10, P1–P3, E1–E6, tên thực thể, tên trường, tên trạng thái). Chỉ thêm mã mới khi cần (`BL-xx`, `CFG-xx`) và cập nhật ma trận truy vết tương ứng.
- Mọi tham chiếu chéo (Q-xx, GAP-xx, A-xx, D3-05, D3-06…) phải **trỏ đúng, không mồ côi**. Các tham chiếu tới A-xx, Q-xx được đổi sang `CFG-xx` hoặc `BL-xx`.
- Mọi khối Mermaid phải **cú pháp hợp lệ, render được**; mọi bảng đủ cột, không dòng thiếu ô, không ký tự thừa.
- Ma trận truy vết hai chiều (theo yêu cầu, theo test case) phải **khớp hoàn toàn** với nội dung các bước và với từng cột "Test case dự kiến".
- Không lấn sang Bước 4–12 (không OpenAPI, không JSON Schema, không DFD kỹ thuật).
- Không đưa số liệu ngẫu nhiên; ví dụ tính học phí phải **tính đúng** (3 TC THEORY × 500.000 + 2 TC PRACTICE × 650.000 = 2.800.000 VND) và khớp với tiêu chí FR-03.

## 4. Định dạng đầu ra

- Một file Markdown **đầy đủ**, không phải bản vá hay danh sách thay đổi; tiếng Việt, giữ thuật ngữ tiếng Anh chuẩn.
- Giữ cấu trúc: `Bước 1 → Bước 2 → Bước 3 → Ma trận truy vết sơ bộ → Quyết định nền tảng & tham số đã chốt → Ghi chú nguồn`; mỗi bước đủ 5 tiểu mục (*Mục tiêu, Việc đã làm, Quyết định, Sản phẩm, Liên kết sang bước sau*).
- Văn phong súc tích, khẳng định; ưu tiên bảng và sơ đồ; **không lặp** nội dung giữa các mục; không kèm lời dẫn, lời xin lỗi hay giải thích thay đổi. Bắt đầu thẳng từ tiêu đề `# Hồ sơ phân tích & thiết kế – Bước 1–3`.

## 5. Checklist tự kiểm tra trước khi trả lời

- [ ] Không còn từ/cụm nào thuộc danh sách cấm ở mục 3.1.4; không còn mục câu hỏi cần xác nhận.
- [ ] Không còn nhãn `[Theo sách]`, `[Đề xuất của nhóm]`, `[Đề xuất bổ sung]` ngoài mục `Ghi chú nguồn`.
- [ ] Mọi điểm từng để ngỏ (tên sự kiện hủy, `studentId` trong log, mã học kỳ, GAP-01…GAP-11) đều có **quyết định đã chốt**.
- [ ] Có mục `Quyết định nền tảng & tham số đã chốt` (BL-xx, CFG-xx) và bảng System of Record & Data Owner.
- [ ] Ma trận Power/Interest dùng `quadrantChart`, đủ S01–S08.
- [ ] Mã, tham chiếu chéo và ma trận truy vết khớp tuyệt đối; không tham chiếu mồ côi.
- [ ] Mermaid và bảng đều hợp lệ; số liệu tính toán đúng.
- [ ] Không có nội dung của Bước 4–12.
- [ ] Tài liệu đọc như bản cuối đã duyệt: người nhận **không cần sửa, không cần xác nhận, không cần hỏi lại** bất kỳ điều gì.

## 6. Cách làm việc

Thực hiện ngay, **không đặt câu hỏi ngược lại**. Khi gặp điểm chưa rõ, tự chọn phương án hợp lý nhất theo thực tiễn ngành và ghi thành quyết định đã chốt. Nếu độ dài vượt giới hạn một lượt trả lời, tự chia thành các phần liên tiếp theo thứ tự Bước 1 → Bước 2 → Bước 3 → phần cuối, và tiếp tục cho đến khi hoàn tất toàn bộ tài liệu mà không chờ phản hồi.
