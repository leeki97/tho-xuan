# V3.6 Vertical Cloud Physics · 45 điểm
27/12/2026. Chỉ đọc kho DATA gốc, giữ SANBAY không đổi.

## Nguồn / giới hạn
- DATA V3.4 yêu cầu hồ sơ 16 mực từ 1000–100 hPa trong yêu cầu Best Match dài.
  Nhật ký SANBAY_DATA run #56 cho thấy nhiều ReadTimeout và quay lại dữ liệu chuẩn.
  Snapshot dùng kiểm chứng có 45 bản gốc, 4/45 có hồ sơ Best Match (VVPB, VVPQ,
  X-KIENAN, X-HOALAU). Không coi đủ các biến mặt đất là đủ hồ sơ.
- Bộ thu DATA V3.6 dùng GFS Global rõ tên mô hình, IFS 0.25° dự phòng; các nhóm
  áp suất nhỏ có cùng lưới, giờ, cao độ và chuỗi biến mặt đất. Thu cloud cover,
  geopotential height, nhiệt độ, RH; trường áp suất dưới đất không dùng.
  Bổ sung vào khóa riêng cloud_profile_v36 trong DATA, giữ nguyên core raw.
  Không yêu cầu app gọi API bổ sung. Không tuyên bố đã thu đủ nếu job chưa đạt.
- [Open-Meteo pressure levels](https://open-meteo.com/en/docs): mây theo áp suất là
  tham số hóa từ RH, cao độ geopotential tính theo MSL. Không phải ảnh hoặc đo mây.
  [GFS](https://open-meteo.com/en/docs/gfs-api) cung cấp nhiều mực gần mặt đất;
  [ECMWF](https://open-meteo.com/en/docs/ecmwf-api) 0.25° có hồ sơ áp suất.
- [WMO cloud levels](https://cloudatlas.wmo.int/en/some-useful-concepts-levels.html)
  vùng nhiệt đới: các tầng thường gặp 0–2, 2–8, 6–18 km chồng nhau;
  Ns/Cu/Cb có thể xuyên tầng. [WMO Cu](https://cloudatlas.wmo.int/observation-of-clouds-from-aircraft-descriptions-cumulus.html):
  humilis vài chục–vài trăm m, mediocris vài trăm m đến ~2 km, congestus có
  thể vượt 5 km. Các giá trị V3.6 chỉ là ngưỡng ứng viên, không phải định nghĩa
  cứng của giống/loài mây. Cc/Ci/Cs vẫn có thể nhập nhằng về hình thái.
- [Bolton TLCL](https://pashev.ru/files/bolton-1980.pdf#page=3), phương trình (15).
  T,Td Kelvin; T_LCL=1/[1/(Td−56)+ln(T/Td)/800]+56; H≈cp/g(T−T_LCL).
  H dùng hệ số địa phương 45 điểm đã có, không tự hiệu chuẩn từ NWP.

## Công thức
1. Giữ V3.5 làm đường chuẩn. LCL chỉ điều chỉnh lớp thấp có nguồn khí bề mặt;
   giữ kịch bản thấp cũ. Không dùng LCL bề mặt để gán chân Ac/As/Ci. Với
   tầng thấp thưa 10–15%, chỉ thêm ước lượng khi RH2≥90%, RH850≥80%,
   LCL≤500 m, có giờ liền kề có mây thấp ≥15%, không sương che khuất.
2. Hồ sơ theo giờ: cùng mô hình/lưới và khung giờ; xác nhận nguồn bổ sung phù hợp
   vị trí trong 0.5°, cao độ lưới khác tối đa 250 m, trường áp suất hợp lệ.
   Đổi z_AGL=z_MSL−cao độ lưới DATA gốc. Không áp dụng trên độ cao đường băng
   chưa được khảo sát. Dò các đoạn ngưỡng cover 20%, nội suy tuyến tính giữa
   hai mực lân cận; không nối qua mẫu thiếu. Nếu mẫu đầu có mây, thiếu mẫu
   dưới thì chân chưa biết, chỉ dùng LCL khi lớp đầu gần đất (≤450 m, RH đủ).
   Trần ước lượng là chân lớp đủ hỗ trợ phủ dày (≥65% cả trong hồ sơ và độ phủ
   tầng, kịch bản chứ không phải BKN/OVC quan trắc). Không nâng trần thấp mạnh
   chỉ vì lưới bổ sung không thấy lớp thấp; giữ kịch bản cũ độc lập.
3. Đỉnh bằng số khi các đoạn có mẫu quang bên trên, đủ chuỗi mực và bao phủ
   những tầng NWP thấy mây; giữ dấu chưa xác định khi thiếu. Phân tách đỉnh lớp
   thấp, độ cao chính xác tương đối và dải giới hạn; không gán đỉnh giả.
4. Sau hình học, phân loại theo chân, bề dày, độ phủ, gradient nhiệt (lapse≤4.5
   K/km hỗ trợ ổn định), độ ẩm, ngưỡng đối lưu và lượng mưa. St được hỗ trợ
   chân rất thấp (≤350–450 m) và lớp nông ẩm; Sc thường cao/dày hơn; Cu hum
   dưới ~450 m bề dày, med 450–2000 m, con từ ~2 km kèm hỗ trợ đối lưu,
   các ngưỡng tiên nghiệm mềm; Ns cần mưa tầng duy trì. Không tách một lớp
   Cu/Cb/Ns xuyên tầng thành các loại mây cao độc lập nếu hồ sơ không tách lớp.
   As/Ac theo chân trung và độ dày, Ci/Cs/Cc theo tầng cao, độ phủ, nhiệt độ.
5. Lượng mưa, WMO, chỉ số mưa/dông, tầm nhìn và gió giữ nguyên V3.5. Không
   tuyên bố chính xác hình thái từ hồ sơ RH, không dùng kết quả SANBAY.

## Hồi quy trên dữ liệu thật trước đợt thu bổ sung V3.6
45/45 điểm × 240h = 10.800 giờ nguồn, 10.800 hợp lệ; 9.855 giờ từ 21h 27/12,
1.815 giờ mưa. So với V3.5 trên cùng DATA:
| Chỉ tiêu (9.855 giờ) | V3.5 | V3.6 |
|--|--:|--:|
| Chân mây có số | 4.507 | 4.528 |
| Trần mây có số | 2.366 | 2.366 |
| Đỉnh cao nhất có số | 1.420 | 1.427 |
| Đỉnh lớp thấp có số | 2.904 | 2.911 |
| Trần dưới 1000 ft (ước lượng) | 335 | 347 |
| Lượng mưa dương | 1.815 | 1.815 |

115 giờ thay đổi chân, 153 giờ thay đổi trần, 17 giờ thay đổi đỉnh.
4/45 có hồ sơ, 876 giờ có mẫu và 386 giờ sử dụng được lớp phù hợp. Kiểm tra
toàn bộ nguồn bất biến ngoài các biến mây; kiểm tra trật tự chân/trần/đỉnh,
giữ kịch bản thấp và không suy trần trong fog. 72 kiểm thử logic (64 cũ +
8 V3.6), cùng smoke test Streamlit trên CI. Các fixture profile riêng kiểm
tra gapped level, mô hình không đồng bộ, chiều dày Cu và hai lớp khác nhau.

Đây là hồi quy vật lý/nhất quán dữ liệu mô hình, chưa phải kiểm chứng độ
chính xác quan trắc. Không sử dụng dự báo nghiên cứu thay cho METAR/TAF
chính thức hoặc quyết định an toàn bay.
