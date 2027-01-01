# DUBAOSANBAY V4.2.1 — Nhất quán mây 45 điểm
Ngày 01/01/2027 (UTC+7). Chỉ dùng DATA gốc; không thay đổi kho DATA/SANBAY, không đổi công thức tầm nhìn IFS, gió, mưa, nhiệt độ hay hiện tượng.

## Quy tắc
- Open-Meteo (https://open-meteo.com/en/docs) định nghĩa tỷ lệ các tầng thấp dưới 3 km, trung 3–8 km, cao từ 8 km. Mốc hình thái WMO vùng nhiệt đới khác: thấp mặt đất–2 km, trung 2–8 km, cao 6–18 km. Các tầng giao nhau, một đám mây sâu có thể vượt mốc 6 km. Chân/đỉnh hiển thị AGL theo lưới DATA, tỷ lệ tầng theo MSL.
- 0% ở tầng DATA cơ bản là điều kiện không xác nhận lớp đó trong dự báo chính. Không tạo lớp mây từ hồ sơ khác trái điều kiện này; bất đồng lưu trong chẩn đoán. Không biến mẫu mâu thuẫn thành mẫu quang để suy ra đỉnh giả. Nếu không đủ bằng chứng, dùng giới hạn dưới hoặc —. Không ép mọi đỉnh xuống 6 km.
- Ns không riêng bão: WMO https://cloudatlas.wmo.int/en/nimbostratus-ns.html . DATA không cung cấp chứng cứ hình thái hay thông tin bão được xác thực, nên tắt tự động gán Ns theo yêu cầu người dùng. Khi đủ dấu hiệu lớp mưa tầng sâu, ghi ứng viên “Mây tầng mưa”; khi không đủ, dùng tên ứng viên phù hợp/không rõ. Không xóa hay giảm mưa.
- Tỷ lệ >0 nhưng <1% không làm tròn thành 0%. * ở tên mây báo bất đồng nguồn, có chú thích khi rê chuột.

## Kiểm tra replay raw DATA
45 điểm, 11.880 giờ nguồn; 11.876 giờ hợp lệ, 4 giờ Hòa Lạc bị loại do thiếu trường core. 11.612 giờ có hồ sơ. Cùng đầu vào cho cả V4.2 và V4.2.1.

| Chỉ tiêu giờ-điểm | V4.2 | V4.2.1 |
|---|---:|---:|
| Mây cao DATA = 0% | 4.611 | 4.611 |
| Mây cao = 0% nhưng có lớp cao | 2.892 | 0 |
| Mây cao = 0% nhưng đỉnh/giới hạn dưới đỉnh >6 km AGL | 2.892 | 20 |
| Mây cao = 0% nhưng đỉnh/giới hạn dưới đỉnh >8 km AGL | 1.589 | 0 |
| Mây trung = 0% nhưng có lớp trung | 335 | 0 |
| Mây thấp = 0% nhưng có lớp thấp | 305 | 0 |
| Gán Ns | 485 | 0 |

20 giờ có tín hiệu lớp trung thực sự hỗ trợ đỉnh/giới hạn dưới >6 km. 6.098 giờ có bất đồng ít nhất một tầng — đây là tín hiệu chất lượng nguồn, không phải bằng chứng không có mây thực. Toàn bộ giờ hợp lệ giữ nguyên tầm nhìn, kịch bản thấp, mưa, hiện tượng, gió, nhiệt độ, tỷ lệ lớp mây gốc và kiểm tra thứ tự hình học. Không có quan trắc đỉnh/loại mây để lượng hóa thay đổi độ chính xác. Dự báo tham khảo; không thay thế METAR/TAF chính thức.
