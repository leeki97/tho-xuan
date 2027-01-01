# V4.4 — Kiểm tra tầm nhìn thấp ngày 01/01/2027

## Chẩn đoán

Một lần ở đây là một giờ tại một điểm. Ngưỡng nghiêm ngặt dưới 3.000 m, quan trắc đúng 3.000 m nằm ngoài nhóm thấp. Trong 32 giờ báo sai của V4.3, 27 giờ đã dưới ngưỡng ở IFS, gồm 19 giờ dưới 1.000 m. 5 giờ khác do hiệu chỉnh suy giảm quá mạnh (4 Cát Bi, 1 Nội Bài). Ba giờ ở Đà Nẵng bị giữ tại 2.999 m sau MOS. Đây là các nhóm có giao nhau. Nhánh bụi không làm thay đổi phân loại trong 287 cặp.

Cả 5 giờ thấp quan trắc đều thuộc một đợt ở Nội Bài, 07–11 giờ UTC+7 ngày 31/12. IFS đã dự báo rất thấp trước đó rồi tăng quá nhanh. 09 giờ IFS 5.460 m, METAR 2.400 m, V4.4 2.350 m. Hai giờ 10–11 vẫn bị bỏ sót. Không thể quy toàn bộ sai số cho một quá trình vật lý từ dữ liệu này.

## Điều chỉnh

- Giữ IFS là nguồn tầm nhìn duy nhất. Chỉ dùng T và Td ICON đúng giờ, đúng đơn vị để đối chiếu khả năng bão hòa. Không dùng tầm nhìn ICON, GFS, sản phẩm SANBAY hoặc METAR khi chạy. Thiếu đối chiếu thì không nâng tầm nhìn IFS thấp theo nhánh không khí khô.
- Giảm phần suy giảm bổ sung khi ít mây thấp và sương thiếu bằng chứng. Với IFS 1–3 km, chỉ nâng dự báo khi có tín hiệu khô, xét che chắn địa hình, gió, mưa và mây thấp. Giữ nguyên dự báo dưới 1 km, mã sương, mưa mạnh và kịch bản thấp khi nâng giá trị chính.
- Hạn chế tính trùng giữa MOS và chỉ báo mù ẩm ban đêm. Giảm tác động của thay đổi này khi gió gần lặng. Khi mây thấp kéo dài và 2 giờ IFS liên tiếp trước đó dưới 3 km, làm chậm phục hồi theo suy giảm quang học. Không truyền hiệu chỉnh qua giờ thiếu hoặc từ phiên dự báo trước.
- Các trọng số là giả thuyết thực nghiệm. Không áp trần trên. Kịch bản thấp riêng có thể tiếp tục báo rủi ro ngay cả khi dự báo chính tăng.

## Kiểm chứng hồi cứu

Chạy python audit_v44.py RAW_DIR METAR.json. Ghép đúng giờ, lấy bản DATA đã lưu gần nhất trước quan trắc. MAE tính sau khi quy hai vế về tối đa 10 km cho METAR. Cùng 48 bản lưu của 6 trạm trong đánh giá V4.3. Dữ liệu đã dùng trong phân tích và lựa chọn quy tắc, chưa phải kiểm định độc lập tương lai.

| Mẫu | N | Trúng dưới 3 km | Báo sai | MAE (m) |
|---|---:|---:|---:|---:|
| 6 trạm, 30/12–01/01 | 287 | 2/5 → 3/5 | 32 → 23 | 1481,1 → 1457,1 |
| 24 giờ đầu | 143 | 2/5 → 3/5 | 20 → 14 | 1941,6 → 1908,2 |
| 24 giờ sau | 144 | Không có ca thấp | 12 → 9 | 1023,8 → 1009,1 |
| VVTX sau ngày chốt MOS 20/12 | 85 | 5/9 → 5/9 | 9 → 4 | 1402,6 → 1383,8 |
| VVTX cả giai đoạn ghép được, gồm 119 giờ trong giai đoạn fit | 204 | 12/24 → 12/24 | 35 → 29 | 1561,9 → 1511,4 |

Báo sai dưới 3 km của Đà Nẵng 15 → 10, Cát Bi 9 → 6, Cam Ranh 2 → 1, Nội Bài 6 → 6, Cần Thơ và Tân Sơn Nhất 0 → 0. Tỷ lệ báo sai trong số lần dự báo thấp còn 23/26. Dưới 1 km còn 19 báo sai trên 287 cặp và không có ca thật. Chưa thể xác nhận kỹ năng phát hiện sương mù dày. Không dùng thay METAR/TAF chính thức.

Chạy python audit_v44.py RAW_DIR trên 45 điểm và 11.880 giờ-điểm. 108 giá trị thay đổi, 50 tăng qua ngưỡng 3 km, 6 giảm xuống dưới ngưỡng, không đổi phân nhóm dưới 1 km. Đây là kiểm tra toàn mạng, chưa có METAR kiểm chứng tại 38 điểm còn lại.
