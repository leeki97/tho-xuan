# V4.3 — Tầm nhìn 45 điểm, 01/01/2027

Dự báo nghiên cứu, không thay thế báo cáo và dự báo chính thức.

## Phương pháp

Chỉ đọc trường gốc từ SANBAY_DATA. Tầm nhìn IFS riêng, không lấy tầm nhìn GFS, ICON, Best Match hoặc đầu ra của SANBAY. Các trường nhiệt ẩm bề mặt Best Match không có bảo đảm chỉ thuộc IFS. Giữ hệ số MOS tĩnh và các cơ chế sương V4.2.1, không truy vấn METAR khi dự báo. Tính lại từ đầu vào IFS, không chặn trên giá trị cuối. Các phiên bản cũ vẫn có giới hạn riêng.

Dùng PM2.5 và phần thô max(0, PM10 − PM2.5) từ CAMS theo giờ. Chỉ có PM10 thì dùng hiệu suất phần thô. Không có PM thì bỏ nhánh bụi. Hệ số suy giảm mục tiêu (Mm⁻¹) = 3 × PM2.5 × f(RH) + 0,6 × phần thô với PM tính bằng µg/m³. f tăng trơn từ 1 lên 3 trong khoảng RH 55–98%. Đây là giả thuyết đơn giản hóa theo nguyên lý [IMPROVE](https://downloads.regulations.gov/EPA-R06-OAR-2025-0197-0003/attachment_13.pdf), không có thành phần hóa học để tái tạo IMPROVE. Dùng K = −ln(0,05) theo mã nguồn. Chỉ trộn 25–75% chênh lệch dương giữa suy giảm bụi và K/V sau khi đổi về m⁻¹. Giảm trọng số về 0 khi mưa đạt 0,35 mm/giờ, bỏ qua khi có mã sương mù hoặc mưa mạnh.

Trọng số tăng khi lớp biên IFS nông hoặc nghịch nhiệt IFS gần đất và thông gió yếu. Địa hình theo 16 hướng, độ che chắn theo chiều cao lớp biên, mặt đệm và địa hình xung quanh khi lặng gió lấy từ hồ sơ từng điểm. Thiếu hồ sơ không suy diễn có nghịch nhiệt. Các hệ số thực nghiệm chưa được hiệu chuẩn riêng bằng quan trắc bụi.

## Chạy lại

- python audit_v43.py RAW_DIR với 45 bản mới nhất đã lấy, mỗi tệp JSON là một dòng DATA gốc. 11.880 giờ-điểm có PBL, 6.300 có PM, 471 có tín hiệu nghịch nhiệt. Thay đổi 1.283 giờ, 14 giờ đổi phía ngưỡng 3 km, không đổi phía ngưỡng 1 km. Số giờ ≥35 km từ 399 còn 395. Không thay đổi tầm nhìn gốc, nhiệt độ, tốc độ gió, mã thời tiết, lượng mưa. Đây là kiểm tra hành vi mô hình.
- python audit_v43.py HIST_DIR METAR.json với 8 chu kỳ từ 06 UTC 30/12/2026 đến 00 UTC 01/01/2027 tại VVNB, VVCI, VVCR, VVCT, VVDN, VVTS. Dùng bản lưu gần nhất có captured trước giờ quan trắc, ghép đúng giờ, không nội suy. 287 cặp, chỉ 12 có PM, 6 thay đổi giá trị. MAE sau khi giới hạn cả hai vế ở 10 km cho đánh giá METAR là 1.481,1 m ở cả hai bản. Dưới 3 km cùng trúng 2, sót 3, báo sai 32. Dưới 1 km không có ca thực, báo sai 19. Chưa đủ bằng chứng tăng độ chính xác hoặc xác nhận các giá trị trên 10 km. Không đưa dữ liệu quan trắc riêng vào kho.
