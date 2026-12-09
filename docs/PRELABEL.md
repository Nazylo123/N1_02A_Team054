# CVAT prelabel — pilot local

`src.prelabel` lấy ảnh gốc theo thứ tự của job CVAT, chạy YOLO + ByteTrack (`car`, `imgsz=640`, `conf=0.10`), chuyển ID thành track CVAT và thêm qua API. Không dùng XML; không thay nhãn hiện có, không đổi người được giao hay trạng thái job. Một frame hụt box được đánh dấu `outside` để CVAT không tự nội suy box xuyên qua chỗ hụt.

## Thử bằng một job riêng

1. Tạo task thử trong CVAT local bằng 60 JPEG kickoff gốc, theo đúng thứ tự. Thêm nhãn `car`; chọn job thử trống, ở stage `Annotation`, chưa có ai sửa. Không dùng Job 28 đã có kết quả sửa tay.
2. Trong CVAT, mở hồ sơ → Security, tạo Personal Access Token có quyền ghi, thời hạn ngắn. Trong terminal Ubuntu WSL, nhập token trực tiếp qua prompt ẩn; không gửi qua chat, không đưa vào Git hay URL.
3. Từ gốc repo trong Ubuntu WSL:

```bash
read -rsp 'CVAT access token: ' CVAT_ACCESS_TOKEN; printf '\n'
export CVAT_ACCESS_TOKEN
read -rp 'ID job thử: ' JOB_ID
PYTHONPATH=.:.venv/tracker-deps /mnt/d/YOLO-local/.venv/bin/python -m src.prelabel \
  --weights /mnt/d/YOLO-local/YOLO26/yolo26m.pt --allow-job "$JOB_ID" --job-id "$JOB_ID"
unset CVAT_ACCESS_TOKEN
```

`written: true` nghĩa là script đã đọc lại track qua API và đối chiếu nhãn, frame, `outside` và tọa độ. Sau đó mở đúng job trong UI để kiểm tra track hiển thị và chỉnh được. Nếu lệnh lỗi lúc ghi hoặc đọc lại, kiểm tra job trước khi chạy lại; không tự retry một lần ghi chưa rõ kết quả. Chỉ dùng một tiến trình và không chỉnh song song trên job thử khi đang chạy prelabel.

## Gọi từ phần giao diện sau này

Dùng cùng lệnh với `--serve 8765` thay cho `--job-id ...`; đặt `PRELABEL_SERVICE_KEY` riêng (ít nhất 24 ký tự) trong môi trường của tiến trình. `GET /health` kiểm tra tiến trình; `POST /prelabel` nhận JSON `{"job_id": 31}` và header `Authorization: Bearer <service-key>`, chờ tới khi job đã chạy xong. ID trong ví dụ không phải job đã được kiểm chứng. Khóa dịch vụ khác token CVAT; không nhúng token CVAT vào extension hoặc trang web. Server chỉ bind `127.0.0.1`, xử lý tuần tự, không mở ra mạng. Bản pilot chỉ hỗ trợ job annotation 2D có 1–120 frame liên tiếp, kích thước đồng nhất; chưa hỗ trợ frame step, frame bị xóa hay job QC đặc biệt.
