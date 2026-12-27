# V3.4 Cloud–Rain Physics · 45 điểm · 27/12/2026

Chỉ đọc DATA gốc (Best Match và các trường NWP bổ sung đã có, không đọc sản phẩm SANBAY hoặc METAR). V33 vẫn chọn được để đối chứng. 45 hệ số địa phương LCL và hệ thống tầm nhìn V32/V33 giữ nguyên; không tạo hệ số học máy khi không có quan trắc.

## Quy tắc

- Mỗi tầng thấp/trung/cao có độ phủ từ 10% được nêu riêng. Tín hiệu thấp ổn định ẩm có thể St/Sc; mưa rào/đối lưu có thể Cu/Sc; trung As/Ac; cao khô Ci/Cs/Cc. Chỉ là nhóm nghi ngờ, không phải nhận dạng loài từ ảnh. Cb? là tín hiệu đối lưu có điều kiện. Không chọn riêng tầng có tỷ lệ phủ lớn nhất.
- Giáng thủy tích lũy giờ trước, còn độ phủ mây là giá trị ở mốc giờ. Nếu có mưa nhưng thiếu thấp/trung, ghi chưa rõ tầng mưa, không tự tạo mây thấp hoặc coi Ci gây mưa. Giữ nguyên precipitation, rain, showers. Sàng lọc dùng max của ba trường (không cộng chồng); CSV lưu tách các trường.
- Chỉ số mưa từ PoP gốc + tối đa 20% phần còn lại, nhân (1-exp(-A/0.6)) và hỗ trợ ẩm. Nếu khô, không mưa/không mã mưa, thiếu cả mây thấp và trung, điều chỉnh giảm tối đa 12 điểm theo độ ẩm. Không dùng mây cao để làm tăng chỉ số. Không phải xác suất đã hiệu chuẩn.
- Ước lượng lớp thấp khi độ phủ từ 20%, giữ chân V33 có căn cứ lớp thấp hoặc LCL gần 122(T-Td) m nhân hệ số địa phương; trần có điều kiện từ 65% và hỗ trợ độ ẩm/độ phủ/persistence. Lớp phủ dày ổn định có thể giảm khoảng cách chân–trần, giữ điều chỉnh trung tâm VVTX nếu phù hợp. Kịch bản thấp bảo toàn ngưỡng cảnh báo. Mức 850/700 hPa khô chỉ là giới hạn khả dĩ, không phải nghịch nhiệt đã quan trắc. Không buộc mọi trần bằng chân.
- Hồ sơ đồng nguồn cloud_cover và geopotential_height 16 mực áp suất cho phép nội suy ranh giới 20% khi đủ mẫu liên tiếp. Độ cao AGL so với lưới, không phải cao độ đường băng. Không lấp khoảng trống hoặc cho số đỉnh trung/cao nếu không có hồ sơ đầy đủ. Nếu có lớp thấp, hiển thị đỉnh lớp thấp riêng. Không tự tạo VV khi sương che khuất.
- Giữ đường nhìn, gió, nhiệt, dông và mã WMO gốc theo V33; màu là ngưỡng theo dõi nghiên cứu, không phải giới hạn vận hành.

## Replay thực tế

Đối chứng cùng các payload latest trên 45 khóa DATA; cắt giờ tương lai từ 13h 27/12/2026 giờ Việt Nam. 10.800 giờ nguồn, 10.798 giờ đạt QC, 2 giờ bỏ qua, 10.213 giờ từ mốc cắt. 45/45 điểm. Không dùng METAR.
 
| Chỉ tiêu giờ tương lai | V3.3 | V3.4 |
|---|---:|---:|
| Có lượng mưa dương | 1.977 | 1.977 |
| Mô tả chỉ nghi mây cao Ci/Cs/Cc dù có mưa | 197 | 0 |
| Chân mây có số | 6.561 | 4.188 |
| Trần mây có số | 3.140 | 2.424 |
| Trần dưới 1.000 ft (ước lượng trung tâm) | 68 | 180 |
| Đỉnh mây có số | 5.922 | 1.168 |
| Đỉnh >=20.000 ft | 975 | 0 |

Các số đỉnh cao của bản trước không được xác minh bằng hồ sơ; bản V3.4 tạm để chưa rõ thay vì số cao giả định. Snapshot chưa có giờ sử dụng hồ sơ thẳng đứng; thử nghiệm hồ sơ đầy đủ và thiếu mẫu dùng fixture tổng hợp. Collector bổ sung các trường nguyên gốc cho cả 45 điểm ở các kỳ tiếp theo, khi nhà cung cấp hỗ trợ. 

Kiểm tra mọi giờ: giữ nguyên ba trường lượng mưa, mã WMO, tầm nhìn chính/gốc/kịch bản thấp, gió, nhiệt và chỉ số dông; chân <= trần <= đỉnh khi biết, không xác định đỉnh cao nếu thiếu hồ sơ, giữ kịch bản trần thấp <1.000 ft khi tầng thấp hỗ trợ, không sinh VV. Bảy kiểm thử mới và 48 kiểm thử hồi quy logic chạy tại chỗ. UI chạy trong CI có Streamlit.

Đây là kiểm chứng nhất quán/hồi quy trên NWP và kiểm thử kịch bản, không xác nhận MAE, POD/FAR hoặc độ chính xác với quan trắc. Số trần thấp nhiều hơn không tự chứng minh tốt hơn. Chưa phù hợp làm nguồn duy nhất cho quyết định an toàn bay.
