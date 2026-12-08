# N1-02A — Hướng dẫn gán nhãn 2D qua nhiều khung hình

**Bản v0.3 · Gửi V và G rà soát và dùng thử.** Đây là bản mới nhất cho clip phát triển, chưa khóa làm tiêu chuẩn benchmark. Trên clip 60 ảnh hiện tại, **chỉ gán `car`**; các loại khác dưới đây là quy tắc dùng khi nhóm mở rộng phạm vi.

**Khung** là hình chữ nhật quanh vật thể. **Track** là các khung của cùng một vật thể qua nhiều ảnh. **ID** là mã dùng để nhận ra vật thể đó trong cùng một clip.

## 1. Gán loại nào?

| Nhãn | Quy tắc |
|---|---|
| `car` | Ô tô con, SUV, taxi, bán tải cabin dân dụng rõ dạng và van chở người **dưới 16 chỗ**. |
| `truck` | Xe tải chở hàng, gồm **xe tải thùng và đầu kéo**, kể cả đầu kéo chưa gắn rơ-moóc. Rơ-moóc tách rời hoặc chưa rõ nên vẽ tách/gộp thì ghi để G chốt. |
| `bus` | Xe chở người **từ 16 chỗ trở lên**, gồm xe đúng 16 chỗ. Nếu không xác định được mẫu xe hoặc số chỗ để phân biệt `bus` với `car`, ghi số ảnh cho G xem, không đoán theo kích thước hay màu sơn. |
| `pedestrian` | Người đi bộ, đứng, chạy hoặc đi bộ dắt xe. Không tính người đang ngồi trên xe hai bánh hay trong ô tô. |
| `motor` | Xe hai bánh **có gắn động cơ** xăng hoặc điện, kể cả xe đạp điện nếu nhận ra có động cơ. Xe tắt máy, đang đỗ hoặc được dắt vẫn là `motor`. Nếu chưa phân biệt được có động cơ hay không, ghi để G xem. |
| `bicycle` | Xe đạp **không gắn động cơ**, kể cả xe dựng hoặc được dắt. Vẽ riêng xe, không lấy người. |
| `rider` | Người đang ngồi trên xe hai bánh, kể cả người ngồi sau, xe đang đứng yên hoặc xe đang được người khác dắt. Mỗi người phân biệt được có một khung và ID riêng. |
| `traffic_sign` | **Mở rộng.** Mỗi tấm biển giao thông nhận ra được là một khung. Chỉ lấy tấm biển, không lấy cột, giá đỡ hay biển quảng cáo. Không bắt buộc đọc được chữ. |
| `traffic_light` | **Mở rộng.** Mỗi cụm đèn giao thông là một khung, gồm vỏ cụm nếu nhìn thấy. Không lấy cột, dây, đèn đường hay đèn xe; không vẽ riêng từng bóng. Không bắt buộc nhận ra màu đèn. |
| `train` | **Dự phòng.** Tàu chạy trên đường ray. Chỉ thêm khi có trong phạm vi và dữ liệu đánh giá. |

**Một người dắt xe, một người ngồi trên xe:** Nếu thấy rõ cả ba, vẽ **3 khung, 3 ID**: người dắt = `pedestrian`; người ngồi = `rider`; xe = `motor` hoặc `bicycle`. Không gộp thành một khung.

## 2. Vẽ khung và giữ ID

- Trong CVAT, chọn **Rectangle → Track**. Bắt đầu ở ảnh đầu tiên nhận ra vật thể và vẽ được. Vẽ sát **phần còn nhìn thấy**, không kéo ra ngoài ảnh, không đoán phần khuất. Không lấy bóng đổ, hình phản chiếu hay hình in. Quy tắc vẽ phần nhìn thấy là của nhóm; G cần kiểm tra tương thích với nhãn tham chiếu trước khi chấm.
- Hai vật thể chồng lên nhau vẫn có hai khung nếu phân biệt được. Hai khung có thể chồng nhau. Xe đang đỗ vẫn gán nếu thuộc loại đang làm và đủ rõ.
- Giữ cùng ID khi theo dõi cùng vật thể. Sau khi vật thể biến mất rồi hiện lại, chỉ dùng ID cũ nếu có căn cứ, chẳng hạn vị trí, đường đi và hình dáng khớp. Nếu chưa chắc, giữ riêng và ghi cho G xem.
- Xem lại các ảnh ở giữa hai khung đã vẽ, nhất là lúc xe đổi hướng, bị che hoặc ra khỏi ảnh. Sửa nếu khung CVAT tự điền bị lệch.
- Người chuyển giữa `rider` và `pedestrian` trong clip: ghi ảnh chuyển trạng thái để G chốt cách ghi nhận cùng một người trước benchmark. Không tự tính đây là lỗi ID của model.

## 3. Phân biệt các tình huống dễ nhầm

| Tình huống | Cách xử lý |
|---|---|
| **Xe bị cắt ở mép ảnh nhưng vẫn nhận ra** | Giữ ID, vẽ sát phần còn thấy đến mép ảnh. **Không bật `Outside` hoặc `Occluded` chỉ vì bị cắt mép.** Nếu đồng thời bị vật khác che một phần, có thể bật `Occluded` vì phần bị che đó. |
| **Xe đi ra hẳn khỏi ảnh** | Bật `Outside` ở **ảnh đầu tiên không còn thấy xe**, không phải ảnh cuối còn thấy. |
| **Cây, xe hoặc vật khác che một phần** | Nếu còn nhận ra và vẽ được, giữ ID, vẽ phần còn thấy và bật `Occluded`. Áp dụng cả cho xe, biển báo và đèn. |
| **Vật thể đã có ID nhưng bị che kín** | Không vẽ khung đoán. Bật `Outside` từ ảnh đầu tiên không còn thấy; kiểm tra lại đoạn giữa để tránh khung ảo. Khi thấy lại, giữ ID cũ nếu chắc là cùng vật thể. |
| **Bị lóa, mờ hoặc quá xa** | Nếu vẫn nhận ra và vẽ được, gán bình thường. Không bật `Occluded` chỉ vì khó nhìn. Nếu chưa nhận ra loại hoặc không vẽ được, ghi số ảnh và lý do cho G; không đoán. |
| **Biển quay lưng về camera** | Nếu chắc chắn là biển giao thông nhờ hình dạng hoặc thấy mặt trước ở ảnh khác của cùng clip, gán `traffic_sign`, chỉ ôm tấm biển và giữ ID nếu đã có. Nếu không chắc, ghi cho G xem. **Quay lưng không phải `Occluded`**; chỉ bật nếu có vật khác thực sự che. |
| **Không đọc được chữ trên biển hoặc không rõ màu đèn** | Nếu vẫn xác định được vật thể là biển/đèn giao thông và vẽ được, gán bình thường. Không đoán chữ hoặc màu và không bật `Occluded` chỉ vì thiếu thông tin đó. |

**Ví dụ mép ảnh:** Ảnh 25 còn thấy nửa xe → giữ ID và vẽ nửa xe trong ảnh. Ảnh 26 xe ra hẳn → bật `Outside` ở ảnh 26.

## 4. Việc của V và G

1. **V:** Gán vài track `car` trên gói kickoff 60 ảnh; xuất một file mẫu để H đối chiếu. Clip này dùng để thử quy trình, **không phải bộ nhãn chuẩn benchmark**.
2. **G:** Kiểm tra khung có ôm đúng phần xe nhìn thấy, một xe có giữ đúng ID và `Outside` có đặt đúng ảnh. Ưu tiên rà ca sát mép, bị lóa và bị che nếu có. Ca không xuất hiện thì ghi **chưa kiểm chứng**, không cần tìm cho đủ trên clip này.
3. **Cả hai:** Ghi ca chưa thống nhất theo mẫu `clip | tên ảnh hoặc số frame | tình huống | cách xử lý đề xuất | quyết định`. Trước benchmark, chốt phạm vi lớp, cách xử lý vật thể quá nhỏ (chưa đặt ngưỡng pixel), ca đổi lớp giữa clip và cách đối chiếu nhãn tham chiếu. Hai nhánh vẽ tay và sửa nhãn máy phải dùng cùng một bản.

## Ghi chú cho H khi mở rộng

- Trong CVAT dùng `motor`; ghi bảng ánh xạ sang `motorcycle` khi đối chiếu BDD100K MOT. Kiểm tra tên lớp trong đúng bộ YOLO đang chạy, không tạo hai nhãn trùng nhau.
- Nếu dùng YOLO học sẵn trên COCO, `person` không tự phân biệt `rider` với `pedestrian`; `stop sign` không đại diện cho mọi biển báo. Đừng giả định model tự gán đủ các lớp của nhóm.
- Biển báo và đèn là phần mở rộng, báo riêng; không gộp vào số ID switch đối chiếu bộ lớp MOT chính thức.

**Nguồn đối chiếu:** BDD100K Label Format (Object Detection / Box Tracking); danh sách lớp COCO của Ultralytics; CVAT Track Mode. Các quy tắc phân lớp theo số chỗ và động cơ nêu trên là quy tắc của nhóm, không mặc định là quy tắc của bộ dữ liệu.
