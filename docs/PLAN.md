# Kế hoạch triển khai — N1-02A

Ngày 0 là chuẩn bị; Ngày 1–14 tính từ mốc team chốt, không suy ra từ ngày cập nhật PDF. Vai trò trong bảng là theo PDF v1.1. Xem [HANDOFF.md](HANDOFF.md) để biết checkpoint và bằng chứng hiện tại.

## Checklist thực hiện

Chỉ tick khi có đầu ra đã kiểm tra. Có thể thêm, đổi thứ tự hoặc thay phương án ở các mục chưa làm; nếu đổi cách thực hiện, giữ tiêu chí nghiệm thu. Ghi kết quả kiểm chứng và bước tiếp theo vào `HANDOFF.md`.

### Phần chính — Sprint 14 ngày

- [x] **C01 — Model:** Chạy YOLO pretrained + ByteTrack trên 60 frame kickoff, chỉ `car`; lưu CSV và manifest. Có kết quả Nano và các lượt so sánh; M 640 là ứng viên, chưa khóa cấu hình.
- [x] **C02 — Converter → người sửa:** Tạo XML kickoff và nhập vào CVAT local để sửa track. Bản đã sửa đã được export từ Job 28.
- [ ] **C03 — Converter + người sửa:** Re-import bản đã sửa vào task thử tương ứng; so frame đầu/giữa/cuối, kiểm tra ca track ra/vào cảnh và xác nhận chỉnh sửa còn nguyên. Không ghi đè Job 28.
- [ ] **C04 — Lead + QC:** Chốt phân công, phạm vi và quy cách nộp với mentor; chuẩn bị clip phát triển/đánh giá riêng, rubric, nhãn tham chiếu và mẫu log trước khi đo. QC độc lập bản kickoff.
- [x] **C04a.1 — Kiểm tra gói 500 frame:** 5 sequence × 100 JPEG, CRC và manifest khớp, không trùng ảnh với kickoff; gói không kèm nhãn chuẩn. Chi tiết trong `HANDOFF.md`.
- [x] **C04a.2 — Khóa vai trò bộ 500 frame theo sequence:** Phát triển `clip01` + `clip04` (200 frame); giữ kín cho tuning `clip03` + `clip05` (200 frame; khó/dễ theo mô tả nhóm); `clip02` dự phòng (100 frame). Không trộn frame giữa các tập hoặc giữa các task. Kickoff 60 frame vẫn là pilot, không đưa vào benchmark. Hiện không có tập train.
- [ ] **C04a.3 — Chuẩn bị benchmark:** Lead xác nhận với mentor phạm vi lớp và phương án 2 clip; nếu cần 4 clip đánh giá, bổ sung 2 sequence độc lập mà không đổi vai trò đã khóa. QC xác nhận bối cảnh, mapping frame/lớp và nguồn nhãn tham chiếu độc lập trước khi chấm.
- [ ] **C04a.4 — Cải thiện prelabel `car` với ít thao tác thủ công:**
  - [ ] **a. Tận dụng nhãn kickoff:** Đối chiếu danh sách 60 ảnh có thứ tự của Job 26 với manifest kickoff. Khi khớp, dùng lớp `car` trong `annotation/biuphay.zip` đối chiếu với CSV M 640 đã lưu: box thiếu/thừa và ID đứt/ghép nhầm. Không chạy lại để so đầu ra cũ, không gán lại. Nếu chưa lấy được mapping, tạm hoãn mục này và làm mục b; không suy mapping từ số frame.
  - [ ] **b. Thử tracker trên `clip01`:** Dùng ca ID 84 (frame gốc 44–54) và box detector đã lưu để khoanh lỗi. Giữ weights, kích thước, ngưỡng detector; thử một thay đổi ByteTrack mỗi lượt, giữ baseline và lưu so sánh cùng frame. Khoanh vài ca khác để kiểm tra có giảm ghép nhầm mà không làm tăng đứt ID hoặc mất box đúng; QC chỉ xác nhận các ca chưa rõ, không rà từng frame hay gán mới cả clip.
  - [ ] **c. Kiểm tra trên `clip04`:** Thử lại baseline và ứng viên trên sequence thứ hai. Chỉ thử riêng ngưỡng detector hoặc 960 nếu có dấu hiệu YOLO bỏ sót/sai lớp. Không chọn theo số box hoặc số ID thô. Nếu chưa có bằng chứng tốt hơn, giữ baseline; nếu có, ghi phạm vi đã xác minh và khóa cấu hình trước khi đánh giá. Không chỉnh trên `clip03`/`clip05`.
- [ ] **C05 — Cả nhóm:** Một người không viết pipeline chạy lại theo README; pilot hai nhánh rồi khóa model, lớp, guideline và quy tắc chấm. Không dùng kickoff làm benchmark.
- [ ] **C06 — Annotator + QC:** So gán từ đầu với sửa prelabel trên cùng clip; giữ riêng nhãn nháp, nhãn đã sửa và nhãn đã duyệt. Tổng hợp số lần vẽ lại, ID switch, phút lao động và chất lượng cuối; tách thời gian máy/chờ.
- [ ] **C07 — Lead + cả nhóm:** Đóng gói code/config/README, dữ liệu mẫu được phép chia sẻ, các bản nhãn, bảng đo, báo cáo và video demo; diễn tập trên máy demo.

### Phần mềm bổ sung — không chặn sprint

Tạm dừng web/extension để ưu tiên kiểm chứng và cải thiện chất lượng tracking. Xem `HANDOFF.md` để nối lại đúng bước, không cần làm lại demo.

- [x] **S01 — Pilot Python:** Có `src/prelabel.py` nhận `job_id`, tạo payload track và gọi API; 7 test đã qua. Chưa ghi vào CVAT thật.
- [ ] **S02 — Việc kế tiếp của phần mềm:** Tạo job thử trống trên CVAT local với đúng 60 ảnh kickoff và nhãn `car`. Thiết lập quyền ghi tại máy theo [PRELABEL.md](PRELABEL.md); không gửi token qua chat.
- [ ] **S03 — Kiểm thử đầu-cuối:** Chạy `job_id → YOLO26m + ByteTrack → CVAT local`; đọc lại track qua API, kiểm tra đúng frame và sửa/lưu được trong UI. Kiểm tra lần chạy lại không ghi trùng hoặc thay nhãn đã sửa. Nếu vướng API, dùng XML cho phần chính.
- [x] **S04a — Web giao việc demo:** Kiểm thử trình duyệt luồng Lead giao → Member nộp thử → Lead duyệt thử. Demo local chưa dùng tài khoản và dữ liệu thật.
- [ ] **S04b — Web dùng chung:** Cấu hình Supabase và host `web/`; kiểm tra quyền truy cập bằng các tài khoản thật, tải gói và nộp file. Xem [WEB.md](WEB.md).
- [ ] **S05 — Extension (tùy chọn, có thể thay bằng nút trên web):** Hiện nút **Prelabel** trong trang job, lấy `job_id` từ trang và gọi dịch vụ đã kiểm chứng. Đăng nhập trên CVAT, không nhập mật khẩu CVAT vào extension.
- [x] **S05a — Nhận việc trên CVAT riêng, bản thử:** Popup đọc gói giao việc theo mã thành viên và tải XML; đã thử bằng Chromium. Xem [EXTENSION.md](EXTENSION.md).
- [x] **S05a.1 — Gói đầy đủ:** Đóng ZIP gồm ảnh gốc, schema `car` và prelabel; script nhận theo mã thành viên đã chạy kiểm tra gói. Chưa kiểm thử tạo task qua API.
- [ ] **S05a.2 — Nhập thử vào CVAT local:** Chạy `src.receive_bundle --apply` với quyền trên máy, kiểm tra job mới có đủ ảnh và track, sửa/lưu được; không dùng Job 28.
- [ ] **S05b — Nhận/nộp qua web nhóm:** Xác thực tài khoản nhóm, tải đúng gói được giao, nhập ảnh và nhãn vào CVAT local, lưu liên kết mã việc–job local để chống trùng; nộp bản sửa và xác nhận lead đã nhận. Không phát weights cho thành viên.
- [ ] **S06 — Fine-tune (ngoài sprint hiện tại):** Chỉ làm nếu mentor đồng ý; dùng dữ liệu riêng, không dùng kickoff hoặc clip benchmark để train; giữ pretrained làm mốc so sánh.

## Mốc theo ngày

| Mốc | Người phụ trách theo vai trò | Đầu ra và cách kiểm tra |
|---|---|---|
| Ngày 0 | Leader | Chốt người, ngày bắt đầu, link code/dữ liệu, máy model và CVAT demo; xác nhận phạm vi và quy cách nộp với mentor. Dùng gói 60 frame để thử `car`, không coi là GT. |
| Ngày 1 | Model + Converter + QC | Model thử chạy YOLO + ByteTrack; Converter tạo tay một track và export định dạng CVAT video làm mẫu; QC thử gán. Thống nhất clip, bảng ánh xạ frame, file tracking mẫu và XML mẫu. Ghi version môi trường; không mặc định các CVAT local đồng bộ. |
| Ngày 2–3 | Model → Converter → QC | Chuyển output tracking thật thành track chỉnh sửa được. Kiểm tra frame đầu/giữa/cuối và một ca ra/vào cảnh hoặc che khuất; sửa một track, export, re-import vào task tương ứng và xác nhận phần sửa còn đúng. Không mở rộng nếu gate này chưa đạt. |
| Ngày 4–7 | Cả nhóm, Leader chốt | Sửa mapping/ID/box và kết thúc track, chuẩn bị nhãn tham chiếu và rubric. Ngày 5: một người không viết pipeline tự chạy theo README. Ngày 6: pilot hai nhánh, ghi thời gian và lỗi. Ngày 7: khóa cấu hình, lớp, guideline, quy tắc khớp với nhãn tham chiếu và số clip đánh giá. |
| Ngày 8–11 | QC + Model + Converter + annotator/reviewer | Dùng cấu hình khóa để tạo pre-label và tổ chức hai nhánh trên cùng clip. Thu log, duyệt chung rubric, tổng hợp kết quả và lỗi còn sót; không chỉnh pipeline trên tập đánh giá. |
| Ngày 12–14 | Cả nhóm, Leader nghiệm thu | Đóng gói code/config/môi trường/README, mẫu dữ liệu được phép chia sẻ kèm manifest, nhãn tự động/sửa/duyệt, bảng đo, báo cáo, slide và video demo dự phòng. Diễn tập trên máy demo. |

## Hợp đồng Model → Converter

`sequence_id, frame_index, track_id, class, x1, y1, x2, y2, confidence`

- Index từ 0; lưu mapping sang frame gốc và frame CVAT. Box dùng pixel ảnh gốc; ghi kích thước gốc và schema lớp. ID chỉ có nghĩa trong một sequence; reset tracker khi đổi sequence. Không suy ra occlusion từ output detector.
- Giữ nguyên pre-label để đối chiếu. Tách bản sửa và bản duyệt, ghi clip/giai đoạn/người làm/phiên bản. CVAT local trao đổi bằng file và cần kiểm tra import/export trên máy demo.

## Benchmark và quyết định còn mở

- Mục tiêu dữ liệu theo PDF §2: 2 đoạn phát triển và 4 đoạn đánh giá riêng, ưu tiên khác sequence nguồn; nếu thiếu thời gian và mentor đồng ý, giữ 2 đoạn đánh giá (dễ/khó), cả hai đều chạy hai nhánh. Không dùng kickoff làm đánh giá cuối.
- Cùng clip, lớp, guideline, rubric cho manual và assisted. Hai người khác nhau làm hai nhánh của một clip, đổi vai qua clip khác; người làm manual không xem pre-label. Reviewer không biết nhánh nếu tổ chức được.
- Đo số lần vẽ lại mỗi chuỗi, ID switch, phút lao động mỗi chuỗi (thao tác, import nếu có, review, làm lại) và chất lượng cuối. Tách thời gian máy/chờ; chưa đo ghi `N/A`. Mục tiêu giảm 20–30% là kỳ vọng thử nghiệm, không phải kết quả hoặc ngưỡng đạt. Quy tắc chi tiết và trường log: PDF tr. 8.
- Trước benchmark: xác nhận phạm vi lớp, quy tắc vật thể nhỏ, ca đổi lớp, cách đối chiếu nhãn tham chiếu (kể cả quy tắc vẽ phần nhìn thấy), và phương thức nộp. Không tự chuyển `train` hoặc lớp mở rộng vào phạm vi đo.

**Nguồn:** PDF v1.1 tr. 1 (mục tiêu/phạm vi), tr. 2–5 (môi trường/dữ liệu/hợp đồng/bàn giao), tr. 6–7 (mốc), tr. 8–9 (đo/nghiệm thu); guideline v0.3 §§1–4 và ghi chú cho H.
