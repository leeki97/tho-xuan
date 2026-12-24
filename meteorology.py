# -*- coding: utf-8 -*-
"""Thuật toán khí tượng hàng không, hiệu chỉnh mô hình và phân tích hình thế synoptic."""

from __future__ import annotations

import html
import math
import re
import time
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from typing import Any, Dict, List
from zoneinfo import ZoneInfo

import pandas as pd
import requests
import streamlit as st

from airports import (
    AIRPORT_DATABASE,
    FORECAST_DAYS,
    HOURLY_VARIABLES,
    OPEN_METEO_URL,
    REQUEST_TIMEOUT,
    TIMEZONE,
)


@dataclass
class HourlyForecast:
    forecast_time: str
    temperature_2m: float
    relative_humidity_2m: float
    dew_point_2m: float
    precipitation_probability_model: float
    precipitation: float
    rain: float
    showers: float
    weather_code: int
    cloud_cover: float
    cloud_cover_low: float
    cloud_cover_mid: float
    cloud_cover_high: float
    visibility_raw: float | None
    visibility_m: float | None
    surface_pressure: float
    cape: float
    wind_speed_10m: float
    wind_direction_10m: float
    wind_gusts_10m: float
    relative_humidity_850hPa: float
    relative_humidity_700hPa: float
    vertical_velocity_700hPa: float  # m/s, dương khi không khí đi lên

    estimated_cloud_base_ft: float = 0.0
    estimated_cloud_top_ft: float = 0.0
    cloud_type_hint: str = ""
    convection_alert: str = "Bình thường"

    moisture_score: float = 0.0
    cloud_score: float = 0.0
    model_rain_score: float = 0.0
    instability_score: float = 0.0
    lifting_score: float = 0.0
    pop_calibrated: float = 0.0
    thunder_probability: float = 0.0
    rain_level: str = ""
    confidence_note: str = ""
    drizzle_risk: bool = False
    wind_unit: str = "kmh"
    vvtx_site: bool = False
    vvtx_calibrated: bool = False
    visibility_station: str = ""
    station_calibrated: bool = False
    mos_values: dict | None = None
    mos_visibility: bool = False
    mos_source: str = ""
    temp_source: str = "Best Match"
    wind_source: str = "Best Match"
    vis_source: str = "Best Match"


def _get_field(fc: Any, name: str, default: Any = None) -> Any:
    if isinstance(fc, dict):
        return fc.get(name, default)
    return getattr(fc, name, default)


def _to_float_or_none(value: Any) -> float | None:
    """Ép giá trị sang float hữu hạn; trả về None nếu thiếu, sai kiểu hoặc NaN/inf."""
    if value is None or isinstance(value, bool):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


def _wind_in_kmh(speed: float, wind_unit: str) -> float:
    # Loại sai số dấu chấm động khi đổi lại sang km/h tại các ngưỡng phân loại.
    return round(speed * 3.6, 10) if wind_unit in ("ms", "m/s") else speed


def _wind_from_kmh(speed: float, wind_unit: str) -> float:
    return speed / 3.6 if wind_unit in ("ms", "m/s") else speed


def convert_forecast_wind(fc: HourlyForecast, wind_unit: str) -> HourlyForecast:
    """Đổi đơn vị gió 10 m để hiển thị hoặc lưu lịch sử."""
    if fc.wind_unit == wind_unit:
        return fc
    return replace(
        fc,
        wind_speed_10m=_wind_from_kmh(_wind_in_kmh(fc.wind_speed_10m, fc.wind_unit), wind_unit),
        wind_gusts_10m=_wind_from_kmh(_wind_in_kmh(fc.wind_gusts_10m, fc.wind_unit), wind_unit),
        wind_unit=wind_unit,
    )


def safe_float(value: Any, default: float = 0.0) -> float:
    parsed = _to_float_or_none(value)
    return default if parsed is None else parsed


def safe_int(value: Any, default: int = 0) -> int:
    parsed = _to_float_or_none(value)
    return default if parsed is None else int(parsed)


def _extract_series_with_fallback(
    series: List[Any],
    index: int,
    fallback_series: List[Any] | None = None,
    scale: float = 1.0,
    default: float = 0.0,
) -> float:
    if 0 <= index < len(series):
        parsed = _to_float_or_none(series[index])
        if parsed is not None:
            return parsed

    if fallback_series and 0 <= index < len(fallback_series):
        parsed = _to_float_or_none(fallback_series[index])
        if parsed is not None:
            return round(parsed * scale, 1)

    for offset in range(1, len(series)):
        for candidate_idx in (index - offset, index + offset):
            if 0 <= candidate_idx < len(series):
                parsed = _to_float_or_none(series[candidate_idx])
                if parsed is not None:
                    return parsed

    return default


def parse_local_dt(dt_text: str) -> datetime:
    dt = datetime.fromisoformat(dt_text.replace("Z", ""))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=ZoneInfo(TIMEZONE))
    return dt.astimezone(ZoneInfo(TIMEZONE))


def get_3h_cycle_key(now_dt: datetime) -> str:
    shifted = now_dt - timedelta(minutes=30)
    cycle_hour = (shifted.hour // 3) * 3
    cycle_dt = shifted.replace(hour=cycle_hour, minute=30, second=0, microsecond=0)
    if cycle_dt > now_dt:
        cycle_dt -= timedelta(hours=3)
    return cycle_dt.strftime("%Y-%m-%d %H:%M")


def convert_cloud_ft(cloud_ft: float, cloud_unit: str) -> float:
    val = safe_float(cloud_ft, 0.0)
    if cloud_unit == "m":
        return round(val * 0.3048, 0)
    return round(val, 0)


def format_cloud_height(cloud_ft: float, cloud_unit: str) -> str:
    val = convert_cloud_ft(cloud_ft, cloud_unit)
    return f"{val:.0f} {cloud_unit}"


def format_temp_signed(val: float) -> str:
    return f"{val:+.1f}°C" if val < 0 else f"{val:.1f}°C"


def slugify_airport_filename(airport_name: str, airport_code: str, horizon_hours: int) -> str:
    cleaned = re.sub(r"\([^)]*\)", "", airport_name).strip().lower()
    cleaned = re.sub(r"[^a-z0-9]+", "_", cleaned).strip("_")
    base = cleaned or airport_code.lower()
    return f"thoitiet_{airport_code.lower()}_{base}_{horizon_hours}h.csv"


def clamp(value: float, minimum: float = 0.0, maximum: float = 100.0) -> float:
    return max(minimum, min(maximum, value))


def sigmoid(value: float) -> float:
    if value >= 0:
        return 1.0 / (1.0 + math.exp(-value))
    z = math.exp(value)
    return z / (1.0 + z)


def normalize(value: float, low: float, high: float) -> float:
    if high <= low:
        return 0.0
    return clamp((value - low) / (high - low) * 100.0)


def smooth_weight(value: float, low: float, high: float) -> float:
    if high <= low:
        return 1.0 if value >= high else 0.0
    t = clamp((value - low) / (high - low), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def dewpoint_spread(temperature: float, dewpoint: float) -> float:
    return max(0.0, temperature - dewpoint)


def wind_deg_to_dir(deg: float) -> str:
    dirs = ["B", "ĐB", "Đ", "ĐN", "N", "TN", "T", "TB"]
    idx = int((deg + 22.5) // 45) % 8
    return dirs[idx]


def _fog_or_mist_code(fc: HourlyForecast, lat: float | None = None) -> str | None:
    if fc.visibility_m is None or fc.visibility_m > 5000.0:
        return None
    model_fog = fc.weather_code in (45, 48)
    model_drizzle = fc.weather_code in (51, 53, 55, 56, 57)
    rain_amount = max(fc.precipitation, fc.rain, fc.showers)
    if not model_fog and (
        (rain_amount >= 0.2 and not model_drizzle)
        or fc.weather_code in (61, 63, 65, 66, 67, 80, 81, 82, 95, 96, 99)
    ):
        return None

    spread = dewpoint_spread(fc.temperature_2m, fc.dew_point_2m)
    rh_min = 85.0 if (lat is None or lat >= 12.0) else 88.0
    spread_max = 1.6 if (lat is None or lat >= 12.0) else 1.3
    if spread > spread_max or fc.relative_humidity_2m < rh_min:
        return None
    if fc.visibility_m < 1000.0:
        if fc.relative_humidity_2m >= 90.0 and (model_fog or rain_amount < 0.2):
            return "FG"
        return None
    return "BR"


def is_mist_or_fog_condition(fc: HourlyForecast, lat: float | None = None) -> bool:
    return _fog_or_mist_code(fc, lat) is not None


def detect_drizzle_condition(
    fc: HourlyForecast | Dict[str, Any],
    lat: float | None = None,
    *,
    visibility_m: float | None = None,
) -> tuple[bool, str]:
    precipitation = safe_float(_get_field(fc, "precipitation", 0.0), 0.0)
    rain = safe_float(_get_field(fc, "rain", 0.0), 0.0)
    showers = safe_float(_get_field(fc, "showers", 0.0), 0.0)
    rain_amt = max(precipitation, rain, showers)
    if rain_amt >= 0.2:
        return False, ""

    base_ft = _to_float_or_none(_get_field(fc, "estimated_cloud_base_ft", None))
    if base_ft is None:
        return False, ""
    base_m = base_ft * 0.3048

    raw_vis = _get_field(fc, "visibility_m", None) if visibility_m is None else visibility_m
    distance = _to_float_or_none(raw_vis)
    if distance is None:
        return False, ""
    vis_km = distance / 1000.0

    forecast_time = _get_field(fc, "forecast_time", None)
    if not forecast_time:
        return False, ""
    try:
        dt = parse_local_dt(str(forecast_time))
    except (ValueError, TypeError):
        return False, ""

    temp_2m = safe_float(_get_field(fc, "temperature_2m", 0.0), 0.0)
    dew_2m = safe_float(_get_field(fc, "dew_point_2m", temp_2m), temp_2m)
    rh_2m = safe_float(_get_field(fc, "relative_humidity_2m", 0.0), 0.0)
    rh_850 = safe_float(_get_field(fc, "relative_humidity_850hPa", 0.0), 0.0)
    cloud_low = safe_float(_get_field(fc, "cloud_cover_low", 0.0), 0.0)
    cape = safe_float(_get_field(fc, "cape", 0.0), 0.0)
    wind_speed = safe_float(_get_field(fc, "wind_speed_10m", 0.0), 0.0)
    wind_dir = safe_float(_get_field(fc, "wind_direction_10m", 0.0), 0.0)
    wind_unit = str(_get_field(fc, "wind_unit", "kmh") or "kmh")

    spread = dewpoint_spread(temp_2m, dew_2m)

    is_north_central = lat is None or lat >= 17.5
    rh_threshold = 88.0 if is_north_central else 91.0
    spread_threshold = 1.6 if is_north_central else 1.1
    wind_kmh = _wind_in_kmh(wind_speed, wind_unit)
    moist_onshore_wind = (
        (345.0 <= wind_dir or wind_dir <= 130.0)
        and wind_kmh <= 28.0
    )
    low_stratus_deck = (
        cloud_low >= 60.0
        and (base_m <= 500.0 or base_m == 0.0)
        and cape < 220.0
    )
    favorable_hour = (dt.hour <= 9) or (dt.hour >= 20)

    has_drizzle_signal = (
        rh_2m >= rh_threshold
        and spread <= spread_threshold
        and (low_stratus_deck or (vis_km <= 6.5 and cloud_low >= 50.0))
        and (moist_onshore_wind or rh_850 >= 75.0)
    )

    if has_drizzle_signal:
        if favorable_hour and (spread <= 1.1 or vis_km <= 4.5 or (0.0 < base_m <= 260.0)):
            return True, "Nguy cơ mưa phùn nhẹ (-DZ) / mù ướt sát mặt đất (mô hình NWP dễ bỏ sót lượng mưa < 0.2mm)"
        return True, "Khả năng xuất hiện mưa phùn cục bộ / mù ẩm tầng thấp"

    return False, ""


def _is_drizzle_hit(fc: Any, lat: float | None) -> bool:
    if bool(_get_field(fc, "drizzle_risk", False)):
        return True
    try:
        result = detect_drizzle_condition(fc, lat)
    except (AttributeError, TypeError, ValueError):
        return False
    if isinstance(result, tuple):
        return bool(result[0]) if result else False
    return bool(result)


def _strip_st_when_dry(cloud_hint: str, has_rain: bool) -> str:
    """Bảo đảm tuyệt đối không có nhãn mây St khi không có mưa."""
    if has_rain:
        return cloud_hint
    if not re.search(r"\bst\b", cloud_hint, flags=re.IGNORECASE):
        return cloud_hint

    cleaned = re.sub(r"\s*/\s*St\b", "", cloud_hint, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bSt\s*/\s*", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\bSt\b", "Sc", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s{2,}", " ", cleaned).strip()
    return cleaned or "Nghi mây Sc thấp (không mưa)"


def _dominant_cloud_layer(fc: HourlyForecast, base_m: float, top_m: float) -> str:
    """Xác định tầng mây chi phối dựa trên % mây thấp/trung/cao kết hợp chân & đỉnh mây."""
    low_pct = clamp(fc.cloud_cover_low)
    mid_pct = clamp(fc.cloud_cover_mid)
    high_pct = clamp(fc.cloud_cover_high)

    low_eff = low_pct * (1.20 if base_m <= 1500.0 else (1.05 if base_m <= 2500.0 else 0.80))
    mid_eff = mid_pct * (1.15 if (2000.0 <= base_m <= 6500.0 or 3000.0 <= top_m <= 7500.0) else 0.90)
    high_eff = high_pct * (1.15 if top_m >= 6000.0 else 0.85)

    if low_pct >= 45.0 and low_eff >= mid_eff * 0.90 and low_eff >= high_eff * 0.95:
        return "low"
    if mid_pct >= 45.0 and mid_eff > low_eff and mid_eff >= high_eff * 0.95:
        return "mid"
    if high_pct >= 45.0 and high_eff > low_eff and high_eff > mid_eff:
        return "high"

    best_val = max(low_eff, mid_eff, high_eff)
    if best_val < 15.0 and fc.cloud_cover < 15.0:
        return "clear"
    if best_val == low_eff and low_pct >= 20.0:
        return "low"
    if best_val == mid_eff and mid_pct >= 25.0:
        return "mid"
    if best_val == high_eff and high_pct >= 25.0:
        return "high"
    return "mixed"


def classify_cloud_and_convection(
    fc: HourlyForecast,
    thunder_prob: float | None = None,
    lat: float | None = None,
) -> tuple[str, str]:
    base_ft = safe_float(_get_field(fc, "estimated_cloud_base_ft", 0.0), 0.0)
    top_ft = safe_float(_get_field(fc, "estimated_cloud_top_ft", 0.0), 0.0)
    base_m = base_ft * 0.3048
    top_m = top_ft * 0.3048
    rain_amt = max(fc.precipitation, fc.rain, fc.showers)
    has_rain = rain_amt > 0.0
    spread = dewpoint_spread(fc.temperature_2m, fc.dew_point_2m)
    lift = max(0.0, fc.vertical_velocity_700hPa)
    t_prob = fc.thunder_probability if thunder_prob is None else thunder_prob
    is_drizzle = _is_drizzle_hit(fc, lat)
    fog_or_mist = _fog_or_mist_code(fc, lat)

    try:
        month = parse_local_dt(fc.forecast_time).month
    except Exception:
        month = 6
    is_cold_season = month in (11, 12, 1, 2)

    low_pct = clamp(fc.cloud_cover_low)
    mid_pct = clamp(fc.cloud_cover_mid)
    high_pct = clamp(fc.cloud_cover_high)
    dom_layer = _dominant_cloud_layer(fc, base_m, top_m)

    has_low_cloud_deck = low_pct >= 25.0 and base_m <= 850.0
    wind_kmh = _wind_in_kmh(fc.wind_speed_10m, fc.wind_unit)
    has_cufra_signal = (
        low_pct >= 25.0
        and (
            base_m <= 450.0
            or (wind_kmh >= 4.0 and base_m <= 900.0)
            or (0.04 <= lift <= 0.14 and fc.cape < 350.0 and base_m <= 900.0)
        )
    )

    low_stratus_regime = (
        low_pct >= 45.0
        and fc.cape < (450.0 if is_cold_season else 300.0)
        and fc.weather_code not in (95, 96, 99)
    )

    has_convective_cloud = (
        fc.weather_code in (95, 96, 99)
        or fc.cloud_cover >= 25.0
        or low_pct >= 15.0
        or mid_pct >= 25.0
    )

    is_cb = has_convective_cloud and (
        fc.weather_code in (95, 96, 99)
        or (
            fc.cape >= (1200.0 if is_cold_season else 850.0)
            and lift >= (0.18 if is_cold_season else 0.12)
            and top_m >= 7500.0
            and (rain_amt >= 0.2 or fc.relative_humidity_700hPa >= 72.0)
        )
        or (
            t_prob >= 75.0
            and fc.cape >= (800.0 if is_cold_season else 550.0)
            and top_m >= 7000.0
        )
    )
    is_cu_con = (
        not is_cb
        and not low_stratus_regime
        and has_convective_cloud
        and (
            (
                fc.cape >= (650.0 if is_cold_season else 420.0)
                and (lift >= 0.10 or rain_amt >= 0.5)
                and top_m >= 4500.0
            )
            or (
                fc.cape >= (500.0 if is_cold_season else 320.0)
                and lift >= 0.10
                and 300.0 <= base_m <= 1600.0
                and low_pct >= 40.0
                and fc.relative_humidity_850hPa >= 70.0
            )
            or (
                t_prob >= 60.0
                and fc.cape >= (500.0 if is_cold_season else 320.0)
                and lift >= 0.08
            )
        )
    )

    has_mid_cloud = (
        mid_pct >= 35.0
        or fc.relative_humidity_700hPa >= 75.0
        or (3000.0 <= top_m <= 7500.0 and (is_cb or is_cu_con))
    )
    mid_label = "As / Ac" if (fc.relative_humidity_700hPa >= 75.0 or has_rain or is_cb) else "Ac / As"
    high_thunder_certain = (
        fc.weather_code in (95, 96, 99)
        or (has_convective_cloud and t_prob >= 70.0 and (is_cb or is_cu_con))
    )

    if is_cb:
        if rain_amt < 0.2 and (spread >= 4.0 or fc.relative_humidity_850hPa < 65.0):
            conv_alert = "Nguy cơ Cb / dông cao — có thể dông khô hoặc mưa cục bộ/lệch trạm"
        else:
            conv_alert = "Nguy cơ Cb cao — thường kèm dông/giông mạnh, cần vòng tránh"
    elif is_cu_con:
        if rain_amt < 0.2 and (spread >= 4.0 or fc.relative_humidity_850hPa < 65.0):
            conv_alert = "Cu con phát triển — có thể dông/mưa rào cục bộ hoặc ít mưa tại điểm"
        else:
            conv_alert = "Cu con phát triển mạnh — thường kèm mưa rào/dông"
    elif has_convective_cloud and fc.cape >= (350.0 if is_cold_season else 200.0) and lift >= 0.07 and not low_stratus_regime:
        conv_alert = "Đối lưu vừa (Cu / Cumed — chú ý dòng thăng giáng)"
    else:
        conv_alert = "Ít đối lưu"

    if high_thunder_certain:
        if is_cb or t_prob >= 80.0:
            if has_mid_cloud:
                cloud_hint = f"Tổ hợp mây Cb + Cu con + tầng trung ({mid_label}) (dông mức cao)"
            else:
                cloud_hint = "Tổ hợp mây Cb + Cu con phát triển (dông mức cao)"
        else:
            if has_mid_cloud:
                cloud_hint = f"Tổ hợp mây Cu con + tầng trung ({mid_label}) (nguy cơ dông)"
            else:
                cloud_hint = "Tổ hợp mây Cu con phát triển (nguy cơ dông)"
    elif fog_or_mist:
        cloud_hint = "Sương mù (FG)" if fog_or_mist == "FG" else "Mù ẩm (BR)"
        if has_cufra_signal:
            cloud_hint += " kèm mây Cufra thấp"
        elif has_low_cloud_deck:
            cloud_hint += " kèm
