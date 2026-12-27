# DUBAOSANBAY Physics V3.2 — 45 điểm, ngày 27/12/2026

## Phạm vi
Chỉ đọc NWP gốc từ DATA. Không đọc sản phẩm SANBAY, không METAR khi chạy.
Các bản V2, V3.0, V3.1 vẫn gọi được bằng tham số version để tái kiểm định.
45 hồ sơ địa phương là tiên nghiệm vật lý định tính, không phải 45 MOS
được huấn luyện độc lập hoặc địa hình DEM khảo sát. Mã X-* là điểm đại diện.

## Thuật toán
- Tầm nhìn: ECMWF đã bao gồm suy giảm do hơi nước, mây, giáng thủy và
  aerosol. Không cộng lại suy giảm do mưa. Sử dụng MOR = -ln(0.05)/beta.
  Khi mô hình khác có tầm nhìn cao hơn rõ rệt, gió đủ xáo trộn, không
  bão hòa mạnh, không mã sương mù/giáng thủy nặng, kết hợp extinction
  theo trọng số giới hạn, phụ thuộc shelter của từng điểm. Không dùng
  một mô hình duy nhất như bằng chứng bất đồng. Không tăng giá trị
  NWP dưới 1000 m; không giải tỏa mã FG hoặc mưa nặng. Giá trị thấp
  ban đầu luôn được giữ riêng ở kịch bản. VVTX giữ nguyên tầm nhìn
  chính V3.1: thử nới phần dư làm mất một hit <3000 m trên mẫu hồi cứu.
- Nguy cơ: tầng thấp ẩm, RH700 khô, CAPE thấp, gió yếu, cloud cover thấp
  kéo dài và shelter tạo kịch bản mù ẩm có điều kiện. Không chế tạo LWC
  hay aerosol; hai thành phần NWP dưới 1000 m + bão hòa / duy trì là
  căn cứ bổ sung kịch bản nghiêm trọng. Các kịch bản không là xác suất.
- Chân mây: với mưa rào/đối lưu, subcloud khô và cloud thấp không phủ
  rộng, nới giới hạn 50–150 m của parser cũ theo ứng viên LCL, không
  ép mọi trận mưa xuống mây thấp và không vượt đỉnh mây.
- Trần mây: dự báo chính thu khoảng cách chân-trần chỉ khi có bằng
  chứng bổ sung về lớp thấp phủ rộng, RH850 cao, CAPE nhỏ, gió phù hợp,
  mưa phùn/mưa tầng yếu, ít mây giữa/cao. Không ép mọi cloud cover 100%
  thành BKN/OVC tại trạm. Kịch bản lớp thấp và khoảng ước lượng là riêng.
  Fog + visibility thấp: đánh dấu che khuất, không bịa VV.
- Đỉnh mây: điều kiện lớp 850 hPa khô phía trên lớp mây thấp, không đối
  lưu hay nhiều tầng, dùng độ cao xấp xỉ z850 = Rd*Tmean/g*ln(ps/850)
  để giới hạn ứng viên đỉnh. Không dùng mực 850 dưới đất (ps<=865).
  Không coi RH850 là sounding. Những trường hợp khác giữ V3.1.
- Nhiệt, ẩm, gió, lượng mưa và chỉ số dông giữ mô hình V3.1. Tránh thay
  công thức chưa có kiểm định. Màu cảnh báo phân biệt giá trị chính và
  kịch bản thấp; không phải ngưỡng khai thác.

Tài liệu cơ sở: ECMWF IFS Visibility GRIB param 3020:
https://codes.ecmwf.int/grib/param-db/?id=3020
ECMWF Forecast User Guide §9.4:
https://confluence.ecmwf.int/spaces/FUG/pages/673551698/Section+9.4+Visibility
NWS Forecasters Reference Book, fog:
https://www.weather.gov/media/zhu/ZHU_Training_Page/Met_Tutorials/Forecasters_Reference_Book_1997.pdf
Các ngưỡng, trọng số phần dư và độ dày ứng viên vẫn là bán thực nghiệm.

## Kiểm định hồi cứu cùng DATA
Từ METAR/SPECI người dùng cung cấp (VVTX 1–24/12; 1118 báo khác giờ,
165 báo <3000 m, 6 báo <1000 m), ghép giờ đúng nguyên giờ với lần thu NWP
lưu trữ gần nhất trước quan trắc, tối đa 48 h. Không đưa quan trắc vào
đầu vào dự báo. 33 bản VVTX archive, 204 cặp duy nhất 15–24/12.
6 sân bay khác: 288 cặp, 12 bản NWP archive đã có trước quan trắc 25–27/12.
MAE tầm nhìn chặn ở 10 km phù hợp METAR 9999. Báo động giả là dự báo
dưới ngưỡng nhưng quan trắc không dưới ngưỡng. Không gộp cặp mây thiếu.
Các kết quả là mẫu phát triển/hồi cứu, không phải holdout độc lập; mẫu
mây thấp VVTX chỉ một đợt, không khái quát Các mùa.

| Mẫu/chỉ tiêu | V3.1 | V3.2 |
|---|---:|---:|
| 6 sân bay, tầm nhìn MAE (288 cặp), m | 1321.8 | 1093.1 |
| 6 sân bay, báo động giả <3000 | 31 | 10 |
| VVDN, MAE (48 cặp), m | 5006.4 | 3704.2 |
| VVDN, báo động giả <3000 | 27 | 6 |
| VVTX, MAE (204 cặp), m | 1924.0 | 1924.0 |
| VVTX, hit/bỏ sót/báo giả <3000 | 8/16/21 | 8/16/21 |
| VVTX, chân mây MAE (132 cặp), ft | 2062.0 | 2062.0 |
| VVTX, trần mây MAE (116 cặp), ft | 1829.2 | 1804.4 |
| VVTX, trần <1000 ft hit/bỏ sót/báo giả | 0/4/0 | 3/1/0 |
| VVTX, trần <500 ft hit/bỏ sót/báo giả | 0/2/0 | 1/1/0 |

Không có quan trắc <1000 m trong 492 cặp ghép; sáu báo <1000 m của PDF
không ghép được với archive đúng giờ. Không thể kết luận POD của ngưỡng
này hay độ chính xác đỉnh mây. VVTH file kết thúc trước archive khả dụng,
không ghép dữ liệu sai ngày. Mẫu định dạng trần mây chỉ lấy BKN/OVC có
độ cao; không suy ra trần từ FEW/SCT hoặc báo VV.

### Replay toàn bộ 45 điểm
10.798/10.800 giờ hợp lệ, 2 giờ bị loại QC. Cùng một bản gốc cho hai
phiên bản tại mỗi điểm (các điểm có thể khác cycle).
| Số giờ-địa điểm dự báo | V3.1 | V3.2 |
|---|---:|---:|
| Tầm nhìn chính <3000 m | 973 | 797 |
| Tầm nhìn chính <1000 m | 285 | 285 |
| Kịch bản thấp <3000 m | 978 | 983 |
| Kịch bản thấp <1000 m | 285 | 285 |
| Chân mây <500 ft | 990 | 988 |
| Chân mây <1000 ft | 1631 | 1631 |
| Trần mây <500 ft | 0 | 2 |
| Trần mây <1000 ft | 12 | 18 |
| Đỉnh mây <3000 ft | 147 | 148 |

Các số này không phải số lần dự báo đúng. 1.613 giá trị tầm nhìn chính,
20 chân mây, 86 trần mây và 474 đỉnh mây thay đổi. Kiểm tra thứ tự
chân <= trần <= đỉnh, tầm nhìn thấp <= chính và giữ tín hiệu nghiêm trọng.
41 kiểm thử core chạy offline (stubs chỉ cho import requests/Streamlit),
có kiểm thử Streamlit trong CI. Không commit dữ liệu METAR hay NWP riêng.
App nghiên cứu, không thay thế METAR/TAF hay quyết định khai thác.
