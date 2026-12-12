"""Tầm nhìn thực nghiệm VVTX, chỉ dùng IFS 9 km (ecmwf_ifs) tại 19.9017, 105.4678.

Hồi quy logistic phân số cho E[min(V, 10000)] và logistic nhị phân cho V < 5000.
METAR giờ tròn, 9999/CAVOK quy về 10000 m. Học từ tháng 1–9/2026 UTC.
Các lần chạy 00 UTC cách nhau 5 ngày, hạn +6 đến +125 giờ.
Chưa kiểm định độc lập qua nhiều mùa. Không dùng riêng để ra quyết định bay.
Không áp dụng chồng lên tầm nhìn đã hiệu chỉnh trong SANBAY.
"""
import math
from datetime import datetime, timedelta, timezone

VN = timezone(timedelta(hours=7))
MEAN = (0.41081, 0.51822, 0.23827, 0.04495, -0.00579, 0.2984, -0.52864, -0.74342, -1.6701)
LOW = (-0.68455, -0.63999, -0.11179, -0.01557, 0.15851, -0.49461, 0.78952, 1.07113, 1.85532)


def estimate_vvtx(*, time_vn: datetime, visibility_m, temperature_c, dewpoint_c,
                  low_cloud_pct, wind_speed, wind_unit, precipitation_mm):
    """Giờ không kèm múi giờ được hiểu là giờ Việt Nam. Mưa tích lũy 1 giờ.
    Trả về (tầm nhìn trung bình giới hạn 10 km, điểm nguy cơ dưới 5 km, từ 0 đến 1).
    """
    if time_vn.tzinfo is not None:
        time_vn = time_vn.astimezone(VN)
    if wind_unit not in ("m/s", "km/h"):
        raise ValueError("Cần đơn vị m/s hoặc km/h")
    values = (visibility_m, temperature_c, dewpoint_c, low_cloud_pct, wind_speed, precipitation_mm)
    if any(v is None or not math.isfinite(v) for v in values):
        raise ValueError("Thiếu dữ liệu IFS hoặc số không hữu hạn")
    if min(visibility_m, wind_speed, precipitation_mm) < 0 or not 0 <= low_cloud_pct <= 100:
        raise ValueError("Kiểm tra tầm nhìn, gió, mưa và phần trăm mây thấp")
    kmh = wind_speed * 3.6 if wind_unit == "m/s" else wind_speed
    x = (1, math.log1p(visibility_m / 1000), max(0, 25 - temperature_c) / 5,
         min(6, max(0, temperature_c - dewpoint_c)), low_cloud_pct / 100,
         min(kmh, 30) / 10, math.log1p(precipitation_mm),
         math.cos((time_vn.hour - 5) * math.pi / 12),
         math.cos((time_vn.timetuple().tm_yday - 15) * 2 * math.pi / 365))

    def logistic(weights):
        z = sum(a * b for a, b in zip(weights, x))
        return 1 / (1 + math.exp(-z)) if z >= 0 else math.exp(z) / (1 + math.exp(z))

    return 10000 * logistic(MEAN), logistic(LOW)


def assess_vvtx(**inputs):
    """Giữ tín hiệu IFS <1 km tách biệt với giá trị trung bình.

    Thử trên 1708 giờ 01/10–11/12/2026 UTC. MAE trung bình 1825 m so với
    IFS giới hạn ở 10 km là 2013 m. Trung bình bỏ sót 15/15 giờ dưới 1 km.
    IFS phát hiện 9/15, báo giả 71 giờ. Không suy ra sương mù chỉ từ VIS.
    Điểm nguy cơ trung bình 0.207 so với tần suất 0.094, chưa hiệu chuẩn.
    Ngưỡng 0.40 chỉ minh họa, không phải ngưỡng nghiệp vụ.
    """
    mean_m, score = estimate_vvtx(**inputs)
    raw = inputs["visibility_m"]
    return dict(ifs_m=raw, mean_m=mean_m, score_below_5km=score,
                watch_5km=score >= 0.40, ifs_below_1km=raw < 1000)


if __name__ == "__main__":
    v, p = estimate_vvtx(time_vn=datetime(2026, 2, 15, 6), visibility_m=6000,
                         temperature_c=18, dewpoint_c=17.5, low_cloud_pct=95,
                         wind_speed=2, wind_unit="m/s", precipitation_mm=0.2)
    print(f"Ví dụ giả định VVTX | {v/1000:.1f} km | Điểm nguy cơ dưới 5 km {p:.2f}")


def visibility_watch(dt, raw, hourly, i, wind_unit):
    """Theo dõi VIS <1 km, không xác nhận FG. Các giờ lân cận cùng lần dự báo."""
    if raw < 1000:
        return "IFS <1 km"
    if dt.hour > 8:
        return ""
    def value(key, index):
        try:
            v = hourly[key][index]
            return v if isinstance(v, (int, float)) and math.isfinite(v) else None
        except (KeyError, TypeError, IndexError):
            return None

    t, td, speed = (value(k, i) for k in ("temperature_2m", "dew_point_2m", "wind_speed_10m"))
    if None in (t, td, speed) or speed < 0:
        return ""
    wind = round(speed * (3.6 if wind_unit == "m/s" else 1), 8)
    spread = round(t - td, 2)
    if wind <= 5 and spread <= 1.5:
        for j in range(max(0, i - 1), min(len(hourly["time"]), i + 2)):
            vis = value("visibility", j)
            if vis is None or not 0 <= vis <= 2000:
                continue
            try:
                stamp = datetime.fromisoformat(hourly["time"][j])
                if stamp.tzinfo is None:
                    stamp = stamp.replace(tzinfo=VN)
                if abs((stamp - dt).total_seconds()) <= 3600:
                    return "Ẩm, gió yếu"
            except (ValueError, TypeError):
                continue
    cloud = value("cloud_cover_low", i)
    if (value("weather_code", i) in (51, 53, 55) and cloud is not None
            and 90 <= cloud <= 100 and wind <= 10 and spread <= 2.5):
        return "Mưa phùn"
    return ""
