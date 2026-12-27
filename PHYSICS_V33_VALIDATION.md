# DUBAOSANBAY V3.3 Marine Physics — 27/12/2026

## Phạm vi và dữ liệu

15 điểm: VVCR VVVD VVVT VVPQ X-THOCHU VVCS X-PHULAM X-THITU X-XUBI
X-BABINH X-VANHKHAN X-CHUTHAP X-TRUONGSA X-THUYENCHAI X-HOALAU.
Tham số địa điểm/LCL giữ từ hồ sơ V3.2 riêng từng điểm; không hiệu chỉnh
tầm nhìn, hiện tượng, nhiệt độ, gió, mưa hay dông của V3.2. 30 điểm còn lại
giữ nguyên toàn bộ các trường dự báo V3.2. Không đọc METAR hoặc sản phẩm SANBAY.

## Công thức và giả thiết

- DATA hiện có 3 tỷ lệ mây, RH2m/850/700, T/Td, P, CAPE và hiện tượng. Không
  có hồ sơ mây/độ cao từng mực. Tỷ lệ phủ là trung bình lưới, không phải
  lượng mây tại trạm; không đủ để tính độ cao mây trung/cao.
- Lớp thấp có tín hiệu từ 20%: sử dụng LCL thô 122*(T-Td) m, hệ số LCL
  tiên nghiệm riêng địa điểm; giữ chân thấp V3.2 có căn cứ khi mây thấp >=35%.
  Không dùng LCL để gán độ cao mây trung/cao.
- Lớp thấp 65% trở lên: kịch bản trần bằng chân. Đưa vào dự báo chính khi
  thấp >=80% hoặc được củng cố bởi giờ liên tục và cấu trúc ẩm tầng trên;
  không cần mưa hoặc bão hòa mặt đất. Không khẳng định BKN/OVC.
- Đỉnh thấp: với tầng 850 hPa khô (RH<=60%) hoặc 700 hPa khô (RH<=55%),
  dùng phương trình độ dày khí quyển z=Rd*Tmean/g*ln(Ps/P) (m AGL gần đúng),
  trung tâm kịch bản base+0.35*(z-base), không vượt 3 km cho lớp thấp.
  Hệ số 0.35 và ngưỡng là tiên nghiệm bán thực nghiệm, **không phải tham số
  huấn luyện hoặc phép đo nghịch nhiệt**. Không ép đỉnh trong mưa rào/dông,
  CAPE>=500 hoặc mưa >=3 mm. Khi không có tầng khô, chỉ giữ ước lượng V3.2
  nếu lớp thấp đơn độc và đỉnh phù hợp nhóm độ cao thấp.
- Nếu có mây trung/cao >=20%: không tự tạo số đỉnh cao nhất bằng tỷ lệ phủ.
  Hiển thị mây trung/cao và đỉnh lớp thấp riêng khi tính được. Đỉnh chưa rõ
  không có nghĩa là không có mây. Sương che khuất không gán tầm nhìn đứng.
- Tương thích DATA mới: các mẫu cloud_cover_p hPa (%) và geopotential_height_p
  hPa (m MSL) từ Best Match cùng giờ/lưới, đổi sang gần đúng AGL bằng độ cao
  lưới. Độ cao tăng đơn điệu và mực phải ở trên mặt đất. Nội suy ngưỡng 20%
  giữa mẫu có/không có mây; chỉ coi lớp đủ dày có thể là trần khi độ phủ
  đạt 65% và phù hợp tín hiệu ba tầng. Không nội suy qua mực thiếu; không
  suy ra đỉnh trên mẫu cuối còn mây. Đỉnh cao nhất cần hồ sơ kín đầy đủ.
  Mây áp suất là ước lượng tham số hóa RH của nhà cung cấp, không phải quan
  trắc hoặc độ cao sân bay chính xác. Số marine làm tròn 100 ft.
- Tham chiếu: https://open-meteo.com/en/docs (Pressure Level Variables);
  https://www.weather.gov/source/zhu/ZHU_Training_Page/clouds/stratus_form_dissipate/Marine_Layer.html

## Đối chứng replay

Cùng các payload DATA đã tải, 45 điểm x 240 giờ dự báo, tổng 10.800 giờ-điểm:
10.798 hợp lệ, 2 thiếu dữ liệu gốc bỏ qua như V3.2. Trong đó 3.599 giờ-điểm
biển và 7.199 giờ-điểm khác. So sánh từng trường: toàn bộ trường ngoài mây
giữ nguyên; 30 điểm đất liền giữ tất cả giá trị dự báo như V3.2. Kiểm tra
thứ tự chân/trần/đỉnh, không tạo đỉnh cao thiếu hồ sơ, che khuất, không xóa
kịch bản tầm nhìn thấp. Không dùng METAR. Tập biển kỳ IFS 18 UTC 26/12,
chụp sáng ngày 27/12 VN.

| Tập 48h (13h 27/12 – 12h 29/12 UTC+7), 720 giờ-điểm | V3.2 | V3.3 |
| --- | ---: | ---: |
| Nhóm lớp mây thấp chiếm ưu thế (L>=65, M/H<20, CAPE<500; không WMO dông), số mẫu |34|34|
| Có trần số trong nhóm đó |31|31|
| Chênh trung vị chân–trần, ft |2108|0|
| Trần >=2000 ft trong nhóm |31|8|
| Chân <1000 ft nhưng trần >=2000 ft trong nhóm |3|0|
| Đỉnh cao nhất >=20000 ft suy từ tỷ lệ mây |269|0|
| Có giá trị số đỉnh cao nhất (mọi trường hợp) |644|63|

Có 399 giờ-điểm trong 48h với tín hiệu mây trung/cao, vẫn giữ tín hiệu.
94 giờ-điểm có ước lượng đỉnh lớp thấp. Giảm giá trị số là thay đổi cách
biểu diễn dữ liệu thiếu, **không khẳng định đỉnh thật dưới 20.000 ft**.
Phú Lâm 15h 28/12: chân/trần/đỉnh 1721/3829/4987 -> 1700/1700/4600 ft.
Cam Ranh 13h 27/12: 20024/20024/26001 -> chân 2600 ft, đỉnh lớp thấp
~5100 ft; mây cao hiện diện, chưa xác định đỉnh cao nhất.
Trong 3404 giờ-điểm biển tương lai, trần dưới 1000 ft 0 -> 50 và dưới
500 ft 0 -> 9. Đây là thay đổi sàng lọc, chưa phải tỷ lệ phát hiện đúng.

## Kiểm thử và giới hạn

Các bộ test mô phỏng các trường hợp không có hồ sơ, mây nhiều tầng, mây
thấp khô mặt đất, sương che khuất, đối lưu, tầng dưới đất, hồ sơ đủ và
hồ sơ thiếu/sai đơn vị. Kiểm tra hồi quy V3.2, duy trì tầm nhìn và 45 điểm.
Hồ sơ DATA bổ sung từ các lần thu tiếp theo, không thay đổi các bản lưu cũ.
Các trường thực tế tại mực áp suất mới chưa có trong snapshot replay này;
bài test hồ sơ mây là dữ liệu giả lập. Không có quan trắc trần/đỉnh mây
độc lập ở cả 15 điểm nên chưa thể tính MAE/bias/POD/FAR hoặc kết luận độ
chính xác thực tế hơn. Không dùng để thay thế METAR/TAF hay quyết định bay.
