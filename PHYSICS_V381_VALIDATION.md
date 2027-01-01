# V3.8.1 — Visibility Physics, kiểm chứng hồi cứu
## Phạm vi và phương pháp
Giữ chính xác mã chuỗi V3.8, thêm bước hậu xử lý cuối cùng chỉ cho tầm nhìn chính của 11 điểm miền Trung ven biển/bán đảo. 5 điểm được yêu cầu: Chu Lai (VVCA), Đà Nẵng (VVDN), Phù Cát (VVPC), Tuy Hòa (VVTH), Phú Bài (VVPB); 6 điểm tương tự: Vinh, Đồng Hới, Nước Mặn, Cam Ranh, Thành Sơn, Phan Thiết. Hệ số từng điểm là tiên nghiệm bán thực nghiệm, không phải hệ số MOS đã hiệu chuẩn. Chỉ VVCA và VVPB có đối chứng dự báo lịch sử ghép quan trắc cùng giờ.

V3.8 giữ nguyên tầm nhìn gốc và kịch bản thấp. V3.8.1 phục hồi có điều kiện khi IFS/GFS cùng giờ thực sự có mặt, tầm nhìn gốc khớp IFS, GFS cao hơn, trời không mưa hoặc mưa phùn rất nhẹ, nhiệt ẩm không hỗ trợ rõ sương mù. Không áp dụng cho FG, mưa rào, dông, mưa vừa/mưa lớn, tầm nhìn mô hình/chính dưới 1000 m. Dùng beta=−ln(0.05)/V, beta_new=(1−w)*beta_raw+w*beta_GFS+max(0,beta_V38−beta_raw)*(1−relief). w và relief giảm theo độ bão hòa, gió biển, mùa mưa, mây thấp và khả năng pha trộn; không cộng thêm phần tắt sáng đã tính trong mô hình. Nếu thiếu thành viên hoặc tín hiệu không đủ, giữ V3.8. Không tăng vượt ngưỡng 3000 m khi bất kỳ mô hình có tầm nhìn thấp mà V3.8 đã dưới ngưỡng; các điểm chưa ghép quan trắc không tăng vượt ngưỡng 1000/3000/5000 m so với V3.8. Nhánh V3.8 vẫn gọi được để hồi cứu.

## Dữ liệu kiểm chứng
Bốn tập METAR lịch sử năm 2026 (VVCA, VVPB, VVDN, VVTH) của người dùng. Chỉ Chu Lai và Phú Bài có đủ ngày dự báo archive trùng quan trắc. Chọn mỗi ngày phiên DATA được thu trước 00:00 địa phương, ghép METAR định kỳ đúng giờ hợp lệ, không dùng số liệu quan trắc tương lai trong dự báo. Giới hạn tầm nhìn tại 10000 m khi so sánh vì METAR 9999/CAVOK chỉ xác nhận ít nhất 10 km. Có 493 cặp hợp lệ: VVCA 381 (16–31/12), VVPB 112 (27–31/12). Hai tập sau theo thời gian (VVCA 26–31/12 và VVPB 30–31/12) là đối chứng nhạy cảm bổ sung, không phải thí nghiệm mù độc lập: thiết kế đã xem thống kê cùng giai đoạn. Không công bố dữ liệu gốc/quan trắc.

| Điểm | V3.8 MAE (m) | V3.8.1 MAE (m) | IFS gốc MAE (m) | GFS gốc MAE (m) |
|---|---:|---:|---:|---:|
| VVCA | 2766.20 | 2429.66 | 2191.92 | 885.30 |
| VVPB | 2734.41 | 2336.45 | 2418.48 | 1336.16 |
| VVCA giai đoạn sau (142) | 2124.46 | 1716.25 | 1744.08 | 1095.21 |
| VVPB giai đoạn sau (43) | 3381.91 | 2691.93 | 2931.86 | 1712.79 |

| Điểm | Ngưỡng m | V3.8 đúng / báo khống / bỏ sót | V3.8.1 đúng / báo khống / bỏ sót |
|---|---:|---|---|
| VVCA | <3000 | 6 / 72 / 9 | 6 / 70 / 9 |
| VVPB | <3000 | 2 / 25 / 2 | 2 / 25 / 2 |
| VVCA | <1000 | 0 / 8 / 0 | 0 / 8 / 0 |
| VVPB | <1000 | 2 / 17 / 0 | 2 / 17 / 0 |

GFS riêng lẻ có MAE nhỏ hơn nhưng bỏ sót 17/19 trường hợp dưới 3000 m và cả 2/2 trường hợp dưới 1000 m trong các cặp này. V3.8.1 chưa loại được nhiều báo khống do IFS dự báo FG, cũng chưa cải thiện độ nhạy dưới 1000 m. VVCA không có trường hợp quan trắc dưới 1000 m trong đoạn ghép. Mẫu nhỏ và thiên về tháng 12, không có kết luận chính xác cho mọi tháng hoặc các điểm chưa ghép quan trắc.

## Regression và phạm vi tác động
Chạy lại 45/45 điểm với DATA gốc thu ngày 31/12/2026: 10799/10800 giờ qua kiểm tra đầu vào, 1 giờ VNHL bị loại giống V3.8. Đủ trường tầm nhìn IFS/GFS cho 2640/2640 giờ ở 11 điểm. 1173 giờ thay đổi tầm nhìn chính, 1 giờ vượt ngưỡng 3000 m tại nhóm ghép quan trắc, không có giờ vượt ngưỡng 1000 m. So sánh từng trường và chẩn đoán: giữ nguyên mây (dạng, đáy, đỉnh), nhiệt độ, điểm sương, gió/hướng/gió giật, mưa/lượng mưa, mã WMO, chỉ số mưa/dông, kịch bản tầm nhìn thấp, tầm nhìn gốc; chỉ tầm nhìn chính, nguồn/chẩn đoán liên quan và định danh phiên bản thay đổi. 34 điểm ngoài phạm vi giữ nguyên mọi giá trị dự báo. 101 kiểm thử cục bộ (không gồm UI Streamlit thực; CI có AppTest). Không thay DATA collector, Supabase hoặc SANBAY. Sản phẩm nghiên cứu, không thay METAR/TAF chính thức.
