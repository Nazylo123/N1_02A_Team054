# Hướng dẫn thao tác nhanh 48 giờ — Từng thành viên (N1-02A · Team 054)

Tài liệu này giúp từng thành viên **làm ngay không cần hỏi lại** trong 2 ngày nước rút (**08/12 → 10/12/2026**).  
**Phạm vi khóa cứng:** Chỉ lớp `car` · Model `YOLO26m 640 + ByteTrack` mặc định · 2 clip benchmark 100 ảnh: `clip05` (dễ) và `clip03` (khó).

---

## 1. Dành cho HOÀ (Kỹ thuật & Xuất Prelabel — Xong trước 22h00 tối 08/12)

### Bước 1: Đồng bộ repo & kiểm tra test
```bash
git pull
python -m unittest discover -s tests -v
```
*(Phải báo `Ran 4 tests ... OK`.)*

### Bước 2: Xuất `requirements.txt` từ môi trường đang chạy YOLO
```bash
pip freeze > requirements.txt
```

### Bước 3: Chạy `YOLO26m 640 + ByteTrack` và xuất CVAT XML cho `clip05` và `clip03`
Đảm bảo file `N1-02A_BDD100K_MOT_500frames.zip` nằm ở `data/raw/` và `yolo26m.pt` nằm ở `weights/`.

**Clip 05 (dễ, 100 ảnh):**
```bash
python tools/prepare_mot_dev.py --zip data/raw/N1-02A_BDD100K_MOT_500frames.zip --clip clip05 --out runs/bench/clip05
python -m src.track --manifest runs/bench/clip05/frames.csv --images runs/bench/clip05/images --weights weights/yolo26m.pt --tracker configs/bytetrack-baseline.yaml --imgsz 640 --device 0 --out runs/bench/clip05-m640
python -m src.to_cvat --tracking runs/bench/clip05-m640/tracking.csv --manifest runs/bench/clip05-m640/frames.csv --out annotations/prelabel/clip05_prelabel_m640.xml --zip
```

**Clip 03 (khó, 100 ảnh):**
```bash
python tools/prepare_mot_dev.py --zip data/raw/N1-02A_BDD100K_MOT_500frames.zip --clip clip03 --out runs/bench/clip03
python -m src.track --manifest runs/bench/clip03/frames.csv --images runs/bench/clip03/images --weights weights/yolo26m.pt --tracker configs/bytetrack-baseline.yaml --imgsz 640 --device 0 --out runs/bench/clip03-m640
python -m src.to_cvat --tracking runs/bench/clip03-m640/tracking.csv --manifest runs/bench/clip03-m640/frames.csv --out annotations/prelabel/clip03_prelabel_m640.xml --zip
```

### Bước 4: Bàn giao cho Đức & Văn
1. Ghi lại số `seconds` trong `runs/bench/clip05-m640/run.json` và `runs/bench/clip03-m640/run.json` gửi cho Giang nhập cột **TG máy chạy (giây)**.
2. Commit & push: `requirements.txt`, `annotations/prelabel/clip05_prelabel_m640.xml`, `annotations/prelabel/clip03_prelabel_m640.xml` (không commit ảnh/weights/`runs/`).

---

## 2. Dành cho VĂN (CVAT & Annotator chính)

### Tối 08/12 (15–20 phút)
1. **Đóng mốc C03:** Lấy file XML đã sửa xuất ra từ **Job 28** (clip kickoff 60 ảnh), tạo 1 task trống mới trên CVAT với cùng 60 ảnh kickoff, chọn **Actions → Upload annotations → CVAT 1.1** để nhập lại. Mở kiểm tra frame đầu (0), giữa (30), cuối (59) cùng Giang → chụp 1 ảnh màn hình xác nhận phần sửa còn nguyên.
2. **Tạo sẵn 4 task CVAT cho ngày mai** (dùng nhãn từ `configs/cvat_labels_car.json`, chỉ có 1 nhãn `car`):
   - `clip05_Manual` ← upload `clip05_b1cebfb7-284f5117_100frames.zip`
   - `clip05_AI` ← upload `clip05_b1cebfb7-284f5117_100frames.zip` (nhập thêm `clip05_prelabel_m640.xml` bằng định dạng **CVAT 1.1** khi Hoà gửi)
   - `clip03_Manual` ← upload `clip03_b1ca2e5d-84cf9134_100frames.zip`
   - `clip03_AI` ← upload `clip03_b1ca2e5d-84cf9134_100frames.zip` (nhập thêm `clip03_prelabel_m640.xml` bằng định dạng **CVAT 1.1** khi Hoà gửi)

### Ngày 09/12
- **Sáng:** Gán **Manual** trên `clip05_Manual` (không xem trước `clip05_AI`). Bấm giờ tổng thời gian gán. Xong export **CVAT for video 1.1** đặt tên `clip05_manual_Van_corrected.xml`.
- **Chiều:** Sửa **AI-assisted** trên `clip03_AI`. Bấm giờ riêng **thời gian import** và **thời gian sửa**, đếm nhanh số lần phải **xóa vẽ lại / vẽ thêm xe bị sót**. Xong export **CVAT for video 1.1** đặt tên `clip03_ai_Van_corrected.xml`.

---

## 3. Dành cho ĐỨC (Leader & Annotator đổi vai)

### Tối 08/12
1. Đẩy các thay đổi đã chuẩn bị trong `N1_02A_Team054` lên GitHub (`git add ...`, `git commit`, `git push`).
2. Gửi gói dữ liệu cho Văn & Giang (thư mục `goi_gui_van_va_giang/`) và gửi tin nhắn chốt việc.

### Ngày 09/12
- **Sáng:** Sửa **AI-assisted** trên `clip05_AI` (nhập `clip05_prelabel_m640.xml` bằng **CVAT 1.1**). Bấm giờ riêng lúc import + lúc sửa, đếm số lần vẽ lại. Xong export đặt tên `clip05_ai_Duc_corrected.xml`.
- **Chiều:** Gán **Manual** trên `clip03_Manual` (không xem trước `clip03_AI`). Bấm giờ gán. Xong export đặt tên `clip03_manual_Duc_corrected.xml`.

### Ngày 10/12
1. Chạy chấm tự động sau khi Giang duyệt xong 4 bản:
   ```bash
   python -m src.eval_benchmark --ref annotations/reviewed/clip05_reviewed.xml --pred annotations/prelabel/clip05_prelabel_m640.xml --out reports/clip05_eval.json
   python -m src.eval_benchmark --ref annotations/reviewed/clip03_reviewed.xml --pred annotations/prelabel/clip03_prelabel_m640.xml --out reports/clip03_eval.json
   ```
2. Hoàn thiện báo cáo, slide và quay **video demo dự phòng 2–3 phút** (mở terminal chạy `src.track` + `src.to_cvat` → import XML vào CVAT → kéo sửa 1 track → export).

---

## 4. Dành cho GIANG (QC độc lập & Quản lý Log)

### Tối 08/12 (10 phút)
- Xác nhận cùng Văn bản re-import Job 28 không bị lệch frame/mất phần sửa (đóng C03).

### Ngày 09/12 — QC độc lập 4 bản (làm cuốn chiếu, xong bản nào QC ngay bản đó)
Kiểm tra theo [N1-02A_Guideline_gan_nhan_v0.3.md](N1-02A_Guideline_gan_nhan_v0.3.md) (chỉ `car`):
1. Khung ôm sát phần xe nhìn thấy, **cắt mép ảnh không bật `Outside`/`Occluded`**.
2. Xe ra hẳn khỏi ảnh bật `Outside` ở **frame đầu tiên không còn thấy**.
3. Không sót xe rõ, không có khung thừa (như nắp ca-pô, phản chiếu).
4. Kiểm tra giữ ID qua các frame che khuất/giao nhau.
5. Bấm giờ **TG QC + sửa lại đến khi đạt**, ghi các lỗi cụ thể vào sheet `Chi_tiet_loi_QC` và tổng hợp số phút/lỗi vào sheet `Log_Benchmark_Chinh` trong file `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx`.
6. Export 4 bản đạt chuẩn vào `annotations/reviewed/`:
   - `clip05_manual_reviewed.xml`, `clip05_ai_reviewed.xml`
   - `clip03_manual_reviewed.xml`, `clip03_ai_reviewed.xml`

### Sáng 10/12
- Chụp **2–3 ảnh màn hình** trên CVAT (trước sửa vs sau sửa, 1 ca ID switch hoặc che khuất trên `clip03`) gửi Đức chèn vào slide.
