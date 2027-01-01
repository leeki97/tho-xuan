# DUBAOSANBAY V4.1 — nghiên cứu Local MOS có ràng buộc

Ngày 01/01/2027 UTC+7. Không chuyển web chính từ V3.8.1. V4.0 là nền của ứng viên V4.1, không phải bản production. Mục tiêu là giảm sai số điểm và giữ cảnh báo nguy cơ, không tối ưu MAE bằng cách xóa các ca tầm nhìn thấp.

## Phương pháp
- 45 hồ sơ địa hình/lớp phủ gió theo hướng như V4.0. Chữ Thập vẫn thiếu raster. Tính toàn bộ 45 từ SANBAY_DATA, không lấy dự báo SANBAY.
- 985 cặp tầm nhìn METAR và DATA trước giờ hiệu lực ở 9 sân bay. Chia theo ngày địa phương UTC+7 ~2/3 số ngày trước dùng fit, phần sau sàng lọc: 637/348 cặp. Không dùng ngày tương lai để fit. Tuy nhiên tập này đã được xem trong nghiên cứu trước; **không phải kiểm định độc lập/prospective**.
- Ridge alpha 30, trọng số 3 cho mẫu <3000 m; hiệu chỉnh log(Vobs / V4), giới hạn hệ số hiệu chỉnh 0,4–2,5; bảo toàn lớp ngưỡng 1000/3000 m. Chỉ học riêng VVCA/VVPB/VVTX khi đủ mẫu đủ trường. VVTX dùng bộ đặc trưng không GFS do thiếu lịch sử GFS. Chỉ thử ở DJF, hạn 0–48h kể từ cycle, không dùng hệ số ngoại suy các sân bay còn lại. Ngưỡng và alpha là giả thuyết sàng lọc, không phải hằng vật lý. Không yêu cầu METAR liên tục.
- Hai tín hiệu riêng: lớp ẩm nông, gió yếu (low cover ≥80%, RH850≥85%, RH700≤45%, wind≤2 m/s, rain<0,5mm); mưa tầng thấp + IFS/GFS phân kỳ (cover≥50%, RH850≥90%, RH700≤30%, 0,3–<3mm, GFS>2×IFS). Chỉ khi áp suất mặt đất>865hPa, không xem áp suất 850 dưới đất là lớp ẩm. Chỉ hiện dấu ?; không chuyển thành mức thấp chắc chắn.
- Fog là che khuất, không phải bằng chứng đáy mây dưới 500 m. V4.1 bỏ giới hạn đó, giữ dải lớp thấp theo DATA nếu không có profile phân giải. Dải mở rộng không phải cải thiện chính xác hình học; không gán độ cao số mới. Đọc thêm hai model cloud-cover raw nếu các packet phù hợp; chỉ nêu khả năng lớp thấp, không xác định chắc chắn độ cao từ độ phủ.

## Hồi cứu theo thời gian: 348 cặp sàng lọc, tính lại qua pipeline thực
|Sân bay|N|MAE V4.0 (m)|MAE V4.1 (m)|Số cặp có thay đổi MOS|
|---|---:|---:|---:|---:|
|VVCA|142|1416|1187|39|
|VVPB|43|2052|1903|10|
|VVTX|85|1857|1712|24|
|VVDN|13|1634|1634|0|
|VVCI/VVNB/VVCR/VVCT/VVTS|65|0|0|0|
|Tất cả|348|1346|1199|73|

Cắt 10 km để so sánh METAR 9999. Mức giảm MAE 10,9% so với V4 trên phần sàng lọc đã xem; 0 sai số ở 65 mẫu không chứng minh tuyệt đối. Trên toàn bộ 985 cặp (cả học + kiểm tra) MAE V3.8.1 1913, V4.0 1382, V4.1 1216 m; không coi đây là out-of-sample. 
- <3000 m: ở 348 cặp có 16 sự kiện, V4.0/V4.1 đều 3 hit, 28 false, 13 miss. Toàn 985 cặp đều 16 hit/84 false/27 miss (V3.8.1 16/126/27).
- <1000 m: 2 sự kiện thật, 2 hit/9 false/0 miss trên phần sàng lọc, 2/25/0 toàn mẫu. Không đủ ca để hiệu chuẩn ngưỡng này.
- Nếu coi dấu ? là cảnh báo <3km (không làm vậy trong model): thêm 13 hit (5 VVCA, 8 VVTX) nhưng thêm 33 false (12 VVCA, 14 VVTX, 7 VVDN) trên phần sàng lọc. Không tự động đổi ngưỡng. Nguy cơ cao báo giả, cần kiểm định thêm.

## Chân, đỉnh mây, mưa
Cùng tập điểm có giá trị số, MAE chân không đổi so với V4.0: VVCA 592m/237, VVPB 994m/55, VVTX 120m/115. Ridge chân mây thử nghiệm không qua tiêu chí phát hiện dưới 300m hoặc số mẫu quá ít, không đưa vào. 
Độ chứa của các khoảng chân (không phải confidence interval) VVCA 37/55 → 40/55, VVPB 11/52 → 25/52, VVTX 4/17 → 4/17; cải thiện một phần do mở rộng khoảng khi sương mù, chưa cải thiện sai số điểm. Thiếu trường mây thấp độc lập, nhất là tại Phú Bài. 
Không mất nhãn mây trung và cao khi DATA có độ che phủ nhưng thiếu cao độ lưới; giữ đỉnh không xác định. Đỉnh mây chưa có đối chứng thật; không tuyên bố chính xác. Lượng mưa mm vẫn giữ nguyên DATA vì METAR không có lượng mưa giờ để fit. Các giờ có mưa không buộc mây thấp hay tầm nhìn thấp.

## Chạy đủ 45 điểm, 24h + 10 ngày
11.876/11.880 giờ hợp lệ, 4 giờ Hòa Lạc (03–06h 10/01/2027 UTC+7) nhiệt độ/điểm sương Best Match mâu thuẫn; IFS cũng vậy, GFS có T/Td hợp lệ nhưng thiếu RH độc lập, không trộn nhiệt ẩm tùy tiện. 11.503 giờ có dữ liệu địa lý theo hướng, 4.605 SST, 5.736 PBL, 0 PM trong **bản raw hiện có**; 551 giờ có tín hiệu ?, 73 giờ được MOS. Kiểm tra không âm, không mất cảnh báo raw <1000 m, tổng mưa đúng raw, không đỉnh số thấp hơn chân số. Đây là kiểm tra tính hợp lệ, không phải đối chứng dự báo tương lai.

## Phát hành
124 kiểm thử cục bộ đạt, bao gồm 6 mới. CI #53116480835 đã kiểm tra UI mặc định lẫn preview thành công sau sửa nhãn mây cao. DATA read-only lần 1: 41/45 PBL và CAMS, 37/45 mây IFS/GFS. Sau khi kết hợp IFS và thử lại riêng trường thiếu, GitHub Actions #53116381675: PBL 45/45 (11.880 giờ), mây IFS 45/45 (11.880), mây GFS 45/45 (11.880), CAMS 45/45 (6.300 giờ hợp lệ, 140 giờ/điểm trong cửa sổ 144 giờ; không ngoại suy). Đây là lấy API thật, không phải số liệu đo hoặc xác nhận đã ghi toàn bộ DB. DATA main commit `b439c819f004b51d45e7df4ac2ae5dad08dfa228` bật thu bổ sung ở workflow hiện có sau 18 test fixture. Giữ nguyên core, cycle, original capture, schema và quyền, CAS revision; tiếp tục xác nhận coverage đợt ghi production. Không bật production cho đến khi tăng kỹ năng ngưỡng thấp và có kiểm định đỉnh/mưa hoặc để rõ chưa xác thực. Giữ V3.8.1 mặc định. Không sử dụng độc lập cho quyết định khai thác bay.
