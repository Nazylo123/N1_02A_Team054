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
| **Nguyễn Hán Trường Giang** | QC độc lập & Log | Xác nhận C03 cùng Văn; **QC độc lập cả 4 bản** theo `Guideline v0.3`; ghi lỗi & điền bảng `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx`; chụp 2–3 ảnh minh họa lỗi. |

---

## 2. Checklist hoàn thiện (Chỉ tick khi có đầu ra đã kiểm tra)

### Đã hoàn thành
- [x] **C01 — Model baseline:** Chạy `YOLO26m 640 + ByteTrack` lớp `car`, tái lập khớp từng byte; có `src/track.py`, `configs/bytetrack-baseline.yaml`.
- [x] **C02 — Converter & Prelabel kickoff:** Đã import và sửa xong Job 28; đã bổ sung `src/to_cvat.py` và `src/eval_benchmark.py` lên `main` (4/4 unit test pass).
- [x] **C04a.1–C04a.2 — Gói 500 frames & khóa vai trò:** Đã kiểm tra SHA-256, tách riêng `clip05` (dễ) và `clip03` (khó) làm tập benchmark độc lập; gom `Guideline v0.3`, schema CVAT JSON và Excel log về repo `main`.

### Cần hoàn thành trong 48 giờ (08/12 → 10/12)
- [ ] **C03 — Đóng cổng Re-import (Tối 08/12 · Văn + Giang):** Re-import XML đã sửa của Job 28 vào 1 task trống mới, kiểm tra frame đầu/giữa/cuối và chụp ảnh xác nhận phần sửa còn nguyên.
- [ ] **B01 — Xuất prelabel benchmark (Tối 08/12 · Hoà):** Xuất `requirements.txt`; chạy `src.track` + `src.to_cvat` cho `clip05` (100f) và `clip03` (100f); lưu XML vào `annotations/prelabel/` và gửi thời gian máy chạy (giây).
- [ ] **B02 — Tạo 4 task CVAT (Tối 08/12 · Văn):** Tạo `clip05_Manual`, `clip05_AI`, `clip03_Manual`, `clip03_AI` dùng đúng ZIP trong gói 500 frames và schema `configs/cvat_labels_car.json`.
- [ ] **B03 — Benchmark `clip05` (Sáng 09/12 · Văn + Đức → Giang QC):** Văn làm Manual, Đức sửa AI-assisted; bấm giờ đầy đủ; Giang QC độc lập cả 2 bản và export vào `annotations/reviewed/`.
- [ ] **B04 — Benchmark `clip03` (Chiều 09/12 · Đức + Văn → Giang QC):** Đổi vai — Đức làm Manual, Văn sửa AI-assisted; bấm giờ đầy đủ; Giang QC độc lập cả 2 bản và export vào `annotations/reviewed/`.
- [ ] **B05 — Tổng hợp số liệu (Tối 09/12 – Sáng 10/12 · Giang + Đức):** Chạy `src.eval_benchmark` cho `clip05` & `clip03`; hoàn thiện bảng `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx` đủ 3 chỉ số (số lần vẽ lại, số ID switch, thời gian lao động/chuỗi).
- [ ] **C07 — Đóng gói, Báo cáo, Slide & Video Demo (10/12 · Cả nhóm):** Hoàn thiện báo cáo thực nghiệm, slide 8–10 trang, video demo dự phòng 2–3 phút, kiểm tra lại `README.md` và nộp bài.

---

## 3. Quy tắc bắt buộc khi đo Benchmark
1. **Không xem trước nhãn máy** khi làm nhánh Manual.
2. **Bấm giờ tách bạch:** Ghi riêng `TG import (phút)`, `TG gán/sửa (phút)`, `TG QC + sửa lại (phút)`. Thời gian máy chạy (`giây`) ghi riêng, không cộng vào thời gian người làm.
3. **Đếm lỗi chuẩn theo đề N1-02A:** Tách riêng **số lần vẽ lại** (vẽ mới/xóa vẽ thay) với **chỉnh box**; tách riêng **ID switch** với **track bị đứt**.
4. **Lưu file không ghi đè:** Nhãn máy ở `annotations/prelabel/`, nhãn annotator sửa ở `annotations/corrected/`, nhãn Giang duyệt ở `annotations/reviewed/`.
