# DUBAOSANBAY Physics V3.8 — dự báo khí tượng sân bay
Một ứng dụng Streamlit độc lập cho 45 điểm dự báo. Không tái sử dụng kết quả SANBAY.
Mở [web chính](https://dubaosanbay.streamlit.app/).

- `raw_source.py`, `batch_forecast.py`: đọc bản NWP mới nhất từ DATA gốc, kiểm tra
  đơn vị/vị trí/thời gian, tính hàng loạt; lỗi một sân bay không thay thế bằng giá trị giả.
- `independent_forecast.py`, `airport_physics.py`, `physics_v3.py`, `physics_v31.py`, `physics_v32.py`, `site_profiles.py`:
  mô hình vật lý bán thực nghiệm và 45 hồ sơ riêng; tầng biên ổn định, nhiệt–ẩm, tầm nhìn thấp, chân/đỉnh/trần mây ước lượng,
  gió ổn định ban đêm, mùa mưa/đối lưu, hướng ẩm/khô.
- `risk_summary.py`: lọc ngưỡng và gom giờ liên tiếp, không nối qua dữ liệu thiếu.
- `app.py`, `ui/`: hình thế toàn hạn 10 ngày, bảng giờ/CSV kiểu V2, biểu đồ, so sánh sân bay theo ngày/giờ (màu sàng lọc, danh sách tùy chọn), tài liệu có tìm kiếm; đáp ứng màn hình nhỏ và lớn.
- `history_store.py`: lịch sử dự báo độc lập cục bộ, không phải METAR.
- Xem [nguồn và cấu hình](RAW_DATA_THOXUAN.md) và [kiểm định V3](PHYSICS_V3_VALIDATION.md).

## Chạy và kiểm thử
```bash
pip install -r requirements.txt
python -m unittest -v test_raw_independence test_airport_physics test_v3 test_v31 test_v32 test_v33 test_v34 test_v35 test_v36 test_v37 test_v38 test_comparison test_v3_ui
streamlit run app.py
```

App tự kiểm tra DATA mỗi 5 phút khi có phiên mở; không phải worker lưu dự báo 24/7.
Đây là dự báo nghiên cứu, không thay thế METAR/TAF chính thức hay quyết định an toàn bay.

Giao diện mặc định cố định 240 giờ (chỉ hiện dữ liệu thực có). Bảng so sánh không nội suy giờ thiếu. Bảng giờ, biểu đồ và so sánh thống nhất đáy mây thấp nhất và đỉnh cao nhất ước lượng; trần mây không hiển thị. Màu là ngưỡng sàng lọc nghiên cứu, không phải tiêu chuẩn khai thác.


## Mở rộng danh mục
Bỏ VVMC ở riêng DUBAOSANBAY; 21 khóa DATA cũ giữ nguyên và 24 điểm bổ sung.
Mã X-* là mã nội bộ. Các đảo xa, vùng sân bay dã chiến cũ, dự án hoặc sân bay
chuyên dụng được ghi loại và dùng điểm đại diện, không phải hạ tầng khai thác
đã xác nhận. 24 hồ sơ mới là tiên nghiệm địa hình chưa kiểm chứng bằng METAR.
Chỉ dự báo khi DATA gốc có giờ đủ QC; không chuyển kết quả SANBAY hoặc tự tạo giá trị.
Danh sách so sánh được lưu ở tham số compare của liên kết.

## V3.1
Xem [công thức và kiểm thử V3.1](PHYSICS_V31_VALIDATION.md). Giữ nguyên khóa máy chủ DATA, lịch sử và đường dẫn Streamlit; đổi tên hiển thị DUBAOSANBAY, bỏ danh sách sân bay ưu tiên. Chọn riêng trong bảng so sánh vẫn được lưu vào liên kết.


## V3.2
Xem [kiểm định V3.2](PHYSICS_V32_VALIDATION.md). Phân biệt dự báo tầm nhìn chính và kịch bản thấp; điều kiện mây tầng thấp, chân mây mưa rào, đỉnh mây giới hạn bởi lớp khô. Giữ 45 hồ sơ địa phương, chỉ đọc DATA gốc. V3.1 còn dùng được cho hồi cứu.

## V3.3 Marine Physics (15 điểm)
[Xem đối chứng và giới hạn](PHYSICS_V33_VALIDATION.md). Chỉ thay đổi phần
chân/trần/đỉnh mây của 15 điểm biển; các yếu tố khác và 30 địa điểm còn lại
giữ V3.2. Tách đỉnh lớp thấp và đỉnh cao nhất, không suy độ cao mây cao từ
tỷ lệ phủ. Nhận hồ sơ mây/độ cao 16 mực áp suất trong DATA gốc nếu có; nếu
thiếu, hiển thị tín hiệu mây trung/cao và kịch bản lớp thấp, không tự tạo độ
cao giả. Không cần METAR, không đọc sản phẩm SANBAY.

## V3.4 Cloud–Rain (45 điểm)
[Xem công thức, replay và giới hạn](PHYSICS_V34_VALIDATION.md). Mọi tầng có tín hiệu được liệt kê ngắn gọn, không gán loại mây chiếm ưu thế. Giữ lượng mưa DATA nguyên gốc, phân biệt thời điểm mây với lượng mưa tích lũy giờ liền trước; tách chỉ số mưa khỏi loại mây cao. Cả 45 điểm nhận hồ sơ mây theo mực áp suất nếu có.

## V3.5 Cloud Classification Physics (45 điểm)
[Xem phương pháp, đối chứng và giới hạn](PHYSICS_V35_VALIDATION.md). Nhận dạng ứng viên 10 loại mây và Cu fra/hum/med/con, Ns trong mưa tầng ẩm kéo dài, từng tầng độc lập. Dấu ? là ứng viên, không phải hình thái thực đo. Dải tầng được hiển thị riêng với số ước lượng chân/trần/đỉnh; không tự suy ra trần cao khi đang có mưa. Lượng mưa DATA, mã WMO, gió, nhiệt độ và tầm nhìn không đổi.

## V3.6 Vertical Cloud Physics (45 điểm)
[Xem kiểm chứng](PHYSICS_V36_VALIDATION.md). Ước tính LCL theo Bolton, tập trung
chân mây thấp; phân giải từng lớp từ dữ liệu áp suất và phân loại theo chân,
độ dày, gradient nhiệt và hiện tượng, không gán loại mây cao từ riêng độ phủ.
Đọc hồ sơ bổ sung GFS/IFS gốc có nguồn, cùng giờ và kiểm tra vị trí; không trộn
các mực áp suất khác mô hình. Hiển thị số điểm/giờ có hồ sơ thực tế, giữ ứng
viên và dải khi thiếu. Giữ các công thức tầm nhìn, gió và mưa DATA nguyên gốc.


## V3.7 Cloud Morphology (45 điểm)
[Xem công thức, kiểm chứng và giới hạn](PHYSICS_V37_VALIDATION.md). Nhận dạng theo vùng độ cao điển hình của tài liệu người dùng và WMO, bề dày, độ phủ, nhiệt ẩm, đối lưu và mưa. Bảo toàn hình học V3.6.1; chẩn đoán từng lớp và giữ khoảng chưa xác định thay vì gán số giả.

## Tính sẵn độc lập khi không mở web

`.github/workflows/precompute.yml` kiểm tra bản DATA mới mỗi 15 phút và khi cập nhật mã. Worker chỉ đọc mirror NWP gốc bằng khóa publishable; tính riêng V3.7 cho điểm thay đổi, lưu bảng so sánh gọn theo giờ (cả 45 điểm, hai đơn vị gió/mây) tại nhánh `forecast-cache`. Đây là dữ liệu dự báo nghiên cứu đã hiển thị công khai trên web, không phải raw archive hay khóa bí mật. Không ghi Supabase và không dùng dự báo SANBAY. Web ưu tiên bản tính sẵn khớp phiên bản/công thức, kiểm tra lại mỗi 5 phút; nếu thiếu bản hợp lệ thì dùng cơ chế tính nền hiện có. GitHub Actions có thể chạy muộn so với lịch, không cam kết thời gian tuyệt đối. Các tab xem riêng vẫn tính theo yêu cầu; lịch sử cục bộ không tạo khi web đóng.

## V3.8 — hình học chân và đỉnh mây
Xem [kiểm chứng V3.8](PHYSICS_V38_VALIDATION.md). Ưu tiên các lớp có hồ sơ DATA nhất quán; khi chỉ có thông tin bề mặt, báo khoảng kịch bản theo dạng mây và LCL, không biến bề dày điển hình thành giới hạn vật lý cứng. Đỉnh từng lớp và đỉnh cao nhất được phân biệt. Không đổi tầm nhìn, gió, mưa hay số chân mây đã xác định; không dùng sản phẩm SANBAY.

## V3.9 — Coastal & Marine Physics
- 29 điểm ven biển/đảo (kể cả Cà Mau), mỗi điểm giữ tiên nghiệm gió ẩm, địa hình và mùa riêng.
- Tầm nhìn của cả 45 điểm dùng IFS định danh, ICON nếu IFS không có đúng giờ. Không sử dụng giá trị tầm nhìn GFS hay Best Match không rõ mô hình; thiếu cả hai thì báo thiếu giờ, không tự tạo 10 km.
- SST theo lưới biển, độ cao lớp biên và gió 100 m từ DATA gốc là trường bổ sung. Nếu chỉ có PBL/gió 100 m GFS, hiển thị độ phủ và dùng cho đối chiếu lớp mây; không sử dụng trường GFS này để tăng/giảm tầm nhìn. Dùng nhiệt độ điểm sương trừ SST/nhiệt độ bề mặt, hướng gió, độ bão hòa, độ ẩm và tính duy trì để chọn phần dư suy giảm tầm nhìn; không cộng chồng phần dư cũ. Gió vừa không tự loại trừ sương mù bình lưu. Không nâng qua ngưỡng 3 km của tầm nhìn gốc IFS/ICON ở các điểm ven biển.
- Dùng hồ sơ mây thực sự có mẫu cùng lưới/mô hình; đỉnh của lớp St/Sc thấp có thể được giới hạn trong kịch bản nếu hồ sơ chứa mẫu nghịch nhiệt và lớp khô ngay phía trên. Không cắt đỉnh mây đối lưu sâu, không đánh đồng lớp biên với đỉnh mây. Khi không có hồ sơ, khoảng chân/đỉnh là kịch bản vật lý; không phải quan trắc.
- Các trường mới không bắt buộc để có bản dự báo cơ bản; báo rõ độ phủ SST, PBL và hồ sơ. Không dùng sản phẩm SANBAY, không yêu cầu METAR thường xuyên. Các tiên nghiệm chưa hiệu chuẩn độc lập, không thay thế TAF/METAR chính thức.

## V4.0 — Physics–MOS từ METAR lịch sử

- Giữ độc lập SANBAY_DATA, IFS/ICON định danh cho tầm nhìn của cả 45 điểm. V3.9 vẫn là đường đối chiếu tính lại; không cần tải METAR lúc vận hành.
- Bốn sân bay có tiên nghiệm khí hậu từ METAR: Chu Lai (VVCA), Phú Bài (VVPB), Đà Nẵng (VVDN), Tuy Hòa (VVTH). Chỉ VVCA/VVPB có cặp DATA lịch sử để hồi cứu; không coi hai điểm còn lại là MOS đã kiểm định. Tại bảy điểm ven biển tương tự, chỉ dùng cơ chế giảm phần dư tắt sáng khi thiếu hỗ trợ, không sao chép hệ số MOS và không nâng qua ngưỡng 1/3/5 km.
- Dùng phần dư tắt sáng có điều kiện: khi khô hoặc mưa phùn nhẹ, không gần bão hòa có hỗ trợ rõ, không có mô hình định danh báo tầm nhìn dưới 3 km, giảm phần dư V3.9; giữ cảnh báo/kịch bản thấp cũ. Không điều chỉnh lên tầm nhìn gốc dưới 3 km hoặc tầm nhìn V3.9 dưới 1 km, FG, mưa mạnh, dông, sương bình lưu được SST hỗ trợ.
- Chân mây thấp không có hồ sơ đủ tin cậy: phối hợp yếu với khí hậu địa phương theo chế độ mưa/khô và giữ nguyên các ngưỡng đáy thấp. Không chỉnh lớp có mẫu hình học DATA, không tạo đỉnh mây thiếu căn cứ. Khi điều chỉnh chân mây, kiểm tra lại khoảng đỉnh cùng lớp, giới hạn nghịch nhiệt/khô và trần nội bộ.
- Hiệu chỉnh nhỏ gió duy trì và nhiệt/điểm sương chỉ cho các sân bay có cặp kiểm chứng. Giảm trọng số theo mùa và hạn báo; không làm gió duy trì vượt gió giật, không để Td > T; bảo toàn hướng gió, gió giật, lượng mưa, chỉ số dông/mưa và các lớp mây có hồ sơ.
- Kết quả hồi cứu chỉ phản ánh một tập hạn báo và mùa giới hạn; METAR không xác nhận được đỉnh mây và không đủ mẫu dông/tầm nhìn cực thấp để hiệu chuẩn mọi yếu tố. Không dùng cho quyết định khai thác bay. Không lưu hoặc xuất METAR cá nhân cung cấp hay gói DATA lịch sử trong mã/phát hành.
