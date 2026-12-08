# Báo cáo Thực nghiệm — Đề tài N1-02A (Team 054)

**Tên đề tài:** Tracking bbox 2D bằng detector + tracker (`YOLO + ByteTrack → CVAT`)  
**Khối / Lĩnh vực:** Giảm thao tác tay  
**Dữ liệu:** BDD100K (MOT)  
**Nhóm thực hiện:** Team 054 — Cù Việt Đức (Leader / Annotator), Nguyễn Văn Hoà (Kỹ thuật & Prelabel), Bùi Lê Đình Văn (Annotator chính / CVAT), Nguyễn Hán Trường Giang (QC độc lập & Log)  
**Trạng thái tài liệu:** Bản khung đã điền sẵn toàn bộ số liệu kỹ thuật & pilot đã kiểm chứng; các ô `N/A` sẽ được điền sau khi hoàn tất đo benchmark 2 nhánh (09–10/12/2026).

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

### 4.2. Bảng so sánh 2 nhánh: Manual vs AI-assisted (3 chỉ số bắt buộc)

*(Điền từ `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx` và kết quả `src/eval_benchmark.py` sau ngày 09/12/2026; chưa đo giữ nguyên `N/A`.)*

| Clip (Độ khó) | Nhánh | Người làm | TG máy chạy (giây) | TG import (phút) | TG gán/sửa (phút) | TG QC + sửa lại (phút) | **Tổng TG lao động (phút)** | **Số lần vẽ lại / chuỗi** | Số lần chỉnh box | **Số ID switch** | Số track đứt | Kết luận QC |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `clip05` (Dễ, 100f) | Manual | Văn | 0 | 0 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| `clip05` (Dễ, 100f) | AI-assisted | Đức | 70,279 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| `clip03` (Khó, 100f) | Manual | Đức | 0 | 0 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |
| `clip03` (Khó, 100f) | AI-assisted | Văn | 50,702 | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A | N/A |

### 4.3. Tổng hợp mức tiết kiệm & chất lượng prelabel (tự động từ `src/eval_benchmark.py`)

| Chỉ số tổng hợp | `clip05` (Dễ) | `clip03` (Khó) | Tổng 2 clip |
|---|---:|---:|---:|
| Tiết kiệm thời gian lao động: `(T_manual - T_assisted) / T_manual × 100%` | N/A | N/A | N/A |
| Giảm số lần vẽ lại / chuỗi | N/A | N/A | N/A |
| Prelabel vs Bản duyệt — Precision / Recall / Mean IoU | N/A | N/A | N/A |
| Prelabel vs Bản duyệt — ID switch / Track đứt / Track bỏ sót | N/A | N/A | N/A |

---

## 5. Phân tích Lỗi Điển hình & Minh họa CVAT

*(Điền sau khi Giang hoàn tất QC ngày 09–10/12 và chọn 2–3 ảnh minh họa từ `reports/N1-02A_Chi_tiet_loi_QC.csv`.)*

| STT | Clip | Frame | Track ID | Loại lỗi (FN / FP / ID switch / lệch box) | Mô tả & cách xử lý của Annotator/QC |
|---:|---|---:|---|---|---|
| 1 | `clip05` | N/A | N/A | N/A | *(Chờ QC ghi nhận)* |
| 2 | `clip03` | N/A | N/A | N/A | *(Chờ QC ghi nhận)* |

- **Ảnh minh họa đính kèm (chờ Giang gửi sáng 10/12):**
  1. `clip05` — So sánh khung prelabel trước sửa và sau sửa/duyệt trên CVAT.
  2. `clip03` — Một ca che khuất / giao nhau gây đứt track hoặc ID switch trong cảnh phố đêm.

---

## 6. Giới hạn Thực nghiệm và Hướng Cải thiện

### 6.1. Giới hạn của đợt thử nghiệm
- **Quy mô nhỏ:** Benchmark thực hiện trên 2 clip 100 frame (`clip05` dễ, `clip03` khó) và chỉ trên lớp `car`; kết quả phản ánh thử nghiệm quy mô nhỏ của nhóm, chưa suy rộng cho toàn bộ bộ dữ liệu BDD100K MOT hay mọi loại đối tượng.
- **CVAT local độc lập:** Trao đổi dữ liệu giữa các thành viên qua file XML/ZIP đánh phiên bản; chưa đồng bộ trực tiếp nhiều máy qua một server CVAT chung.

### 6.2. Hướng cải thiện đề xuất sau sprint
1. **Tinh chỉnh tham số ByteTrack (ưu tiên trước fine-tune):** Khi cảnh đông xe hoặc ban đêm (`clip03`) phát sinh nhiều ID switch dù detector vẫn bắt đúng box, thử tinh chỉnh từng tham số riêng lẻ (`match_thresh`, `track_high_thresh`) trên tập phát triển (`clip01`, `clip04`) trước khi thay đổi detector.
2. **Mở rộng đa lớp & fine-tune có điều kiện:** Nếu mở rộng sang `truck`, `bus`, `motor`, `traffic_light`, `traffic_sign` hoặc cần cải thiện recall xe nhỏ/ban đêm, cần tách rõ quy tắc gom nhóm `car/truck` (như xe bán tải) và chỉ fine-tune YOLO bằng dữ liệu BDD100K riêng có nhãn gốc đã QC (không dùng tập benchmark).
3. **Tự động hóa giao/nhận việc (phần mở rộng đang tạm dừng `S01–S05b`):** Nối luồng web giao việc + import trực tiếp vào CVAT local để giảm thao tác tải/nhập file thủ công.
