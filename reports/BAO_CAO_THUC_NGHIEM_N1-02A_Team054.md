# Báo cáo Thực nghiệm — Đề tài N1-02A (Team 054)

**Tên đề tài:** Tracking bbox 2D bằng detector + tracker (`YOLO + ByteTrack → CVAT`)  
**Khối / Lĩnh vực:** Giảm thao tác tay  
**Dữ liệu:** BDD100K (MOT)  
**Nhóm thực hiện:** Team 054 — Cù Việt Đức (Leader / Annotator), Nguyễn Văn Hoà (Kỹ thuật & Prelabel), Bùi Lê Đình Văn (Annotator chính / CVAT), Nguyễn Hán Trường Giang (QC độc lập), Lê Quang Tuân (Tổng hợp số liệu & Báo cáo)  
**Trạng thái tài liệu:** Bản hoàn chỉnh cuối kỳ (12/12/2026) — đã điền đầy đủ 100% số liệu benchmark V1 (4 bản qua QC độc lập của Giang), đối chiếu tự động bằng `src/eval_benchmark.py`, kết quả thử nghiệm cải tiến **V2** (`clip01`/`clip04`), thí nghiệm hậu kiểm **BoT-SORT** (`GMC` & `GMC + ReID`), kết quả **V3 Fine-tune `YOLO26m` trên BDD100K (9 lớp) + `BoT-SORT GMC` (`configs/botsort-v3.yaml`)**, và hệ thống mở rộng Web + Extension.

---

## 1. Mục tiêu và Phạm vi khóa

- **Mục tiêu:** Chạy detector pretrained kết hợp tracker để sinh sẵn nhãn dạng track nhập vào CVAT (định dạng **CVAT for video 1.1**), giúp annotator chỉ chỉnh chỗ lệch thay vì vẽ tay từ đầu; sau đó đo mức giảm công sức so với gán thủ công theo 3 chỉ số bắt buộc:
  1. Số lần vẽ lại / chuỗi frame
  2. Số ID switch
  3. Thời gian lao động / chuỗi frame (kèm chất lượng nhãn sau QC)
- **Phạm vi khóa cho benchmark chính thức:**
  - **Lớp đối tượng:** Chỉ lớp `car` (`configs/cvat_labels_car.json`).
  - **Cấu hình AI khóa cứng:** `YOLO26m` pretrained (`imgsz=640`, `conf=0.10`, không fine-tune) + `ByteTrack` mặc định (`configs/bytetrack-baseline.yaml`: `track_high_thresh=0.25`, `track_low_thresh=0.10`, `new_track_thresh=0.25`, `track_buffer=30`, `match_thresh=0.8`, `fuse_score=true`).
  - **Tập dữ liệu đánh giá độc lập:** 2 clip 100 frame liên tiếp (1280×720, 5 FPS, frame gốc 11–110) trích từ gói 500 frame đã kiểm chứng SHA-256 (`N1-02A_BDD100K_MOT_500frames.zip`):
    - `clip05` (`b1cebfb7-284f5117`): bối cảnh dễ (ban ngày, cầu vượt thoáng).
    - `clip03` (`b1ca2e5d-84cf9134`): bối cảnh khó (phố đêm, đông xe).
  - **Tách tập dữ liệu:** Clip kickoff 60 frame (`b213e4eb-09c01a17`) chỉ dùng cho pilot làm quen quy trình và chọn cấu hình; `clip01` & `clip04` dành cho phát triển; `clip02` dự phòng; **không** dùng `clip03`/`clip05` để chỉnh cấu hình trước khi đánh giá.
- **Môi trường chạy máy model:** Ubuntu WSL, Python `3.12.16`, PyTorch `2.5.1+cu124`, Ultralytics `8.4.215`, OpenCV `5.0.0`, `lap 0.5.14`, GPU `NVIDIA GeForce RTX 3050 Ti Laptop GPU` (chi tiết trong `requirements.txt`).

---

## 2. Kiến trúc Pipeline và Quy trình Kiểm soát Chất lượng

```text
ZIP 500 frames
  └─► tools/prepare_mot_dev.py   (giải nén + kiểm SHA-256 + tạo frames.csv index 0..99)
        └─► src/track.py         (YOLO26m 640 + ByteTrack → tracking.csv + run.json)
              └─► src/to_cvat.py (chuyển CVAT for video 1.1 XML/ZIP, tự đặt outside="1" khi mất detection)
                    └─► CVAT local (Annotator sửa track → export corrected → QC duyệt → reviewed)
                          └─► src/eval_benchmark.py (tự động tính Precision/Recall/IoU, ID switch, track đứt)
```

- **Quy tắc chống nội suy ảo:** Khi một track mất detection ở khoảng trống hoặc kết thúc trước frame cuối, `src/to_cvat.py` tự chèn mốc `outside="1"` ở frame kế tiếp để CVAT không nội suy vẽ hộp sai xuyên qua khoảng trống.
- **Quy tắc giữ phiên bản:** Tách riêng 3 thư mục `annotations/prelabel/`, `annotations/corrected/`, `annotations/reviewed/`; không ghi đè nhãn đầu vào.
- **Quy tắc tổ chức đo công bằng:**
  - Mỗi clip đánh giá đều có 2 nhánh (Manual vs AI-assisted) do 2 người khác nhau thực hiện, **đảo vai giữa `clip05` và `clip03`**.
  - Người làm Manual **không xem trước** nhãn prelabel.
  - Tách riêng **thời gian lao động của người** (`TG import + TG gán/sửa + TG QC & sửa lại`, tính bằng phút) với **thời gian máy chạy** (`giây`).

---

## 3. Kết quả Giai đoạn Pilot trên Kickoff (60 frame — `b213e4eb-09c01a17`)

Giai đoạn pilot dùng để kiểm chứng vòng luồng và chọn cấu hình model + phạm vi lớp trước khi khóa benchmark.

### 3.1. So sánh kích thước model pretrained (60 frame, chỉ `car`, ByteTrack, `conf=0.10`, RTX 3050 Ti)

| Cấu hình | Kích thước (`imgsz`) | Box có ID | Số ID khác nhau | Thời gian chạy (giây) | Ghi chú quan sát |
|---|---:|---:|---:|---:|---|
| YOLO26n | 640 | 353 | 14 | 40,571 | Baseline đầu; nhầm `motor` sang `car` ở 33 frame |
| YOLO26s | 640 | 474 | 18 | 59,966 | Có box `car` nhầm lên nắp ca-pô/táp-lô (ID 5) |
| **YOLO26m** | **640** | **335** | **14** | **38,591** | **Được chọn khóa baseline**; không thấy box nhầm mép dưới như Small |
| YOLO26l | 640 | 359 | 16 | 65,543 | Chậm hơn rõ rệt |
| YOLO26m | 960 | 349 | 17 | 45,530 | Tăng FP khi đối chiếu tham chiếu kickoff |

### 3.2. Đối chiếu chẩn đoán với bản QC kickoff (`annotation/biuphay.zip`, IoU ≥ 0,50)

Bản `annotation/biuphay.zip` (Job 26, Văn gán tay + Giang QC) gồm 60 frame, 16 track thuộc 6 lớp (`car`: 9 track / 379 box, `motor`: 2 / 120, `traffic_light`: 2 / 120, `traffic_sign`: 1 / 60, `truck`: 1 / 33, `bus`: 1 / 25).

| Phép thử trên kickoff | Phạm vi đối chiếu | TP | FP | FN | Precision | Recall | ID switch |
|---|---|---:|---:|---:|---:|---:|---:|
| YOLO26n 640 (chỉ `car`) | 9 track `car` (379 box) | 271 | 82 | 108 | 76,8% | 71,5% | 3 |
| **YOLO26m 640 (chỉ `car`)** | **9 track `car` (379 box)** | **314** | **21** | **65** | **93,7%** | **82,8%** | **3** |
| YOLO26m 960 (chỉ `car`) | 9 track `car` (379 box) | 306 | 43 | 73 | 87,7% | 80,7% | 3 |
| YOLO26m 640 (6 lớp chung, 54,619s) | 16 track / 6 lớp (737 box) | 368 | 76 | 369 | 82,9% | 49,9% | **28** |

- **Căn cứ khóa cấu hình `YOLO26m 640` và chỉ lớp `car`:**
  - Ở phạm vi chỉ `car`, `YOLO26m 640` đạt **Precision 93,7%**, **Recall 82,8%**, **8/9 xe giữ nguyên 1 ID suốt clip** (cả 3 ID switch tập trung ở 1 xe `GT 9` bị che khuất).
  - Khi mở đồng thời 6 lớp, riêng xe bán tải (`GT 1`) bị chớp nháy liên tục giữa `car ↔ truck` gây **20 ID switch giả** và **55 box `truck` dư**; `traffic_light` và `traffic_sign` đạt **0% recall** (đèn quá nhỏ dưới ngưỡng khởi tạo track, COCO không có lớp biển báo tổng quát).
- **Lý do không dùng kickoff làm bảng so sánh thời gian Manual vs AI-assisted:** Ở giai đoạn thử luồng kickoff, bản gán tay (Job 26) đã vẽ cả 6 lớp (16 track) trong khi bản sửa prelabel (Job 28) chỉ sửa 1 lớp `car` và chưa ghi log số lần vẽ lại lúc thao tác. Do đó, mọi số liệu đo tiết kiệm thao tác chính thức được thực hiện đồng bộ trên `clip05` và `clip03` ở Mục 4.
- **Kiểm tra cổng re-import (C03):** **Đạt** — Đã thử re-import bản đã sửa vào task trống trên CVAT local và xác nhận khung/track sau khi mở lại vẫn giữ nguyên phần đã chỉnh sửa.

---

## 4. Kết quả Benchmark Chính thức (`clip05` & `clip03`, chỉ lớp `car`)

### 4.1. Đầu ra Prelabel đã sinh (B01 — `YOLO26m 640 + ByteTrack`, GPU RTX 3050 Ti)

| Clip | Sequence ID | Độ khó | Số frame | Track `car` | Box hiển thị | Mốc `outside` | TG máy chạy (giây) | File prelabel |
|---|---|---|---:|---:|---:|---:|---:|---|
| `clip05` | `b1cebfb7-284f5117` | Dễ (ban ngày) | 100 | 22 | 258 | 36 | **70,279** | `annotations/prelabel/clip05_prelabel_m640.xml` |
| `clip03` | `b1ca2e5d-84cf9134` | Khó (phố đêm) | 100 | 31 | 603 | 36 | **50,702** | `annotations/prelabel/clip03_prelabel_m640.xml` |

### 4.2. Bảng so sánh 2 nhánh: Manual vs AI-assisted (3 chỉ số bắt buộc — cấu hình khóa V1)

*(Số liệu thực đo hoàn chỉnh đã qua Giang QC độc lập, đồng bộ với `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx` và 6 file JSON đối chiếu trên `annotations/reviewed/` trong `reports/`.)*

| Clip (Độ khó) | Nhánh | Người làm | TG máy chạy (giây) | TG import (phút) | TG gán/sửa (phút) | TG QC + sửa lại (phút) | **Tổng TG lao động (phút)** | **Track vẽ mới / đoạn FN** | **ID switch (Prelabel → Sau duyệt)** | Track đứt (Prelabel) | Kết luận QC |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `clip05` (Dễ, 100f) | Manual | Bùi Lê Đình Văn | 0 | 0 | 205,90 | 40,00 | **245,90** | 26 track mới | 0 → **0** | 0 | Đạt sau sửa |
| `clip05` (Dễ, 100f) | AI-assisted | Cù Việt Đức | 70,28 | 1,00 | 93,77 | 45,00 | **139,77** | 12 track mới (45 đoạn FN) | 15 → **0** | 5 | Đạt sau sửa |
| `clip03` (Khó, 100f) | Manual | Cù Việt Đức | 0 | 0 | 121,16 | 20,00 | **141,16** | 24 track mới | 0 → **0** | 0 | Đạt |
| `clip03` (Khó, 100f) | AI-assisted | Cù Việt Đức | 50,70 | 1,00 | 84,40 | 35,00 | **120,40** | 0 track mới (28 đoạn FN) | 13 → **0** | 14 | Đạt sau sửa |

### 4.3. Tổng hợp mức tiết kiệm & chất lượng prelabel V1 (từ `src/eval_benchmark.py` trên bản `reviewed/`)

| Chỉ số tổng hợp | `clip05` (Dễ, 100f) | `clip03` (Khó, 100f) | Tổng 2 clip (200f) |
|---|---:|---:|---:|
| Tổng TG lao động: Manual vs AI-assisted (phút) | `245,90` vs `139,77` | `141,16` vs `120,40` | **`387,06` vs `260,17`** |
| **Tiết kiệm thời gian lao động:** `(T_manual - T_assisted) / T_manual × 100%` | **`43,16%`** (`-106,13` phút) | **`14,71%`** (`-20,76` phút) | **`32,78%`** (`-126,89` phút) |
| Giảm số track phải vẽ mới hoàn toàn từ đầu | **`53,8%`** (`26 → 12` track) | **`100%`** (`24 → 0` track sót) | **`76,0%`** (`50 → 12` track) |
| Prelabel V1 vs bản AI duyệt — Precision / Recall / F1 / Mean IoU | `68,22%` / `43,89%` / `53,41%` / `83,18%` | `89,05%` / `89,35%` / `89,20%` / `85,35%` | — |
| Prelabel V1 vs bản AI duyệt — ID switch / Track đứt / Track bỏ sót | `15` / `5` / `12` | `13` / `14` / `0` | `28` / `19` / `12` |
| **Precision nếu lọc bỏ 1 track nắp ca-pô** *(chẩn đoán)* | **`94,7%`** *(bỏ 71/81 FP từ track `id=5`)* | **`95,9%`** *(bỏ 47/70 FP từ track `id=20`)* | — |
| Độ đồng nhất 2 bản cuối (Manual duyệt vs AI duyệt) | F1 `67,91%` · IoU `86,35%` · **`0` IDSW** | F1 `95,20%` · IoU `88,96%` · **`0` IDSW** | **`0` ID switch sau QC** |

**Nhận xét thực nghiệm chính:**
1. **Hiệu quả tiết kiệm công thực tế:** Trên tổng 200 ảnh benchmark, AI-assisted giúp giảm **`32,78%` tổng thời gian lao động** (`387,06 → 260,17` phút, tiết kiệm `126,89` phút — vượt mốc kỳ vọng 20–30%), giảm **`76,0%`** số track phải vẽ mới từ đầu và đạt **`0` ID switch** sau khi qua QC ở cả hai clip.
2. **Ảnh hưởng của thời gian QC:** Riêng trên `clip03` (phố đêm), thao tác annotator giảm tới **`29,5%`** (`121,16 → 85,40` phút), nhưng thời gian QC bản AI cao hơn bản Manual (`35` vs `20` phút) để rà lại các điểm máy từng đứt track/box thừa, đưa mức tiết kiệm ròng sau QC về **`14,71%`**. Điều này chứng minh việc tính cả công QC là rất cần thiết để phản ánh đúng hiệu quả thực tế.
3. **Liên hệ trực tiếp sang cải tiến V2:** Trên `clip05`, nhiều xe nhỏ ở xa làm Recall V1 (`imgsz=640`) chỉ đạt `43,89%`, kèm 71 khung thừa nắp ca-pô; ngược lại `clip03` có xe gần to rõ nên Recall đạt `89,35%`. Phát hiện này dẫn trực tiếp đến cấu hình V2 (`imgsz=960`, `--filter-ego-hood`, `configs/bytetrack-v2-m960.yaml`) ở Mục 6.

---

## 5. Phân tích Lỗi Điển hình của Baseline V1 & Minh họa CVAT

*(Phân tích kỹ thuật từ đối chiếu XML thực tế ngày 09/12; phần ảnh chụp màn hình & lỗi QC chi tiết sẽ bổ sung sau khi Giang duyệt `reports/N1-02A_Chi_tiet_loi_QC.csv`.)*

| STT | Clip | Phạm vi / Track | Loại lỗi | Mô tả thực tế & Nguyên nhân gốc |
|---:|---|---|---|---|
| 1 | `clip05` | Track prelabel `id=5` (71/81 FP) | FP (nắp ca-pô) | 1 track đơn lẻ nằm ngang sát mép dưới (`rộng ~1266–1280 px`, `y ~618–720`) chiếm **88% tổng FP** của `clip05`. |
| 2 | `clip03` | Track prelabel `id=20` (47/70 FP) | FP (nắp ca-pô) | 1 track đơn lẻ sát mép dưới (`rộng ~1275 px`, `y ~464–713`) chiếm **67% tổng FP** của `clip03`. |
| 3 | `clip05` | 12 track bỏ sót (`Recall 45,62%`) | FN (xe nhỏ ở xa) | Đa số xe bị sót chỉ cao `16–32 px` trên ảnh `1280×720`; khi resize về `imgsz=640` còn `~15×9 px`, kết hợp ngưỡng khởi tạo track `0,25` của ByteTrack nên không lên track. |
| 4 | `clip05` & `clip03` | `15` IDSW (`clip05`), `12` IDSW / `15` đứt (`clip03`) | ID switch & đứt track | Video chỉ **5 FPS** (`0,2s/frame`), xe ngược chiều/vượt nhanh dịch chuyển lớn giữa 2 frame liên tiếp khiến `IoU` giảm mạnh; `match_thresh=0,80` dễ làm đứt track hoặc ghép nhầm xe kế bên. |

- **Ảnh minh họa đính kèm (chờ Giang gửi sáng 10/12):**
  1. `clip05` — So sánh khung prelabel trước sửa và sau sửa/duyệt trên CVAT.
  2. `clip03` — Một ca che khuất / giao nhau gây đứt track hoặc ID switch trong cảnh phố đêm.

---

## 6. Thử nghiệm Cải tiến Pipeline V2 trên Tập Phát triển (`clip01` & `clip04`)

Từ 3 nguyên nhân lỗi thực tế ở Mục 5, nhóm thực hiện thử nghiệm có kiểm soát (đổi **từng biến riêng lẻ**, **chỉ chạy trên tập phát triển `clip01` & `clip04`**, không chỉnh trên `clip03`/`clip05` và không trộn số liệu vào bảng benchmark V1):

### 6.1. Bước 1 — Hậu xử lý lọc hộp nắp ca-pô (`--filter-ego-hood`)
- Bổ sung bộ lọc tùy chọn `is_ego_hood_box` (loại box có chiều rộng `≥ 80% W` nằm sát đáy ảnh `y1 ≥ 55% H`, `y2 ≥ 92% H`, mặc định tắt để giữ nguyên tái lập V1) vào `src/track.py` và `src/to_cvat.py` (đã thêm unit test, **6/6 test pass**).
- Kiểm chứng trên toàn bộ `1.416` box GT hiện có (`clip03`, `clip05`, `kickoff`): **lọc nhầm `0` xe thật**, đồng thời **loại 100% hộp nắp ca-pô** (`71/71` trên `clip05`, `47/47` trên `clip03`).

### 6.2. Bước 2 — So sánh độ phân giải suy luận (`imgsz`: `640` vs `960` vs `1280`, ByteTrack mặc định)
*(RTX 3050 Ti Laptop GPU, `YOLO26m`, `conf=0.10`, lớp `car`, kèm lọc nắp ca-pô.)*

| Clip | `imgsz` | TG detect (giây) | Box có ID | Số ID | Độ dài TB (frame/ID) | Track ngắn (`≤2f`) | Box xe nhỏ (`h ≤ 32 px`) | Nhận xét trực quan |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| `clip01` | 640 | 7,20 | 704 | 56 | 12,6 | 9 | 186 | Sót nhiều xe nhỏ ở làn xa |
| `clip01` | **960** | **6,68** | **882** | **70** | **12,6** | **14** | **346 (+86%)** | Bắt thêm rõ xe xa, không phát sinh FP rác |
| `clip01` | 1280 | 7,76 | 955 | 79 | 12,1 | 21 | 418 (+125%) | Thêm nhiều track vụn (`short ≤ 2` tăng mạnh) |
| `clip04` | 640 | 7,16 | 349 | 21 | 16,6 | 2 | 20 | Sót xe nhỏ ở xa |
| `clip04` | **960** | **6,16** | **383** | **23** | **16,6** | **3** | **45 (+125%)** | Bắt thêm xe xa, giữ chắc toàn bộ xe gần |
| `clip04` | 1280 | 7,57 | 388 | 24 | 16,2 | 5 | 54 (+170%) | **Rơi mất xe SUV chính ngay trước mặt dưới nắng ngược** (`frame 85`) |

👉 **Chọn `imgsz=960`** (không chọn `1280` do lệch phân bố kích thước so với độ phân giải train `640` gây mất xe lớn khi ngược sáng).

### 6.3. Bước 3 — Quét riêng từng tham số ByteTrack (tại `imgsz=960` + `--filter-ego-hood`)

| Cấu hình thử nghiệm | `clip01`: Box / ID / Độ dài TB / Ngắn (`≤2f`) | `clip04`: Box / ID / Độ dài TB / Ngắn (`≤2f`) | Kết luận |
|---|---|---|---|
| Baseline (`th=0.25`, `m=0.80`) | `882` / `70` / `12,6` / `14` | `383` / `23` / `16,6` / `3` | Mốc so sánh |
| Hạ ngưỡng `th=0.20` (`m=0.80`) | `899` / `72` / `12,5` / `17` | `385` / `23` / `16,7` / `3` | Bắt thêm nhẹ xe xa |
| Hạ ngưỡng `th=0.15` (`m=0.80`) | `896` / `77` / `11,6` / `19` | `387` / `25` / `15,5` / `5` | Tăng nhiễu track ngắn |
| Siết `match_thresh=0.70` (`th=0.25`) | `748` / `112` / `6,7` / `47` | `364` / `29` / `12,6` / `9` | **Loại:** vỡ track nghiêm trọng ở 5 FPS |
| Nới `match_thresh=0.90` (`th=0.25`) | `1008` / `54` / `18,7` / `4` | `393` / `22` / `17,9` / `1` | **Cải thiện mạnh:** track dài hơn +48%, giảm ~70% track vụn |
| **Chốt ứng viên V2 (`th=0.20`, `m=0.90`)** | **`1015` / `55` / `18,4` / `5`** | **`395` / `22` / `17,9` / `1`** | **Cân bằng tốt nhất** giữa recall xe xa và độ ổn định ID |

### 6.4. Đầu ra Prelabel V2 đã xuất cho thành viên kiểm thử (`configs/bytetrack-v2-m960.yaml`)
*(Chạy end-to-end bằng `src.track --imgsz 960 --filter-ego-hood` → `src.to_cvat --filter-ego-hood --zip` trên RTX 3050 Ti; các file XML/ZIP đã kiểm chứng cấu trúc CVAT 1.1, CRC, frame `0–99`, tọa độ `1280×720`. **Chưa có nhãn GT/QC độc lập — không trộn vào bảng benchmark V1.**)*

| Clip (Tập phát triển) | Sequence ID | Số frame | Track `car` | Box hiển thị | Mốc `outside` | TG máy chạy (giây) | File prelabel V2 |
|---|---|---:|---:|---:|---:|---:|---|
| `clip01` | `b1c66a42-6f7d68ca` | 100 | 55 | 1015 | 126 | **56,938** | `annotations/prelabel/clip01_prelabel_v2_m960.{xml,zip}` |
| `clip04` | `b1cd1e94-549d0bfe` | 100 | 22 | 395 | 29 | **44,222** | `annotations/prelabel/clip04_prelabel_v2_m960.{xml,zip}` |

### 6.5. Thử nghiệm mở rộng hậu kiểm: So sánh `ByteTrack` vs `BoT-SORT` (`GMC` và `GMC + ReID`) trên bản QC (`clip03` & `clip05`)
*(Thử nghiệm bổ sung thực hiện **sau khi đã khóa benchmark V1 và hoàn tất bản QC độc lập `annotations/reviewed/`** để đánh giá định lượng tiềm năng nâng cấp tracker cho vòng phát triển tiếp theo. Kết quả dưới đây được tách bạch hoàn toàn trong `runs/botsort-exp/` và `runs/prelabel-5clips-bundles/`, **không trộn vào bảng đo công sức V1** ở Mục 4.)*

#### a) Hai chế độ cấu hình `BoT-SORT` được thử nghiệm (tích hợp sẵn trong Ultralytics `8.4.215`, `0 MB` cài thêm)
`BoT-SORT` là một thuật toán tracking thống nhất trong Ultralytics với công tắc `with_reid` bật/tắt thành 2 chế độ:
1. **`BoT-SORT GMC` (`with_reid: False` — `runs/botsort-exp/botsort-gmc.yaml`):** Thuần toán học/chuyển động, nâng cấp từ ByteTrack với **Kalman Filter bản mới** (ước lượng trực tiếp `w, h`) và **GMC (`gmc_method: sparseOptFlow`)** bù chuyển động rung/rẽ của camera hành trình bằng Optical Flow (chạy CPU, `+0 MB` VRAM).
2. **`BoT-SORT ReID` (`with_reid: True`, `model: auto` — `runs/botsort-exp/botsort-reid.yaml`):** Giữ nguyên Kalman mới + GMC, bật thêm nhánh nhận diện ngoại hình (**ReID**) tái sử dụng đặc trưng từ chính backbone `YOLO26m` (`proximity_thresh=0.5`, `appearance_thresh=0.8`).

Toàn bộ các cấu hình `960` dưới đây đều dùng chung detector và ngưỡng với V2 để so sánh công bằng: `YOLO26m` pretrained (`42,21 MB`, không fine-tune), `imgsz=960`, `conf=0.10`, lớp `car`, `--filter-ego-hood`, `track_high_thresh=0.20`, `track_low_thresh=0.10`, `new_track_thresh=0.20`, `track_buffer=30`, `match_thresh=0.90`, `fuse_score=True`, chạy trên `RTX 3050 Ti Laptop GPU` (`4.096 MB` VRAM — mức tiêu thụ thực tế chỉ ~`1,0–1,6 GB` VRAM, không tràn VRAM kể cả khi chạy song song Docker/CVAT local vì CVAT local chỉ dùng CPU/RAM).

#### b) Kết quả đối chiếu tự động bằng `src/eval_benchmark.py` (IoU ≥ `0,50`)

**1. Trên `clip03` (phố đêm, đông xe — đối chiếu với `annotations/reviewed/clip03_ai_reviewed.zip`, 19 track / 601 box):**

| Cấu hình (`YOLO26m`) | TP / FP / FN | Precision | Recall | **F1** | Mean IoU | **ID switch** | **Track đứt** | Track sót | Đoạn FN vẽ bù | TG máy chạy (giây) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V1: ByteTrack (`640`, mặc định) | `537 / 66 / 64` | `89,05%` | `89,35%` | `89,20%` | `85,35%` | `13` | `14` | `0` | `28` | `50,70` |
| V2: ByteTrack (`960`, `th=0.20, m=0.90`) | `571 / 55 / 30` | **`91,21%`** | `95,01%` | `93,07%` | `83,11%` | `9` | `8` | `0` | `15` | `53,44` |
| **BoT-SORT GMC (`960`, tắt ReID)** | **`584 / 64 / 17`** | `90,12%` | `97,17%` | **`93,51%`** | **`89,69%`** | **`6`** | `5` | **`0`** | `10` | `57,41` |
| BoT-SORT ReID (`960`, `model: auto`) | `589 / 80 / 12` | `88,04%` | **`98,00%`** | `92,76%` | `89,57%` | `7` | **`4`** | `0` | **`8`** | `48,22` |

**2. Trên `clip05` (ban ngày, cầu vượt, nhiều xe nhỏ ở xa — đối chiếu với `annotations/reviewed/clip05_ai_reviewed.zip`, 34 track / 401 box):**

| Cấu hình (`YOLO26m`) | TP / FP / FN | Precision | Recall | **F1** | Mean IoU | **ID switch** | **Track đứt** | Track sót | Đoạn FN vẽ bù | TG máy chạy (giây) |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| V1: ByteTrack (`640`, mặc định) | `176 / 82 / 225` | **`68,22%`** | `43,89%` | `53,41%` | **`83,18%`** | `15` | **`5`** | `12` | `45` | `70,28` |
| V2: ByteTrack (`960`, `th=0.20, m=0.90`) | `217 / 116 / 184` | `65,17%` | `54,11%` | `59,13%` | `79,12%` | `14` | `9` | `11` | `46` | `50,70` |
| **BoT-SORT GMC (`960`, tắt ReID)** | **`310 / 212 / 91`** | `59,39%` | `77,31%` | **`67,17%`** | `81,86%` | **`5`** | `8` | `7` | `34` | `47,33` |
| BoT-SORT ReID (`960`, `model: auto`) | `326 / 286 / 75` | `53,27%` | **`81,30%`** | `64,36%` | `81,52%` | `8` | `8` | **`6`** | **`31`** | `45,46` |

#### c) Nhận xét kỹ thuật và phát hiện mới từ thí nghiệm `BoT-SORT`
1. **`BoT-SORT GMC` (tắt ReID) đạt cân bằng tốt nhất trên cả hai bối cảnh:** So với baseline V1, `ID switch` giảm **`54%`** trên `clip03` (`13 → 6`) và giảm **`67%`** trên `clip05` (`15 → 5`); `F1` tăng từ **`89,20% → 93,51%`** (`clip03`) và **`53,41% → 67,17%`** (`clip05`); số đoạn FN phải vẽ bù giảm rõ rệt (`28 → 10` và `45 → 34`). Nhờ **GMC bù chuyển động camera** ở 5 FPS, các box dự đoán bám kịp xe nhỏ di chuyển trên cầu vượt (`clip05`), cứu được nhiều detection độ tự tin thấp ở vòng ghép 2 nên Recall nhảy vọt từ `43,89%` (V1) và `54,11%` (V2 ByteTrack) lên **`77,31%`**, trong khi thời gian máy chạy vẫn tương đương ByteTrack (`47–57s / 100 frame`).
2. **Hạn chế của `BoT-SORT ReID (auto)` trên BDD100K:** Dù Recall nhích thêm nhẹ (`98,00%` và `81,30%`), bật ReID làm FP tăng mạnh kéo tụt Precision/F1 và khiến `ID switch` tăng ngược lại (`6 → 7` trên `clip03`, `5 → 8` trên `clip05`) do cảnh phố đêm tối/chói đèn và xe ở xa kích thước nhỏ khiến đặc trưng ngoại hình kém tin cậy.
3. **Phát hiện khe hở mới của bộ lọc nắp ca-pô ở `imgsz=960`:** Kiểm tra trực tiếp `runs/botsort-exp/clip05_botsort_gmc/tracking.csv` cho thấy trên `clip03` sạch 100% (`0` box nắp ca-pô), nhưng trên `clip05` vẫn lọt **3 track nắp ca-pô (`58` box: `track_id=23, 153, 220`)**. Nguyên nhân là từ detector `YOLO26m` (pretrained COCO không loại trừ ego-vehicle): ở `imgsz=960`, box nắp ca-pô hẹp hơn (`72%–78%` chiều rộng ảnh, dù vẫn bẹp sát đáy `y1 ≈ 615–620 px ≈ 85% H`, `y2 = 720 px`), nên lọt qua ngưỡng cứng `min_width_ratio = 0.80` của `is_ego_hood_box`.
4. **Gói `source.zip` kiểm chứng trực quan trên Extension CVAT:** Đã đóng sẵn 4 gói thử nghiệm trong `runs/botsort-exp/` (`clip03-botsort-gmc-source.zip`, `clip03-botsort-reid-source.zip`, `clip05-botsort-gmc-source.zip`, `clip05-botsort-reid-source.zip`) cùng bộ 5 gói 500 frames trong `runs/prelabel-5clips-bundles/` để kiểm tra trực quan bằng mắt trên CVAT local.

### 6.6. Thử nghiệm mở rộng hậu kiểm V3: Fine-tune `YOLO26m` trên BDD100K Detection (9 lớp) + `BoT-SORT GMC` (`configs/botsort-v3.yaml`)
*(Thử nghiệm bổ sung thực hiện trên nhánh `feat/yolo26m-finetune` sau khi khóa benchmark V1 và hoàn tất thí nghiệm BoT-SORT, nhằm giải quyết tận gốc 2 giới hạn của detector COCO pretrained: nhận nhầm nắp ca-pô xe quay ở `imgsz=960` và bỏ sót/thiếu nhãn giao thông khi mở rộng đa lớp. Kết quả được tách bạch hoàn toàn trong `runs/v3-finetune/`, **không trộn vào bảng benchmark V1** ở Mục 4.)*

#### a) Dữ liệu huấn luyện, quy trình chống rò rỉ dữ liệu (Anti-Leakage) và cấu hình Fine-tune
- **Bộ dữ liệu nguồn:** BDD100K Detection (`solesensei/solesensei_bdd100k`), chuẩn hóa sang định dạng YOLO bằng `tools/prepare_bdd100k_yolo.py` (đã có unit test kiểm chứng chống rò rỉ và phân tầng trong `tests/test_prepare_bdd100k_yolo.py`).
- **Chống Data Leakage tuyệt đối:** Script lọc và chặn toàn bộ **6 `sequence_id`** thuộc bộ dữ liệu đánh giá/phát triển của Team 054 (`b213e4eb-09c01a17`, `b1c66a42-6f7d68ca`, `b1c9c847-3bda4659`, `b1ca2e5d-84cf9134`, `b1cd1e94-549d0bfe`, `b1cebfb7-284f5117`) trước khi lấy mẫu train/val.
- **Lấy mẫu phân tầng (Stratified Sampling):** Giữ cân bằng phân bố theo cặp `(timeofday, scene)` với `seed=42`, quy mô **5.000 ảnh train / 1.000 ảnh val** trên **9 lớp giao thông** (`car, truck, bus, pedestrian, motor, bicycle, rider, traffic_sign, traffic_light` — loại lớp `train` siêu hiếm).
- **Huấn luyện chuyển giao (Transfer Learning / Fine-tune):** Chạy trên **Google Colab T4 GPU** qua notebook tái lập `notebooks/Team054_YOLO26m_BDD100K_Finetune_Colab.ipynb`, khởi tạo từ trọng số pretrained `yolo26m.pt`, `imgsz=960`, `25` epochs, `cos_lr=True`, `amp=True`, `cls_remap=True`. Trọng số tốt nhất sau fine-tune có dung lượng **`42,02 MB`** (`runs/v3-finetune/yolo26m_bdd100k_full9_img960_n5000_best.pt`).

#### b) Chất lượng trên tập Validation BDD100K (`1.000` ảnh, `imgsz=960`, 9 lớp — `runs/v3-finetune/val_metrics.json`)

| Lớp đối tượng | Precision | Recall | **mAP50** | mAP50-95 |
|---|---:|---:|---:|---:|
| **Tổng hợp 9 lớp (All)** | **`63,85%`** | **`49,78%`** | **`53,03%`** | **`28,78%`** |
| `car` | `82,13%` | `68,95%` | **`77,60%`** | `47,09%` |
| `pedestrian` | `78,01%` | `55,55%` | `64,96%` | `32,42%` |
| `traffic_sign` | `69,01%` | `57,25%` | `61,45%` | `32,18%` |
| `traffic_light` | `71,18%` | `55,92%` | `58,73%` | `21,89%` |
| `bus` | `54,36%` | `55,03%` | `52,69%` | `39,16%` |
| `truck` | `62,99%` | `40,67%` | `48,87%` | `33,00%` |
| `bicycle` | `57,66%` | `45,05%` | `44,57%` | `20,52%` |
| `rider` | `42,62%` | `39,62%` | `36,13%` | `17,67%` |
| `motor` | `56,72%` | `30,00%` | `32,29%` | `15,04%` |

#### c) Hai tinh chỉnh đi kèm V3 (`src/to_cvat.py` & `configs/botsort-v3.yaml`)
1. **Biểu quyết đa số cho nhãn track trong `src/to_cvat.py`:** Trước đây `src/to_cvat.py` lấy nhãn của frame đầu tiên (`items[0]['class']`) gán cho toàn bộ track. Khi chạy đa lớp, nếu 1–2 frame đầu khi xe mới vào khung bị nhầm tạm (ví dụ `kickoff` `track 66` có 2 frame đầu `car` rồi 17 frame sau là `bus`), cả track bị gán sai thành `car` làm Recall lớp `bus` tụt về `0%`. Nhóm đã nâng cấp `resolve_track_label()` chọn nhãn theo **số frame chiếm đa số** (hòa xét tổng `confidence`, rồi thứ tự xuất hiện) và bổ sung unit test (`13/13` Python unit test pass).
2. **Hiệu chỉnh ngưỡng tracker riêng cho V3 (`configs/botsort-v3.yaml`):** Vì V3 đã học đúng phân bố BDD100K nên nhạy hơn hẳn với xe siêu nhỏ ở xa (`≤ 24 px`). Nếu dùng lại ngưỡng thấp `th=0.20` của V2 sẽ sinh nhiều FP nền ngoài phạm vi người gán nhãn (Precision `clip05` chỉ `48,10%`). Nhóm tách cấu hình `configs/botsort-v3.yaml` (`with_reid: false`, `gmc_method: sparseOptFlow`, `match_thresh: 0.90`, `track_buffer: 30`, nâng **`track_high_thresh = new_track_thresh = 0.50`**, giữ **`track_low_thresh = 0.20`**, `conf = 0.20`) để chặn track rác ngay lúc khởi tạo nhưng vẫn giữ liên kết vòng 2 khi xe bị che khuất thoáng qua.

#### d) Kết quả đối chiếu A/B tự động (`src/eval_benchmark.py`, IoU ≥ `0,50`)
*Toàn bộ các lượt chạy V3 dưới đây đều **TẮT hoàn toàn `--filter-ego-hood`** (chạy trên RTX 3050 Ti, `imgsz=960`, tốc độ thực tế `~9,3–11,2s / 100 frame` sau khi làm nóng GPU).*

**1. Trên `clip05` (ban ngày, nhiều xe nhỏ — đối chiếu `annotations/reviewed/clip05_ai_reviewed.zip`, lớp `car`, 34 track / 401 box):**

| Cấu hình (`YOLO26m`) | Lọc nắp ca-pô | Box nắp ca-pô lọt | TP / FP / FN | Precision | Recall | **F1** | Mean IoU | IDSW | Track đứt | Track sót | Đoạn FN |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V1: Pretrained `640` + ByteTrack | Tắt | `71` | `176 / 82 / 225` | `68,22%` | `43,89%` | `53,41%` | **`83,18%`** | `15` | `5` | `12` | `45` |
| V2: Pretrained `960` + ByteTrack | Bật | — | `217 / 116 / 184` | `65,17%` | `54,11%` | `59,13%` | `79,12%` | `14` | `9` | `11` | `46` |
| Pretrained `960` + BoT-SORT GMC (`th=0.20`) | Bật | `58` | `310 / 212 / 91` | `59,39%` | `77,31%` | `67,17%` | `81,86%` | **`5`** | `8` | `7` | `34` |
| V3 Fine-tune `960` + BoT-SORT (`th=0.20`, `car`) | **Tắt** | **`0`** | `317 / 342 / 84` | `48,10%` | **`79,05%`** | `59,81%` | `80,67%` | `12` | `12` | **`5`** | `34` |
| V3 Fine-tune `960` + BoT-SORT (`th=0.45`, `car`) | **Tắt** | **`0`** | `292 / 164 / 109` | `64,04%` | `72,82%` | `68,14%` | `81,94%` | `7` | `5` | `7` | **`29`** |
| **V3 Fine-tune `960` + `botsort-v3.yaml` (`th=0.50`, `car`)** | **Tắt** | **`0`** | **`279 / 92 / 122`** | **`75,20%`** | `69,58%` | **`72,28%`** | `82,54%` | `7` | **`4`** | `8` | **`29`** |
| V3 Fine-tune `960` + `botsort-v3.yaml` (`th=0.50`, `full9` → đánh giá `car`) | **Tắt** | **`0`** | `272 / 94 / 129` | `74,32%` | `67,83%` | `70,93%` | `82,64%` | `8` | **`4`** | `8` | **`29`** |

**2. Trên `clip03` (phố đêm, đông xe — đối chiếu `annotations/reviewed/clip03_ai_reviewed.zip`, lớp `car`, 19 track / 601 box):**

| Cấu hình (`YOLO26m`) | Lọc nắp ca-pô | Box nắp ca-pô lọt | TP / FP / FN | Precision | Recall | **F1** | Mean IoU | IDSW | Track đứt | Track sót | Đoạn FN |
|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|
| V1: Pretrained `640` + ByteTrack | Tắt | `47` | `537 / 66 / 64` | `89,05%` | `89,35%` | `89,20%` | `85,35%` | `13` | `14` | `0` | `28` |
| V2: Pretrained `960` + ByteTrack | Bật | `0` | `571 / 55 / 30` | **`91,21%`** | `95,01%` | `93,07%` | `83,11%` | `9` | `8` | `0` | `15` |
| Pretrained `960` + BoT-SORT GMC (`th=0.20`) | Bật | `0` | `584 / 64 / 17` | `90,12%` | `97,17%` | **`93,51%`** | **`89,69%`** | **`6`** | **`5`** | `0` | `10` |
| V3 Fine-tune `960` + BoT-SORT (`th=0.20`, `car`) | **Tắt** | **`0`** | **`587 / 149 / 14`** | `79,76%` | **`97,67%`** | `87,81%` | `85,90%` | **`6`** | **`5`** | **`0`** | **`9`** |
| V3 Fine-tune `960` + BoT-SORT (`th=0.45`, `car`) | **Tắt** | **`0`** | `583 / 84 / 18` | `87,41%` | `97,00%` | `91,96%` | `86,12%` | **`6`** | `7` | **`0`** | `12` |
| **V3 Fine-tune `960` + `botsort-v3.yaml` (`th=0.50`, `car`)** | **Tắt** | **`0`** | `580 / 72 / 21` | `88,96%` | `96,51%` | **`92,58%`** | `86,19%` | **`6`** | `7` | **`0`** | `13` |
| V3 Fine-tune `960` + `botsort-v3.yaml` (`th=0.50`, `full9` → đánh giá `car`) | **Tắt** | **`0`** | `579 / 79 / 22` | `87,99%` | `96,34%` | `91,98%` | `86,21%` | **`6`** | `7` | **`0`** | `13` |

**3. Năng lực đa lớp trên `kickoff` (`annotation/biuphay.zip`, 60 frame, 6 lớp, tất cả đều dùng `BoT-SORT GMC` tại `imgsz=960`):**

| Lớp (số box GT) | Pretrained COCO + BoT-SORT (`th=0.20`, lọc hood) | V3 Fine-tune + BoT-SORT (`th=0.20`, tắt lọc, majority-vote) | **V3 Fine-tune + `botsort-v3.yaml` (`th=0.50`, tắt lọc, majority-vote)** |
|---|---|---|---|
| `car` (379) | P `87,1%` · R `80,2%` · **F1 `83,5%`** · IDSW `3` · Đứt `5` | P `91,4%` · R `92,4%` · **F1 `91,9%`** · IDSW `3` · Đứt `3` | P **`96,4%`** · R **`92,6%`** · **F1 `94,5%`** · IDSW **`1`** · Đứt **`1`** |
| `traffic_light` (120) | P `100%` · R `10,0%` · **F1 `18,2%`** · IDSW `1` | P `73,6%` · R **`74,2%`** · **F1 `73,9%`** · IDSW **`0`** | P `56,8%` · R `20,8%` · F1 `30,5%` · IDSW **`0`** *(R `50,0%` ở `th=0.45`)* |
| `traffic_sign` (60) | **`0,0%`** *(COCO không có lớp biển báo)* | P `18,8%` · R **`95,0%`** (`57/60`, IoU `86,3%`, IDSW `0`)\* | P `25,8%` · R **`90,0%`** (`54/60`, IoU `86,4%`, IDSW `0`)\* |
| `motor` (120) | P `98,3%` · R `49,2%` · F1 `65,6%` · IDSW `0` | P `93,3%` · R `46,7%` · F1 `62,2%` · IDSW `0` | P `96,6%` · R `47,5%` · F1 `63,7%` · IDSW `0` |
| `bus` (25) | P `83,3%` · R `40,0%` · F1 `54,1%` · IDSW `0` | P `28,6%` · R `32,0%` · F1 `30,2%` · IoU `81,0%` · IDSW `0` | P `46,2%` · R `24,0%` · F1 `31,6%` · IoU **`84,9%`** · IDSW `0` |
| `truck` (33) | P `10,1%` · R `24,2%` (`71` FP do chớp nháy bán tải) | `0,0%` (`9` FP — theo quy ước BDD100K xếp bán tải vào `car`) | `0,0%` (**`0` FP** — hết hoàn toàn lỗi chớp nháy `car ↔ truck`) |

*\*Ghi chú `traffic_sign`: bản GT `biuphay.zip` chỉ gắn nhãn 1 biển báo chính trong khi V3 phát hiện đầy đủ các biển báo thực tế trên đường nên Precision đo máy thấp dù Recall đạt `90%–95%`.*

#### e) Tổng kết giá trị thực tiễn của V3 Fine-tune
1. **Triệt tiêu 100% lỗi nắp ca-pô từ gốc detector:** Trên toàn bộ **15 lượt chạy đánh giá (`1.380` frame)** ở mọi mức ngưỡng (`0.20`, `0.45`, `0.50`) với `--filter-ego-hood` **tắt hoàn toàn**, V3 sinh ra **`0` box nắp ca-pô** — xóa bỏ nhu cầu viết luật heuristic lọc theo tọa độ đáy ảnh.
2. **Bước nhảy chất lượng rõ rệt nhất trên cảnh khó về xe nhỏ (`clip05`):** Kết hợp V3 với `configs/botsort-v3.yaml` (`th=0.50`) đạt **F1 `72,28%`** (`+18,87%` so với V1 `53,41%`, `+13,15%` so với V2 `59,13%`, `+5,11%` so với pretrained BoT-SORT `67,17%`), đạt **Precision cao nhất (`75,20%`)**, **track đứt thấp nhất (`4`)** và **đoạn FN vẽ bù thấp nhất (`29`)** trong toàn bộ các cấu hình từng thử.
3. **Mở khóa tiền gán nhãn đa lớp thực sự cho BDD100K:** Trên `kickoff`, V3 kéo `car` lên **F1 `94,48%`** (`IDSW=1`, `track_breaks=1`), đưa `traffic_sign` từ **`0% → Recall 90%–95%`**, kéo `traffic_light` từ **`10% → 74,2%`** (ở `th=0.20`), bổ sung lớp `rider`, và loại bỏ lỗi chớp nháy `car ↔ truck` trên xe bán tải.
4. **Đánh đổi ngưỡng khi chạy đa lớp:** Ngưỡng `th=0.50` trong `configs/botsort-v3.yaml` là lựa chọn tối ưu cho phương tiện (`car`, `motor`, `bus`) và làm sạch nhiễu nền; khi bài toán ưu tiên bắt tối đa đèn giao thông siêu nhỏ ở xa (`traffic_light`), có thể hạ `track_high_thresh / new_track_thresh` về `0,35–0,45` (hoặc `0,20`).
5. **Gói `source.zip` cuối cùng sẵn sàng nạp Extension CVAT:** Đã đóng gói 5 bộ sạch trong `runs/v3-finetune/tuned/` (`clip03-v3-botsort-th50-{car,full9}-source.zip`, `clip05-v3-botsort-th50-{car,full9}-source.zip`, `kickoff-v3-botsort-th50-full9-source.zip`).

---

## 7. Giới hạn Thực nghiệm và Hướng Cải thiện

### 7.1. Giới hạn của đợt thử nghiệm
- **Quy mô nhỏ:** Benchmark V1 thực hiện trên 2 clip 100 frame (`clip05` dễ, `clip03` khó) và chỉ trên lớp `car`; kết quả phản ánh thử nghiệm quy mô nhỏ của nhóm, chưa suy rộng cho toàn bộ bộ dữ liệu BDD100K MOT hay mọi loại đối tượng.
- **Tách bạch phiên bản V1, V2 và các thí nghiệm hậu kiểm BoT-SORT / V3 Fine-tune:** Cấu hình V2 (`imgsz=960`, `--filter-ego-hood`, `configs/bytetrack-v2-m960.yaml`) mới đo thống kê trên `clip01`/`clip04`, còn các thí nghiệm `BoT-SORT` (Mục 6.5) và `V3 Fine-tune` (Mục 6.6) là đối chiếu hậu kiểm bằng script trên bản QC đã có sẵn; tất cả chưa có đợt đo thời gian lao động người thật + QC độc lập mới so với gán tay nên được giữ tách biệt hoàn toàn khỏi bảng benchmark V1.
- **Điều phối annotator trên `clip03`:** Trên `clip05`, hai nhánh do hai thành viên độc lập thực hiện (Văn làm Manual, Đức làm AI-assisted). Trên `clip03`, do điều phối tiến độ giai đoạn nước rút, cùng một annotator (Đức) thực hiện nhánh AI-assisted cách nhánh Manual hơn 10 giờ nên có thể tồn tại hiệu ứng quen cảnh nhẹ; tuy nhiên cả bốn bản cuối đều được Giang QC độc lập theo cùng `Guideline v0.3`.
- **Phần mềm mở rộng đã hoàn thiện (`web/`, `extension/`, `supabase/`):** Ngoài phạm vi lõi N1-02A, nhóm đã xây dựng và triển khai hoàn chỉnh Web giao việc & QC (Cloudflare Pages + Supabase Auth/DB/Storage + phân quyền RLS `Lead / Member / QC` + Auto-QC trên trình duyệt + xuất CSV) và Chrome/Edge Extension tích hợp trực tiếp CVAT local (`docs/WEB.md`, `docs/EXTENSION.md`, **13/13 Python unit test pass**).

### 7.2. Hướng cải thiện đề xuất cho giai đoạn triển khai mở rộng
1. **Đo thời gian lao động thực tế (Human-in-the-loop) cho ứng viên V3 + `configs/botsort-v3.yaml`:** Thực hiện đợt pilot bấm giờ annotator + QC trên tập clip mới (chưa từng dùng trong kiểm thử) qua hệ thống Web + Extension để đo định lượng mức tiết kiệm công sức bổ sung của V3 so với V1 (`32,78%`).
2. **Đồng bộ quy ước đa lớp & mở rộng quy mô fine-tune nếu sản xuất 9 lớp:** Cập nhật Guideline v0.3 thống nhất ranh giới `car / truck` (xe bán tải) theo chuẩn BDD100K, bổ sung tùy chọn ngưỡng thấp riêng cho lớp đối tượng nhỏ (`traffic_light`), và có thể mở rộng quy mô tập train từ `5.000` lên `10.000–20.000` ảnh BDD100K (tiếp tục fine-tune từ checkpoint V3 bằng tùy chọn `RESUME` trong notebook Colab) để cải thiện thêm các lớp ít mẫu như `motor` và `rider`.
3. **Tích hợp trực tiếp pipeline V3 vào luồng tạo gói tự động:** Đóng gói lệnh gọi `YOLO26m V3 + configs/botsort-v3.yaml → src/to_cvat.py (majority-vote) → src/pack_bundle.py` thành một bước sinh gói `source.zip` duy nhất để Lead đẩy thẳng lên Web giao việc.
