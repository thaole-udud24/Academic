# Hồ sơ phân tích & thiết kế – Bước 9–12

**Đề tài (BTL Chủ đề 09):** Vận dụng quy trình 12 bước Application Integration (Linthicum, 1999) vào dự án tích hợp **Academic – Finance – Notification** cho quy trình *Đăng ký học phần → Tạo khoản thu → Thông báo sinh viên*.

## Mã tham chiếu dùng trong Bước 9–12

Các mã `BR-xx`, `FR-xx`, `NFR-xx`, `IR-xx`, `DR-xx`, `SR-xx`, `MR-xx` được định nghĩa ở `b_i_btl_ch_09.md` (mục 3); `IF-xx`, `EV-xx`, `TF-xx` và danh mục chặng `TransactionLog.step` ở Bước 7–8. Hồ sơ này không định nghĩa mã mới cho `BR/FR/NFR/IR/DR/SR/MR`; chỉ bổ sung hai dải mã mới, không trùng các mã đã dùng:

- **`TC-xx`**: ca kiểm thử. `TC-01`…`TC-10` đã đặt tên ở `b_i_btl_ch_09.md` mục 8.3; giữ nguyên ý nghĩa, chỉ bổ sung các ca con (`TC-01a`, `TC-06a`…) khi một mã gốc có nhiều test thực tế, và thêm `TC-11`, `TC-12`, `TC-13` cho các nhóm test không có trong danh sách gốc (bảo mật API, hợp đồng dữ liệu, học phí).
- **`OP-xx`**: thủ tục vận hành/bảo trì ở Bước 12 (không trùng `IF-xx`, `MR-xx`).

**Đối chiếu `TC-xx` ↔ test thật trong `tests/`**

| Mã | Tên theo đề bài (ch_09 mục 8.3) | File test thật | Hàm test | Khớp hay mở rộng |
|---|---|---|---|---|
| TC-01 | Đăng ký hợp lệ 1 học phần | `tests/test_tc01_tc02.py` | `test_TC01_luồng_thành_công_đầu_cuối`, `test_TC01_log_không_chứa_dữ_liệu_cá_nhân`, `test_TC01_mọi_thông_điệp_mang_transactionId_không_đổi` | Khớp, mở rộng SR-03/IR-04 |
| TC-02 | Đăng ký nhiều học phần | `tests/test_tc01_tc02.py` | `test_TC02_vi_phạm_tiên_quyết_bị_từ_chối_không_có_sự_kiện`, `test_TC02_đạt_tiên_quyết_khi_đã_hoàn_thành`, `test_TC02_trùng_lịch_bị_từ_chối`, `test_TC02_hết_sĩ_số_giữ_chỗ_nguyên_tử`, `test_TC02_từ_chối_trọn_gói_không_giữ_chỗ_và_không_có_Outbox`, `test_TC02_đổi_cấu_hình_rồi_kiểm_tra_lại` | Mở rộng: thực tế test điều kiện đăng ký (tiên quyết, trùng lịch, sĩ số BR-10) nhiều hơn mô tả gốc "nhiều học phần"; cùng `test_FR02_mỗi_giao_dịch_có_đúng_một_Outbox_và_timestamp_tăng_dần` xác nhận FR-02 |
| TC-03 | Hủy đăng ký khi chưa thanh toán | `tests/test_tc03_tc05.py` | `test_TC03a_gửi_lại_cùng_eventId_chỉ_một_khoản_thu`, `test_TC03b_đăng_ký_thêm_cập_nhật_cùng_một_bản_ghi`, `test_TC03c_sự_kiện_cũ_đến_muộn_bị_bỏ_qua`, `test_TC03_xử_lý_lặp_nhiều_lần_không_nhân_đôi_dòng` | Khác nội dung: TC-03 thật là **chống trùng và thứ tự sự kiện** (BR-08, BR-09), không phải hủy đăng ký — giữ số hiệu gốc nhưng ghi lại đúng nội dung thật ở mục 9.2 |
| TC-04 | Tra cứu theo `transactionId` | `tests/test_tc03_tc05.py` | `test_TC04_hủy_một_phần_hủy_hết_đăng_ký_lại`, `test_TC04_giữ_unitPrice_cũ_khi_đơn_giá_đã_sửa`, `test_TC04_hủy_một_học_phần_không_ở_trạng_thái_CONFIRMED_bị_từ_chối_trọn_gói` | Khác nội dung: TC-04 thật là **hủy đăng ký khi chưa thanh toán** (BR-04, BR-11); tra cứu đầu cuối theo `transactionId` được minh họa riêng ở Bước 7 mục 7.4, không có test tự động riêng — ghi nhận là khoảng trống kiểm thử |
| TC-05 | Tắt Finance rồi bật lại | `tests/test_tc03_tc05.py` | `test_TC05_thay_đổi_sau_thanh_toán_chỉ_đánh_dấu_thủ_công` | Khác nội dung: TC-05 thật là **hủy/thay đổi sau khi đã thanh toán** (BR-04, BR-07); kịch bản "tắt Finance rồi bật lại" trùng với TC-06 thật |
| TC-06 | Gửi trùng cùng một sự kiện | `tests/test_tc06_tc09.py` | `test_TC06a_Finance_ngừng_rồi_chạy_lại_không_mất_sự_kiện`, `test_TC06b_hết_lượt_retry_vào_DLQ_có_cảnh_báo_rồi_phát_lại`, `test_TC06_lỗi_tạm_thời_phục_hồi_trong_thời_gian_retry` | Khác nội dung: TC-06 thật là **Finance không phản hồi, retry, DLQ, phát lại** (MR-01, MR-02, FR-08); gửi trùng cùng `eventId` được kiểm bởi TC-03 thật |
| TC-07 | Học phần thiếu đơn giá | `tests/test_tc06_tc09.py` | `test_TC07_thiếu_đơn_giá_DLQ_ngay_không_retry_không_thông_báo_rồi_phát_lại` | Khớp |
| TC-08 | Notification lỗi | `tests/test_tc06_tc09.py` | `test_TC08a_Notification_lỗi_tạm_thời_retry_rồi_SENT_khoản_thu_giữ_nguyên`, `test_TC08a_hết_lượt_retry_vào_DLQ_khoản_thu_vẫn_đúng`, `test_TC08b_thiếu_liên_hệ_FAILED_DLQ_ngay_sửa_rồi_phát_lại` | Khớp, cả hai nhánh lỗi tạm thời và thiếu liên hệ |
| TC-09 | Payload sai schema | `tests/test_tc06_tc09.py` | `test_TC09_payload_sai_hợp_đồng_vào_DLQ_ngay_không_tới_Finance`, `test_TC09_log_sai_hợp_đồng_không_có_giá_trị_nhạy_cảm` | Khớp, cả nội dung và SR-03 |
| TC-10 | 100 rồi 500 đăng ký đồng thời | *(không có file test)* | — | **Chưa triển khai** — xem Bước 10 |
| TC-11 *(mới)* | Xác thực và phân quyền API Academic | `tests/test_api_security.py` | `test_không_xác_thực_bị_từ_chối`, `test_sai_vai_trò_bị_từ_chối`, `test_sinh_viên_chỉ_thao_tác_dữ_liệu_của_mình`, `test_đăng_ký_trả_transactionId_trong_header_và_body`, `test_đăng_ký_trùng_và_học_phần_không_tồn_tại_bị_từ_chối`, `test_định_dạng_sai_trả_422`, `test_xuất_liên_hệ_theo_lô_cho_dịch_vụ` | Mới, kiểm SR-01, SR-02, IF-01, IF-13 |
| TC-12 *(mới)* | Hợp đồng dữ liệu và biến đổi | `tests/test_unit_contract.py` | `test_mẫu_thông_điệp_của_đề_bài_hợp_lệ`, `test_sai_schema_bị_từ_chối`, `test_phiên_bản_không_hỗ_trợ`, `test_thông_điệp_hủy_cho_phép_snapshot_rỗng`, `test_lỗi_không_chứa_giá_trị_dữ_liệu`, `test_TF01_đăng_ký_sang_định_dạng_Finance_và_TF04_đổi_tên_trường`, `test_TF02_hủy_giữ_snapshot_còn_lại`, `test_TF03_khoản_thu_sang_dữ_liệu_thông_báo_chọn_mẫu_theo_changeType`, `test_đầu_ra_TF01_TF02_TF03_đạt_schema_định_dạng_đích` | Mới, kiểm IR-02, IR-03, IR-04, DQ-01, DQ-02 ở mức đơn vị (không qua broker) |
| TC-13 *(mới)* | Công thức học phí và quy tắc khoản thu | `tests/test_unit_tuition.py` | `test_ví_dụ_Bước_3_năm_bước_liên_tiếp`, `test_hạn_nộp_theo_ngày_UTC7_cộng_15_ngày_và_giữ_khi_cập_nhật`, `test_BR07_khoản_đã_thanh_toán_không_đổi_tiền_và_bật_cờ_thủ_công`, `test_BR11_giữ_đơn_giá_cũ_cho_dòng_không_đổi`, `test_BR06_thiếu_đơn_giá`, `test_BR06_thiếu_đơn_giá_không_ảnh_hưởng_dòng_cũ_đã_có_giá` | Mới, kiểm BR-01, BR-03, BR-04, BR-06, BR-07, BR-11, BR-12 ở mức đơn vị (không qua API/broker) |

**Thủ tục vận hành (`OP-xx`)** — định nghĩa và dùng ở Bước 12.

| Mã | Thủ tục |
|---|---|
| OP-01 | Theo dõi độ dài hàng đợi và cảnh báo khi có message DLQ |
| OP-02 | Xem nội dung DLQ (không làm mất message) |
| OP-03 | Phát lại message DLQ sau khi khắc phục nguyên nhân |
| OP-04 | Tra cứu một giao dịch lỗi theo `transactionId` trước khi phát lại |
| OP-05 | Dừng êm và khởi động lại một dịch vụ |
| OP-06 | Xoay `JWT_SECRET` và `API_KEY_SERVICE` |
| OP-07 | Đọc log JSON theo `transactionId` để chẩn đoán sự cố |
| OP-08 | Sao lưu và khôi phục PostgreSQL |

## Bước 9 – Testing, Testing, and Testing

### 9.1. Chiến lược kiểm thử

Bộ test nằm ở `tests/` (file `__init__.py`, `conftest.py`, `harness.py`, `helpers.py` cộng 6 file test), chạy bằng SQLite (`aiosqlite`) và một broker giả lập trong `tests/harness.py` — **không cần Docker, RabbitMQ hay PostgreSQL thật**, nhưng chạy đúng mã nguồn consumer, logic retry và DLQ thật của `services/common/amqp.py` (README, mục *Chạy test*). Cấu hình trong `pytest.ini`:

```ini
[pytest]
pythonpath = services services/academic services/integration services/finance services/notification
asyncio_mode = auto
testpaths = tests
```

Chạy toàn bộ test:

```bash
pip install -r services/academic/requirements.txt pytest pytest-asyncio aiosqlite httpx
pytest -q
# hoặc, nếu dự án đã cài sẵn các gói trên:
make test        # = pytest -q tests
```

Chạy một ca riêng, ví dụ TC-07:

```bash
pytest -q tests/test_tc06_tc09.py -k TC07
```

Các mức kiểm thử:

| Mức | File | Đối tượng kiểm | Phụ thuộc |
|---|---|---|---|
| Đơn vị — hợp đồng dữ liệu | `test_unit_contract.py` | Schema JSON, `transformer.py` (TF-01…TF-04) | Không cần DB, không cần broker |
| Đơn vị — nghiệp vụ học phí | `test_unit_tuition.py` | Công thức tính tiền, `dueDate`, BR-06, BR-07, BR-11 | Không cần DB, không cần broker |
| Tích hợp API | `test_api_security.py` | Xác thực, phân quyền, hợp đồng phản hồi IF-01, IF-13 | `httpx` + app FastAPI thật, DB SQLite |
| Tích hợp đầu cuối (E2E giả lập) | `test_tc01_tc02.py`, `test_tc03_tc05.py`, `test_tc06_tc09.py` | Toàn luồng Academic → Integration Layer → Finance → Notification qua `tests/harness.py` | Broker giả lập chạy đúng code `Consumer`, `Publisher` thật; DB SQLite riêng từng "hệ thống" |

Fixture dùng chung tên `world` (định nghĩa ở `conftest.py`/`harness.py`) dựng bốn "hệ thống" giả (Academic, Integration, Finance, Notification) nối với nhau qua broker giả trong tiến trình, cho phép chạy hết một giao dịch và khẳng định trạng thái cuối ở từng DB SQLite cũng như các dòng `TransactionLog`.

### 9.2. Kết quả kiểm thử theo `TC-xx` (nội dung lấy từ assertion thật trong test)

| Mã | Nội dung theo test thật | Minh chứng/assert chính |
|---|---|---|
| TC-01 | Đăng ký `SV001` 2 học phần → khoản thu đúng tiền → `Notification` `SENT`; không message nào chứa họ tên/email/phone trong log; mọi dòng log giữ nguyên `transactionId` | Kiểm tra `Receivable.totalAmount`, `Notification.status == SENT`, log JSON không có khóa nhạy cảm, `transactionId` khớp ở mọi bước |
| TC-02 | Điều kiện đăng ký: tiên quyết chưa hoàn thành bị từ chối và không phát sự kiện; tiên quyết đã hoàn thành thì được; trùng lịch bị từ chối; hết sĩ số giữ chỗ nguyên tử (không vượt `capacity`); từ chối trọn gói nếu một học phần trong yêu cầu không hợp lệ (không tạo `Outbox` một phần); FR-02 mỗi giao dịch có đúng một `Outbox` với `timestamp` tăng dần | Assert `Registration` không tạo khi vi phạm; đếm `Outbox` = 1 cho mỗi `transactionId` |
| TC-03 | Chống trùng và thứ tự: gửi lại cùng `eventId` chỉ sinh một khoản thu (BR-08); đăng ký thêm thì cập nhật bản ghi cũ, không tạo mới; sự kiện cũ đến muộn (`timestamp` nhỏ hơn `lastEventAt`) bị bỏ qua (BR-09); xử lý lặp nhiều lần không nhân đôi dòng `ReceivableItem` | Đếm số `Receivable` theo `studentId + semester`, so khớp `ProcessedEvent` |
| TC-04 | Hủy đăng ký khi chưa thanh toán: hủy một phần thì tính lại theo snapshot còn lại, hủy hết thì `totalAmount = 0` và `CANCELLED`, đăng ký lại sau khi hủy hết; giữ `unitPrice` dòng cũ dù đơn giá đã sửa (BR-11); hủy một học phần không ở trạng thái `CONFIRMED` bị từ chối trọn gói | Assert `Receivable.status`, `totalAmount`, `ReceivableItem.unitPrice` không đổi theo giá mới |
| TC-05 | Thay đổi/hủy sau khi khoản thu đã `PAID`: tiền và trạng thái `PAID` giữ nguyên, chỉ bật `needsManualReview = true` kèm lý do (BR-04, BR-07), không phát `ReceivableCreated`, không gửi thông báo | Assert `Receivable.totalAmount` không đổi, `needsManualReview == True` |
| TC-06 | Finance ngừng rồi chạy lại: message vẫn còn trong queue, được xử lý đúng khi Finance chạy lại, không mất sự kiện; lỗi tạm thời được retry theo TTL tăng dần và phục hồi trong thời gian retry; hết 3 lần retry thì vào DLQ kèm cảnh báo, sau đó phát lại qua `dlq.replay` thì áp dụng đúng một lần | Assert tổng số sự kiện phát bằng tổng số đã xử lý cộng số còn trong DLQ (NFR-03); đếm `attempt` tăng dần |
| TC-07 | Thiếu `TuitionRate`: vào DLQ ngay, không retry (lỗi `BUSINESS`), không tạo/sửa `Receivable`, không gửi thông báo; sau khi cấu hình đơn giá và phát lại DLQ thì áp dụng thành công | Assert không có `Receivable` trước khi phát lại; có sau khi phát lại |
| TC-08 | Notification lỗi tạm thời (sandbox lỗi) thì retry rồi `SENT`, khoản thu ở Finance giữ nguyên trong mọi nhánh; hết lượt retry thì vào DLQ; thiếu `RecipientContact` hợp lệ thì `FAILED` và vào DLQ ngay, sau khi nạp lại liên hệ và phát lại thì `SENT` | Assert `Notification.status` chuyển `FAILED → SENT`; `Receivable` không đổi giữa các nhánh |
| TC-09 | Payload sai hợp đồng (thiếu trường, sai kiểu, sai `version`, thiếu `transactionId`) bị từ chối ngay tại Integration Layer, vào DLQ, không tới Finance; dòng log `REJECTED` không chứa giá trị dữ liệu gốc (chỉ vị trí lỗi và mã lỗi) | Assert message không xuất hiện ở hàng đợi Finance; log không chứa giá trị payload |
| TC-11 | Không có `Authorization`/`X-API-Key` bị từ chối 401; vai trò sai bị 403; sinh viên chỉ thao tác dữ liệu của chính mình; đăng ký trả `transactionId` trong cả header `X-Transaction-Id` và body; đăng ký trùng hoặc học phần không tồn tại bị từ chối; body sai định dạng trả `422`; xuất liên hệ theo lô cho dịch vụ dùng `X-API-Key` | Assert mã trạng thái HTTP và nội dung response |
| TC-12 | Mẫu thông điệp đúng như đề bài hợp lệ theo schema; sai schema bị từ chối; phiên bản không hỗ trợ bị từ chối; thông điệp hủy cho phép snapshot rỗng; lỗi không chứa giá trị dữ liệu gốc; TF-01 đổi tên trường đúng TF-04; TF-02 giữ snapshot còn lại; TF-03 chọn mẫu theo `changeType`; đầu ra TF-01/02/03 đạt schema định dạng đích | Assert theo `jsonschema.validate` và so khớp cấu trúc payload đầu ra |
| TC-13 | Ví dụ 5 bước liên tiếp của Bước 3 ra đúng số tiền; hạn nộp = ngày tạo UTC+7 cộng 15 ngày và giữ nguyên khi cập nhật; BR-07 khoản đã `PAID` không đổi tiền, chỉ bật cờ thủ công; BR-11 giữ đơn giá cũ cho dòng không đổi; BR-06 thiếu đơn giá là lỗi, không ảnh hưởng dòng cũ đã có giá | Assert số tiền, `dueDate`, các cờ đúng theo quy tắc |
| TC-10 | 100 rồi 500 đăng ký đồng thời, đo thời gian xử lý | **Không có test** — xem Bước 10 |

Đếm sơ bộ theo README: 58 ca kiểm thử (đơn vị, hợp đồng dữ liệu, TC-01…TC-09, API/bảo mật); phần phân loại theo `TC-xx` ở trên gộp các hàm test thành từng mã để truy vết, không phải đếm 1-1.

### 9.3. Khoảng trống kiểm thử đã biết (theo README, mục *Giới hạn đã biết*)

- Chưa chạy trên Docker/RabbitMQ/Postgres thật trong môi trường phát triển; broker và DB trong test đều là giả lập — rủi ro: hành vi AMQP thật (ví dụ publisher confirm, quorum queue, mất kết nối mạng) chưa được test tự động, chỉ được chứng minh bằng thao tác thủ công khi `make up`.
- Chưa có test tự động cho phát lại sự kiện cũ (BL-19 — kiểm tra `timestamp`/`lastEventAt` trước khi phát lại DLQ để không ghi đè dữ liệu mới hơn).
- Chưa có test E2E bằng testcontainers (RabbitMQ, PostgreSQL thật trong container cho chính pytest, phân biệt với `make up` chạy toàn hệ thống).
- TC-10 (kiểm thử tải 100/500 đăng ký đồng thời) chưa có kịch bản hay script nào trong `tests/` hoặc `scripts/` — xem Bước 10.
- Trang tra cứu đầu cuối theo `transactionId` (IF-11, FR-05) được minh họa bằng ví dụ thủ công ở Bước 7 (mục 7.4) nhưng không có test tự động riêng xác nhận nội dung trả về của `/transactions/{transaction_id}`.

## Bước 10 – Considering Performance

### 10.1. Mục tiêu hiệu năng đã đặt ra

Theo `b_i_btl_ch_09.md` mục 3 (nhóm *Phi chức năng*):

| Mã | Mục tiêu |
|---|---|
| NFR-01 | Thời gian xử lý tích hợp dưới 1 giây ở tải bình thường |
| NFR-02 | Chịu được 100–500 đăng ký đồng thời khi demo |
| NFR-03 | Không mất sự kiện khi một hệ thống tạm ngừng |

### 10.2. Những gì đã thực sự đo được

Có **một** điểm dữ liệu định lượng trong hồ sơ hiện tại, lấy từ ví dụ minh họa thủ công ở Bước 7 (mục 7.4, không phải từ một bộ đo tải): trong kịch bản mẫu `trx-20261126-0001`, thời điểm `RECEIVABLE_APPLIED` trừ `timestamp` gốc của sự kiện là 410 ms — dưới 1 giây, khớp NFR-01 cho **một giao dịch đơn, không có tải đồng thời**. Đây là minh họa cho cách tính độ trễ theo `TransactionLog` (CFG-08), không phải kết quả benchmark có ý nghĩa thống kê.

NFR-02 (100–500 đăng ký đồng thời) **chưa được đo bằng bất kỳ số liệu nào**. Rà soát toàn repo xác nhận:

- Không có script hay công cụ tải nào (`locust`, `k6`, `wrk`, `ab`, hoặc script Python tự viết) trong `scripts/` hay nơi khác.
- TC-10 được đặt tên trong `b_i_btl_ch_09.md` mục 8.3 ("100 rồi 500 đăng ký đồng thời") nhưng không có file test tương ứng trong `tests/`.
- README tự nhận trong mục *Giới hạn đã biết*: "chưa có kiểm thử tải TC-10".

**Kết luận trung thực:** không có số liệu benchmark tải thật trong dự án này ở thời điểm viết hồ sơ. Mọi con số về thời gian xử lý dưới tải 100/500 request sẽ là bịa đặt nếu đưa vào đây — hồ sơ không đưa ra số đó.

### 10.3. Phương án đo (đề xuất, chưa triển khai) — ghi nhận là hướng phát triển

Nếu triển khai tiếp để lấp TC-10, cách làm tối thiểu phù hợp quy mô BTL:

1. **Script đo bằng `httpx` (không cần công cụ ngoài)** — gửi N request `POST /registrations` đồng thời bằng `asyncio.gather`, mỗi request dùng một `studentId` khác nhau (seed đã tạo `SEED_STUDENTS` sinh viên, mặc định 1000 theo `scripts/seed/seed.py`), đo:
   - Thời gian phản hồi HTTP của Academic (nhận yêu cầu, không phải toàn luồng).
   - Thời gian từ `timestamp` sự kiện gốc đến khi xuất hiện dòng `NOTIFICATION_SENT` cho cùng `transactionId`, đọc qua `GET /transactions/{transactionId}` (IF-11) — đây là phép đo NFR-01 cho toàn luồng dưới tải.
2. **Hoặc dùng k6/Locust** nếu muốn báo cáo có biểu đồ phân phối (p50/p95/p99) — không có trong repo hiện tại, cần cài thêm, ngoài phạm vi "chạy bằng một lệnh" hiện có.
3. Chạy với `make up` (hệ thống thật trên Docker, RabbitMQ/PostgreSQL thật) vì `tests/harness.py` dùng broker giả lập trong tiến trình, không phản ánh độ trễ mạng/broker thật.
4. Theo dõi `OUTBOX_BATCH`, `OUTBOX_POLL_MS` (relay Academic) và kích thước pool kết nối PostgreSQL (SQLAlchemy async) làm các điểm nghẽn khả dĩ trước khi đổ lỗi cho broker.

### 10.4. Rủi ro hiệu năng đã biết từ thiết kế (không cần benchmark để nhận ra)

- `GET /dlq/{queue}` và `peek()` trong `dlq.py` lấy rồi `nack(requeue=True)` toàn bộ message xem — với hàng đợi DLQ lớn, lệnh gọi lặp lại nhiều lần có thể gây giật message qua lại; giới hạn `limit=20` mặc định giảm nhẹ rủi ro này.
- Retry dùng TTL cộng dồn 5 + 30 + 120 giây (`.retry.1/2/3`); dưới tải cao kèm lỗi tạm thời lặp lại, một sự kiện có thể "sống" tới 155 giây trước khi vào DLQ — vượt xa NFR-01 cho riêng sự kiện đó, nhưng đây là đánh đổi có chủ đích của MR-01, không phải lỗi.

## Bước 11 – Defining the Value

### 11.1. Vấn đề gốc (theo `b_i_btl_ch_09.md` mục 1)

> Finance chờ Đào tạo xuất file Excel/CSV rồi nhập tay để tính học phí, dẫn tới trễ và sai sót; sinh viên đăng ký xong nhưng không biết phải đóng bao nhiêu, đến khi nào; đăng ký bị hủy hoặc thay đổi nhưng khoản thu không được điều chỉnh, dữ liệu lệch giữa hai hệ thống; không ai truy vết được một đăng ký đã "đi" đến đâu.

### 11.2. Hard money (định lượng được, giả định hợp lý cho quy mô ~10.000 sinh viên — ghi rõ là ước lượng, không phải số đo thật)

| Khoản | Quy trình thủ công (trước) | Hệ thống đã triển khai (sau) | Cơ sở trong mã nguồn |
|---|---|---|---|
| Nhập liệu tính học phí | Cán bộ Tài chính nhập tay từ file Academic xuất ra; với đợt đăng ký tập trung, ước lượng vài giờ/đợt cho ~10.000 dòng, có sai sót gõ nhầm | 0 — Finance tính tự động theo `BR-01`/`BR-03`/`BR-04`/`BR-06`/`BR-11`/`BR-12` khi nhận `RegistrationConfirmed`/`RegistrationCancelled` qua `il.receivable.in` | `tests/test_unit_tuition.py`, `services/finance` |
| Đối soát khi hủy/đổi đăng ký | Thủ công dò lại file, dễ bỏ sót (chính là vấn đề gốc "dữ liệu lệch giữa hai hệ thống") | Tự động: TF-02 chuyển snapshot còn lại, Finance tính lại hoặc đánh dấu `needsManualReview` nếu đã `PAID` (BR-04, BR-07) — chỉ phần ngoại lệ thật sự cần người can thiệp | `tests/test_tc03_tc05.py` (TC-04, TC-05 thật) |
| Gửi thông báo học phí | Thủ công (gọi điện, thông báo chung, hoặc không gửi kịp) | Tự động qua `Notification` ngay sau khi khoản thu được tạo/cập nhật (BR-05), có retry khi lỗi tạm thời | `services/notification`, `tests/test_tc06_tc09.py` (TC-08) |
| Phát hiện và xử lý lỗi tích hợp | Không có cơ chế; lỗi phát hiện muộn, khi sinh viên hoặc Tài chính báo | Tự động hóa một phần: lỗi tạm thời tự phục hồi qua retry (MR-01); lỗi nghiệp vụ vào DLQ có cảnh báo (MR-04), người quản trị chỉ xử lý phần thật sự cần | `services/common/amqp.py`, `services/integration/integration_app/dlq.py` |

**Không đưa số tiền/giờ công cụ thể quy đổi VND**: đề bài không cho đơn giá lao động hay số liệu lịch sử của một trường thật, nên hồ sơ không bịa ra một con số ROI; chỉ nêu đúng các khoản công việc được loại bỏ hoặc giảm, như trên.

### 11.3. Soft money (định tính)

| Khoản | Lợi ích |
|---|---|
| Trải nghiệm sinh viên | Biết số tiền và hạn nộp (`dueDate` = ngày tạo UTC+7 cộng 15 ngày theo CFG-03) ngay sau khi đăng ký, qua thông báo tự động, không phải chờ hỏi |
| Minh bạch, truy vết | Mọi `transactionId` có thể tra cứu đầy đủ các chặng qua `TransactionLog` (IF-11); giải quyết đúng vấn đề gốc "không ai truy vết được một đăng ký đã đi đến đâu" |
| Giảm rủi ro mất dữ liệu | Outbox pattern (Academic) đảm bảo không có đăng ký lưu thành công mà thiếu sự kiện phát đi (FR-02, NFR-03); retry + DLQ đảm bảo không mất sự kiện khi một hệ thống tạm ngừng |
| An toàn dữ liệu cá nhân | Log không bao giờ chứa họ tên/email/phone/nội dung thông báo (`drop_sensitive` trong `services/common/logging.py`, SR-03) — giảm rủi ro rò rỉ khi debug hoặc chia sẻ log |
| Tách trách nhiệm rõ ràng | Mỗi hệ thống chỉ làm đúng phần của mình (Notification không tính lại học phí, Finance không kiểm tra lại điều kiện đăng ký) — dễ bảo trì, đúng nguyên tắc "tránh trùng lặp" ở Bước 4 |

### 11.4. Đánh đổi phải ghi nhận (để giá trị không bị thổi phồng)

Thêm hai thành phần phải vận hành (RabbitMQ, Integration Layer — đã nêu ở Bước 8 mục 8.1); thêm một lớp vai trò/JWT giả lập (SR-02) cần quản lý `JWT_SECRET`; toàn bộ con số "giảm sai sót, giảm thời gian" ở mục 11.2 là ước lượng định tính từ thiết kế, không phải đo trên một trường đại học thật.

## Bước 12 – Creating Maintenance Procedures

### 12.1. Phân vùng trách nhiệm vận hành

| Vùng | Ai quản lý | Công cụ |
|---|---|---|
| Broker RabbitMQ (queue, DLQ, cảnh báo) | Quản trị tích hợp | RabbitMQ Management UI (`:15672`), API DLQ của Integration Layer (IF-15) |
| Bảo mật (JWT, API key dịch vụ) | Quản trị tích hợp | `.env` (sinh bởi `scripts/init-env.sh`), `scripts/make_token.py` |
| Dữ liệu nghiệp vụ (học phần, đơn giá, liên hệ) | Cán bộ Đào tạo (IF-13), Cán bộ Tài chính (IF-12) | API riêng từng hệ thống |
| Log và chẩn đoán sự cố | Quản trị tích hợp, Dev hệ thống | `docker compose logs`, log JSON structlog |
| CSDL (sao lưu, khôi phục) | Quản trị tích hợp | `docker compose` volume PostgreSQL |

### 12.2. OP-01 — Theo dõi hàng đợi và cảnh báo

```bash
curl -s http://localhost:8004/alerts -H "Authorization: Bearer $ADMIN_TOKEN"
curl -s http://localhost:8004/dlq -H "Authorization: Bearer $ADMIN_TOKEN"
```

`GET /dlq` gọi `dlq.summary()` (`services/integration/integration_app/dlq.py`), trả về số message đang chờ trong từng hàng đợi `*.dlq` của danh sách cố định:

```
il.registration.in.dlq, finance.registration.in.dlq, il.receivable.in.dlq,
notification.receivable.in.dlq, il.notification.result.in.dlq
```

Có message trong DLQ nghĩa là có giao dịch dừng ở trạng thái lỗi `BUSINESS` hoặc hết lượt retry (MR-02) — cần xử lý theo OP-02/OP-03, không được bỏ qua vì sẽ vi phạm NFR-03 (không mất sự kiện, nhưng sự kiện đứng yên không được xử lý cũng coi như mất về mặt nghiệp vụ).

### 12.3. OP-02 — Xem nội dung DLQ an toàn (không làm mất message)

```bash
curl -s "http://localhost:8004/dlq/finance.registration.in.dlq?limit=20" -H "Authorization: Bearer $ADMIN_TOKEN"
```

Gọi `dlq.peek()`: lấy tối đa `limit` message, đọc `eventId`, `transactionId`, `type` và các header `x-error-category`, `x-error-code`, `x-attempt`, sau đó **`nack(requeue=True)` toàn bộ** để trả message về đúng chỗ — xem không bao giờ xóa message khỏi DLQ. Dùng `errorCategory`/`errorCode` trả về để xác định nguyên nhân (ví dụ `SCHEMA_INVALID`, `MISSING_RATE`, `MISSING_CONTACT`, `RETRY_EXHAUSTED`) trước khi quyết định có nên phát lại hay không.

### 12.4. OP-04 — Tra cứu giao dịch trước khi phát lại

```bash
curl -s http://localhost:8004/transactions/trx-20261126-0001 -H "Authorization: Bearer $ADMIN_TOKEN"
```

Xem toàn bộ chặng của `transactionId` lấy từ message DLQ (OP-02) để biết giao dịch đang dừng ở đâu và liệu dữ liệu đích đã có phiên bản mới hơn chưa (tránh ghi đè dữ liệu mới bằng dữ liệu cũ khi phát lại — rủi ro đã ghi ở README là "chưa có kiểm tra phát lại sự kiện cũ, BL-19"; vì chưa có kiểm tra tự động, **người vận hành phải tự xác minh bước này bằng tay** trước khi gọi OP-03).

### 12.5. OP-03 — Phát lại message DLQ

Trước khi phát lại, phải đã khắc phục nguyên nhân gốc (ví dụ: cấu hình `TuitionRate` còn thiếu qua IF-12 cho lỗi `MISSING_RATE`; nạp lại `RecipientContact` qua IF-13/IF-14 cho lỗi `MISSING_CONTACT`; khởi động lại dịch vụ đang ngừng cho lỗi `RETRY_EXHAUSTED`).

```bash
curl -s -X POST http://localhost:8004/dlq/replay -H "Authorization: Bearer $ADMIN_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"queue": "finance.registration.in.dlq", "count": 10}'
```

Cơ chế thật trong `dlq.replay()`:

1. Suy ra hàng đợi gốc bằng cách bỏ hậu tố `.dlq` (ví dụ `finance.registration.in.dlq` → `finance.registration.in`).
2. Lấy tối đa `count` message, loại các header `x-error-*`, đặt lại `x-attempt = 0`.
3. Publish nguyên vẹn `body` (giữ `eventId`, `transactionId`) về hàng đợi gốc với `delivery_mode=PERSISTENT`.
4. `ack()` message cũ trong DLQ chỉ sau khi publish thành công.
5. Gọi `on_replayed(envelope)` — ở Integration Layer, hàm này ghi `TransactionLog.step = REPLAYED` (danh mục chặng, Bước 7–8) để việc phát lại cũng được truy vết.

Nếu gọi `queue` không thuộc danh sách `DLQ_QUEUES` cố định, hàm raise `ValueError("UNKNOWN_DLQ")` — API trả lỗi tương ứng; không thể phát lại nhầm một hàng đợi tuỳ ý.

### 12.6. OP-05 — Dừng êm và khởi động lại một dịch vụ

Theo `services/common/lifecycle.py` (`stop_all`): khi nhận lệnh dừng, mỗi consumer gọi `consumer.stop(GRACE_S)` — ngừng nhận message mới nhưng để message đang xử lý hoàn tất trong tối đa `SHUTDOWN_GRACE_S` giây (biến môi trường, mặc định 30 giây, CFG-14), sau đó publisher mới đóng kết nối. Vận hành:

```bash
docker compose stop finance      # gửi SIGTERM, lifecycle.stop_all chạy trong handler shutdown của FastAPI/uvicorn
docker compose start finance
docker compose logs -f finance   # xác nhận consumer tái kết nối và tiếp tục từ hàng đợi chính, không mất message (S-03, Bước 7)
```

Không cần thao tác gì ở Academic hay broker: message đã phát vẫn nằm `Ready` trong hàng đợi chính trong lúc Finance ngừng, đúng kịch bản TC-06 thật.

### 12.7. OP-06 — Xoay bí mật (`JWT_SECRET`, `API_KEY_SERVICE`)

Theo `services/common/security.py`: xác thực dịch vụ dùng so khớp hằng số thời gian (`hmac.compare_digest`) với `API_KEY_SERVICE`; xác thực người dùng dùng JWT HS256 ký bằng `JWT_SECRET`, vai trò phải thuộc `{STUDENT, ACADEMIC_STAFF, FINANCE_STAFF, INTEGRATION_ADMIN}`.

Quy trình xoay khóa (gián đoạn ngắn, cần đồng bộ cả bốn dịch vụ cùng lúc vì không có hỗ trợ nhiều khóa song song trong code hiện tại):

1. Sinh giá trị mới cho `JWT_SECRET` và/hoặc `API_KEY_SERVICE` trong `.env` (có thể chạy lại `scripts/init-env.sh` nếu muốn sinh ngẫu nhiên).
2. `docker compose up -d` để các dịch vụ đọc lại `.env` (không có endpoint reload nóng; cần restart container).
3. Phát lại token cho người dùng đang hoạt động bằng `scripts/make_token.py --role <ROLE> --sub <ID>`.
4. Mọi token/API key cũ ngay lập tức không còn hợp lệ sau bước 2 — thông báo trước cho người dùng demo/test để tránh gián đoạn bất ngờ.

### 12.8. OP-07 — Đọc log để chẩn đoán

`services/common/logging.py` cấu hình `structlog` xuất JSON một dòng mỗi sự kiện log, luôn qua bước `drop_sensitive` loại các khóa `fullName, email, phone, content, password, token, subject, body` (ghi đè thành `"[REDACTED]"`) trước khi render — đúng SR-03, không cần người vận hành tự lọc. Thực hành chẩn đoán:

```bash
docker compose logs integration | grep '"transactionId":"trx-20261126-0001"'
docker compose logs finance notification academic | grep '"transactionId":"trx-20261126-0001"'
```

Mỗi dòng log của Integration Layer khi xử lý một envelope đều có `step` (theo danh mục chặng ở Bước 7–8), `result` (`OK`/`ERROR`), và khi lỗi có thêm `error_category`, `error_code` — đủ để xác định một giao dịch dừng ở đâu mà không cần vào DB trực tiếp.

### 12.9. OP-08 — Sao lưu và khôi phục PostgreSQL

Bảng được tạo bằng `create_all` khi khởi động dịch vụ (không dùng Alembic — README, mục *Giới hạn đã biết*), nên không có cơ chế migrate có kiểm soát phiên bản; sao lưu/khôi phục chỉ ở mức dữ liệu:

```bash
docker compose exec postgres pg_dumpall -U postgres > backup_$(date +%Y%m%d).sql
# khôi phục trên môi trường mới:
docker compose exec -T postgres psql -U postgres < backup_20261126.sql
```

Vì bốn database (`academic`, `finance`, `notification`, `integration`) nằm trong một instance PostgreSQL với bốn role riêng (DR-01), `pg_dumpall` là cách đơn giản nhất để lấy đủ cả bốn trong một lệnh ở quy mô demo; không cần point-in-time recovery cho phạm vi BTL.

### 12.10. Chỉ số theo dõi tối thiểu (để một người vận hành biết hệ thống còn "khỏe")

| Chỉ số | Cách lấy | Ngưỡng cảnh báo gợi ý |
|---|---|---|
| Số message trong từng `*.dlq` | `GET /dlq` (OP-01) | > 0 cần xử lý, không phải lỗi hệ thống sập nhưng là nợ xử lý |
| `Outbox.publishStatus = PENDING` tồn đọng lâu | Truy vấn `Outbox` ở Academic (hoặc log relay) | Tồn đọng quá vài chu kỳ `OUTBOX_POLL_MS` → relay có thể đã dừng |
| `/health` của từng dịch vụ | `GET :8001.../health`, …, `GET :8004/health` | Khác `200`/`ok` |
| Log có `result = "ERROR"` liên tục cho cùng `step` | `docker compose logs | grep '"result":"ERROR"'` | Lặp lại nhiều lần cho cùng `step` → lỗi hệ thống, không phải ca đơn lẻ |

Không có công cụ dashboard (Grafana/Prometheus) trong repo; các chỉ số trên đọc trực tiếp từ API và log — phù hợp quy mô BTL, ghi nhận là hướng phát triển nếu mở rộng.

## Ghi chú về nguồn

- **Lấy từ mã nguồn thật, đọc trực tiếp:** nội dung từng `TC-xx` (9.2), danh sách hàm test (9.1, bảng đối chiếu), cơ chế DLQ/replay (`dlq.py`), retry và TTL (`services/common/amqp.py`, đã nêu đầy đủ ở Bước 7–8), cấu hình `pytest.ini`/`Makefile`, lệnh log/bảo mật (`services/common/logging.py`, `security.py`), dừng êm (`lifecycle.py`), lệnh seed và sinh token (`scripts/seed/seed.py`, `scripts/make_token.py`), giới hạn đã biết (README).
- **Lấy từ `b_i_btl_ch_09.md`, giữ nguyên:** tên 12 bước theo sách; `BR-xx`, `FR-xx`, `NFR-xx`, `IR-xx`, `DR-xx`, `SR-xx`, `MR-xx`; vấn đề gốc ở mục 1; tên và mô tả gốc của `TC-01`…`TC-10` ở mục 8.3.
- **Đề xuất/kết luận của nhóm trong hồ sơ này:** đối chiếu `TC-xx` gốc với test thật và ghi nhận chỗ lệch nội dung (9.2); toàn bộ phần hiệu năng (Bước 10) là đánh giá trung thực về việc **chưa có số liệu đo tải**, không suy diễn thêm; phân tích hard/soft money (Bước 11) là ước lượng định tính, không có số tiền quy đổi vì đề bài không cung cấp dữ liệu lao động thật; toàn bộ runbook `OP-xx` ở Bước 12 là quy trình suy ra trực tiếp từ hành vi mã nguồn đã đọc, không phải quy trình chuẩn ngoài ngành.
