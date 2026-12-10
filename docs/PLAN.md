# Kế hoạch nước rút 48 giờ — N1-02A (08/12 → 10/12/2026)

**Phạm vi khóa cứng:** Dùng **`YOLO26m 640 + ByteTrack` mặc định**, chỉ **lớp `car`**, đo benchmark đối chứng trên **2 clip mới 100 ảnh**: `clip05` (`b1cebfb7-284f5117`, dễ) và `clip03` (`b1ca2e5d-84cf9134`, khó).  
**Đóng băng toàn bộ phần phụ (`S01–S06`):** Tạm dừng web Supabase, Chrome extension, CVAT API tự động, fine-tune và tuning thêm tham số tracker cho đến khi nộp xong bài.

Xem hướng dẫn thao tác từng người tại [HUONG_DAN_48H_TUNG_THANH_VIEN.md](HUONG_DAN_48H_TUNG_THANH_VIEN.md).

---

## 1. Phân công 4 thành viên

| Thành viên | Vai trò (08/12 → 10/12) | Đầu ra bắt buộc |
|---|---|---|
| **Nguyễn Văn Hoà** | Kỹ thuật & Prelabel | `requirements.txt`; 2 file XML prelabel (`clip05`, `clip03`) + thời gian máy chạy (giây); hỗ trợ xử lý lỗi import; đóng gói sạch repo `main`. |
| **Bùi Lê Đình Văn** | Annotator chính (CVAT) | Đóng C03 (re-import Job 28); tạo 4 task CVAT; hoàn thành **`clip05` Manual** và **`clip03` AI-assisted** (kèm thời gian thao tác & file XML). |
| **Cù Việt Đức** | Leader + Annotator đổi vai | Chốt kế hoạch & đồng bộ repo; hoàn thành **`clip05` AI-assisted** và **`clip03` Manual** (đổi vai với Văn); duyệt báo cáo/slide; quay video demo 2–3 phút & nộp bài. |
| **Nguyễn Hán Trường Giang** | QC độc lập | Xác nhận C03 cùng Văn; **QC độc lập cả 4 bản** theo `Guideline v0.3`; chụp 2–3 ảnh minh họa lỗi. |
| **Lê Quang Tuân** | Tổng hợp số liệu & Báo cáo | Tổng hợp bảng benchmark `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx` và hoàn thiện báo cáo thực nghiệm. |

---

## 2. Checklist hoàn thiện (Chỉ tick khi có đầu ra đã kiểm tra)

### Đã hoàn thành
- [x] **C01 — Model baseline:** Chạy `YOLO26m 640 + ByteTrack` lớp `car`, tái lập khớp từng byte; có `src/track.py`, `configs/bytetrack-baseline.yaml`.
- [x] **C02 — Converter & Prelabel kickoff:** Đã import và sửa xong Job 28; đã bổ sung `src/to_cvat.py` và `src/eval_benchmark.py` lên `main` (4/4 unit test pass).
- [x] **C04a.1–C04a.2 — Gói 500 frames & khóa vai trò:** Đã kiểm tra SHA-256, tách riêng `clip05` (dễ) và `clip03` (khó) làm tập benchmark độc lập; gom `Guideline v0.3`, schema CVAT JSON và Excel log về repo `main`.

### Cần hoàn thành trong 48 giờ (08/12 → 10/12)
- [x] **C03 — Đóng cổng Re-import (Văn + Giang):** Đã re-import bản sửa vào task trống mới, xác nhận phần sửa còn nguyên.
- [x] **B01 — Xuất prelabel benchmark (Hoà):** Đã xuất `requirements.txt` và `annotations/prelabel/clip05_prelabel_m640.xml` (`70,28s`), `clip03_prelabel_m640.xml` (`50,70s`).
- [x] **B02 — Tạo 4 task CVAT (Văn + Đức):** Đã tạo đủ 4 task riêng cho `clip05` và `clip03` (lớp `car`).
- [x] **B03 — Benchmark `clip05` (Văn + Đức → Giang QC):** Hoàn tất — Manual `245,90p` vs AI-assisted `139,77p` (**tiết kiệm `43,16%`**), đã lưu vào `annotations/reviewed/`.
- [x] **B04 — Benchmark `clip03` (Đức → Giang QC):** Hoàn tất — Manual `141,16p` vs AI-assisted `120,40p` (**tiết kiệm `14,71%`**), đã lưu vào `annotations/reviewed/`.
- [x] **B05 — Tổng hợp số liệu & Báo cáo (Tuân + Đức):** Đã chạy `src.eval_benchmark` trên cả 4 bản duyệt và hoàn thiện `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx` (**tổng tiết kiệm `32,78%`** trên 200 ảnh).
- [x] **C07 — Đóng gói, Báo cáo & Slide (10/12 · Cả nhóm):** Đã hoàn thiện `reports/BAO_CAO_THUC_NGHIEM_N1-02A_Team054.md`, `reports/SLIDE_VA_KICH_BAN_DEMO.md`, kiểm thử 9/9 unit test pass (chỉ còn quay video demo 2p30s & push nộp bài).

---

## 3. Quy tắc bắt buộc khi đo Benchmark
1. **Không xem trước nhãn máy** khi làm nhánh Manual.
2. **Bấm giờ tách bạch:** Ghi riêng `TG import (phút)`, `TG gán/sửa (phút)`, `TG QC + sửa lại (phút)`. Thời gian máy chạy (`giây`) ghi riêng, không cộng vào thời gian người làm.
3. **Đếm lỗi chuẩn theo đề N1-02A:** Tách riêng **số lần vẽ lại** (vẽ mới/xóa vẽ thay) với **chỉnh box**; tách riêng **ID switch** với **track bị đứt**.
4. **Lưu file không ghi đè:** Nhãn máy ở `annotations/prelabel/`, nhãn annotator sửa ở `annotations/corrected/`, nhãn Giang duyệt ở `annotations/reviewed/`.
