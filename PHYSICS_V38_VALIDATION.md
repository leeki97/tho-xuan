# V3.8 — hình học chân và đỉnh mây

## Phạm vi

DUBAOSANBAY, 45 điểm, chỉ dùng bản gốc SANBAY_DATA. Không thay đổi SANBAY hay DATA collector.
Cơ chế cũ V3.7.2 giữ cho hồi cứu. V3.8 chạy sau V3.7.2. Không thay đổi tầm nhìn, kịch bản tầm nhìn thấp, gió, nhiệt, mưa, dông, chân mây đã có giá trị số, hoặc trần mây nội bộ.

## Cơ sở và thuật toán

- Tài liệu người dùng `01_10 LOẠI MÂY.docx`: độ cao tham chiếu của 10 giống mây và bốn dạng Cu; không dùng độ cao điển hình làm giới hạn tuyệt đối.
- [WMO International Cloud Atlas — levels](https://cloudatlas.wmo.int/useful-concepts.html); [St](https://cloudatlas.wmo.int/en/observation-of-clouds-from-aircraft-descriptions-stratus.html); [Sc](https://cloudatlas.wmo.int/en/observation-of-clouds-from-aircraft-descriptions-stratocumulus.html); [Cu](https://cloudatlas.wmo.int/observation-of-clouds-from-aircraft-descriptions-cumulus.html); [Ns](https://cloudatlas.wmo.int/observation-of-clouds-from-aircraft-descriptions-nimbostratus.html); [As](https://cloudatlas.wmo.int/en/observation-of-clouds-from-aircraft-descriptions-altostratus.html).
- Dùng đoạn mây ≥20% của hồ sơ cùng lưới, cùng giờ, không nối qua mực thiếu; ghi mực đầu/cuối có mây và khoảng kẹp. Chỉ nâng độ tin cậy của đỉnh toàn hệ thống khi đủ mực và các tầng NWP có mây được hỗ trợ; giữ kiểm tra đỉnh cao V3.7.2.
- Khi chưa rõ chân và có quan hệ với lớp biên, dùng LCL Bolton và độ ẩm, địa hình (45 hệ số LCL đã có) tạo khoảng kịch bản. Nếu không có mực độ cao, khoảng tiên nghiệm theo dạng mây là **kịch bản có điều kiện**, không phải đo đạc hoặc khoảng tin cậy. Không tự tạo giá trị chân đơn lẻ.
- Khi chưa rõ đỉnh lớp thấp, áp dụng khoảng bề dày điển hình vào khoảng chân, kết hợp mực khô phía trên khi có hỗ trợ. Biên kịch bản (m): St 30–650, Cu fra 30–500, Sc 200–1400, Cu hum 30–500, Cu med 300–2000. Mở rộng biên so với tài liệu để không coi hình thái là giới hạn vật lý. Tránh cắt đỉnh Cu con, Cb, Ns hay As bằng một ngưỡng cố định; không bịa đỉnh mây cao. Nếu hồ sơ cho thấy lớp dày hơn vùng điển hình, sửa ứng viên dạng mây, không cắt độ cao hồ sơ. Mây nhiều lớp: chân thấp nhất, đỉnh cao nhất; tooltip và CSV lưu hình học từng lớp.
- Độ cao AGL theo lưới DATA. Khoảng làm tròn ra ngoài, hiển thị mặc định m, các khoảng thấp <=1000 m làm tròn đến 10 m để không làm thô thêm. Ngưỡng màu giữ nguyên, không biến khoảng kịch bản thành giá trị chắc chắn.

## Chạy lại cùng DATA đã lưu

45 bản gốc, mỗi bản 240 giờ, thu ngày 27/12/2026. So sánh cùng đầu vào V3.7.2 và V3.8. Có 10.800/10.800 giờ hợp lệ, 0 giờ bỏ; 9.810 giờ từ 22h 27/12 (UTC+7) trở đi, trong đó 8.284 giờ có hồ sơ mây hợp lệ và 2.315 giờ chỉ có tín hiệu tầng thấp (>=10%, trung/cao <10%).

| Chỉ số kiểm tra nhất quán | V3.7.2 | V3.8 |
|---|---:|---:|
| Chỉ tầng thấp: khoảng chân hữu hạn, số giờ | 569 | 569 |
| Trung vị bề rộng khoảng chân hữu hạn (m, làm tròn) | 3018 | 1250 |
| Chỉ tầng thấp: khoảng đỉnh hữu hạn | 282 | 1585 |
| Trung vị bề rộng khoảng đỉnh hữu hạn (m) | 3018 | 1128 |
| Chỉ tầng thấp: không có số đỉnh lẫn khoảng đỉnh | 698 | 0 |
| Chỉ báo St/Cu fra hoặc kết hợp hai loại, có cả chân và đỉnh dạng số | 490 | 38 |
| Trong nhóm trên, bề dày tổng >850 m | 246 | 0 |
| Tất cả các giờ: đỉnh dạng số | 1779 | 1093 |

1.048 khoảng chân, 3.843 khoảng đỉnh, 769 giá trị đỉnh số và 561 tên mây thay đổi; 46 giờ phục hồi/chỉnh đỉnh theo hồ sơ khớp. Cột đỉnh dạng số giảm vì thay các đỉnh không được hồ sơ xác nhận bằng khoảng kịch bản, không nhằm tăng số liệu giả. So sánh độ rộng khoảng đỉnh có mẫu khác nhau giữa hai bản nên không coi là thước đo độ chính xác.

Ví dụ cùng DATA, Phù Lâm 01/01/2027 22h: St, chân 335 m, đỉnh cũ 2012 m, đỉnh mới khoảng 335–1006 m (trước khi làm tròn hiển thị). Cam Ranh 02/01 01h: St, chân 244 m, đỉnh cũ 1951 m, khoảng mới 244–914 m. Các ví dụ là dự báo mô hình, không phải quan trắc.

Kiểm tra bất biến mọi 10.800 giờ: giữ toàn bộ biến không thuộc hình học/nhãn mây, không thay đổi bất kỳ chân mây dạng số nào hay trần nội bộ, giữ tầm nhìn/mưa gốc, không đỉnh số < chân/trần; các khoảng hợp lệ; không chẩn đoán trần số khi bị che khuất. 96 kiểm thử logic/snapshot chạy cục bộ với stub cho thư viện giao diện/mạng; CI thực tế kiểm tra thêm giao diện Streamlit. Không tuyên bố sai số độ cao hay cải thiện skill score từ các kiểm tra này. Thiếu quan trắc đồng thời của chân/đỉnh mây, đặc biệt radar/ceilometer hoặc sounding, nên chưa thể xác minh sai số thực tế; METAR thường quy không cung cấp đỉnh mây đầy đủ. Không dùng cho quyết định an toàn bay.
