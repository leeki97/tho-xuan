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


## V3.0 (26/12/2026)
Một truy vấn GET đọc bản mới nhất cho cả 22 khóa (mirror công khai), hoặc tối đa
4 truy vấn song song cho kho riêng. Không ghi Supabase. Mỗi sân bay được QC/tính
độc lập với bộ hồ sơ tương ứng; lỗi một nơi không chặn nơi khác. Chỉ fallback
raw cache còn giờ dự báo, ghi nhãn bản cũ. VVPL là khóa DATA của Pleiku,
hiển thị VVPK như trước. Giờ gốc yêu cầu UTC+7 khi metadata có mặt.
Runtime không dùng METAR. V3 lưu lịch sử cục bộ riêng trong
`tho_xuan_raw_history_v3.db` (lead tối đa 48h, giữ 7 ngày); khi Streamlit ngủ
không có bảo đảm thu thập liên tục. Không thay đổi DATA, SANBAY, schema hay quyền.
Xem PHYSICS_V3_VALIDATION.md.

## Mở rộng danh mục
45 điểm THO-XUAN (21 cũ + 24 mới); Móng Cái không hiển thị. DATA giữ khóa cũ
cho SANBAY. Kho latest được giới hạn chính xác theo whitelist, không cấp quyền
mới. Chia truy vấn GET tối đa 16 khóa; điểm chưa có dữ liệu hiển thị thiếu DATA.
