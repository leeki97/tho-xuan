# V4.5 — Tầm nhìn ngang ở 2,5 m trên mặt đất

Ngày 01/01/2027 · Dự báo thử nghiệm. Không dùng thay METAR, TAF hoặc RVR.

## Đọc bảng

- IFS gốc lấy từ DATA ở 10 m AGL. Dòng ước tính 2,5 m là kết quả sau khi xét cả vi khí hậu và sự thay đổi theo độ cao. Dấu — chỉ giờ thiếu dữ liệu phù hợp hoặc ngoài miền áp dụng.
- Dự báo chính dùng kết quả mới khi đủ điều kiện. Nếu riêng bước đổi độ cao làm giảm qua 3 km hoặc 1 km, giữ giá trị V4.4 ở dòng chính và đưa kết quả thấp vào kịch bản rủi ro. Không dùng bước này để nâng tín hiệu thấp khi IFS hoặc V4.4 dưới 3 km. Không áp trần trên tầm nhìn.
- Cao độ mặt đất Z là trường elevation của điểm DATA (m so với mực biển). Hai mốc Z+10 và Z+2,5 cách nhau 7,5 m ở mọi sân bay. Không coi Z là cao độ đường băng khảo sát. Trên đảo nhỏ, điểm lưới có thể nằm trên mặt biển.

## Công thức nghiên cứu

1. Dùng áp suất mặt đất p_s đã phản ánh độ cao địa phương. Kiểm tra tính nhất quán giữa p_s và Z, không hiệu chỉnh độ cao hai lần. Lấy e₂ từ điểm sương 2 m theo eₛ(T)=6,112 exp[17,67 T/(T+243,5)] hPa, T theo °C. Đặt H=R_d T_v/g với nhiệt độ ảo theo K, p(z)=p_s exp(−z/H).
2. Giả sử tỷ số trộn gần như không đổi trong lớp mỏng, e(z)=e₂ exp[−(z−2)/H]. Ước lượng T(z)=T₂+(T₂−T_s)(1−M) ln[(z+z₀)/(2+z₀)] / ln[1+2/z₀]. Độ nhám hiệu dụng z₀ dùng tỷ phần nước, cây và xây dựng theo hướng gió từ hồ sơ DATA 16 hướng. Khi lặng gió dùng trung vị các hướng đủ mẫu. M là chỉ số xáo trộn của V4.4 xét gió, che chắn, mặt đệm và độ sâu lớp biên khi có. T_s lấy từ nhiệt độ đất 0 cm hoặc nhiệt độ mặt biển ngoài khơi. Nếu thiếu SST, chỉ xét độ dốc nhiệt giữa 2 m và mực IFS gần nhất trong lớp trộn cách mặt biển 10–150 m khi gió ≥5,5 m/s và độ dốc hợp lý.
3. Với r=e/eₛ(T) dạng tỷ phần, dùng hàm tăng tiết diện hạt hút ẩm F(r)=[1+0,3r/(1−r)]^(2/3). Tỷ số suy giảm quang học R=1+f[F(r₂․₅)/F(r₁₀)−1]. f trong khoảng 0–0,25 theo độ ẩm và mưa. Tầm nhìn IFS riêng sau chuyển đổi bằng V₁₀/R. Để tránh tính trùng, dự báo thử nghiệm sau hiệu chỉnh địa phương tính bằng V₄․₄/[1+(R−1) min(1,V₄․₄/V₁₀)].
4. Không ngoại suy công thức hạt hút ẩm vào sương dày, nhiệt độ ≤0°C, mưa ≥0,2 mm/giờ, mã sương hay giáng thủy mạnh, r ≥0,98 hoặc khi IFS hay dự báo cũ dưới 1 km. Không có nước lỏng và phổ giọt ở hai độ cao để mô phỏng kích hoạt giọt sương. Trong các giờ này giữ dự báo V4.4.

Đây là mô hình bán thực nghiệm, với giả thiết về độ nhám, độ hút ẩm và tỷ phần suy giảm chưa được hiệu chuẩn tại từng sân bay. Chỉ dùng DATA gốc lúc chạy, giữ MOS tĩnh và các kiểm tra của V4.4. Không dùng đầu ra SANBAY, tầm nhìn GFS hay tầm nhìn ICON.

Tham khảo [ECMWF VIS](https://codes.ecmwf.int/grib/param-db/?id=3020), [nhiệt độ 2 m của IFS](https://www.ecmwf.int/en/newsletter/178/earth-system-science/improved-two-metre-temperature-forecasts-2024-upgrade), [hạt hút ẩm và sương](https://acp.copernicus.org/articles/26/11991/2026/). Công thức rút gọn trên không phải thuật toán chính thức của ECMWF.

## Đối chiếu hồi cứu

Chạy python audit_v45.py RAW_DIR METAR.json trên cùng bản DATA đã lưu trước từng giờ quan trắc. MAE tính với cả hai vế quy về tối đa 10 km theo cách chấm METAR. Đây là dữ liệu đã xem khi lựa chọn quy tắc. Không có quan trắc đồng thời tại 10 m và 2,5 m để kiểm chứng trực tiếp chênh lệch theo chiều cao.

| Tập | Số giờ | MAE V4.4 → chính V4.5 (m) | Trúng dưới 3 km | Báo sai dưới 3 km |
|---|---:|---:|---:|---:|
| VVNB, VVCI, VVCR, VVCT, VVDN, VVTS |287|1457,1 → 1438,9|3/5 → 3/5|23 → 23|
| 24 giờ đầu |143|1908,2 → 1869,0|3/5 → 3/5|14 → 14|
| 24 giờ sau |144|1009,1 → 1011,8|Không có ca thấp|9 → 9|
| VVTX sau ngày chốt MOS |85|1383,8 → 1381,3|5/9 → 5/9|4 → 4|
| VVTX gồm cả giai đoạn fit |204|1511,4 → 1507,5|12/24 → 12/24|29 → 29|

Trong 249/287 giờ có ước tính 2,5 m, MAE V4.4 là 1023,0 m, ước tính trước bảo vệ là 1002,8 m, dự báo chính là 1002,1 m. Dùng thẳng ước tính mới thay dự báo chính khi có dữ liệu làm tăng báo sai dưới 3 km từ 23 lên 25 trên 287 giờ. Bản chính giữ nguyên phân loại theo thiết kế. Dưới 1 km có 19 báo sai, không có ca thật trên 287 giờ. MAE Cam Ranh và Đà Nẵng tăng nhẹ. Chưa có căn cứ khẳng định hiệu quả tại 38 điểm còn lại.

## Độ phủ 45 điểm

Chạy python audit_v45.py RAW_DIR. Trong 11.880 giờ-điểm có 9.750 ước tính, gồm 68 giờ giữ tín hiệu thấp và 10 giờ chỉ đưa vào kịch bản thấp. 2.067 giờ ngoài miền áp dụng và 63 giờ thiếu đầu vào. Tầm nhìn chính thay đổi 8.280 giờ. Mỗi điểm có 264 giờ nguồn.

| Điểm | Z lưới (m MSL) | Mốc đích (m MSL) | Giờ có ước tính |
|---|---:|---:|---:|
|Sân bay Hòa Lạc (Hà Nội) · VNHL|17|19.5|250|
|Sân bay Biên Hòa (Đồng Nai) · VVBH|28|30.5|251|
|Sân bay Buôn Ma Thuột (VVBM) · VVBM|531|533.5|260|
|Sân bay Chu Lai (VVCA) · VVCA|7|9.5|99|
|Sân bay Cát Bi (VVCI) · VVCI|3|5.5|253|
|Cà Mau · VVCM|1|3.5|250|
|Sân bay Cam Ranh (VVCR) · VVCR|10|12.5|215|
|Côn Đảo · VVCS|5|7.5|261|
|Sân bay Cần Thơ (VVCT) · VVCT|2|4.5|249|
|Điện Biên Phủ · VVDB|483|485.5|248|
|Sân bay Đồng Hới (VVDH) · VVDH|20|22.5|165|
|Liên Khương · VVDL|954|956.5|253|
|Sân bay Đà Nẵng (VVDN) · VVDN|8|10.5|126|
|Sân bay Gia Lâm (VVGL) · VVGL|6|8.5|247|
|Sân bay Kép (Bắc Giang) · VVKP|12|14.5|251|
|Long Thành · VVLT|83|85.5|243|
|Sân bay Nội Bài (VVNB) · VVNB|13|15.5|249|
|Nà Sản · VVNS|620|622.5|257|
|Phú Bài · VVPB|14|16.5|145|
|Sân bay Phù Cát (VVPC) · VVPC|30|32.5|165|
|Sân bay Pleiku (VVPL) · VVPL|718|720.5|250|
|Phú Quốc · VVPQ|5|7.5|262|
|Sân bay Thành Sơn (Phan Rang) · VVPR|5|7.5|264|
|Sân bay Phan Thiết (Bình Thuận) · VVPT|4|6.5|264|
|Rạch Giá · VVRG|2|4.5|251|
|Sân bay Tuy Hòa (VVTH) · VVTH|4|6.5|128|
|Sân bay Tân Sơn Nhất (VVTS) · VVTS|8|10.5|244|
|Sân bay Thọ Xuân (VVTX) · VVTX|18|20.5|231|
|Vân Đồn · VVVD|5|7.5|245|
|Sân bay Vinh (VVVH) · VVVH|6|8.5|220|
|Vũng Tàu · VVVT|9|11.5|258|
|Sân bay Yên Bái · VVYB|66|68.5|252|
|Anh Sơn (Dừa) · X-ANHSON|59|61.5|232|
|Ba Bình · X-BABINH|0|2.5|166|
|Chữ Thập · X-CHUTHAP|0|2.5|129|
|Hoa Lau · X-HOALAU|0|2.5|228|
|Kiến An · X-KIENAN|2|4.5|248|
|Nước Mặn · X-NUOCMAN|9|11.5|126|
|Phú Lâm · X-PHULAM|0|2.5|221|
|Thị Tứ · X-THITU|2|4.5|184|
|Thổ Chu · X-THOCHU|61|63.5|237|
|Thuyền Chài · X-THUYENCHAI|0|2.5|191|
|Trường Sa Lớn · X-TRUONGSA|0|2.5|136|
|Vành Khăn · X-VANHKHAN|0|2.5|195|
|Xu Bi · X-XUBI|0|2.5|151|
