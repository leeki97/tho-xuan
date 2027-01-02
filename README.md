# DUBAOSANBAY — Local Microclimate & Vertical Cloud Physics V4.12
Một ứng dụng Streamlit độc lập cho 45 điểm dự báo. Không tái sử dụng kết quả SANBAY.
Mở [web chính](https://dubaosanbay.streamlit.app/).

## V4.12 — Chân và đỉnh mây kế thừa

Chỉ sửa các biên ↺ đã qua điều kiện V4.11. Giữ khung độ cao của tầng hiện tại và quy đổi về địa hình lưới DATA. Khi hai mực kề cách nhau trên 400 đến 800 m và cùng kẹp ngưỡng độ phủ 20% và RH 90%, dùng biên ẩm như khi đọc hồ sơ đầy đủ. Với Cu? hoặc Sc/Cu? tầng thấp, chỉ dịch về mực ngưng kết tối đa 25% khoảng chênh khi ban ngày có xáo trộn và mực này nằm giữa hai mực kề. Nếu thiếu biên ẩm thì giữ kết quả V4.11 cho chân Cu.

Với đỉnh và các chân còn lại ngoài Cu, dùng trung vị cùng tầng trong kỳ cũ (±3 giờ, ít nhất bốn giờ lân cận). Chỉ dịch nửa khoảng cách đến trung vị đã giới hạn trong hai mực kề. Đây là trọng số thử nghiệm. Giữ riêng trần mây và tầm nhìn.

Kiểm tra che hồ sơ ngày 02/01/2027 trên 45 điểm, dùng kết quả khi có hồ sơ DATA đầy đủ làm tham chiếu. MAE tính bằng mét trên các biên kế thừa có đối chiếu, không phải sai số so với quan trắc. Đã dùng cùng đợt này trong quá trình chọn phương pháp.

| Biên | Số cặp | V4.11 | V4.12 |
|---|---:|---:|---:|
| Chân | 267 | 304,0 | 280,6 |
| Chân thấp Cu? và Sc/Cu? | 224 | 139,2 | 112,1 |
| Đỉnh | 591 | 792,5 | 787,4 |

Khi có cả giá trị kỳ trước, trên 257 chân mây sao chép đạt 278,8 m so với V4.12 đạt 280,1 m. Trên 555 đỉnh mây tương ứng là 819,8 và 789,9 m. Cần kiểm chứng thêm ở kỳ khác. Không dùng làm căn cứ khai thác bay.

## V4.11 — Hồ sơ mây giữa các kỳ DATA

Dấu ↺ đánh dấu chân hoặc đỉnh còn thiếu được ước tính từ hồ sơ gốc kỳ trước, cùng điểm và đúng giờ hiệu lực. Kỳ hiện tại được ưu tiên theo giờ. Không kế thừa tiếp từ bản đã hiệu chỉnh. Không đổi tầm nhìn, trần mây hoặc dùng biên bổ sung để phân mức.

Khoảng cách kỳ 6 giờ cho phép hiệu chỉnh áp suất, độ cao địa thế vị, nhiệt độ, độ ẩm và độ phủ. Với 12 giờ, điều kiện ổn định chặt hơn và không tính lớp cao. Với 18 giờ, chỉ giữ thông tin tầng mây trong CSV. Loại từ 24 giờ. Giới hạn thử nghiệm trong 7 ngày sau khi gắn hồ sơ, không bổ sung chân dưới 1.000 ft. Không thay thế quan trắc hay dự báo hàng không chính thức.

## V4.10 — Ước tính theo từng lớp mây

Giữ nguyên các biên đã tính được và trần mây V4.9.1. Dấu ~ đánh dấu biên thử nghiệm, không dùng để xếp mức so sánh. Độ cao tính trên địa hình lưới DATA. Khi có hồ sơ nhiệt ẩm, tìm lớp ẩm liên tục và các mực khô kề bên. Khi thiếu, chỉ xét lớp thấp có dữ liệu nhiệt ẩm, áp suất bề mặt và độ phủ phù hợp. Không suy đỉnh cao nhất từ lớp thấp khi còn mây phía trên.

Nhóm mây dùng cho bề dày được ước tính độc lập với độ cao đang thiếu. Các ngưỡng ẩm, nhóm và độ dày là giả định mô hình. Lớp nghịch nhiệt và chiều cao lớp biên chỉ được dùng khi có dữ liệu. Không áp dụng phương pháp bổ sung cho dông hoặc sương mù có mã tương ứng. Thông tin thử nghiệm, không thay thế quan trắc hay bản tin hàng không.

## V4.9.1 — Nội suy chân và đỉnh mây

Tìm riêng biên dưới và trên theo độ phủ 20% giữa hai mực DATA liền kề, cách nhau tối đa 2.500 m. Dùng độ cao trên địa hình lưới của hồ sơ. Khi thiếu, chỉ nối 1–2 giờ giữa các mốc của cùng bản dự báo có tầng mây và điều kiện tương đồng. Không ngoại suy. Ký hiệu ≈ đánh dấu ước lượng nội suy. Ngưỡng và giới hạn là giả định thử nghiệm. Trần mây giữ phương pháp V4.9.

## V4.9 — Trần trong mưa và nội suy theo giờ

Dùng độ ẩm từ DATA, độ phủ, mưa và chênh nhiệt độ với điểm sương của ICON để kiểm tra lớp mây thấp trong cột khí rất ẩm. Trần dưới 1.000 ft từ nhánh mưa cần tín hiệu cùng loại ở cả hai giờ liền kề. Ngưỡng là giả định thử nghiệm. Khi vị trí mực ẩm 90% không ổn định nếu thay độ ẩm bề mặt 1 điểm phần trăm, hiển thị khoảng hoặc chưa rõ. Chỉ nội suy một giờ giữa hai mốc cùng bản dự báo, không nối chuỗi hay ngoại suy. Ký hiệu ≈ đánh dấu nội suy. Trần thấp có thể bị bỏ sót.

## V4.8 — Chân mây và trần mây

Độ cao tính từ địa hình lưới DATA. Chân mây là đáy lớp thấp nhất có đủ căn cứ. Trần mây xét riêng lớp đầu tiên phủ từ 5/8. Hồ sơ chi tiết chỉ nội suy giữa các mực kề nhau trên mặt đất. Khi thiếu, dùng mực ngưng kết có kiểm tra độ ẩm trên cao cho chân mây. Trần suy từ mực chuyển tiếp 90% độ ẩm giữa 2 m và 850 hPa chỉ là ước tính thử nghiệm khi có đủ mây thấp. Các ngưỡng độ ẩm là giả định mô hình. Trần thử nghiệm từ hồ sơ thưa không tham gia phân mức so sánh và có thể bỏ sót trần thấp. Không xem độ cao chưa rõ là 0 m hoặc quang mây. Không dùng thay METAR/TAF.

## V4.7.2 — Tầm nhìn ở 10 m

So sánh tầm nhìn chính và mức thấp có thể xảy ra theo giờ ở 10 m. Có thể sắp xếp theo mức thấp nhất và lọc dưới 3.000 m hoặc 1.000 m.

## V4.5 — Tầm nhìn 2,5 m và cao độ địa phương

Ước tính thử nghiệm trên 45 điểm từ DATA. [Phương pháp, kiểm chứng và bảng cao độ](PHYSICS_V45_VALIDATION.md).

## V4.4 — Kiểm tra chéo tầm nhìn thấp

Phiên bản mặc định cho 45 điểm. Giảm hiệu chỉnh trùng và xét khả năng mây thấp kéo dài. Giữ kịch bản thấp riêng. [Kết quả và giới hạn](PHYSICS_V44_VALIDATION.md).

## V4.3 — Tầm nhìn 45 điểm

Tầm nhìn IFS không áp trần trên. Hiệu chỉnh bụi CAMS theo độ ẩm, lớp biên, nghịch nhiệt và thông gió theo địa hình khi có dữ liệu. [Kiểm chứng và hạn chế](PHYSICS_V43_VALIDATION.md).

## V4.2.1 — Đồng bộ lượng mây, chân và đỉnh mây

- Mặc định cho 45 điểm. Không cộng tầng mây trái lượng mây DATA 0%, không tự suy đỉnh vượt tầng; ghi rõ bất đồng nguồn. Tầng DATA thấp <3 km, trung 3–8 km, cao ≥8 km MSL; độ cao chân/đỉnh AGL. Không gán Ns tự động; giữ mưa gốc.
- Đối chiếu 11.876 giờ raw của 45 điểm: lớp cao trái 0%: 2.892 → 0; Ns: 485 → 0. Tầm nhìn, mưa, gió giữ nguyên. Đây là kiểm chứng nhất quán, không phải kiểm định bằng quan trắc. [Chi tiết](PHYSICS_V421_VALIDATION.md).

## V4.2 — IFS độc lập cho tầm nhìn, hồ sơ thẳng đứng cho mây (45 điểm)

- V4.2 là nền của V4.2.1; không dùng GFS/ICON/Best Match **visibility** hoặc đầu ra dự báo phiên bản cũ. GFS PBL/hồ sơ áp suất không tham gia tính tầm nhìn; Best Match các trường phi tầm nhìn là DATA gốc với nguồn mô hình không định danh. Thiếu IFS thì bỏ giờ, không gán số thay thế.
- Tính hiệu chỉnh vi khí hậu theo hướng gió, địa hình, mặt đệm và trạng thái nhiệt ẩm. MOS offline riêng VVTX, VVCA, VVPB, VVDN chỉ mùa lạnh và hạn tối đa 48 giờ; không chuyển hệ số sang điểm khác.
- Hồ sơ mây áp suất cùng mô hình/lưới, ngưỡng 20% mây; chân/đỉnh theo biên mây–quang. Khoảng độ cao khi mực mẫu thưa/chưa biết biên; không gán đỉnh mây theo tên mây. Tham chiếu cao độ lưới DATA AGL, không phải độ cao đường băng đo đạc.
- Kiểm định nghiên cứu 348 mẫu ghép giờ tháng 12/2026: MAE 1.711 → 1.174 m, bắt đúng dưới 3 km 2 → 7, bỏ sót 14 → 9; còn nhiều cảnh báo sai, nhất là VVCA/VVPB. Không đủ quan trắc đỉnh mây để khẳng định độ chính xác. Xem [báo cáo V4.2](PHYSICS_V42_VALIDATION.md).
- Dự báo tham khảo, không thay thế sản phẩm khí tượng hàng không chính thức. Hoàn nguyên kỹ thuật chỉ khi đặt rõ `DUBAOSANBAY_V381_COMPAT=1`.

## V4.1 — MOS địa phương có ràng buộc và kiểm tra bất đồng mây

- Khi phát triển V4.1, bản mặc định là V3.8.1; bật V4.1 chỉ trong môi trường thử riêng bằng biến `DUBAOSANBAY_V41_PREVIEW=1`.
- Ridge trên sai số log tầm nhìn của ba sân bay VVCA, VVPB, VVTX, học từ các ngày trước; không lấy quan trắc thời gian thực, không áp hệ số của sân bay này cho sân bay khác, không đổi lớp <1000 / <3000 m.
- Hiển thị dấu ? ở kịch bản thấp khi có tín hiệu lớp ẩm nông hoặc mưa và bất đồng IFS–GFS. Tín hiệu nghiên cứu; không phải xác suất hay mức tầm nhìn xác nhận.
- Phân biệt sương mù che khuất với đáy mây; nhận biết khả năng mây thấp từ dữ liệu mô hình thứ hai nếu packet DATA có đủ nguồn, lưới, đơn vị, giờ; không gán chính xác đáy/đỉnh từ % che phủ.
- Xem `PHYSICS_V41_VALIDATION.md` và `local_mos_v41.json`; không công bố bản ghi METAR riêng. Phần fit dùng sklearn chỉ ở khâu offline, không cần ở worker.

## V4.0 — hồ sơ địa phương từ DATA, chưa phát hành
- Khi phát triển V4.0, web/worker mặc định là V3.8.1. Chỉ chạy V4.0 ở **môi trường thử nghiệm riêng** bằng `DUBAOSANBAY_V40_PREVIEW=1`. Không bật trên web chính trước khi có kiểm định độc lập. 
- `local_geography_v40.json` là nguyên bản tổng hợp địa lý từ nhánh `SANBAY_DATA/v40-local-geography`, commit `dfd998a5fd648e18c92863720c5d87b29b134f7c`, blob `30c41541ed60ae91906d5ccefe561372781b718e`: 45 hồ sơ, 44 có raster hợp lệ; Chữ Thập thiếu dữ liệu, không tự điền. DSM Copernicus GLO-30, ESA WorldCover 2021, 16 hướng và 737 điểm/sân bay, lấy mẫu thưa khoảng 90–120m từ COG overview; không phải khảo sát ARP, chiều cao nhà hoặc PM.
- `physics_v40.py`: dự báo tầm nhìn bắt đầu từ DATA; xét địa hình, che chắn, tỷ lệ mặt nước/cây/đô thị, nhiệt ẩm, gió, SST/PBL đúng giờ. Có kiểm soát bất đồng IFS/GFS và giữ kịch bản thấp. Giữ một số ước lượng V3.8.1 khi hồ sơ mây mới chưa phân giải và khoảng DATA vẫn chứa giá trị ấy; không gọi là quan trắc. 
- DATA có collector tùy chọn cho PBL và CAMS PM2.5/PM10; chưa kích hoạt thu live. CAMS không được kéo dài giả cho 10 ngày. Lượng mưa mm giữ nguyên DATA; chưa hiệu chỉnh định lượng vì chưa có mưa trạm đủ.
- `evaluate_v40.py`: đối chiếu DATA lưu trước giờ hiệu lực với quan trắc lịch sử do người dùng cung cấp, không fetch hoặc publish METAR. Xem `PHYSICS_V40_VALIDATION.md` về kết quả và điều kiện phát hành.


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

## V3.8.1 — chỉ hiệu chỉnh tầm nhìn vùng ven biển
[Xem kiểm chứng và giới hạn](PHYSICS_V381_VALIDATION.md). Giữ nguyên toàn bộ chuỗi vật lý V3.8 trước khi hiệu chỉnh một lần tầm nhìn chính tại VVCA, VVDN, VVPC, VVTH, VVPB cùng VVVH, VVDH, X-NUOCMAN, VVCR, VVPR, VVPT. Kết hợp tắt sáng IFS/GFS có điều kiện theo thời tiết, độ bão hòa, địa hình và mùa; không thay nguồn tầm nhìn gốc và giữ nguyên kịch bản thấp. Không đọc METAR khi vận hành, không thay các trường khí tượng khác. 34 điểm còn lại giữ nguyên công thức V3.8.

## Dự báo 24 giờ đã qua dùng chung (45 điểm)
Trang Dự báo giờ có bảng 24 giờ liền trước giờ hiện tại, kể cả qua ngày.
Ưu tiên tính lại từ bản DATA mới nhất nếu có đúng mốc giờ (không phải METAR
hay bản dự báo đã phát hành trước giờ hiệu lực). Nếu mốc không có trong
DATA hiện tại, dùng bản dự báo đã lưu; không ngoại suy một giờ khác vào.
Mỗi hàng ghi nguồn, phiên bản và giờ thu DATA. Các bản so sánh công bố từ
trước có 10 trường hiển thị; trường chi tiết không có được để trống.

Worker precompute chạy theo lịch cho cả 45 điểm, lưu 48 giờ quá khứ và
36 giờ sắp tới từ dữ liệu mirror DATA công khai. Lần đầu, khôi phục các
bản so sánh đã công bố trước giờ hiệu lực từ lịch sử Git nhánh
`forecast-cache`. Không truy xuất hay xuất kho raw lịch sử riêng tư, không
xuất METAR, khóa hoặc raw bodies, không thay công thức V3.8.1. Lưu bản
dự báo đầy đủ chỉ khi thời điểm tính và thu DATA không muộn hơn giờ hiệu
lực. Không phụ thuộc người dùng đã mở sân bay hoặc web còn chạy.

Web thử đọc kho dùng chung qua CDN và GitHub Contents API, tự đọc lại khi thất bại. Bản dự phòng đóng gói từ kho công khai lần đầu chỉ dùng đúng giờ hiệu lực sẵn có, không kéo dài hay lặp giá trị khi hết phạm vi.

Giờ cập nhật kho lịch sử và các bản DATA hiển thị UTC+7. Bảng 24 giờ phân biệt số mốc giờ có trong DATA mới nhất với số giờ đủ trường để tính lại bằng V3.8.1.
