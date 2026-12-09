# Báo cáo Thực nghiệm Dự án N1-02A — Nhóm A-054

**Đề tài:** Tracking bbox 2D bằng detector + tracker trên dữ liệu BDD100K MOT (AI-assisted Labeling trong CVAT)  
**Nhóm thực hiện:** A-054  
- **Cù Việt Đức** (`2A202603042`) — Leader / Annotator đối chứng  
- **Nguyễn Văn Hoà** (`2A202603139`) — Model / Pipeline / Git  
- **Bùi Lê Đình Văn** (`2A202603124`) — CVAT / Annotator chính  
- **Nguyễn Hán Trường Giang** (`2A202603112`) — QC độc lập & Tổng hợp lỗi  
- **Lê Quang Tuân** (`2A202603052`) — Hỗ trợ dữ liệu & Kiểm thử  

**Ngày hoàn thành:** 10/12/2026  

---

## 1. Mục tiêu và Phạm vi thực nghiệm

* **Mục tiêu:** Xây dựng quy trình gán nhãn tracking 2D hỗ trợ bằng AI (**YOLO + ByteTrack → chuyển đổi sang CVAT for video 1.1 XML → người sửa và QC duyệt trong CVAT**) và đo đạc thực nghiệm so sánh với **gán nhãn thủ công (Manual)** trên cùng chuỗi ảnh theo 3 chỉ số của đề bài:
  1. **Số lần vẽ lại / chuỗi** (tách riêng thao tác vẽ mới/vẽ thay với kéo chỉnh khung có sẵn).
  2. **Số lần đổi ID (ID switch)** (tách riêng với track bị đứt do che khuất).
  3. **Thời gian lao động / chuỗi frame** (gồm thời gian import + gán/sửa + QC/làm lại; tách riêng thời gian máy chạy).
* **Phạm vi thực nghiệm:**
  * Nhóm đã xây dựng **Guideline gán nhãn đầy đủ 10 lớp** (`docs/N1-02A_Guideline_gan_nhan_v0.3.md`) và file schema CVAT 10 lớp (`configs/cvat_labels_full_v0.3.json`) sẵn sàng mở rộng.
  * Trong giới hạn sprint 2 tuần để đánh giá công bằng model pretrained (COCO), nhóm **khóa phạm vi benchmark ở lớp `car`** với cấu hình cố định **`YOLO26m (imgsz=640) + ByteTrack` mặc định** (`conf=0.10`, `track_buffer=30`). Không fine-tune và không chỉnh tham số trên tập đánh giá.

---

## 2. Kiến trúc Pipeline & Công cụ

```
BDD100K MOT (ZIP 100 ảnh/clip)
  │  tools/prepare_mot_dev.py (giải nén + xác thực SHA-256 + tạo frames.csv)
  ▼
YOLO26m (640) + ByteTrack  ──►  src/track.py  ──►  tracking.csv + run.json
  │
  │  src/to_cvat.py (xuất CVAT 1.1 XML, tự đặt outside="1" khi mất track/rời ảnh)
  ▼
CVAT Local (nhập XML → người sửa → QC duyệt → xuất XML)
  │
  │  src/eval_benchmark.py (tự động tính Precision/Recall/F1/IoU, ID switch, track đứt)
  ▼
Bảng tổng hợp Benchmark (reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx)
```

* **Môi trường chạy model:** Python 3.12, Ultralytics `8.4.215`, PyTorch `2.5.1+cu124`, OpenCV `5.0.0`, `lap 0.5.14`, GPU RTX 3050 Ti Laptop (chi tiết trong `requirements.txt`).
* **Kiểm thử tự động:** `python -m unittest discover -s tests -v` — đạt 4/4 test (`test_tracking.py`, `test_to_cvat.py`, `test_eval_benchmark.py`).

---

## 3. Dữ liệu & Thử nghiệm Pilot

### 3.1. Phân chia dữ liệu (tách biệt theo sequence, không rò rỉ dữ liệu)
* **Tập Kickoff / Pilot (60 ảnh):** `b213e4eb-09c01a17` (frame 11–70, `1280×720`) — dùng thử quy trình, chọn cấu hình baseline, **không đưa vào benchmark cuối**.
* **Bộ dữ liệu 500 frames (`N1-02A_BDD100K_MOT_500frames.zip`):** 5 chuỗi liên tiếp × 100 ảnh (`1280×720`, 5 FPS), khác hoàn toàn clip kickoff:
  * **Phát triển:** `clip01` (`b1c66a42-6f7d68ca`), `clip04` (`b1cd1e94-549d0bfe`).
  * **Benchmark chính thức (giữ kín, không chỉnh model):** `clip05` (`b1cebfb7-284f5117` — ban ngày cầu vượt, **ca dễ**) và `clip03` (`b1ca2e5d-84cf9134` — phố đêm đông xe, **ca khó**).
  * **Dự phòng:** `clip02` (`b1c9c847-3bda4659`).

### 3.2. Kết quả Pilot chọn baseline (60 ảnh kickoff, lớp `car`, GPU RTX 3050 Ti)
| Cấu hình | Kích thước | Box có ID | Số ID | Thời gian máy chạy (giây) | Ghi chú |
|---|---:|---:|---:|---:|---|
| YOLO26n + ByteTrack | 640 | 353 | 14 | 40,57 | Nhanh nhưng dễ sót xe nhỏ |
| YOLO26s + ByteTrack | 640 | 474 | 18 | 59,97 | Nhiều box/ID hơn |
| **YOLO26m + ByteTrack** | **640** | **335** | **14** | **38,59** | **Chọn làm baseline khóa** |
| YOLO26l + ByteTrack | 640 | 359 | 16 | 65,54 | Chậm hơn |
| YOLO26m + ByteTrack | 960 | 349 | 17 | 45,53 | Xuất hiện khung thừa nắp ca-pô (frame 11, 26) |

* **Mốc tham khảo gán tay kickoff (60 ảnh, Văn gán + Giang QC):** Riêng gán tay **2h47p26s** (`167,43` phút); tổng cả gán + QC/hoàn thiện **3h14p45s** (`194,75` phút), 9 track `car` đạt chuẩn (`annotation/biuphay.zip`).
* **Kiểm chứng vòng tròn CVAT (C03):** `[ĐIỀN XÁC NHẬN: Đã import XML → sửa track → export → re-import vào task trống, xác nhận giữ nguyên phần sửa, đính kèm ảnh chụp]`.

---

## 4. Kết quả Benchmark Chính thức (Manual vs AI-assisted)

**Thiết kế đối chứng công bằng:** Mỗi clip đánh giá chạy đủ 2 nhánh do **2 người khác nhau** thực hiện, **đổi vai giữa 2 clip** (người làm Manual không xem prelabel), và cùng **1 reviewer độc lập (Giang)** kiểm tra đạt cùng `Guideline v0.3`.

| Clip (Độ khó) | Nhánh | Người làm | TG máy chạy (giây) | TG lao động người (phút) | Số lần vẽ lại | Số ID switch | Track bị đứt | Chất lượng cuối (QC) |
|---|---|---|---:|---:|---:|---:|---:|---|
| `clip05` (Dễ, 100f) | Manual | Bùi Lê Đình Văn | 0 | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[Đạt]` |
| `clip05` (Dễ, 100f) | AI-assisted | Cù Việt Đức | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[Đạt]` |
| `clip03` (Khó, 100f) | Manual | Cù Việt Đức | 0 | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[Đạt]` |
| `clip03` (Khó, 100f) | AI-assisted | Bùi Lê Đình Văn | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[ĐIỀN]` | `[Đạt]` |

### Tổng hợp mức tiết kiệm & Chất lượng Prelabel (từ `src/eval_benchmark.py`)
* **`clip05` (Dễ):** Tiết kiệm thời gian lao động: **`[ĐIỀN]%`** (`[ĐIỀN]` phút). Chất lượng prelabel so với bản duyệt: Precision `[ĐIỀN]`, Recall `[ĐIỀN]`, F1 `[ĐIỀN]`, Mean IoU `[ĐIỀN]`.
* **`clip03` (Khó):** Tiết kiệm thời gian lao động: **`[ĐIỀN]%`** (`[ĐIỀN]` phút). Chất lượng prelabel so với bản duyệt: Precision `[ĐIỀN]`, Recall `[ĐIỀN]`, F1 `[ĐIỀN]`, Mean IoU `[ĐIỀN]`.
* **Tổng chung 2 clip (200 ảnh):** Tổng Manual = `[ĐIỀN]` phút vs Tổng AI-assisted = `[ĐIỀN]` phút → Chênh lệch **`[ĐIỀN]%`**.

---

## 5. Phân tích Lỗi thực tế & Giới hạn thử nghiệm

1. **Các lỗi điển hình của AI-assisted cần người sửa:**
   * **Nhảy ID sau che khuất (ID switch):** Trên `clip01` (frame 44–54), khi xe bị che 3 frame (49–51), ByteTrack (`track_buffer=30`) có thể ghép nhầm ID 84 từ xe van trắng sang xe đen kế bên. Giảm `track_buffer` xuống `0` chỉ làm mất track chứ không giải quyết triệt để ghép nhầm.
   * **Cảnh đông/ánh sáng khó (`clip03`):** `[ĐIỀN 1–2 ca thực tế Giang ghi nhận kèm số frame & ảnh minh họa]`.
   * **Khung thừa / xe sát mép:** `[ĐIỀN ca thực tế nếu có]`.
2. **Giới hạn thử nghiệm:**
   * Quy mô thí nghiệm là **pilot mẫu nhỏ (2 clip × 100 frame, 1 lớp `car`)**, chưa suy rộng cho toàn bộ BDD100K hoặc kịch bản đa lớp (`rider`, `traffic_sign`).
   * Bộ dữ liệu tải từ Hugging Face chưa kèm ground truth gốc; nhóm sử dụng bản đã qua QC độc lập theo `Guideline v0.3` làm nhãn tham chiếu.
3. **Hướng phát triển tiếp theo:** Fine-tune `YOLO26m` trên tập riêng đã QC cho cảnh đêm/che khuất; mở rộng thêm lớp `truck`, `bus`, `pedestrian`; tự động hóa import qua CVAT API.
