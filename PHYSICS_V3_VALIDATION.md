# THO-XUAN Physics V3.0 — kiểm định và giới hạn (26/12/2026)

## Công thức và dữ liệu
Chỉ dùng bản NWP gốc đã lưu do SANBAY_DATA cung cấp (Best Match và các
thành viên IFS/ICON/GFS thực sự có); không lấy dự báo thành phẩm SANBAY,
không yêu cầu METAR lúc vận hành. Mỗi sân bay có hồ sơ quang học V2 riêng
và hồ sơ V3 riêng cho mùa, hướng ẩm/khô và độ che chắn. Các hệ số địa hình
là giả thuyết chuyên môn, không phải DEM đo địa hình chi tiết hoặc MOS huấn luyện.
Địa hình, mùa, tốc độ trộn lớp biên, mặt trời, độ hụt điểm sương và mây thấp
được dùng trong mô hình bán thực nghiệm, không phải giải mô hình PBL động lực đầy đủ.

- Tầm nhìn: giữ V2 cho 21 sân bay. Riêng VVTX, giảm phần suy giảm quang học
  dư không chắc chắn khi raw >= 3000 m và không có WMO FG (45/48).
  V3 tính lại V = K/(beta_baseline + alpha*beta_residual),
  alpha = 0.8 + 0.2*ramp(RH,94,99)*(1-ramp(T-Td,0.4,1.5)).
  Giữ ngưỡng gốc trong các ca tầm nhìn thấp; không nâng giá trị raw <5000 m;
  giới hạn không vượt 35000 m. Kịch bản thấp là min(V2,V3), không phải
  khoảng tin cậy thống kê. Hệ số 0.8 chọn từ hồi cứu, không chuyển nguyên sang sân bay khác.
- Trần mây: giữ 22 hồ sơ V2 với LCL, mây thấp, độ bão hòa và dải kịch bản
  BKN/OVC có điều kiện; không tự coi đáy mây là trần, không suy ra VV từ sương.
  Không đổi công thức trung tâm khi chưa có chứng cứ cải thiện. Đường trần thấp
  là kịch bản; khi chưa đủ bằng chứng trả null.
- Gió: V3 giảm tối đa 12% tốc độ raw theo độ che chắn, bóng tối, gió yếu
  và trộn do giật yếu. Không giảm gust gốc, không suy diễn gió trên đường băng.
- Mưa/dông: profile địa phương điều chỉnh prior theo mùa và hướng gió; dữ liệu
  mưa gốc vẫn giữ. Chỉ số 0–100 chưa hiệu chuẩn xác suất.
- Giữ nguyên QC đơn vị, giá trị hữu hạn, giờ trùng/thiếu và fallback đúng giờ.

## Kiểm định hồi cứu VVTX
32 bản DATA gốc lưu trước thời điểm METAR; ghép đúng giờ nguyên theo UTC,
lead >0 và <=48h, 903 cặp / 145 giờ quan trắc khác nhau. Cả dự báo và METAR
được chặn ở 10000 m (9999 ghi >=10000). Nhiều forecast cùng giờ nên các cặp
không độc lập. Dữ liệu METAR người dùng cung cấp tháng 12/2026, không xuất bản
file gốc hoặc dữ liệu riêng. Chỉ báo dưới 3000 m dùng dấu < nghiêm ngặt.

| Phương pháp | MAE (m) | Trúng | Báo giả | Bỏ sót | CSI |
| --- | ---: | ---: | ---: | ---: | ---: |
| NWP gốc | 1542.7 | 0 | 0 | 96 | 0.000 |
| V2 | 1249.7 | 46 | 73 | 50 | 0.272 |
| V3 | 1225.1 | 42 | 59 | 54 | 0.271 |

MAE giảm 2.0% so với V2, báo giả giảm 14 nhưng bỏ sót thêm 4; CSI gần như
không đổi. Trên phần đầu (313 cặp, ngày <=18 theo giờ địa phương của mục
dự báo), V2/V3 MAE 2148.6/2102.1, trúng 5/5, báo giả 42/33, bỏ sót 13/13.
Phần sau (590 cặp) MAE 772.7/759.9, trúng 41/37, báo giả 31/26,
bỏ sót 37/41. Cả hai phần đã xem trong thiết kế, không gọi là tập giữ lại
độc lập. Không có ca quan trắc <1000 m được ghép; không kết luận độ nhạy ngưỡng này.
Các ngưỡng <1000 m vẫn kiểm tra bảo toàn tín hiệu bằng ca tổng hợp.
Không có METAR ghép đủ cho 21 sân bay khác. Không khẳng định độ chính xác tăng
cho 21 sân bay, gió/mưa/dông hoặc trần mây. V2 đã phát hiện nhiều trần thấp
theo kịch bản nhưng báo giả cao (xem PHYSICS_V2_VALIDATION.md); giữ cảnh báo
này thay vì quảng cáo trần chính xác hơn.

## Replay toàn mạng và kiểm thử
Replay bản DATA mới nhất 26/12/2026: 22/22 sân bay chạy, 5278/5280 giờ hợp lệ;
VVPL và VVCA mỗi điểm loại một giờ QC. Kiểm tra tất cả giá trị tầm nhìn,
gió/giật, trần trong dải, phiên bản và đủ hồ sơ; không lỗi tính. Đây là
kiểm thử kỹ thuật, không xác thực dự báo ngoài VVTX. Không sao chép dữ liệu
gốc vào Git. Kiểm thử 23 ca đơn vị/hồi quy (local stubs với Streamlit/requests);
CI chạy lại với dependencies thật và smoke UI. Ứng dụng là công cụ
nghiên cứu, không thay thế bản tin METAR/TAF chính thức.
