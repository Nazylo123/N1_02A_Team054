# Chạy mẫu YOLO + ByteTrack

Dùng clip kickoff 60 ảnh, chỉ lớp `car`. Giải nén ZIP ngoài rồi ZIP ảnh bên trong vào một thư mục; giữ nguyên JPEG và CSV manifest. Script đọc thứ tự từ CSV, không dùng thứ tự liệt kê thư mục. `frame_index` 0–59 tương ứng ảnh gốc 11–70.

Từ gốc repo, dùng Python 3.12 với Ultralytics, PyTorch, OpenCV và `lap`. Lần thử dùng Ultralytics 8.4.215, Torch 2.5.1+cu124, OpenCV 5.0.0 và lap 0.5.14. Dùng weights phát hiện `yolo26n.pt` cục bộ, không cần CVAT ở bước này.

```bash
python -m src.track --manifest <frames.csv> --images <thu_muc_anh> --weights <yolo26n.pt> --device cpu --out runs/kickoff-car-v1
python -m unittest discover -s tests -v
```

Dùng tên thư mục đầu ra mới cho lần chạy tiếp theo; script không ghi đè run cũ. Lần thử trên máy Hoà dùng Python Ubuntu WSL ở `/mnt/d/YOLO-local/.venv/bin/python`; `lap` cài riêng dưới `.venv/tracker-deps` và được thêm vào `PYTHONPATH`, không đổi môi trường YOLO dùng chung.

| File | Nội dung |
|---|---|
| `tracking.csv` | Box theo pixel ảnh gốc, ID theo clip, confidence. Đây là dữ liệu cho converter, không nhập thẳng vào CVAT. |
| `frames.csv` | Mapping index → tên ảnh, frame gốc và metadata. |
| `bytetrack.yaml` | Bản cấu hình tracker đã dùng. |
| `run.json` | Phiên bản, cấu hình inference, thời gian và số dòng đầu ra. |

Lần thử trên CPU xử lý 60/60 frame, xuất 353 dòng và 14 ID, khoảng 54,3 giây cho vòng đọc ảnh, chạy model và ghi kết quả. Kiểm tra cấu trúc CSV đã qua: không trùng cặp frame–ID, chỉ `car`, tọa độ trong ảnh và confidence hợp lệ. Chưa xác nhận chất lượng box hay ID bằng mắt. Gửi CSV và manifest cho người làm converter; sau đó Gang kiểm thử file track CVAT trên task cùng thứ tự ảnh.
