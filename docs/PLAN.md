# Kế hoạch triển khai — N1-02A

Ngày 0 là chuẩn bị; Ngày 1–14 tính từ mốc team chốt, không suy ra từ ngày cập nhật PDF. Vai trò dưới đây là theo PDF v1.1, chưa gán người. Xem `HANDOFF.md` cho trạng thái thực tế.

| Mốc | Người phụ trách theo vai trò | Đầu ra và cách kiểm tra |
|---|---|---|
| Ngày 0 | Leader | Chốt người, ngày bắt đầu, link code/dữ liệu, máy model và CVAT demo; xác nhận phạm vi và quy cách nộp với mentor. Dùng gói 60 frame để thử `car`, không coi là GT. |
| Ngày 1 | Model + Converter + QC | Model thử chạy YOLO + ByteTrack; Converter tạo tay một track và export định dạng CVAT video làm mẫu; QC thử gán. Thống nhất clip, bảng ánh xạ frame, file tracking mẫu và XML mẫu. Ghi version môi trường; không mặc định các CVAT local đồng bộ. |
| Ngày 2–3 | Model → Converter → QC | Chuyển output tracking thật thành track chỉnh sửa được. Kiểm tra frame đầu/giữa/cuối và một ca ra/vào cảnh hoặc che khuất; sửa một track, export, re-import vào task tương ứng và xác nhận phần sửa còn đúng. Không mở rộng nếu gate này chưa đạt. |
| Ngày 4–7 | Cả nhóm, Leader chốt | Sửa mapping/ID/box và kết thúc track, chuẩn bị nhãn tham chiếu và rubric. Ngày 5: một người không viết pipeline tự chạy theo README. Ngày 6: pilot hai nhánh, ghi thời gian và lỗi. Ngày 7: khóa cấu hình, lớp, guideline, quy tắc khớp với nhãn tham chiếu và số clip đánh giá. |
| Ngày 8–11 | QC + Model + Converter + annotator/reviewer | Dùng cấu hình khóa để tạo pre-label và tổ chức hai nhánh trên cùng clip. Thu log, duyệt chung rubric, tổng hợp kết quả và lỗi còn sót; không chỉnh pipeline trên tập đánh giá. |
| Ngày 12–14 | Cả nhóm, Leader nghiệm thu | Đóng gói code/config/môi trường/README, mẫu dữ liệu được phép chia sẻ kèm manifest, nhãn tự động/sửa/duyệt, bảng đo, báo cáo, slide và video demo dự phòng. Diễn tập trên máy demo. |

## Hợp đồng Model → Converter

`sequence_id, frame_index, track_id, class, x1, y1, x2, y2, confidence`

- Index từ 0; lưu mapping sang frame gốc và frame CVAT. Box dùng pixel ảnh gốc; ghi kích thước gốc và schema lớp. ID chỉ có nghĩa trong một sequence; reset tracker khi đổi sequence. Không suy ra occlusion từ output detector.
- Giữ nguyên pre-label để đối chiếu. Tách bản sửa và bản duyệt, ghi clip/giai đoạn/người làm/phiên bản. CVAT local trao đổi bằng file và cần kiểm tra import/export trên máy demo.

## Benchmark và quyết định còn mở

- Mục tiêu dữ liệu theo PDF §2: 2 đoạn phát triển và 4 đoạn đánh giá riêng, ưu tiên khác sequence nguồn; nếu thiếu thời gian và mentor đồng ý, giữ 2 đoạn đánh giá (dễ/khó), cả hai đều chạy hai nhánh. Không dùng kickoff làm đánh giá cuối.
- Cùng clip, lớp, guideline, rubric cho manual và assisted. Hai người khác nhau làm hai nhánh của một clip, đổi vai qua clip khác; người làm manual không xem pre-label. Reviewer không biết nhánh nếu tổ chức được.
- Đo số lần vẽ lại mỗi chuỗi, ID switch, phút lao động mỗi chuỗi (thao tác, import nếu có, review, làm lại) và chất lượng cuối. Tách thời gian máy/chờ; chưa đo ghi `N/A`. Mục tiêu giảm 20–30% là kỳ vọng thử nghiệm, không phải kết quả hoặc ngưỡng đạt. Quy tắc chi tiết và trường log: PDF tr. 8.
- Trước benchmark: xác nhận phạm vi lớp, quy tắc vật thể nhỏ, ca đổi lớp, cách đối chiếu nhãn tham chiếu (kể cả quy tắc vẽ phần nhìn thấy), và phương thức nộp. Không tự chuyển `train` hoặc lớp mở rộng vào phạm vi đo.

**Nguồn:** PDF v1.1 tr. 1 (mục tiêu/phạm vi), tr. 2–5 (môi trường/dữ liệu/hợp đồng/bàn giao), tr. 6–7 (mốc), tr. 8–9 (đo/nghiệm thu); guideline v0.3 §§1–4 và ghi chú cho H.
