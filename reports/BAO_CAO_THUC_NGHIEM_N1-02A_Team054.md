# Báo cáo Thực nghiệm — Đề tài N1-02A (Team 054)

**Tên đề tài:** Tracking bbox 2D bằng detector + tracker (`YOLO + ByteTrack → CVAT`)  
**Khối / Lĩnh vực:** Giảm thao tác tay  
**Dữ liệu:** BDD100K (MOT)  
**Nhóm thực hiện:** Team 054 — Cù Việt Đức (Leader / Annotator), Nguyễn Văn Hoà (Kỹ thuật & Prelabel), Bùi Lê Đình Văn (Annotator chính / CVAT), Nguyễn Hán Trường Giang (QC độc lập & Log)  
**Trạng thái tài liệu:** Đã cập nhật số liệu kỹ thuật, pilot, kết quả sơ bộ phần của Đức trên benchmark V1 (`clip05`/`clip03`, chờ Giang QC) và kết quả thử nghiệm cải tiến **V2** trên tập phát triển (`clip01`/`clip04`). Các ô chưa đo (phần của Văn và kết luận QC của Giang) giữ nguyên `N/A`.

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
- **Kiểm tra cổng re-import (C03):** `N/A (chờ Văn + Giang xác nhận ảnh chụp re-import Job 28)`.

---

## 4. Kết quả Benchmark Chính thức (`clip05` & `clip03`, chỉ lớp `car`)

### 4.1. Đầu ra Prelabel đã sinh (B01 — `YOLO26m 640 + ByteTrack`, GPU RTX 3050 Ti)

| Clip | Sequence ID | Độ khó | Số frame | Track `car` | Box hiển thị | Mốc `outside` | TG máy chạy (giây) | File prelabel |
|---|---|---|---:|---:|---:|---:|---:|---|
| `clip05` | `b1cebfb7-284f5117` | Dễ (ban ngày) | 100 | 22 | 258 | 36 | **70,279** | `annotations/prelabel/clip05_prelabel_m640.xml` |
| `clip03` | `b1ca2e5d-84cf9134` | Khó (phố đêm) | 100 | 31 | 603 | 36 | **50,702** | `annotations/prelabel/clip03_prelabel_m640.xml` |

### 4.2. Bảng so sánh 2 nhánh: Manual vs AI-assisted (3 chỉ số bắt buộc — cấu hình khóa V1)

*(Cập nhật từ commit `c0befc6` của Đức, `reports/N1-02A_Log_Benchmark_Chinh.csv` và `src/eval_benchmark.py`; các phần chưa đo/chưa QC giữ nguyên `N/A`. Số liệu của Đức hiện là **sơ bộ trước QC**.)*

| Clip (Độ khó) | Nhánh | Người làm | TG máy chạy (giây) | TG import (phút) | TG gán/sửa (phút) | TG QC + sửa lại (phút) | **Tổng TG lao động (phút)** | **Số lần vẽ lại / chuỗi** | Số lần chỉnh box | **Số ID switch** | Số track đứt | Kết luận QC |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `clip05` (Dễ, 100f) | Manual | Văn | 0 | 0 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| `clip05` (Dễ, 100f) | AI-assisted | Đức | 70,279 | 1,0 | 93,77 | N/A | 94,77 *(chưa QC)* | 12 *(track mới)* | N/A | 15 *(prelabel)* | 5 *(prelabel)* | Chờ QC |
| `clip03` (Khó, 100f) | Manual | Đức | 0 | 0 | 121,16 | N/A | 121,16 *(chưa QC)* | N/A | N/A | N/A | N/A | Chờ QC |
| `clip03` (Khó, 100f) | AI-assisted | Văn | 50,702 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |

### 4.3. Tổng hợp mức tiết kiệm & chất lượng prelabel V1 (từ `src/eval_benchmark.py`)

*(Đối chiếu prelabel V1 hiện có đang so với bản sửa **trước QC** của Đức trong `reports/clip05_prelabel_vs_duc_ai.json` và `reports/clip03_prelabel_vs_duc_manual.json`; sẽ chạy lại trên bản `reviewed/` sau khi Giang duyệt.)*

| Chỉ số tổng hợp | `clip05` (Dễ — vs bản Đức AI, chưa QC) | `clip03` (Khó — vs bản Đức Manual, chưa QC) | Tổng 2 clip |
|---|---:|---:|---:|
| Tiết kiệm thời gian lao động: `(T_manual - T_assisted) / T_manual × 100%` | N/A *(chờ Văn Manual & QC)* | N/A *(chờ Văn AI & QC)* | N/A |
| Giảm số lần vẽ lại / chuỗi | N/A | N/A | N/A |
| Prelabel V1 vs bản Đức — Precision / Recall / F1 / Mean IoU | `68,60%` / `45,62%` / `54,80%` / `83,07%` | `88,39%` / `82,13%` / `85,14%` / `80,79%` | — |
| Prelabel V1 vs bản Đức — ID switch / Track đứt / Track bỏ sót | `15` / `5` / `12` | `12` / `15` / `4` | `27` / `20` / `16` |
| **Precision nếu lọc bỏ 1 track nắp ca-pô** *(chẩn đoán)* | **`94,7%`** *(bỏ 71/81 FP từ track `id=5`)* | **`95,9%`** *(bỏ 47/70 FP từ track `id=20`)* | — |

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

---

## 7. Giới hạn Thực nghiệm và Hướng Cải thiện

### 7.1. Giới hạn của đợt thử nghiệm
- **Quy mô nhỏ:** Benchmark V1 thực hiện trên 2 clip 100 frame (`clip05` dễ, `clip03` khó) và chỉ trên lớp `car`; kết quả phản ánh thử nghiệm quy mô nhỏ của nhóm, chưa suy rộng cho toàn bộ bộ dữ liệu BDD100K MOT hay mọi loại đối tượng.
- **Tách bạch phiên bản V1 và V2:** Cấu hình V2 (`imgsz=960`, `--filter-ego-hood`, `configs/bytetrack-v2-m960.yaml`) mới được kiểm chứng định tính qua video trước–sau và số liệu thống kê track trên `clip01`/`clip04`, chưa có bảng đo tiết kiệm thời gian & QC độc lập so với gán tay.
- **CVAT local độc lập:** Trao đổi dữ liệu giữa các thành viên qua file XML/ZIP đánh phiên bản; chưa đồng bộ trực tiếp nhiều máy qua một server CVAT chung.

### 7.2. Hướng cải thiện đề xuất sau sprint
1. **Đánh giá thực tế cấu hình V2 bởi annotator/QC:** Thành viên kiểm thử `clip01_prelabel_v2_m960.zip` và `clip04_prelabel_v2_m960.zip` trên CVAT để xác nhận mức giảm thao tác sửa trước khi chốt thay thế V1 ở vòng sau.
2. **Mở rộng đa lớp & fine-tune có điều kiện:** Chỉ fine-tune `YOLO26m` nếu sau khi nâng lên V2 (`imgsz=960`) vẫn còn sót nhiều xe tầm trung/cảnh đêm và nhóm chuẩn bị được tập train/val BDD100K riêng có nhãn gốc đã QC (không dùng tập benchmark). Khi mở rộng sang `truck`, `bus`, `motor`, `traffic_light`, `traffic_sign`, cần tách rõ quy tắc gom nhóm `car/truck` (như xe bán tải).
3. **Tự động hóa giao/nhận việc (phần mở rộng đang tạm dừng `S01–S05b`):** Nối luồng web giao việc + import trực tiếp vào CVAT local để giảm thao tác tải/nhập file thủ công.
