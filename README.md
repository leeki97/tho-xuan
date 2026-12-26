# THO-XUAN Physics V3.0 — dự báo khí tượng sân bay
Một ứng dụng Streamlit độc lập cho 22 sân bay. Không tái sử dụng kết quả SANBAY.
Mở [web chính](https://dubaosanbay.streamlit.app/).

- `raw_source.py`, `batch_forecast.py`: đọc bản NWP mới nhất từ DATA gốc, kiểm tra
  đơn vị/vị trí/thời gian, tính hàng loạt; lỗi một sân bay không thay thế bằng giá trị giả.
- `independent_forecast.py`, `airport_physics.py`, `physics_v3.py`, `site_profiles.py`:
  mô hình vật lý bán thực nghiệm và 22 hồ sơ riêng; kịch bản tầm nhìn thấp, trần thấp,
  gió ổn định ban đêm, mùa mưa/đối lưu, hướng ẩm/khô.
- `risk_summary.py`: lọc ngưỡng và gom giờ liên tiếp, không nối qua dữ liệu thiếu.
- `app.py`, `ui/`: tổng quan, so sánh 22 sân bay theo đúng ngày và giờ (màu sàng lọc), bảng giờ/CSV kiểu V2, biểu đồ, hình thế toàn hạn 10 ngày kiểu V2, tài liệu có tìm kiếm; đáp ứng màn hình nhỏ và lớn.
- `history_store.py`: lịch sử dự báo độc lập cục bộ, không phải METAR.
- Xem [nguồn và cấu hình](RAW_DATA_THOXUAN.md) và [kiểm định V3](PHYSICS_V3_VALIDATION.md).

## Chạy và kiểm thử
```bash
pip install -r requirements.txt
python -m unittest -v test_raw_independence test_airport_physics test_v3 test_comparison test_v3_ui
streamlit run app.py
```

App tự kiểm tra DATA mỗi 5 phút khi có phiên mở; không phải worker lưu dự báo 24/7.
Đây là dự báo nghiên cứu, không thay thế METAR/TAF chính thức hay quyết định an toàn bay.

Giao diện mặc định cố định 240 giờ (chỉ hiện dữ liệu thực có). Bảng so sánh không nội suy giờ thiếu. Chỉ biểu đồ mây còn đường trần mây ước lượng; tổng quan và bảng giờ hiển thị chân/đỉnh mây. Màu là ngưỡng sàng lọc nghiên cứu, không phải tiêu chuẩn khai thác.
