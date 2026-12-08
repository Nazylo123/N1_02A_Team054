# Báo cáo tiến độ model/tracker — N1-02A Team 054

**Trạng thái bàn giao:** Đã tái lập YOLO26m 640 + ByteTrack cho lớp `car`. Giữ cấu hình mặc định làm mốc so sánh. Chưa có cấu hình thay thế được xác nhận tốt hơn, chưa fine-tune và chưa thực hiện benchmark cuối.

## 1. Kết quả đã chạy

Các lượt kickoff dùng cùng 60 frame, chỉ `car`, ByteTrack, confidence `0.10` và GPU RTX 3050 Ti Laptop. Thời gian gồm đọc ảnh, suy luận, tracking và ghi kết quả.

| Weights | Kích thước suy luận | Box có ID | ID khác nhau | Thời gian (giây) |
|---|---:|---:|---:|---:|
| YOLO26n | 640 | 353 | 14 | 40,571 |
| YOLO26s | 640 | 474 | 18 | 59,966 |
| YOLO26m | 640 | 335 | 14 | 38,591 |
| YOLO26l | 640 | 359 | 16 | 65,543 |
| YOLO26m | 960 | 349 | 17 | 45,530 |

Chọn M 640 làm baseline cho vòng tiếp theo, không phải kết luận M chính xác hơn các model còn lại. Số box và số ID là số lượng đầu ra, không phải số xe thật hay điểm chất lượng.

- **Dữ liệu:** Đã kiểm gói 500 JPEG, 5 sequence × 100 ảnh, 1280×720. `clip01` và `clip04` dùng phát triển, `clip03` và `clip05` giữ lại để đánh giá, `clip02` dự phòng. ZIP không có nhãn chuẩn.
- **Tái lập `clip01`:** Pipeline xử lý 100/100 frame, 704 box có ID, 56 ID, lần đầu 63,934 giây. Lần kiểm tra lệnh trong guide chạy 58,527 giây và tạo `tracking.csv` khớp từng byte với baseline. Script chuẩn bị dữ liệu cũng đã kiểm hash và thứ tự đủ 100 ảnh cho từng clip phát triển; chưa chạy so cấu hình trên `clip04`.
- **Tách detection khỏi tracking:** M chạy riêng xuất 1.469 box trên `clip01`; 762 box không có box tracking nào cùng frame đạt IoU ≥ 0,5. Đây là số box để khoanh vùng rà, không phải 762 xe bị bỏ sót.

## 2. Thử ByteTrack trên cùng đầu vào

Phát lại cùng 1.469 box đã lưu qua ByteTrack; chỉ đổi `track_buffer`, không chạy lại YOLO và không đổi weights. Replay mức `30` khớp đầu ra baseline.

| `track_buffer` | Box có ID | ID khác nhau | Quan sát quanh frame gốc 44–54 |
|---:|---:|---:|---|
| 30 | 704 | 56 | ID 84 mất ở 49–51, trở lại 52–53. Khi xem video, Hoà báo có thể đã nhảy từ van trắng sang xe đen. |
| 2 | 683 | 63 | Giữ cách ghép cũ của ID 84 ở đoạn này, dưới số ID 85. |
| 0 | 674 | 63 | Không xuất box tương ứng ở 52–53. Chưa chứng minh giữ đúng xe; có thể chỉ làm mất track. |

Hoà cũng thấy ID 35 có thể bám nhầm xe trắng trong 1–2 frame nhưng chưa xác định frame cụ thể. CSV cho thấy box ID 35 ở 44–52 không đổi khi chuyển từ buffer `30` sang `0`. Không dùng buffer `0` làm mặc định.

## 3. Nhãn và phần chưa hoàn tất

- `annotation/biuphay.zip` là export QC kickoff đã được Giang xác nhận (Job 26, 60 frame, 9 track `car`). Phải đối chiếu tên và thứ tự ảnh với manifest trước khi dùng chấm kickoff. ZIP chỉ có XML, không có danh sách ảnh nguồn. Không dùng để chấm `clip01`.
- Job 28 là bản prelabel đã sửa riêng. Chưa xác minh re-import và không ghi đè Job 26/28 khi thử nghiệm.
- Chưa đo precision/recall, mAP, ID switch bằng nhãn tham chiếu độc lập hoặc mức tiết kiệm thời gian gán. Chưa chạy `clip03`/`clip05` để đánh giá cuối.

## 4. Việc người phụ trách model làm tiếp

1. Dùng [guide bàn giao](MODEL_QUALITY_HANDOFF.md) để chuẩn bị ZIP local và tái lập baseline. Bắt đầu với frame gốc 44–54 của `clip01`, so box detector-only và track để xác nhận lỗi ID 35/84.
2. Thử từng thay đổi tracker riêng lẻ. So ghép nhầm, đứt ID và box đúng bị mất; kiểm tra ứng viên trên `clip04` trước khi đề xuất thay baseline. Chỉ thay cấu hình detector nếu quan sát cho thấy YOLO thiếu hoặc sai box.
3. Gửi nhóm cấu hình đề xuất hoặc lý do giữ baseline, kết quả trên cùng frame, CSV/manifest và video trước–sau. Giữ nguyên schema CSV cho phần tích hợp. Chỉ cân nhắc fine-tune khi lỗi detector lặp lại, có train/val riêng đã QC và mentor đồng ý.

Log và video gốc nằm ngoài Git tại `runs/s-vs-n-preview/`, `runs/c04a-clip01/` và `runs/handoff-check/`. Nhận các tệp này qua kênh riêng nếu cần xem lại; chỉ guide, code, cấu hình và báo cáo được đưa vào nhánh bàn giao.
