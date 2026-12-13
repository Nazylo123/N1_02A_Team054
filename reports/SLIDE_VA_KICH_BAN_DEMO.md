# Nội dung Slide Thuyết trình (14 trang) & Khung Kịch bản Video Demo — N1-02A (Team 054)

**File PowerPoint đồng bộ:** `reports/N1-02A_Team054_Presentation.pptx` (16:9, kèm 4 biểu đồ độ nét cao & speaker notes đủ 14/14 trang).

---

## Phần A: Nội dung đầy đủ 14 Slide Thuyết trình (Đã cập nhật trọn bộ V1 → V2 → BoT-SORT → V3 Fine-tune + Web/Extension)

### Slide 1 — Trang Intro mở đầu (Không chứa bảng thông số)
- **Đề tài:** N1-02A — Tracking Bbox 2D bằng Detector + Tracker → CVAT (`BDD100K MOT 2020`)
- **Lộ trình 4 phần:** `01 Baseline V1` → `02 V2 & BoT-SORT` → `03 V3 Fine-tune (9 lớp)` → `04 Web + Extension (Vận hành 5 bước)`.
- **Thành viên Nhóm A-054:** Cù Việt Đức (`2A202603042`, Leader / Annotator) · Nguyễn Văn Hoà (`2A202603139`, Model / Pipeline) · Bùi Lê Đình Văn (`2A202603124`, CVAT / Annotator) · Nguyễn Hán Trường Giang (`2A202603112`, QC độc lập).

### Slide 2 — Bài toán & 3 Chỉ số Đo Bắt buộc
- Gán nhãn tracking 2D thủ công tốn rất nhiều công sức (pilot 60 ảnh đã mất `3h14p45s`).
- **3 chỉ số bắt buộc (Baseline → Pilot):**
  1. **Số lần vẽ lại / chuỗi frame** (track sót vẽ mới + đoạn FN vẽ bù)
  2. **Số ID switch** (prelabel → sau QC đạt `0`)
  3. **Thời gian lao động / chuỗi** (`TG import + TG gán/sửa + TG QC & sửa lại`, tách riêng TG GPU)
- **Phạm vi khóa V1:** `YOLO26m 640 + ByteTrack` mặc định trên lớp `car` (`clip05` dễ, `clip03` khó); sau khi khóa số liệu mới tiến hành 3 vòng cải tiến hậu kiểm (V2 → BoT-SORT → V3 Fine-tune) và phần mềm Web + Extension.

### Slide 3 — Kiến trúc Pipeline Khép kín & Kiểm soát Chất lượng
- Luồng 5 bước tái lập 100%: `prepare_mot_dev.py` (SHA-256) → `src/track.py` → `src/to_cvat.py` → CVAT & QC → `src/eval_benchmark.py`.
- 3 trụ cột chất lượng: tự chèn `outside="1"` chống nội suy ảo + **majority-vote nhãn track** cho đa lớp; tách 3 thư mục `prelabel/ corrected/ reviewed/` & cổng Re-import C03 đạt; **13/13 Python unit test pass**.

### Slide 4 — Guideline v0.3 & Thiết kế Dữ liệu Chống Rò rỉ
- **Guideline v0.3:** Chuẩn hóa đủ 10 lớp (`configs/cvat_labels_full_v0.3.json`), khóa lớp `car` cho V1 pretrained, quy tắc `occluded` / `outside` / không gán nắp ca-pô, đảo vai & QC độc lập bởi Giang.
- **Phân tách không rò rỉ theo `sequence_id`:**
  - `kickoff` (60f): Pilot chọn V1 & kiểm tra mở rộng 6 lớp.
  - `clip01`, `clip04` (200f): Tập phát triển tinh chỉnh V2.
  - `clip05`, `clip03` (200f): Tập benchmark chính thức (giữ kín).
  - BDD100K Detection (`5.000` train / `1.000` val, 9 lớp): chặn cứng toàn bộ 6 `sequence_id` của Team 054 + phân tầng `(timeofday, scene)`.

### Slide 5 — Pilot Kickoff (60f): Căn cứ chọn Baseline V1
- So sánh 5 cấu hình trên `annotation/biuphay.zip`: **`YOLO26m 640` (chỉ `car`)** đạt **Precision `93,7%`, Recall `82,8%`**, `38,59s`, **8/9 xe giữ nguyên 1 ID**.
- Mở 6 lớp chung COCO gây **28 ID switch** (20 IDSW giả do xe bán tải chớp `car ↔ truck`) và **0% recall** đèn/biển báo → căn cứ khóa lớp `car` cho V1.

### Slide 6 — Kết quả Benchmark Chính thức V1 (200 ảnh qua QC) *(+ Biểu đồ)*
- **Tổng 200 ảnh:** Manual `387,06p` vs AI-assisted `260,17p` → **Tiết kiệm `32,78%` (`-126,89p`)** (`clip05`: `-43,16%`, `clip03`: `-14,71%`).
- **Track vẽ mới từ đầu:** `50 → 12` (**`-76,0%`**, riêng `clip03` giảm `100%`).
- **ID switch sau QC:** `28 → 0` ở cả 2 clip; độ đồng nhất 2 bản cuối trên `clip03` đạt **F1 `95,20%`**, Mean IoU `88,96%`.

### Slide 7 — Phân tích 3 Lỗi gốc rễ của Baseline V1
1. **FP nắp ca-pô xe quay:** 1 track đơn lẻ chiếm **88% FP** (`clip05`) và **67% FP** (`clip03`); bỏ riêng track này Precision nhảy lên `94,7%–95,9%`.
2. **Xe nhỏ ở xa (`clip05`):** Resize `640` làm xe `16–32 px` còn `~15×9 px` → Recall chỉ `43,89%`.
3. **Vỡ track ở 5 FPS & công QC:** `28` IDSW / `19` track đứt; trên `clip03`, công annotator giảm `29,5%` nhưng QC tốn thêm `15p` rà lỗi máy nên tiết kiệm ròng còn `14,71%`.

### Slide 8 — Vòng cải tiến V2 trên Tập Phát triển (`clip01` & `clip04`)
- Thay đổi từng biến độc lập:
  1. **`--filter-ego-hood`:** Xóa 100% nắp ca-pô V1, lọc nhầm `0/1.416` xe thật.
  2. **`imgsz=960`:** Bắt thêm `+86%` đến `+125%` xe nhỏ (`≤32 px`), loại `1280` vì mất SUV ngược sáng.
  3. **`configs/bytetrack-v2-m960.yaml` (`th=0.20, m=0.90`):** Track dài hơn `+48%`, giảm `~70%` track vụn (`≤2f`).

### Slide 9 — Nâng cấp Tracker: `ByteTrack` vs `BoT-SORT` (`GMC` & `ReID`) *(+ Biểu đồ)*
- **`BoT-SORT GMC` (`with_reid: False`, `sparseOptFlow`, `+0 MB` VRAM):** Giảm **54%–67% IDSW** (`13→6` trên `clip03`, `15→5` trên `clip05`), kéo F1 `clip05` từ `53,4% → 59,1% → 67,2%` (`Recall 77,3%`).
- **`BoT-SORT ReID`:** Tăng FP, tụt F1 và tăng ngược IDSW ở phố đêm/xe xa → chọn tắt ReID.
- **Khe hở phát hiện mới:** Ở `imgsz=960`, `clip05` vẫn lọt **58 box nắp ca-pô** (rộng `72–78% W` < ngưỡng lọc `80%`) → động lực trực tiếp cho V3 Fine-tune.

### Slide 10 — Vòng cải tiến V3: Fine-tune `YOLO26m` trên BDD100K (9 lớp) *(+ Biểu đồ Val mAP50)*
- Chống data leakage 6 `sequence_id`, lấy mẫu phân tầng `5.000` train / `1.000` val, huấn luyện trên **Google Colab T4** (`imgsz=960`, `25` epochs, `42,02 MB`).
- **Validation BDD100K (1.000 ảnh):** All 9 classes **mAP50 `53,03%`** (P `63,85%`), `car` **`77,60%`**, `pedestrian` `64,96%`, `traffic_sign` `61,45%`, `traffic_light` `58,73%`.
- **2 nâng cấp đi kèm:** `resolve_track_label()` (majority-vote trong `src/to_cvat.py`) và `configs/botsort-v3.yaml` (`track_high = new_track = 0.50`, `track_low = 0.20`).

### Slide 11 — Kết quả V3 Fine-tune: Tiến hóa 4 đời & Mở khóa Đa lớp *(+ Biểu đồ)*
- **TẮT hoàn toàn `--filter-ego-hood`:** **`0` box nắp ca-pô** trên toàn bộ 15 lượt đánh giá (`1.380` frame).
- **`clip05` (`car`):** Precision cao nhất **`75,20%`**, **F1 `72,28%`** (`+18,9%` vs V1, `+5,1%` vs pretrained BoT-SORT), track đứt thấp nhất (`4`), đoạn FN thấp nhất (`29`).
- **`clip03` (`car`):** **F1 `92,58%`** (Recall `96,51%`, `6` IDSW, `0` track sót, tốc độ `9,27s / 100f`).
- **`kickoff` (6 lớp):** `car` **F1 `94,48%`** (`1` IDSW, `1` track đứt), `traffic_sign` **`0% → 95%`** Recall (`90%` @0.50), `traffic_light` **`10% → 74,2%`** (@0.20), `bus` khôi phục IoU `84,9%`, **`0` FP `truck`**.

### Slide 12 — Bonus Hệ thống Vận hành: Web Live & Extension `Team054 · CVAT`
- **Web (`https://team054-workflow.pages.dev`):** Cloudflare Pages + Supabase Auth/DB/Storage + phân quyền RLS `Lead / Member / QC` + Auto-QC trên trình duyệt + xuất CSV.
- **Extension (`Team054 · CVAT` trên `localhost:8080`):** 1 chạm tạo Task & nạp `source.zip`, xuất XML + Auto-QC, Tab **Soi bài (QC)** mở trực tiếp bản nộp của Member theo từng vòng sửa.
- **Quy trình 5 bước khép kín:** Lead giao việc → Member tải & nạp CVAT → Sửa & Xuất XML → Nộp bài + Auto-QC → QC soi mắt & Duyệt / CSV.

### Slide 13 — Tổng kết, Giới hạn & Hướng phát triển
- Tổng hợp 3 nhóm kết quả (đạt & vượt đề bài gốc · chuỗi tiến hóa V1→V3 · hệ thống vận hành & kỷ luật kỹ thuật), nêu minh bạch giới hạn thực nghiệm và 3 hướng mở rộng tiếp theo.

### Slide 14 — Cảm ơn & Q&A (4 thành viên thực hiện)
- Lời cảm ơn thầy/cô & mentor, link Web demo live (`https://team054-workflow.pages.dev`) và 4 thẻ vai trò thành viên thực hiện (`Cù Việt Đức`, `Nguyễn Văn Hoà`, `Bùi Lê Đình Văn`, `Nguyễn Hán Trường Giang`).

---

## Phần B: Khung ý tưởng Video Demo (Sẽ lên kịch bản chi tiết từng scene theo mạch nâng cấp)

1. **Scene 1 — Mở đầu & Bài toán gốc + Benchmark V1:** Giới thiệu đề tài N1-02A, kết quả tiết kiệm `32,78%` TG lao động, và cho thấy trực quan trên CVAT các lỗi gốc rễ của V1 (nắp ca-pô, sót xe xa `clip05`, vỡ track).
2. **Scene 2 — Hành trình cải tiến từng đời (`V1 → V2 → BoT-SORT → V3`):** So sánh trực quan trên CVAT cùng đoạn clip (`clip05` / `clip03` / `kickoff`) cách từng đời giải quyết lỗi đời trước — đỉnh điểm là **V3 Fine-tune (`botsort-v3.yaml`, tắt lọc nắp ca-pô)** sạch 100% nắp ca-pô và bắt đa lớp 9 đối tượng.
3. **Scene 3 — Bonus Hệ thống vận hành thực tế (Web + Extension CVAT):** Chạy nhanh trọn vòng 5 bước trên `https://team054-workflow.pages.dev` + `Team054 · CVAT` (`localhost:8080`) từ Lead giao gói → Member nạp/sửa/nộp Auto-QC → QC soi bài & duyệt + xuất CSV.
4. **Scene 4 — Chốt kết quả & Kiểm thử:** Chạy `python -m unittest discover -s tests -v` (`13/13 OK`) và chốt tổng kết dự án.
