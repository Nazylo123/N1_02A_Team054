# Web giao việc & QC — Team054

Web tĩnh thuần (`web/`, không build step, deploy lên Cloudflare Pages) kết nối **Supabase BaaS** (Auth + PostgreSQL RLS + 2 Private Storage buckets).

## 1. Tính năng chính
- **3 vai trò (`lead`, `qc`, `member`):**
  - **Lead:** Đóng gói & giao `source.zip` (AI-assisted hoặc Manual), xem Job List, lọc theo trạng thái/nhánh/member, **đổi người nhận (Reassign)**, hủy việc, duyệt dự phòng, **xuất CSV báo cáo**.
  - **QC:** Xem Job List & kết quả Auto-QC, tải gói gốc & bản nộp, nhập thời gian QC + ghi chú để **Duyệt đạt (`approved`)** hoặc **Yêu cầu sửa lại (`changes_requested`)**.
  - **Member:** Chỉ thấy việc của mình, tải `source.zip`, nộp/nộp lại `.xml`/`.zip` (tự động chạy **Auto-QC kỹ thuật** trước khi gửi) kèm thời gian làm (phút), xem ghi chú sửa từ QC.
- **Giữ phiên đăng nhập qua F5** (`localStorage` + tự động làm mới `refresh_token`) và thanh tiến độ upload/download (`%` + MB).
- **Auto-QC kỹ thuật (trên trình duyệt):** Chặn nộp nếu XML lỗi/rỗng 0 track/sai nhãn/sai tọa độ; cảnh báo mềm nếu có track ngắn (≤ 2 keyframe) hoặc nhảy khoảng dài thiếu `outside="1"`.

## 2. Chạy Demo cục bộ (chưa cần Supabase)
Từ gốc repo:
```powershell
python -m http.server 8768 --bind 127.0.0.1 --directory web
```
Mở `http://127.0.0.1:8768`. Khi `web/config.mjs` để trống, Web tự bật chế độ Demo với 4 vai (Lead Đức, QC Giang, Member Văn, Member Hoà) để thử toàn bộ luồng bao gồm kiểm tra gói ZIP và Auto-QC trên file XML/ZIP thật.

## 3. Đóng gói `source.zip` cho Lead
Dùng `src/pack_bundle.py` (không khóa cứng `memberId` nên có thể đổi người nhận tự do trên Web):
```powershell
# Nhánh AI-assisted (có prelabel)
python -m src.pack_bundle `
  --images runs/bench/clip05/images `
  --manifest runs/bench/clip05/frames.csv `
  --labels configs/cvat_labels_car.json `
  --xml annotations/prelabel/clip05_prelabel_m640.xml `
  --assignment-id clip05-ai `
  --clip-name clip05 `
  --out runs/extension-pilot/clip05-ai-source.zip

# Nhánh Manual (bỏ tham số --xml)
python -m src.pack_bundle `
  --images runs/bench/clip03/images `
  --manifest runs/bench/clip03/frames.csv `
  --labels configs/cvat_labels_car.json `
  --assignment-id clip03-manual `
  --clip-name clip03 `
  --out runs/extension-pilot/clip03-manual-source.zip
```

## 4. Cấu hình bản dùng chung (Supabase + Cloudflare Pages)
1. Tạo project Supabase mới, chạy [supabase/schema.sql](../supabase/schema.sql) trong SQL Editor.
2. Tắt self-signup trong Supabase Auth, tạo tài khoản cho từng thành viên và chèn bản ghi tương ứng vào `public.profiles` với `role` là `lead`, `qc`, hoặc `member`.
3. Điền `supabaseUrl` và `supabasePublishableKey` vào [web/config.mjs](../web/config.mjs). **Không** điền `service_role` key hay mật khẩu CVAT.
4. Kiểm thử phân quyền RLS trên project Supabase hosted với 1 Lead, 1 QC, 2 Member (Member B không đọc được job hoặc file Storage của Member A).
5. Deploy **chỉ thư mục `web/`** lên Cloudflare Pages (static site, không build command). Không deploy `runs/`, `weights/`, hay dữ liệu ảnh.

Giới hạn Supabase Free: gói `source.zip` ≤ 50 MB, file nộp ≤ 10 MB.
