# Báo cáo Thực nghiệm — Đề tài N1-02A (Team 054)

**Tên đề tài:** Tracking bbox 2D bằng detector + tracker (`YOLO + ByteTrack → CVAT`)  
**Khối / Lĩnh vực:** Giảm thao tác tay  
**Dữ liệu:** BDD100K (MOT)  
**Nhóm thực hiện:** Team 054 — Cù Việt Đức (Leader / Annotator), Nguyễn Văn Hoà (Kỹ thuật & Prelabel), Bùi Lê Đình Văn (Annotator chính / CVAT), Nguyễn Hán Trường Giang (QC độc lập), Lê Quang Tuân (Tổng hợp số liệu & Báo cáo)  
**Trạng thái tài liệu:** Bản hoàn chỉnh cuối kỳ (11/12/2026) — đã điền đầy đủ 100% số liệu benchmark V1 (4 bản qua QC độc lập của Giang), đối chiếu tự động bằng `src/eval_benchmark.py`, chuỗi cải tiến định lượng **V2 → V3 (Fine-tuned BDD100K) → V4 (BoxMOT + OSNet ReID)** và phần mềm mở rộng Web + Extension.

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

### 6.5. Mở rộng tối ưu độ chính xác: V2.5 (BoT-SORT) → V3 (Fine-tune BDD100K) → V4 (BoxMOT + OSNet ReID)

Để xử lý triệt để các lỗi còn tồn tại ở V1/V2 (nhận nhầm xe xích lô ở `clip03`, khung nắp ca-pô lọt khe, rác nền bốt bảo vệ `15×11 px` ở `clip05` và đổi ID sau che khuất), nhóm thực hiện thêm 2 vòng nâng cấp có kiểm chứng định lượng trên cùng 200 ảnh duyệt (`clip05` & `clip03`, tuyệt đối không đưa vào tập train):

1. **V3 — Fine-tune `YOLO26m` trên tập train gốc BDD100K (`tools/finetune_yolo26m_bdd100k_car.ipynb`):**
   - Dữ liệu train tách biệt 100%: **1.500 ảnh `train` + 300 ảnh `val`** từ `dronefreak/BDD100K` (chỉ lớp `car`), huấn luyện 20 epoch ở `imgsz=960` trên Google Colab T4 (`yolo26m_bdd100k_car_best.pt`).
   - Kết quả trực quan trên CVAT: **tự loại bỏ 100% khung nắp ca-pô** ngay từ detector (`0` box cần lọc), **xóa hoàn toàn lỗi nhận nhầm xe xích lô** ở `clip03` và giữ nguyên `CAR 1` xuyên suốt 100 ảnh `clip05`.
2. **V4 — Thay thế ByteTrack bằng BoxMOT SOTA (`DeepOcSort` & `BoostTrack`) + mạng ReID chuyên biệt `OSNet` (`tools/run_boxmot_v4.py`):**
   - Kết hợp `yolo26m_bdd100k_car_best.pt` (`imgsz=960`) + lọc nhiễu siêu nhỏ `min_area ≥ 220 px²` (xóa sạch ca nhầm bốt bảo vệ `15,5×11,1 px` ở frame 54 `clip05`) + `osnet_x0_25_msmt17.pt` + bù chuyển động camera (CMC).

| Clip & Bản đối chiếu | Thế hệ / Cấu hình | Track | Precision | Recall | **F1** | **Mean IoU** | **ID switch** |
|---|---|---:|---:|---:|---:|---:|---:|
| **`clip05`** *(vs `ai_reviewed`)* | V1 Baseline (`m640` + ByteTrack) | 22 | 68,2% | 43,9% | 53,4% | 83,2% | **15** |
| | V2.5 (`m960` pretrained + BoT-SORT ReID) | 32 | 60,6% | **81,0%** | 69,4% | 81,5% | 9 |
| | V3 (`Fine-tuned` + BoT-SORT `auto`, `conf≥0,55`) | 30 | 78,6% | 66,8% | **72,2%** | 82,9% | 6 |
| | **V4 (`Fine-tuned` + `DeepOcSort + OSNet`) ★** | **26** | **79,2%** | 64,6% | **71,2%** | **87,5%** | **4 (-73%)** |
| **`clip03`** *(vs `ai_reviewed`)* | V1 Baseline (`m640` + ByteTrack) | 31 | 89,0% | 89,3% | 89,2% | 85,4% | **13** |
| | V3 (`Fine-tuned` + BoT-SORT `auto`, `conf≥0,55`) | 28 | 92,5% | **92,2%** | 92,3% | 86,8% | **6** |
| | **V4 (`Fine-tuned` + `DeepOcSort + OSNet`) ★** | **27** | **95,5%** | 91,3% | **93,4%** | **87,6%** | 10 |
| | **V4 (`Fine-tuned` + `BoostTrack + OSNet`) ★** | **29** | **93,6%** | 90,5% | **92,0%** | 86,3% | **6 (-54%)** |

*(So với `manual_reviewed`, `V4 DeepOcSort + OSNet` đạt Precision **`97,6%`** trên `clip03`, còn `V4 BoostTrack + OSNet` giữ **`6` ID switch**; chỉ còn một số ít ca che khuất dài 11–20 frame ở cảnh đêm cần annotator bấm 1 click `Merge tracks` trong CVAT. Toàn bộ file JSON lưu tại `reports/v2_accuracy_sweep.json`, `v25_reid_eval.json`, `v3_finetuned_eval.json`, `v4_boxmot_eval.json`.)*

---

## 7. Giới hạn Thực nghiệm và Hướng Cải thiện

### 7.1. Giới hạn của đợt thử nghiệm
- **Quy mô nhỏ:** Benchmark V1 thực hiện trên 2 clip 100 frame (`clip05` dễ, `clip03` khó) và chỉ trên lớp `car`; kết quả phản ánh thử nghiệm quy mô nhỏ của nhóm, chưa suy rộng cho toàn bộ bộ dữ liệu BDD100K MOT hay mọi loại đối tượng.
- **Tách bạch phiên bản V1 và V2:** Cấu hình V2 (`imgsz=960`, `--filter-ego-hood`, `configs/bytetrack-v2-m960.yaml`) mới được kiểm chứng định tính qua video trước–sau và số liệu thống kê track trên `clip01`/`clip04`, chưa có bảng đo tiết kiệm thời gian & QC độc lập so với gán tay.
- **Điều phối annotator trên `clip03`:** Trên `clip05`, hai nhánh do hai thành viên độc lập thực hiện (Văn làm Manual, Đức làm AI-assisted). Trên `clip03`, do điều phối tiến độ giai đoạn nước rút, cùng một annotator (Đức) thực hiện nhánh AI-assisted cách nhánh Manual hơn 10 giờ nên có thể tồn tại hiệu ứng quen cảnh nhẹ; tuy nhiên cả bốn bản cuối đều được Giang QC độc lập theo cùng `Guideline v0.3`.
- **Phần mềm mở rộng đã hoàn thiện (`web/`, `extension/`, `supabase/`):** Ngoài phạm vi lõi N1-02A, nhóm đã xây dựng hoàn chỉnh Web giao việc & QC (kết nối Supabase, Auto-QC trên trình duyệt) và Chrome/Edge Extension tích hợp trực tiếp CVAT local (`docs/WEB.md`, `docs/EXTENSION.md`, 9/9 Python unit test pass) sẵn sàng trình diễn mở rộng.

### 7.2. Hướng cải thiện đề xuất sau sprint
1. **Đánh giá thực tế cấu hình V2 bởi annotator/QC:** Thành viên kiểm thử `clip01_prelabel_v2_m960.zip` và `clip04_prelabel_v2_m960.zip` trên CVAT để xác nhận mức giảm thao tác sửa trước khi chốt thay thế V1 ở vòng sau.
2. **Mở rộng đa lớp & fine-tune có điều kiện:** Chỉ fine-tune `YOLO26m` nếu sau khi nâng lên V2 (`imgsz=960`) vẫn còn sót nhiều xe tầm trung/cảnh đêm và nhóm chuẩn bị được tập train/val BDD100K riêng có nhãn gốc đã QC (không dùng tập benchmark). Khi mở rộng sang `truck`, `bus`, `motor`, `traffic_light`, `traffic_sign`, cần tách rõ quy tắc gom nhóm `car/truck` (như xe bán tải).
3. **Tự động hóa giao/nhận việc (phần mở rộng đang tạm dừng `S01–S05b`):** Nối luồng web giao việc + import trực tiếp vào CVAT local để giảm thao tác tải/nhập file thủ công.
