# Tho-xuan độc lập với SANBAY

Tho-xuan không đọc `sanbay_runs` và không import bộ tính hoặc MOS của SANBAY.
Dữ liệu duy nhất là phản hồi NWP gốc do SANBAY_DATA lưu (Best Match, IFS/ICON/GFS nếu có).
Tính bằng chính `meteorology.py` và `visibility_context.py` của repo tho-xuan.
Bổ sung biến bị thiếu chỉ từ mô hình gốc có đúng đơn vị và đúng giờ; không tạo mặc định.
Bỏ giờ không đủ biến, đánh dấu số giờ QC trên giao diện. Không dùng lịch sử đã
lưu từ sản phẩm SANBAY: raw cache và lịch sử được tách sang DB mới.
Không gọi Open-Meteo trực tiếp để dự báo trong app.

Cấu hình đọc dữ liệu gốc:
- Đặt `SANBAY_RAW_SUPABASE_URL` nếu khác URL dự án đang dùng.
- Nếu kho gốc riêng: thiết lập secret phía máy chủ `SANBAY_RAW_SUPABASE_SECRET_KEY`.
  Không đưa giá trị khóa bí mật vào mã nguồn, CSV, UI hoặc log.
- Nếu chủ dự án đã cho phép endpoint công khai chỉ bản mới nhất: dùng khóa đọc
  `SANBAY_RAW_SUPABASE_READ_KEY` (hoặc publishable key hiện có) với bảng
  `tho_xuan_nwp_latest`. Bảng này chứa nguyên văn raw body từ DATA, không có
  kết quả tính của SANBAY. Không cấp quyền truy cập bảng lịch sử gốc.
- Khi kho không truy cập được: chỉ dùng bản raw riêng lưu trên máy chủ nếu còn
  giờ hợp lệ, nếu không thì báo lỗi. Tuyệt đối không fallback sang SANBAY.

Kiểm thử replay 24/12/2026 phiên 06 UTC: 22/22 sân bay chạy, 5275/5280 giờ hợp lệ,
5 giờ bị bỏ vì biến thiếu/không đạt QC, không lỗi tạo bản tin nhận định.
Đây là kiểm thử kỹ thuật chứ chưa kiểm chứng sai số dự báo độc lập bằng METAR.
Chân mây từ NWP chỉ là ước lượng; không phải trần mây BKN/OVC quan trắc.

## Physics V2 (25/12/2026)
Luồng chính dùng `airport_physics.py` với 22 hồ sơ riêng, chỉ từ NWP gốc;
`visibility_context.py` là nhánh lịch sử, không được cộng dồn với V2.
Xem `PHYSICS_V2_VALIDATION.md` về kiểm định, giới hạn và các ngưỡng.
