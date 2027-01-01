# V4.2 — kiểm chứng nội bộ 01/01/2027 (UTC+7)

## Dữ liệu và phương pháp

- 45 điểm DUBAOSANBAY: chỉ đọc dữ liệu NWP gốc của SANBAY_DATA. Không đọc sản phẩm SANBAY, không gọi METAR lúc dự báo. Tập địa hình/mặt đệm tĩnh 16 hướng đã thu trong DATA.
- Tầm nhìn chính và kịch bản thấp bắt đầu từ **visibility_ecmwf_ifs** (hoặc trường visibility trong IFS riêng), không dùng visibility Best Match, GFS, ICON hay dự báo cũ. Không dùng hồ sơ/PBL GFS cho tầm nhìn. Best Match phi tầm nhìn có nguồn mô hình không định danh; không tuyên bố toàn bộ trường khí tượng là IFS.
- Sử dụng định luật suy giảm quang học (K=-ln 0,02), hiệu chỉnh bổ sung có ngưỡng khi có bằng chứng độc lập về sương bức xạ, thung lũng, gió biển, lớp ẩm nông. Không tính mưa hai lần. IFS <1000m được giữ; với IFS 1000–2999m, chỉ được nâng dự báo chính nếu MOS riêng địa phương và gió/độ hụt điểm sương hỗ trợ, giữ kịch bản thấp từ IFS.
- MOS ridge có ràng buộc, fit từ dữ liệu đã ghép lịch sử của đúng trạm; trạm khác chỉ dùng vật lý. VVCA/VVPB/VVTX có số mẫu tốt hơn; VVDN chỉ 35 giờ huấn luyện, 13 giờ kiểm tra, toàn bộ quan trắc không dưới 3km; không khẳng định mô hình VVDN đã học được sự kiện tầm nhìn thấp. Fit script nhận cặp dữ liệu được cấp quyền; không công khai METAR thô.
- Mây: profile mực áp suất của một nguồn, một lưới, một trục giờ. Bỏ mực dưới đất; không nội suy qua khoảng mực mất. Biên tại che phủ 20% là quy tắc chẩn đoán nghiên cứu, không phải biên mây đo. Chân/đỉnh có điểm ước lượng nếu khoảng mẫu lân cận ≤400/1000m tương ứng, nếu không hiển thị khoảng hoặc cận dưới. Đỉnh lớp thấp phân biệt đỉnh cao nhất; không dựng đỉnh từ tên mây. VVTX có thể dùng ước lượng LCL khi hồ sơ thiếu nhưng có nhiệt ẩm/mây thấp hỗ trợ; ở điểm khác chỉ nêu khoảng. Không xem sương che khuất là chân mây đã đo.
- Độ cao AGL theo mốc lưới DATA; không phải độ cao đo từ đường băng. Mưa, mưa rào, xác suất mưa vẫn lấy DATA gốc.

## So sánh tầm nhìn theo thời gian

986 cặp giờ, 985 có tầm nhìn quan trắc; 348 mẫu ở các ngày cuối không đưa vào hệ số fit, 9 sân bay. Dùng đúng bản DATA trước thời điểm quan trắc, không điền ngược dự báo hiện tại để đánh giá. MAE tính trên min(10000m, tầm nhìn) vì METAR 9999 chỉ cho biết ≥10km. Tập ngày cuối đã dùng trong quá trình lựa chọn phương án, **không phải kiểm định độc lập triển khai tương lai**.

| Trạm | N | MAE V3.8.1 (m) | MAE V4.2 (m) | Bắt đúng <3km cũ→mới | Bỏ sót <3km | Báo sai <3km |
|---|---:|---:|---:|---:|---:|---:|
| VVCA Chu Lai | 142 | 1716.2 | 1147.3 | 0→0 | 5→5 | 18→4 |
| VVPB Phú Bài | 43 | 2691.9 | 2640.0 | 2→2 | 0→0 | 14→13 |
| VVTX Thọ Xuân | 85 | 2323.3 | 1402.6 | 0→5 | 9→4 | 3→9 |
| VVDN Đà Nẵng | 13 | 2968.7 | 1000.0 | 0→0 | 0→0 | 1→0 |
| VVCI, VVCR, VVCT, VVNB, VVTS | 65 | 0 | 0 | 0→0 | 0→0 | 0→0 |
| Tổng | 348 | 1711.3 | 1174.3 | 2→7 | 14→9 | 36→26 |

Giảm MAE 31,4% trên mẫu kiểm tra. Ngưỡng <1km: 2/2 bắt đúng, 9 báo sai, không đổi. Số mẫu nghiêm trọng quá ít, Chu Lai vẫn bỏ sót 5/5; không thể khẳng định đạt chuẩn nghiệp vụ. Chi tiết: validation_v42_visibility.json.

## Hình học mây và toàn mạng

- Thử bản ngày 01/01 có hồ sơ áp suất tại 44/45 điểm: 11.876/11.880 giờ hợp lệ (4 giờ loại vì T/Td mâu thuẫn). 11.612 giờ có hồ sơ. Các tầng có mẫu mây được kiểm tra chân ≤ mẫu mây đầu ≤ mẫu cuối ≤ đỉnh; không ghép hai mô hình; không chế tạo đỉnh khi thiếu mẫu quang trên.
- Đợt core 20:00 UTC+7: 45/45 điểm, 11.880/11.880 giờ đủ IFS định danh; hồ sơ thẳng đứng mới bị xóa khi đổi kỳ core nên cần tiến trình bổ sung. DATA được nâng cấp ưu tiên thu hồ sơ mây ở cả 45 điểm trước trường phụ. Web không dùng hồ sơ kỳ cũ một cách âm thầm.
- METAR có đáy mây, không có đỉnh đầy đủ. Nhiều bản lưu cũ không có profile áp suất: không thể so sánh sai số đáy/đỉnh trên tập đồng nhất đủ lớn. VVTX: 47 ước lượng LCL có MAE 105,1 m, 72/85 khoảng khác chứa báo cáo đáy; đây là mẫu sử dụng có chọn lọc, không so trực tiếp MAE toàn tập cũ. Với VVCA/VVPB, độ phân giải/độ ẩm không đủ để chốt chân nên dùng khoảng; không khẳng định đã cải thiện MAE chân mây.
- Không có radar, ceilometer, đỉnh mây vệ tinh hoặc quan trắc thường xuyên để kiểm định đỉnh; kiểm chứng hình học khác kiểm định độ chính xác. Kết quả trên 45 điểm là kiểm thử dữ liệu và hợp đồng vật lý, không phải 45 trạm có METAR.
- Tham khảo: ECMWF Forecast User Guide, Section 9.4 Visibility (https://confluence.ecmwf.int/spaces/FUG/pages/673551698/Section%2B9.4%2BVisibility); WMO Cloud Atlas — Levels (https://cloudatlas.wmo.int/en/some-useful-concepts-levels.html).

**Dùng nghiên cứu, không thay thế METAR/TAF/bản tin khí tượng chính thức, không dùng để quyết định an toàn bay.**
