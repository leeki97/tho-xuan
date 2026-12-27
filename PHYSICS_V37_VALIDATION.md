# V3.7 Cloud Morphology (45 điểm) — 27/12/2026

## Phương pháp
Nguồn duy nhất là các trường NWP gốc đã có ở SANBAY_DATA: lớp mây
theo mực, độ cao địa thế vị, nhiệt độ, độ ẩm, mưa, mưa rào, CAPE và vận
động thẳng đứng. Không đọc kết quả SANBAY, không ghép hồ sơ khác mô hình
hoặc thời điểm, không cần METAR thường xuyên.

Tham chiếu: tài liệu người dùng "01_10 LOẠI MÂY.docx", phần phân loại
10 chi và bốn dạng Cu; [WMO International Cloud Atlas — Levels](https://cloudatlas.wmo.int/en/some-useful-concepts-levels.html),
[Stratus](https://cloudatlas.wmo.int/en/observation-of-clouds-from-aircraft-descriptions-stratus.html),
[Nimbostratus](https://cloudatlas.wmo.int/en/definition-nimbostratus-ns.html).
Không sử dụng các hướng dẫn xử trí chuyến bay trong tài liệu.

- Giữ phép xác định biên lớp mây V3.6.1 (ngưỡng phủ chẩn đoán 20%,
  nội suy giữa hai mực liền nhau; không bắc cầu qua mực thiếu).
- Dùng vùng cao điển hình dạng hình thang có biên mềm cho St,
  Sc, Cu, Ci/Cs/Cc. Các hệ số điểm là tiên nghiệm bán thực nghiệm,
  không phải xác suất, không phải tham số đã huấn luyện.
- Độ dày, độ phủ, nhiệt độ, độ ẩm của lớp và gradient nhiệt theo độ cao
  là các đặc trưng bổ trợ. CAPE/vận động đứng và mưa rào phân biệt ứng
  viên Cu; ưu tiên mã mưa phùn khi mâu thuẫn với chỉ dấu mưa rào.
  Cu fra/St được coi là ứng viên khó phân biệt khi mây thấp rời rạc và ẩm.
- Ns cần dấu hiệu mưa tầng kéo dài; Cb cần dấu hiệu dông hoặc đối lưu sâu
  phù hợp. Không biến đỉnh cao của một lớp có đáy thấp thành mây Ci.
- Dùng dải tầng DATA khi không có hình học lớp đủ tin cậy. Nếu đáy
  tổng hợp đã biết, không dùng nó làm đáy của tất cả tầng mây.
  Không ép một dạng cụ thể nếu hồ sơ thiếu đặc trưng hình thái.
- Từng lớp được ghi nguồn, biên dưới/trên (nếu biết), dải mực bao quanh,
  bề dày và đặc trưng nhiệt ẩm vào chẩn đoán và CSV. Rê chuột trên ô
  Dạng mây để xem các lớp ước lượng. Không thêm trường trần mây
  vào giao diện, không tạo bảng dữ liệu mới. V3.6.1 vẫn chạy được
  bằng biến V36_VERSION.

## Kiểm tra cùng DATA đã lưu
Bộ 45 bản DATA, mỗi bản 240 mốc; 10.800/10.800 mốc qua QC.
Tính từ 22:00 ngày 27/12/2026 (UTC+7): 9.810 mốc.

| Chỉ tiêu | V3.6.1 | V3.7 |
|---|---:|---:|
| Mốc đáy dưới 1.000 m | 4.312 | 4.312 |
| Mốc có đáy dưới 1.000 m nhưng chỉ báo ứng viên tầng trên | 0 | 0 |
| Mốc mã mưa phùn có nhãn Cu con/Cu med-con/Cb | 47 | 0 |
| Mốc thay đổi chuỗi tên mây (kể cả thay đổi cách phân biệt) | — | 3.602 |

3.857 giờ có ít nhất một lớp được gán ứng viên từ hồ sơ theo mực,
4.630 lớp như vậy, 3.901 lớp có cả biên đáy và đỉnh ước lượng.
345 giờ có lớp thấp dày chưa đủ cơ sở xác định dạng.
Đối chiếu toàn bộ 10.800 mốc: mọi biến số khí tượng, kể cả đáy/đỉnh
tổng hợp, lượng mưa gốc, tầm nhìn, gió và các ngưỡng thấp, giữ nguyên;
chỉ tên mây, nguồn giải thích và chẩn đoán hình thái thay đổi.
Kiểm thử tổng hợp gồm 81 bài logic (75 trước đó + 6 V3.7), cùng
smoke test Streamlit ở CI.

## Giới hạn
Phân loại dựa trên hồ sơ ô lưới và đặc trưng vật lý, không phải ảnh mây
hoặc nhận dạng hình thái quan trắc. Số liệu độ cao tôn trọng tham chiếu
AGL của DATA; không phải phép đo trực tiếp tại đường băng. Không sử dụng
chỉ số phù hợp để khẳng định tỷ lệ chính xác. Đây là cải tiến nhất quán
vật lý, chưa được xác thực bằng ceilometer, lidar, ảnh mây hoặc METAR.
Không thay thế TAF/METAR chính thức hay quyết định an toàn bay.
