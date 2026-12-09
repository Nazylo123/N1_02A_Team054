# Extension Team054 — CVAT Workflow Bridge (v0.2)

Chrome/Edge Extension (MV3) nhúng trực tiếp một bảng điều khiển nổi (**Team054 · CVAT**) ngay trong trang CVAT local (`http://localhost:8080/*`).

- **Không cần mật khẩu hay PAT CVAT:** Extension chạy cùng origin với tab CVAT local và tự sử dụng phiên đăng nhập + `csrftoken` của trình duyệt.
- **Không cần gắn key Supabase trong Extension:** Dùng chung 1 bản đóng gói cho mọi thành viên (Phương án B1).
- **Chống tạo trùng & không ghi đè:** Kiểm tra tên Task chính xác (`Team054 | <assignmentId>`) trước khi tạo mới; nếu đã tồn tại thì chỉ mở lại Job cũ.

## 1. Cài đặt trên máy thành viên
1. Mở `chrome://extensions` hoặc `edge://extensions`.
2. Bật **Developer mode** (Chế độ dành cho nhà phát triển).
3. Chọn **Load unpacked** (Tải tiện ích đã giải nén) và trỏ tới thư mục `extension/` (hoặc giải nén file `team054-extension.zip`).

## 2. Luồng sử dụng cho Member
1. Đăng nhập Web Team054 → tải gói `source.zip` của việc được giao.
2. Mở `http://localhost:8080` và đăng nhập tài khoản CVAT local như bình thường.
3. Bấm nút **Team054 · CVAT** ở góc phải dưới màn hình CVAT → tab **Nhận & Xuất việc**.
4. Chọn file `source.zip` → kiểm tra xem trước (số ảnh, lớp nhãn, số track prelabel) → bấm **Tạo Task & Nạp tự động**.
   - Extension tự tạo Task đúng schema nhãn, tải toàn bộ ảnh theo đúng thứ tự, đối chiếu frame & job trống, nhập `prelabel.xml` (nếu là nhánh AI-assisted) và đọc lại xác minh số track.
5. Bấm **Mở Job ngay** để chỉnh track trên CVAT.
6. Khi sửa xong, bấm **Save (`Ctrl+S`)** trong CVAT → mở bảng **Team054 · CVAT** → bấm **Xuất XML & Chạy Auto-QC** để tải file `task-X-job-Y-corrected.xml` về máy và nộp lên Web.

## 3. Luồng sử dụng cho QC (Soi bài trên CVAT)
1. Tải cả `source.zip` và file nộp của Member từ Web Team054.
2. Mở bảng **Team054 · CVAT** trên CVAT local → chuyển sang tab **Soi bài (QC)**.
3. Chọn `source.zip` và bản nộp của Member → bấm **Tạo Task QC & Nạp bản nộp**. Extension tạo một task `[QC]` tách biệt (không chạm task Member) và mở thẳng Job để kiểm tra bằng mắt.

## 4. Phương án dự phòng bằng CLI Python
Nếu cần nạp gói qua dòng lệnh (không dùng trình duyệt):
```powershell
& .\.venv\receive-sdk\Scripts\python.exe -m src.receive_bundle <duong-dan-source.zip> --apply
```
*(Nếu chưa có biến `CVAT_ACCESS_TOKEN`, script hỏi PAT qua prompt ẩn.)*

## 5. Kiểm thử tự động
```powershell
node --test tests/test_web_and_qc.mjs
python -m unittest discover -s tests -v
```
