# DUBAOSANBAY Physics V3.1 — 45 điểm
Ngày 26/12/2026. Công thức bán thực nghiệm, không phải MOS hiệu chuẩn 45 trạm.
Không đọc sản phẩm SANBAY, không cần METAR trực tuyến. Mỗi mã có Profile
(extinction, drainage, moist advection, LCL, wind mixing) và Regime (shelter,
season, wind-from sectors) trong airport_physics.py / expansion_profiles.py /
site_profiles.py. Các hệ số đó là tiên nghiệm định tính, không phải DEM đo được.

## Cấu trúc vật lý
- T, Td, RH: thêm phần dư lạnh tối đa 0,60°C theo độ che chắn, góc mặt trời,
  trời ít mây, gió yếu, xu thế lạnh ở các thời điểm liền nhau hoặc nhiệt độ
  da đất thấp. Giữ điểm sương, giới hạn Td<=T, tính lại RH theo áp suất hơi
  bão hòa Magnus khi hiệu chỉnh nhiệt. Không áp thêm suất giảm nhiệt theo
  độ cao vì API đã downscale. Không tự tạo giá trị nếu trường gốc thiếu.
- Tầm nhìn: giữ cơ sở MOR = -ln(0.05)/beta từ V3; các cơ chế sương bức xạ,
  mù ẩm, bình lưu và mưa phùn là các thành phần chồng lấn (max, không cộng
  hai lần). Trong mưa phùn yếu với độ bão hòa thấp và vis gốc tốt, giảm một
  phần hiệu chỉnh extinction thay vì coi mưa là sương mù. Giữ nguyên V3
  VVTX do hồ sơ hồi cứu METAR có giới hạn; không nâng tầm nhìn gốc dưới
  5000m. Không diễn giải chỉ số là xác suất đã hiệu chuẩn.
- Mây: LCL xấp xỉ 122(T-Td) m AGL. Phối hợp LCL đã hiệu chỉnh nhiệt với
  lớp thấp và RH850, áp hệ số LCL khác nhau tại mỗi điểm. Giảm bề dày thấp
  chỉ khi lớp ổn định, yếu CAPE và ít mây giữa/cao; giữ envelope khi có
  đối lưu hoặc nhiều tầng. Chân/đỉnh/trần ước lượng không là quan trắc,
  không suy ra BKN/OVC/VV chính thức từ phần trăm mây. Không ép mọi trận
  mưa xuống chân mây 50–150m trong bước bổ sung.
- Gió: giảm phần tốc độ gió 10m tối đa 12% trong lớp ổn định về đêm,
  theo shelter, trời quang/cooling, gió/giật. Giữ hướng và tín hiệu gió
  giật gốc (bảo đảm gust>=speed), không suy ra hướng đường cất hạ cánh.
- Mưa: chỉ hiệu chỉnh mưa vết <0,35 mm khi cột khí dưới mây khô và không
  có mã giáng thủy gốc; không tạo mưa, không giảm mưa vừa/nặng hoặc mã
  mưa gốc. Các tín hiệu mưa/dông địa phương được đưa vào log-odds có
  giới hạn, theo cột ẩm, lực nâng, CAPE, gió ẩm/khô, mùa và địa hình;
  thay cho hệ số mùa cố định, không nhân lặp lại. Không xóa mã dông NWP.
- Hiện tượng: chỉ gọi sương mù/mù ẩm theo ngưỡng tầm nhìn và độ bão hòa
  nhất quán; phân biệt mã mô hình và hiện tượng suy luận. Không tự suy
  ra HZ do không có aerosol. Giữ khí áp, hướng gió, lượng mây và hồ sơ
  mực đẳng áp từ DATA.

Tài liệu định hướng: WMO No. 782 (2022), CAA CAP 746 (2023), LCL 120–125
m/K (Smoke Management Guide 2001, Stull 2000); tài liệu API Open-Meteo.
Các hệ số phần dư ở trên là giả thuyết giới hạn, không phải hằng số vật lý.

## Kiểm chứng
- 45/45 điểm tính được; 10.798 giờ hợp lệ / 10.800 giờ nguồn; Pleiku và
  Chu Lai mỗi điểm có một giờ không đạt QC, không nội suy.
- Hồi cứu VVTX: 903 cặp theo lead (0,48h], trùng hoàn toàn tầm nhìn V3;
  MAE với vis chặn 10 km là 1225,1 m ở cả hai. Đây là hồi cứu cùng hồ sơ,
  không phải dữ liệu độc lập hoặc bằng chứng tăng độ chính xác.
- Kiểm thử phần mềm: 35 bài kiểm thử core và bộ smoke Streamlit trong CI.
- Không có quan trắc độc lập cho những điểm khác; chưa thể khẳng định
  tăng độ chính xác dự báo nhiệt, mưa, chân/đỉnh/trần mây hoặc dông.
- Chỉ dùng dự báo nghiên cứu, không thay thế METAR/TAF và quyết định
  an toàn hàng không.
