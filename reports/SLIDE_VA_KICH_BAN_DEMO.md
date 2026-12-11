# Nội dung Slide Thuyết trình (11 trang) & Kịch bản Video Demo — N1-02A (Team 054)

---

## Phần A: Nội dung đầy đủ 11 Slide Thuyết trình (Đã điền 100% số liệu thật V1 → V4)

### Slide 1 — Trang bìa
* **Đề tài:** N1-02A — Tracking bbox 2D bằng Detector + Tracker (`YOLO26m + ByteTrack → CVAT`)
* **Dữ liệu:** BDD100K MOT 2020
* **Nhóm A-054:** Cù Việt Đức (`2A202603042`, Lead) · Nguyễn Văn Hoà (`2A202603139`, Model/Pipeline) · Bùi Lê Đình Văn (`2A202603124`, CVAT) · Nguyễn Hán Trường Giang (`2A202603112`, QC độc lập) · Lê Quang Tuân (`2A202603052`, Tổng hợp số liệu & Báo cáo).

### Slide 2 — Bài toán & Mục tiêu
* Gán nhãn tracking 2D thủ công tốn rất nhiều công sức (pilot 60 ảnh đã mất `3h14p45s`).
* **Mục tiêu:** Xây dựng luồng **AI-assisted Labeling** (máy tạo sẵn track → nhập vào CVAT cho người sửa & QC duyệt) và đo đối chứng công bằng với gán tay trên **3 chỉ số bắt buộc**:
  1. **Số lần vẽ lại / chuỗi**
  2. **Số ID switch**
  3. **Thời gian lao động / chuỗi frame** (gồm import + gán/sửa + QC/làm lại; tách riêng thời gian máy chạy).

### Slide 3 — Kiến trúc Pipeline & Kiểm soát chất lượng
* Luồng 4 bước tái lập 100% (9/9 unit test pass):  
  `prepare_mot_dev.py` (check SHA-256) → `src/track.py` (`YOLO26m + ByteTrack`) → `src/to_cvat.py` (xuất CVAT 1.1 XML, tự đặt `outside="1"` tại khoảng trống tránh nội suy ảo) → CVAT sửa & QC → `src/eval_benchmark.py` (tự động chấm F1/IoU/ID switch).
* Tách sạch 3 thư mục nhãn: `annotations/prelabel/`, `annotations/corrected/`, `annotations/reviewed/`.
* Đã kiểm chứng cổng re-import CVAT (**C03 đạt**).

### Slide 4 — Guideline & Thiết kế dữ liệu
* **Guideline v0.3:** Thiết kế đầy đủ **10 lớp** (`configs/cvat_labels_full_v0.3.json`) sẵn sàng mở rộng; khóa phạm vi thực nghiệm ở lớp **`car`** để đo công bằng với model pretrained (COCO).
* **Phân chia dữ liệu không rò rỉ:**
  * Pilot chọn baseline: `kickoff` (60f).
  * Phát triển (dùng cho thử nghiệm V2): `clip01`, `clip04` (200f).
  * **Benchmark chính thức (giữ kín):** `clip05` (100f, ban ngày cầu vượt — **dễ**) và `clip03` (100f, phố đêm đông xe — **khó**).

### Slide 5 — Chọn Baseline V1 (`YOLO26m 640`) trên Pilot Kickoff
* So sánh 5 cấu hình (`n/s/m/l 640`, `m 960`) trên 60 ảnh kickoff (`annotation/biuphay.zip`):
  * **`YOLO26m 640` (chỉ `car`):** Precision **`93,7%`**, Recall **`82,8%`**, `38,59s`, **8/9 xe giữ nguyên 1 ID**.
  * Khi mở 6 lớp chung: tụt xuống **28 ID switch** (20 ID switch giả do xe bán tải nhảy `car ↔ truck`), `0%` recall đèn/biển báo → chứng minh bằng số liệu lý do khóa lớp `car`.

### Slide 6 — Kết quả Benchmark Chính thức (Manual vs AI-assisted — 200 ảnh qua QC)
| Clip (100 ảnh) | Manual (phút) | AI-assisted (phút) | **Tiết kiệm TG** | Track vẽ mới (Manual → AI) | ID switch (Máy → Sau QC) |
|---|---:|---:|---:|---:|---:|
| **`clip05` (Dễ)** | 245,90 *(205,9 + 40 QC)* | 139,77 *(1 + 93,8 + 45 QC)* | **`43,16%`** (`-106,1p`) | `26 → 12` (**-53,8%**) | `15 → 0` |
| **`clip03` (Khó)** | 141,16 *(121,2 + 20 QC)* | 120,40 *(1 + 84,4 + 35 QC)* | **`14,71%`** (`-20,8p`) | `24 → 0` (**-100%**) | `13 → 0` |
| **TỔNG 200 ẢNH** | **387,06 phút** | **260,17 phút** | **`32,78%` (`-126,9p`)** | **`50 → 12` (-76,0%)** | **`28 → 0`** |

*(Thời gian máy chạy tách riêng: `70,28s` ở `clip05` và `50,70s` ở `clip03` trên RTX 3050 Ti. Độ đồng nhất 2 bản sau QC: `clip03` F1 = `95,20%`, Mean IoU = `0,890`, `0` ID switch.)*

### Slide 7 — Phân tích sâu lỗi gốc rễ của Baseline V1
* **Khung thừa nắp ca-pô (FP):** Chiếm tới **88% FP** trên `clip05` (`71/81`) và **67% FP** trên `clip03` (`47/70`). Nếu chỉ lọc riêng 1 track nắp ca-pô này, Precision tăng vọt lên **`94,7%–95,9%`**.
* **Xe nhỏ ở xa (`clip05`):** Resize về `640` làm xe xa còn `~15×9 px` → Recall chỉ `43,89%`. Ngược lại ở `clip03` (đêm nhưng xe gần to rõ), Recall tới `89,35%`.
* **Ảnh hưởng của QC:** Trên `clip03`, công annotator giảm **29,5%** nhưng QC bản AI tốn thêm 15 phút rà lỗi máy → tiết kiệm ròng sau QC là **14,71%**.

### Slide 8 — Cải tiến có kiểm soát lên Pipeline V2 (trên `clip01` & `clip04`)
Từ 3 lỗi gốc rễ ở Slide 7, nhóm thử nghiệm từng biến riêng lẻ **chỉ trên tập phát triển**:
1. **Bộ lọc `--filter-ego-hood`:** Loại **100% khung nắp ca-pô**, lọc nhầm **`0/1.416` xe thật**.
2. **Nâng `imgsz=960`:** Bắt thêm **+86% đến +125%** xe nhỏ ở xa (loại `1280` vì mất xe lớn khi ngược sáng).
3. **ByteTrack V2 (`th=0.20`, `m=0.90` cho 5 FPS):** Track **dài hơn +48%**, giảm **~70% track vụn (`≤ 2f`)**.

### Slide 9 — Đột phá V3 (Fine-tune BDD100K) & V4 (BoxMOT + OSNet ReID)
* **Fine-tune V3 (`YOLO26m` trên 1.800 ảnh BDD100K `car`, Colab T4):** Tự loại **100% nắp ca-pô** (`0` box) và **xóa sạch lỗi nhận nhầm xe xích lô** ở `clip03`; giữ nguyên `CAR 1` xuyên suốt 100 ảnh `clip05`.
* **Nâng cấp tracker V4 (`BoxMOT DeepOcSort / BoostTrack + OSNet ReID` + lọc `min_area ≥ 220 px²`):** Xóa sạch ca nhầm bốt bảo vệ `15×11px` ở frame 54 `clip05`, đưa chất lượng lên kỷ lục:
  * **`clip05` (`DeepOcSort + OSNet`):** Precision **`79,2%`**, F1 **`71,2%`** (+17,8% vs V1), Mean IoU **`87,5%`**, **ID switch chỉ còn `4` (-73% vs V1)**, đúng `26` track khớp manual.
  * **`clip03` (`DeepOcSort` / `BoostTrack + OSNet`):** Precision **`95,5% – 97,6%`**, F1 **`93,4%`**, **ID switch giảm hơn một nửa (`13 → 6`)**.

### Slide 10 — Mở rộng Hệ thống: Web giao việc + Chrome Extension CVAT
* **Web giao việc & QC (`web/` + Supabase):** Phân quyền 3 vai (`Lead`, `QC`, `Member`), **Auto-QC ngay trên trình duyệt** (chặn nộp XML rỗng/sai nhãn), xuất báo cáo CSV.
* **Chrome/Edge Extension (`extension/`):** Nhúng nút **Team054 · CVAT** trực tiếp vào `http://localhost:8080` — tự đọc `source.zip`, tạo Task + nạp `prelabel.xml`, chống tạo trùng và xuất XML + Auto-QC trong 1 click (không cần mật khẩu CVAT).

### Slide 11 — Kết luận, Giới hạn & Hướng phát triển
* **Kết luận:** Luồng `YOLO26m + ByteTrack → CVAT` đạt mức tiết kiệm thực tế **`32,78%` tổng thời gian lao động** và giảm **`76%` số track phải vẽ mới** trên 200 ảnh benchmark, giữ `0` ID switch sau QC.
* **Giới hạn:** Thử nghiệm mẫu nhỏ (2 clip × 100 ảnh, lớp `car`); trên `clip03` do điều phối tiến độ giai đoạn nước rút, cùng một annotator thực hiện hai nhánh cách nhau hơn 10 giờ (cả 4 bản cuối đều qua Giang QC độc lập); V2 mới kiểm chứng định tính trên tập phát triển.
* **Hướng tiếp theo:** Đo benchmark chính thức cho V2 (`m960`), mở rộng đa lớp, và triển khai chính thức Web + Extension cho cả nhóm.

---

## Phần B: Kịch bản Quay Video Demo Dự phòng (2 phút 30 giây)

1. **[0:00 – 0:25] Giới thiệu Repo & Kiểm thử:** Mở `N1_02A_Team054`, chạy `python -m unittest discover -s tests -v` (hiện `Ran 9 tests ... OK`).
2. **[0:25 – 0:55] Chạy Converter & Chấm tự động:** Chạy `python -m src.eval_benchmark --ref annotations/reviewed/clip03_ai_reviewed.zip --pred annotations/prelabel/clip03_prelabel_m640.xml` (hiện F1 `89,2%`, Mean IoU `0,854`, 13 IDSW).
3. **[0:55 – 1:50] Demo trực tiếp trên CVAT local (`http://localhost:8080`):** Mở `clip04_AI_v2_m960` (Task #35) tua vài frame cho thấy khung V2 ôm sát sạch bóng nắp ca-pô; kéo chỉnh thử 1 khung + lưu (`Ctrl+S`) → Export `CVAT for video 1.1`.
4. **[1:50 – 2:30] Tổng kết kết quả:** Mở sheet `Tong_hop_So_sanh` trong `reports/N1-02A_Bang_Log_Benchmark_Team054.xlsx` (chốt mức tiết kiệm **43,2%** ở `clip05`, **14,7%** ở `clip03`, **32,8%** tổng chung) và lướt nhanh giao diện Web Team054.
