# DUBAOSANBAY V4.0 — kiểm chứng ứng viên Local Microclimate Physics
Ngày 01/01/2027, UTC+7. **Không phát hành V4.0 làm phiên bản mặc định.**
Base main: `92eec9ab6a6bde67847926caeccd5b1dfd365505`.

## 1. Dữ liệu địa phương
DATA branch `v40-local-geography` chạy GitHub Actions #53101120328 thành công. Bộ dữ liệu địa lý commit `dfd998a5fd648e18c92863720c5d87b29b134f7c`, blob `30c41541ed60ae91906d5ccefe561372781b718e`, đã đối chiếu Git hash với file dùng ở DUBAO.

- 45 hồ sơ, 44 điểm có cả raster DSM và lớp phủ đất. Chữ Thập thiếu raster: trường giữ null.
- 737 vị trí lấy mẫu mỗi điểm: 17 điểm trung tâm, 16 hướng × 9 bán kính × 5 góc phụ, 0,5–35 km, dùng điểm raster nearest-neighbor khoảng 90–120 m. Đây là tỷ lệ mẫu, không phải phần trăm diện tích chính xác; DSM gồm vật thể bề mặt, không phải cao độ sân bay đã khảo sát.
- Water/trees/built/open/wet và chênh DSM phân vị 90 được tính theo từng hướng gió, không gán một số cố định theo mã. WorldCover là năm 2021; thay đổi sử dụng đất sau đó chưa chắc phản ánh. Không suy xây dựng thành nồng độ PM hoặc chiều cao nhà.
- Mô hình lịch sử có SST/PBL ở một số điểm; CAMS chưa có trong các bản raw được kiểm tra. DATA collector PBL + PM của tất cả điểm mới ở chế độ tùy chọn, mặc định tắt, đã qua 2 kiểm thử fixture. Không có METAR thời gian thực.

## 2. Kiểm tra cửa sổ 24h quá khứ + 10 ngày về sau
45/45 site, 11.880 giờ gốc, **11.876 giờ tính được**, 4 thiếu trường core Hòa Lạc bị loại, không tự điền. 11.503 giờ có mẫu địa lý theo hướng gió; 4.605 giờ có SST phù hợp; 5.736 giờ có PBL từ DATA, 0 giờ PM. Không có đỉnh số thấp hơn chân số, tất cả lượng mưa mm giữ nguyên DATA, raw <1 km vẫn <1 km. Không phải bằng chứng accuracy vì đây là dự báo chưa quan trắc.

Trong cửa sổ 72h từ 13:00 01/01/2027, 3.240 giờ-điểm: số giờ primary <3 km giảm từ 86 (V3.8.1) xuống 27, so với 39 gốc; kịch bản thấp vẫn giữ ít nhất bằng mức bảo thủ của V3.8.1. Không diễn giải việc giảm số giờ là tự động chính xác.

## 3. Hồi cứu 985 cặp tầm nhìn ở 9 sân bay
Dùng đúng những cặp dự báo/quan trắc hồi cứu trước đây; chỉ các bản raw đã thu trước giờ hiệu lực. Cắt 10 km vì METAR 9999 là ≥10 km. Đây là tập đã dùng chẩn đoán, **không phải holdout độc lập**. Số thấp rất hiếm ở nhiều sân bay.

| Mã | n | MAE V3.8.1 (m) | MAE V4.0 (m) | H/F/M dưới 3km V3.8.1 → V4.0 |
|---|---:|---:|---:|---|
| VVCA | 381 | 2430 | 1563 | 6/70/9 → 6/35/9 |
| VVPB | 112 | 2336 | 2021 | 2/25/2 → 2/19/2 |
| VVTX | 204 | 1924 | 1621 | 8/21/16 → 8/20/16 |
| VVDN | 48 | 3668 | 3201 | 0/6/0 → 0/9/0 |
| VVCR | 48 | 394 | 56 | 0/0/0 → 0/0/0 |
| VVCT | 48 | 1082 | 673 | 0/1/0 → 0/1/0 |
| VVTS | 48 | 1190 | 428 | 0/3/0 → 0/0/0 |
| VVCI | 48 | 0 | 0 | 0/0/0 → 0/0/0 |
| VVNB | 48 | 0 | 0 | 0/0/0 → 0/0/0 |

MAE gộp 1913 → 1382 m (giảm 27,7%). Dưới 3 km: 16 hits, 27 misses ở cả hai; báo thấp giả 126 → 84. POD 16/43=37,2% còn thấp. Dưới 1 km: hai hits, 25 false, không miss ở hai bản, chỉ 2 sự kiện thực trong mẫu. Không đủ cải thiện detection và chưa chứng minh được khả năng phát hiện sương mù dày ngoài mẫu. Đà Nẵng tăng 3 cảnh báo giả ngưỡng 3 km dù giảm MAE; cần trường riêng, không ưu tiên GFS vô điều kiện.

## 4. Mây và mưa
| Mã | MAE chân V3.8.1 (m), n | MAE chân V4.0 (m), n | Dải chân V4.0 chứa quan trắc |
|---|---|---|---|
| VVCA | 529, 265 | 592, 237 | 37/55 |
| VVPB | 827, 76 | 994, 55 | 11/52 |
| VVTX | 123, 118 | 120, 115 | 4/17 |

Số cặp chân dạng số khác nhau; MAE không so trực tiếp như cùng mẫu. V4 không cho endpoint số nếu không phân giải được, hạn chế gán độ cao giả. Nhưng Phú Bài và Chu Lai vẫn chưa đủ tốt. METAR không cung cấp đỉnh mây; chưa kiểm định đỉnh bằng dữ liệu độc lập. Lượng mưa không thay; chỉ đổi cách hiển thị điểm mưa về xác suất gốc của mô hình, không tự hiệu chuẩn. Cần mưa giờ trạm/vệ tinh với cùng thời đoạn, không dùng METAR hiện tượng tức thời để đo mm.

## 5. Kiểm thử và yêu cầu phát hành
118 kiểm thử cục bộ về vật lý, hồi quy, dữ liệu thiếu, snapshot và so sánh đạt; môi trường cục bộ không có Streamlit AppTest, CI cần chạy smoke UI riêng. Phiên bản mặc định là V3.8.1; `DUBAOSANBAY_V40_PREVIEW=1` chỉ dành cho môi trường thử nghiệm. Chưa có kiểm định độc lập tại 36 điểm còn lại.
Điều kiện trước khi đổi web chính:
1. CAMS/PBL thực tế cho các nhóm điểm chưa có, vẫn giữ ô thiếu khi hết hạn.
2. Kiểm định holdout theo đợt và hạn dự báo, tăng POD dưới 3/1 km, giảm báo giả, không làm xấu điểm có METAR.
3. Cải thiện chân mây Phú Bài/Chu Lai; kiểm tra dải chân có đủ độ phủ/độ rộng. Đỉnh cần hồ sơ/vệ tinh/radar độc lập.
4. Chưa hiệu chỉnh mm mưa khi không có mưa giờ trạm.
5. Chạy shadow, kiểm tra giao diện và lịch sử, chỉ sau đó chọn release.
Đây là công cụ nghiên cứu dự báo, không thay thông tin khí tượng hàng không chính thức, không dùng đơn độc cho quyết định khai thác.
