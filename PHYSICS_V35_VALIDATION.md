# V3.5 Cloud Classification Physics — 45 điểm
27/12/2026 · chỉ dùng DATA gốc; không dùng sản phẩm SANBAY, không cần METAR. Bản V3.4 vẫn được giữ cho đối chứng.

## Cơ sở và giới hạn
- [WMO International Cloud Atlas: levels](https://cloudatlas.wmo.int/en/some-useful-concepts-levels.html): 10 genera mô tả hình thái, các dải độ cao vùng nhiệt đới chồng lấn; Cu/Cb có thể xuyên tầng. [Cu mediocris/congestus](https://cloudatlas.wmo.int/cl-2.html): độ phát triển theo phương đứng, congestus có thể sinh mưa rào. [Ns](https://cloudatlas.wmo.int/en/definition-nimbostratus-ns.html): mưa tương đối liên tục, lớp dày và có thể có mây thấp rách bên dưới. Không dùng bảng độ cao minh họa làm độ cao gán cứng.
- [DATA provider: hourly variable definitions](https://open-meteo.com/en/docs): phân lớp low đến 3 km, mid 3–8 km, high từ 8 km; độ phủ tức thời khác lượng mưa tích lũy giờ trước. Các dải cao độ mô hình chỉ là dải giới hạn, không phải quan trắc chân hoặc đỉnh. AGL trừ cao độ lưới gốc, không phải cao độ đường băng.
- [METAR description](https://www.weather.gov/asos/METAR.html): trần là chân lớp che phủ đủ mức thấp nhất. Tỷ lệ lưới NWP không tương đương lượng mây tại sân bay; mọi trần là kịch bản ước lượng, không phải mã METAR.
- Các ngưỡng gate và trọng số là tiên nghiệm bán thực nghiệm, chưa được hiệu chuẩn với quan trắc. Dấu "?" là ứng viên; nhóm Ci/Cs/Cc và As/Ac có thể không phân biệt được do thiếu hình thái. Không tuyên bố chính xác từng loại chỉ từ độ phủ NWP.

## Cấu trúc V3.5
- Giữ pipeline V3.4 để bảo toàn 45 bộ hệ số địa phương và hệ thống tầm nhìn. Tại mỗi giờ, đọc các lớp thấp/trung/cao >=10%, độ ẩm, chênh lệch T–Td, CAPE, chuyển động đứng 700 hPa, mã thời tiết và các giờ liền kề; không dùng giờ cách quãng.
- St/Sc theo độ cao chân, độ ẩm và mức ổn định; Cu fra/St khi có tầng thấp rời rạc, ẩm/giáng thủy và tín hiệu biến thiên/gió. Cu hum/med/con dựa trên độ phát triển đứng khi hồ sơ có đủ mẫu, kết hợp CAPE, độ ẩm và mưa rào. Cb phải có mã dông hoặc hỗ trợ mạnh đồng thời từ nhiều biến; không dùng mưa đơn lẻ làm bằng chứng Cb. As/Ac theo tính liên tục/độ phủ và điều kiện động lực; Ci/Cs/Cc là các ứng viên hình thái yếu. Ns khi mưa tầng liên tục (ít nhất hai giờ liền kề), không có mưa rào, mây trung đủ, cột ẩm 850/700 hPa và đối lưu yếu; không gán Ns từ riêng mưa phùn hoặc mây cao.
- Chân thấp dùng LCL 122(T–Td) m nhân hệ số địa phương hoặc ranh giới hồ sơ thẳng đứng. Thêm kịch bản chân khi tầng thấp từ 15% và ẩm đủ, không tự sinh mây thấp. Khi hồ sơ có ranh giới, cho phép lớp thấp xuyên tầng trung/cao; không lấp khoảng trống hồ sơ.
- Trần: giữ số V3.4 có căn cứ; chỉ ghép chân–trần vào một lớp St rất dày khi độ phủ >=95%, ẩm cao, ổn định, tồn tại nhiều giờ (giữ trung tâm VVTX). Dải kịch bản thấp từ mây lớp thấp có căn cứ; tầng trung/cao đủ phủ có thể là trần nếu chưa rõ ranh giới. **Không gán trần cao chỉ vì mây cao nhiều trong mưa.** Sương che khuất không có số VV.
- Đỉnh: giữ đỉnh lớp thấp riêng, thêm kịch bản trần giới hạn bởi mẫu khí khô 850 hoặc 700 hPa trên chân, chỉ với chế độ nông không phải Ns/Cb/Cu con. Đỉnh cao nhất bằng số đòi hỏi hồ sơ đầy đủ, có mẫu quang phía trên, nhất quán với các tầng được báo. Nếu thiếu: hiện dải tầng mô hình, tầng cao là cận dưới mở, không đặt sẵn đỉnh cao. Dải không phải khoảng tin cậy hay độ cao chính xác; không tô mức nguy hiểm theo dải.
- Mưa: giữ nguyên precipitation/rain/showers, mã WMO và chỉ số dông V3.4. Index từ PoP NWP, với lượng mưa dương bổ sung (100-PoP) * [0.15 + 0.08*Ns*persistence + 0.03*showers] * (0.5+0.5*moisture) * (1-exp(-amount/0.6)); cắt 0–100. Không tăng vì mây cao; khi khô không mã mưa, chỉ giảm tối đa 12 điểm nếu thiếu thấp/trung và ít hỗ trợ ẩm. Không hiệu chuẩn xác suất. Không cộng chồng các thành phần mưa; biểu diễn max gốc nhất quán, CSV lưu riêng từng trường.
- Bảng giờ, so sánh, biểu đồ, bản tin và CSV dùng cùng chẩn đoán, mã ngắn có dấu ?, các dải có nhãn và nét chấm riêng.

## Đối chứng trên DATA latest thực tế
Snapshot 45 khóa đọc trực tiếp từ kho DATA, 21 điểm cycle 07:00 ngày 27/12 (UTC+7), 23 cycle 01:00 ngày 27/12, 1 cycle 19:00 ngày 26/12. Tổng 10.800 giờ nguồn, 10.799 hợp lệ (bỏ một giờ thiếu QC); 10.079 từ 16h 27/12 trở đi. Tất cả 45 có cao độ lưới, **0/45 có hồ sơ mây áp suất trong snapshot**. Không sử dụng METAR hoặc sản phẩm SANBAY.

| Chỉ tiêu trong 10.079 giờ từ mốc cắt | V3.4 | V3.5 |
|---|---:|---:|
| Có lượng mưa dương | 1.993 | 1.993 |
| Chân mây có số ước lượng | 4.162 | 4.452 |
| Trần mây có số ước lượng | 2.424 | 2.424 |
| Đỉnh cao nhất có số | 1.200 | 1.257 |
| Đỉnh lớp thấp có số | 2.531 | 2.780 |
| Trần ước lượng dưới 1.000 ft | 194 | 356 |
| Chân chưa rõ nhưng có dải tầng | 0 | 3.168 |
| Trần chưa rõ nhưng có dải có điều kiện | 0 | 890 |
| Đỉnh chưa rõ nhưng có dải tầng | 0 | 5.789 |
| Ns ứng viên | 0 | 8 |

Ca Trường Sa Lớn ngày 28/12: các giờ 02–04 và 06 có Cu fra/St? kèm ứng viên mây trung/cao; 05,07,08 là St/Sc? kèm tầng trên. Mưa 0,3/0,1/0,1/0,3/0,4/1,1/0,2 mm không đổi. Vẫn chưa rõ trần/đỉnh chính xác nếu thiếu hồ sơ; không gán trần mây cao trong mưa. Dải tầng cao là cận dưới mở, không phải dự báo đỉnh 8 km.
- Replay mọi giờ: bất biến visibility_raw, visibility_m, kịch bản thấp, gió, nhiệt, điểm sương, mã WMO, thunder_probability; ba trường lượng mưa đúng nguồn; kiểm tra chân<=trần<=đỉnh nếu biết, giữ kịch bản thấp <1.000 ft có căn cứ, không tạo trần trong sương che khuất; tất cả dải hợp lệ.
- 64 kiểm thử logic (55 cũ + 9 mới). Fixture kiểm tra 10 genera, 4 dạng Cu, Ns không gán từ mưa phùn, mưa rào hoặc giờ cách quãng, mây cao không kích mưa, profile đầy đủ và thiếu mẫu, phân biệt trần/chân. CI suite test_v34 nạp cả kiểm thử V3.5. Cb không xuất hiện trong snapshot mùa đông này, được kiểm tra bằng fixture; các dạng Cc/Cs vẫn là nhóm ứng viên chứ không khẳng định ảnh mây.
- Đây là kiểm chứng hồi quy và nhất quán trên dữ liệu NWP, **không phải kiểm định độ chính xác theo quan trắc**. Tăng số giờ có dải tầng không đồng nghĩa tăng độ chính xác. Dữ liệu mới từ bộ thu profile V3.4 sẽ được dùng khi có thực tế; không tự tải thêm nguồn khi app chạy. Dự báo nghiên cứu không thay thế METAR/TAF hay quyết định an toàn bay.
