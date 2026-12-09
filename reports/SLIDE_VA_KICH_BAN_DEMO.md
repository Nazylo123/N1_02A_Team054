# Dàn ý Slide (9 trang) & Kịch bản Video Demo — N1-02A (Nhóm A-054)

---

## Phần A: Dàn ý 9 Slide Thuyết trình (gọn, trực quan, đúng trọng tâm)

1. **Slide 1 — Trang bìa:** Tên đề tài **N1-02A: Tracking bbox 2D bằng Detector + Tracker (BDD100K MOT → CVAT)**, Nhóm A-054, danh sách 5 thành viên & vai trò.
2. **Slide 2 — Bài toán & Mục tiêu:** Gán nhãn tracking thủ công tốn nhiều công (minh họa: 60 ảnh `car` mất ~3h15p). Mục tiêu: dùng `YOLO26m + ByteTrack` tạo track trước, sửa trên CVAT và đo thực nghiệm xem có thực sự tiết kiệm công hay không.
3. **Slide 3 — Kiến trúc Pipeline:** Sơ đồ 4 bước (`prepare_mot_dev.py` → `src/track.py` → `src/to_cvat.py` → CVAT sửa/QC → `src/eval_benchmark.py`). Nhấn mạnh điểm kỹ thuật: **tự động đặt `outside="1"` ở khoảng trống/kết thúc track** để CVAT không sinh khung ảo.
4. **Slide 4 — Guideline & Dữ liệu:** Giới thiệu Guideline v0.3 (thiết kế 10 lớp sẵn sàng mở rộng, khóa thực nghiệm lớp `car`) + cách tách bộ 500 frames (giữ kín `clip05` dễ & `clip03` khó làm benchmark, không rò rỉ dữ liệu).
5. **Slide 5 — Chọn Baseline (`YOLO26m 640`) & Phân tích kỹ thuật:** Bảng so sánh 5 model trên kickoff (`n/s/m/l 640`, `m 960`) + phân tích lỗi ByteTrack (ca ID 84 frame 44–54 trên `clip01`, lý do giữ baseline mặc định).
6. **Slide 6 — Thiết kế Benchmark đối chứng:** Sơ đồ đổi vai công bằng (`clip05`: Văn Manual vs Đức AI; `clip03`: Đức Manual vs Văn AI; Giang QC độc lập) + định nghĩa 3 chỉ số bắt buộc của đề.
7. **Slide 7 — Kết quả Benchmark (Slide ăn điểm nhất):** Bảng & biểu đồ cột so sánh **Thời gian lao động**, **Số lần vẽ lại**, **Số ID switch** giữa Manual và AI-assisted trên `clip05` (dễ) và `clip03` (khó), kèm % tiết kiệm và điểm F1/IoU từ `src/eval_benchmark.py`.
8. **Slide 8 — Minh họa thực tế trên CVAT:** Chèn 2–3 ảnh chụp màn hình của Giang: (a) Trước khi sửa vs Sau khi sửa trên CVAT; (b) 1 ca lỗi thực tế (ID switch hoặc che khuất/lóa đèn ở `clip03`).
9. **Slide 9 — Kết luận, Giới hạn & Hướng phát triển:** Tổng kết kết quả thật, nêu rõ giới hạn mẫu nhỏ (2 clip × 100 ảnh, 1 lớp `car`), hướng phát triển (fine-tune cảnh đêm, mở rộng đa lớp, CVAT API).

---

## Phần B: Kịch bản Quay Video Demo Dự phòng (2 phút 30 giây — làm chiều 10/12)

*Dùng OBS hoặc Windows Game Bar (`Win + Alt + R`), quay màn hình độ phân giải 1080p, nói chậm rõ ràng:*

1. **[0:00 – 0:25] Giới thiệu & Mở repo:** Mở VS Code tại `N1_02A_Team054`, cho thấy cấu trúc sạch (`src/track.py`, `src/to_cvat.py`, `src/eval_benchmark.py`, `annotations/`) và chạy nhanh `python -m unittest discover -s tests -v` (hiện `Ran 4 tests ... OK`).
2. **[0:25 – 1:00] Chạy Pipeline tạo Prelabel:** Chạy sẵn lệnh `src.to_cvat` từ `tracking.csv` ra file `clip05_prelabel_m640.xml` (hoặc chiếu log chạy `src.track` đã hoàn tất + file XML tạo ra).
3. **[1:00 – 1:55] Import & Sửa trực tiếp trên CVAT:**
   - Mở CVAT local (`http://localhost:8080`), vào task `clip05_AI`.
   - Chọn **Actions → Upload annotations → CVAT 1.1**, nạp `clip05_prelabel_m640.xml`.
   - Bấm phát qua vài frame cho thấy khung `car` có sẵn ID bám theo xe.
   - Dừng ở 1 frame có khung lệch/sót → kéo chỉnh khung + lưu (`Ctrl+S`) → Export CVAT 1.1 XML.
4. **[1:55 – 2:30] Chạy chấm chỉ số & Mở bảng kết quả:**
   - Chạy lệnh `python -m src.eval_benchmark` hiện kết quả JSON (`F1`, `Mean IoU`, `id_switches`, `track_breaks`).
   - Mở sheet `Tong_hop_So_sanh` trong `N1-02A_Bang_Log_Benchmark_Team054.xlsx` chốt kết quả so sánh Manual vs AI-assisted.
