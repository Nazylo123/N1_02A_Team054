# Bàn giao model/tracker — N1-02A Team 054

**Việc đầu tiên:** tái lập YOLO26m 640 + ByteTrack trên `clip01`, rồi tìm nguyên nhân ID 35 bám nhầm xe. Chưa train mặc định. Người phụ trách model làm trên `feat/model-quality`; Hoà làm web/extension trên `feat/web-extension`. Không tự sửa web, CVAT job thật hay hợp nhất vào `main`. Giữ giao diện CSV của model để nhánh web/extension có thể phát triển độc lập.

## 1. Cần nhận gì?

- **Từ Git:** guide này, `.gitignore`, `docs/PLAN.md`, `src/track.py`, `configs/bytetrack-baseline.yaml`, `tools/prepare_mot_dev.py`, và các test. `annotation/biuphay.zip` đã được theo dõi trong commit `b6eec97`; đó là nhãn QC kickoff Job 26, **không phải nhãn cho clip01**. Chỉ dùng tham chiếu kickoff sau khi đối chiếu tên ảnh theo thứ tự của Job 26.
- **Qua kênh riêng được phép:** ZIP nguồn `N1-02A_BDD100K_MOT_500frames.zip`, SHA-256 `71d133f2775d828697d04b7e87808489aaf6527fff88050ee82556de517c9a6e`; guideline `N1-02A_Guideline_gan_nhan_v0.3.md` nếu cần QC nhãn. Để đối chiếu ca cũ nhanh, có thể gửi riêng `runs/c04a-clip01/m640-detector-only.csv`, thư mục `m640-bytetrack/`, `b2-buffer00/`, `b2-buffer02/`, và MP4 `b2-buffer30-vs-0.mp4`; đây là bằng chứng tùy chọn, không phải điều kiện để chạy baseline. Không gửi token hoặc `.env`.
- Không commit ZIP ảnh, weights `.pt`, `runs/`, cache Python, môi trường hoặc `docs/HANDOFF.md` (handoff local của Hoà). Không đưa dữ liệu lên AI/cloud nếu chưa được phép. Agent có thể đọc guide và chạy script trong workspace mà không cần dán ảnh hay token vào chat.

## 2. Cài môi trường và tải đúng weights

Môi trường đã chạy: Python 3.12, Ultralytics `8.4.215`, PyTorch `2.5.1+cu124` + torchvision `0.20.1+cu124`, OpenCV `5.0.0`, `lap 0.5.14`. Lệnh dưới dùng **Bash trên Ubuntu/WSL**, tại gốc repo, cho GPU NVIDIA tương thích. Nếu dùng máy/OS khác, chọn bộ PyTorch phù hợp rồi ghi lại phiên bản; không dùng nguyên đường dẫn máy Hoà. CPU chạy pilot được bằng `--device cpu`, không dùng thời gian CPU để so với log GPU. FFmpeg/ffprobe chỉ cần nếu dựng MP4.

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install torch==2.5.1 torchvision==0.20.1 --index-url https://download.pytorch.org/whl/cu124
python -m pip install ultralytics==8.4.215 lap==0.5.14
python -m pip check
python -c 'import cv2, lap, torch, ultralytics; print(cv2.__version__, lap.__version__, torch.__version__, ultralytics.__version__, torch.cuda.is_available())'
python -m unittest discover -s tests -p test_tracking.py -v
mkdir -p weights
curl -fL https://github.com/ultralytics/assets/releases/download/v8.4.0/yolo26m.pt -o weights/yolo26m.pt
printf '%s  %s\n' 401cea9ab23ad19246ff7744859816bc599f350e93c9dd30367b6f0a0745d0b7 weights/yolo26m.pt | sha256sum -c -
```

Chỉ nạp weights sau khi hash khớp. Download chính thức đã được đối chiếu byte với bản máy Hoà. Các lệnh cài sạch là hướng dẫn; không coi máy bạn đã cài xong nếu `pip check` hoặc kiểm tra CUDA chưa qua.

## 3. Tái lập baseline và chẩn đoán

Chép ZIP nguồn vào `data/raw/`. Chỉ giải nén `clip01`, `clip04` khi đến lượt; giữ nguyên `clip03`, `clip05` cho đánh giá và `clip02` dự phòng. Script phát triển kiểm tra 100 ảnh theo manifest, thứ tự và hash; `frame_index` 0–99 tương ứng frame gốc 11–110, 5 FPS.

```bash
sha256sum data/raw/N1-02A_BDD100K_MOT_500frames.zip
python tools/prepare_mot_dev.py --zip data/raw/N1-02A_BDD100K_MOT_500frames.zip --clip clip01 --out runs/model-quality/clip01
python -m src.track --manifest runs/model-quality/clip01/frames.csv --images runs/model-quality/clip01/images --weights weights/yolo26m.pt --tracker configs/bytetrack-baseline.yaml --imgsz 640 --device 0 --out runs/model-quality/clip01-m640-baseline
```

Run tạo `frames.csv`, `tracking.csv`, `bytetrack.yaml`, `run.json`; không ghi đè thư mục cũ. Scope `car`, `conf=0.10`; baseline máy Hoà xử lý 100 frame, 704 box có ID, 56 ID khác nhau. Một lần kiểm tra lại bằng lệnh mới cho cùng số liệu. Đây là chỉ dấu tái lập, **không phải điểm accuracy**; báo chênh theo môi trường thay vì ép trùng số.

1. Xem frame gốc **44–54**. Người xem báo ID 84 ở baseline có thể nhảy từ van trắng sang xe đen sau khoảng trống 49–51; ID 35 có thể bám nhầm xe trắng trong 1–2 frame, chưa chốt frame nào. So ảnh gốc, box detector-only và track trên đúng frame. Box đúng có sẵn nhưng ID gán nhầm → ưu tiên tracker. Xe còn nhìn rõ mà detector-only thiếu/sai box → thử detector. Không coi số ID giữa hai lượt là danh tính cố định.
2. **Đã thử `track_buffer=2` và `0`:** với cùng 1.469 box detector, `2` giữ hiện tượng ghép cũ dưới ID 85; `0` không xuất box tương ứng ở frame 52–53, không phải đã giữ đúng track. Box ID 35 ở 44–52 không đổi. Không chọn `0` làm mặc định.
3. Nếu ảnh và box xác nhận ID 35 ghép nhầm khi track còn hoạt động, thử **một giá trị `match_thresh` chặt hơn**, ví dụ `0.8 → 0.7`, chỉ như một thử nghiệm; giữ `track_buffer=30`. Chép baseline YAML sang bản thử, đổi duy nhất dòng đó, chạy lại cùng input với `--tracker` trỏ YAML mới. Giữ output riêng. Nếu tái sử dụng detections để chạy nhanh, phải replay baseline khớp ID, box và score trước khi so. So cả ghép nhầm, track đứt và box đúng bị mất; không kết luận dựa vào tổng số box hay chỉ một xe.
4. Nếu lỗi nằm ở YOLO, so M `--imgsz 640` với `--imgsz 960`, chỉ đổi kích thước. Ngưỡng detector `0.10` hiện nằm trong `src/track.py`; nếu cần thử ngưỡng, thêm cờ CLI giữ mặc định cũ, rồi thử riêng, không đổi cùng tracker/kích thước. Chạy lại baseline và ứng viên trên **clip04** trước khi đề xuất khóa cấu hình. Nếu chưa có nhãn tham chiếu, chỉ báo kết quả rà mẫu, không coi đó là điểm toàn clip. Chỉ hỏi QC vài đoạn còn mơ hồ; không yêu cầu gán lại cả 500 ảnh.

## 4. Chỉ fine-tune nếu xác nhận lỗi detector lặp lại và mentor đồng ý

- Ưu tiên đối chiếu nhãn BDD100K MOT nếu nhóm có quyền dùng, khớp sequence/frame/lớp và quy tắc box theo guideline; không coi nhãn tải về mặc nhiên khớp. Nếu phải gán mới, chọn đúng kiểu lỗi (xe nhỏ, che khuất một phần, ánh sáng khó), dùng prelabel để giảm công nhưng phải sửa cả **xe bỏ sót**. Dùng train/val riêng đã QC, tách theo **nguồn clip**. ZIP 500 frame không chứa nhãn chuẩn; không lấy kickoff, `clip03` hoặc `clip05` đi train, không dùng prediction thô làm ground truth.
- Chuẩn bị dataset detection YOLO `images/{train,val}` và `labels/{train,val}`: `.txt` khớp tên ảnh, `class x_center y_center width height` chuẩn hóa 0–1, tên lớp `0: car`, không ghi track ID vào dòng nhãn detector. Kiểm tra toàn bộ ảnh có trạng thái nhãn rõ ràng (kể cả ảnh không có xe), không trùng sequence giữa split và `dataset.yaml` trỏ đúng dữ liệu. Nếu asset có ảnh nhưng chưa có nhãn được duyệt, dừng ở đây.

  Mẫu `data/train_car/dataset.yaml` (thay đường dẫn tuyệt đối theo máy):

  ```yaml
  path: /absolute/path/to/N1_02A_Team054/data/train_car
  train: images/train
  val: images/val
  names:
    0: car
  ```
- Sau khi đủ điều kiện, chạy thử **2 epoch, batch nhỏ** để kiểm tra VRAM và thời gian/epoch; đây là smoke test, không phải công thức tối ưu. Nếu thiếu VRAM mới xem GPU khác/Colab khi được phép đưa dữ liệu lên cloud. Không suy thời gian train từ thời gian inference. Dùng lệnh minh họa dưới sau khi `data/train_car/dataset.yaml` đã sẵn sàng; chưa chạy lệnh train này trên dữ liệu dự án.

```bash
yolo detect train model=weights/yolo26m.pt data=data/train_car/dataset.yaml imgsz=640 epochs=2 batch=1 workers=2 device=0 seed=42 project=runs/model-quality name=m-car-smoke
```

- Giữ M gốc; dùng val chọn `best.pt`. M fine-tune một lớp có thể mang `car=0`, không hardcode COCO `car=2`; `src.track` lấy ID theo `model.names`. So pretrained và fine-tuned với cùng evaluator và scope `car` (ánh xạ theo tên nếu class index khác); báo precision/recall, mAP và ví dụ lỗi box. Để so tracking, cố định cùng tracker/ngưỡng và dùng tham chiếu có ID. Chỉ dùng `clip03`/`clip05` sau khi khóa phương án và xác nhận có nhãn phù hợp; không tuning lại trên đó.

## 5. Kết quả trả lại nhóm sau khi thử model

Đưa code, cấu hình đã chọn, test và báo cáo ngắn vào nhánh model; giữ artifacts nặng ngoài Git. Báo clip/frame, version/weights hash, thay đổi duy nhất mỗi lượt, số liệu có nhãn tham chiếu hay chỉ rà mẫu, thời gian thực tế và lý do chọn/giữ baseline. Gửi MP4 đồng bộ trước/sau, CSV dự đoán và manifest qua kênh được phép; nếu có checkpoint mới thì kèm SHA-256. CSV giữ nguyên cột `sequence_id,frame_index,track_id,class,x1,y1,x2,y2,confidence`. Hoà chỉ tích hợp cấu hình hoặc weights sau khi đã xem kết quả. Không ghi đè CVAT Job 26/28; không tuyên bố đã cải thiện nếu chưa có đối chiếu phù hợp.

### Prompt chuyển tiếp cho Antigravity

> Đọc `docs/MODEL_QUALITY_HANDOFF.md` và `docs/PLAN.md` trong repo N1-02A Team 054. Làm trên nhánh `feat/model-quality`. Dùng ZIP dữ liệu local và đúng weights/hash để tái lập baseline M 640 + ByteTrack. Ưu tiên ca ID 35 và ID 84 trên clip01, làm thử từng biến, xuất video/CSV trước–sau và kiểm tra ứng viên trên clip04. Không chỉnh trên clip03/05, không đụng web/extension, không tự upload dữ liệu hoặc commit weights. Chỉ fine-tune khi có lỗi detector đã xác nhận, mentor đồng ý và có train/val đã QC. Nếu chưa đủ, báo blocker, không tự dùng nhãn máy làm chuẩn.
