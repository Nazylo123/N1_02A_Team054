# N1_02A_Team054 — Tracking bbox 2D bằng Detector + Tracker (BDD100K MOT → CVAT)

Nhóm A-054 triển khai quy trình gán nhãn tracking 2D trên dữ liệu **BDD100K MOT 2020**: chạy **YOLO26m (640) + ByteTrack** tạo sẵn track, chuyển sang **CVAT for video 1.1 XML**, nhập vào CVAT để người sửa/duyệt, và **benchmark so sánh với gán nhãn thủ công** theo 3 chỉ số bắt buộc của đề N1-02A (*số lần vẽ lại/chuỗi, số ID switch, thời gian lao động/chuỗi*).

## 1. Cấu trúc thư mục
- `src/track.py` — Chạy YOLO + ByteTrack trên một chuỗi ảnh có manifest (`frames.csv`), xuất `tracking.csv`.
- `src/to_cvat.py` — Chuyển `tracking.csv` + `frames.csv` sang file **CVAT for video 1.1 XML** (và `.zip` nếu dùng `--zip`), tự động đặt `outside="1"` tại khoảng trống/kết thúc track để tránh nội suy ảo.
- `src/eval_benchmark.py` — Đối chiếu 2 file XML/ZIP CVAT để tự động tính `Precision/Recall/F1/IoU`, `ID switch`, `track_breaks` và số track bị bỏ sót.
- `tools/prepare_mot_dev.py` — Giải nén và kiểm tra SHA-256 từng clip (`clip01`–`clip05`) từ gói `N1-02A_BDD100K_MOT_500frames.zip`.
- `configs/` — Cấu hình ByteTrack baseline (`bytetrack-baseline.yaml`) và schema nhãn CVAT (`cvat_labels_car.json`, `cvat_labels_full_v0.3.json`).
- `annotations/` — Lưu tách biệt 3 giai đoạn: `prelabel/`, `corrected/`, `reviewed/`.
- `docs/` — Kế hoạch ([PLAN.md](docs/PLAN.md)), hướng dẫn gán nhãn ([N1-02A_Guideline_gan_nhan_v0.3.md](docs/N1-02A_Guideline_gan_nhan_v0.3.md)), báo cáo model ([MODEL_QUALITY_REPORT.md](docs/MODEL_QUALITY_REPORT.md)).
- `reports/` — Bảng log benchmark ([N1-02A_Bang_Log_Benchmark_Team054.xlsx](reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx)).

## 2. Quy trình chạy từ đầu đến cuối (Baseline khóa: `YOLO26m 640 + ByteTrack`, lớp `car`)

### Bước 1: Chuẩn bị 1 clip từ gói 500 frames (ví dụ `clip05` dễ hoặc `clip03` khó)
```bash
python tools/prepare_mot_dev.py \
  --zip data/raw/N1-02A_BDD100K_MOT_500frames.zip \
  --clip clip05 \
  --out runs/bench/clip05
```

### Bước 2: Chạy YOLO26m (640) + ByteTrack
```bash
python -m src.track \
  --manifest runs/bench/clip05/frames.csv \
  --images runs/bench/clip05/images \
  --weights weights/yolo26m.pt \
  --tracker configs/bytetrack-baseline.yaml \
  --imgsz 640 \
  --device 0 \
  --out runs/bench/clip05-m640
```
*(Nếu chạy trên CPU, đổi `--device 0` thành `--device cpu`.)*

### Bước 3: Chuyển `tracking.csv` sang CVAT for video 1.1 XML
```bash
python -m src.to_cvat \
  --tracking runs/bench/clip05-m640/tracking.csv \
  --manifest runs/bench/clip05-m640/frames.csv \
  --out annotations/prelabel/clip05_prelabel_m640.xml \
  --zip
```
Nhập file `annotations/prelabel/clip05_prelabel_m640.xml` (hoặc `.zip`) vào CVAT bằng định dạng **CVAT 1.1** để sửa track, sau đó export bản sửa vào `annotations/corrected/` và bản duyệt vào `annotations/reviewed/`.

### Bước 4: Chấm chỉ số tự động giữa Prelabel và Bản đã duyệt
```bash
python -m src.eval_benchmark \
  --ref annotations/reviewed/clip05_reviewed.xml \
  --pred annotations/prelabel/clip05_prelabel_m640.xml \
  --out reports/clip05_eval.json
```

## 3. Chạy kiểm thử tự động
```bash
python -m unittest discover -s tests -v
```
