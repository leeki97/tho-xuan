"""Hiệu chỉnh tầm nhìn trên web từ sản phẩm dự báo theo giờ của SANBAY."""
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from math import isfinite
from typing import TYPE_CHECKING
from zoneinfo import ZoneInfo

from airports import TIMEZONE

if TYPE_CHECKING:
    from meteorology import HourlyForecast

LOCAL = ZoneInfo(TIMEZONE)
HOUR = timedelta(hours=1)
FOG = {45, 48}
DRIZZLE = {51, 53, 55, 56, 57}
COOL_MONTHS = {11, 12, 1, 2, 3}
SPRING = {2, 3, 4}
WET_MONTHS = {5, 6, 7, 8, 9, 10}


@dataclass(frozen=True)
class Site:
    region: str
    # Hướng gió đến có thể đưa ẩm từ biển vào trạm, tính theo độ.
    marine: tuple[int, int] | None = None


SITES = {
    "VVTX": Site("north_central"),
    "VVMC": Site("north", (65, 210)),
    "VVYB": Site("north"),
    "VVKP": Site("north"),
    "VVNB": Site("north"),
    "VNHL": Site("north"),
    "VVGL": Site("north"),
    "VVCI": Site("north", (65, 165)),
    "VVVH": Site("north_central", (35, 145)),
    "VVDH": Site("north_central", (30, 140)),
    "VVDN": Site("central_coast", (20, 135)),
    "VVCA": Site("central_coast", (35, 130)),
    "VVPL": Site("highland"),
    "VVPC": Site("central_coast", (35, 140)),
    "VVTH": Site("central_coast", (35, 145)),
    "VVBM": Site("highland"),
    "VVCR": Site("south_coast", (45, 145)),
    "VVPR": Site("south_coast", (55, 165)),
    "VVPT": Site("south_coast", (90, 215)),
    "VVBH": Site("south"),
    "VVTS": Site("south"),
    "VVCT": Site("south"),
}

RADIATION = {"valley_basin": 1.0, "delta": .85, "highland": .86, "coastal": .68}


def _ramp(value, low, high):
    fraction = max(0.0, min(1.0, (value - low) / (high - low)))
    return fraction * fraction * (3 - 2 * fraction)


def _number(value, low, high):
    return type(value) in (int, float) and isfinite(value) and low <= value <= high


def _local_time(value):
    stamp = datetime.fromisoformat(value)
    return stamp.replace(tzinfo=LOCAL) if stamp.tzinfo is None else stamp.astimezone(LOCAL)


def _speed(value, unit):
    return value if unit in ("m/s", "ms") else value / 3.6


def _usable(row):
    return (row.wind_unit in ("kmh", "km/h", "ms", "m/s")
            and _number(row.temperature_2m, -60, 60)
            and _number(row.dew_point_2m, -70, row.temperature_2m + .2)
            and _number(row.relative_humidity_2m, 0, 100)
            and _number(row.wind_speed_10m, 0, 200)
            and _number(row.wind_gusts_10m, 0, 300)
            and _number(row.wind_direction_10m, 0, 360)
            and _number(row.cloud_cover, 0, 100)
            and _number(row.cloud_cover_low, 0, 100)
            and _number(row.weather_code, 0, 99)
            and all(_number(v, 0, 300) for v in (row.precipitation, row.rain, row.showers)))


def _fog_inputs(row):
    context = (row.mos_values or {}).get("fog_context")
    return context if isinstance(context, dict) else {}


def _in_sector(rows, sector):
    return all(sector[0] <= row.wind_direction_10m % 360 <= sector[1] for row in rows)


def _season(site, month, regime):
    if regime == "radiation":
        if site.region in ("north", "north_central"):
            return 1.0 if month in COOL_MONTHS else .76
        if site.region in ("highland", "south"):
            return 1.0 if month in WET_MONTHS else .82
        return .90
    if site.region in ("north", "north_central"):
        return 1.0 if month in COOL_MONTHS | SPRING else .72
    if site.region == "central_coast":
        return 1.0 if month in (9, 10, 11, 12, 1) else .76
    if site.region == "south_coast":
        return 1.0 if month in (9, 10, 11, 12) else .76
    return 1.0 if month in WET_MONTHS else .80


def _mechanisms(stamp, rows, previous_day, site, terrain):
    first, middle, row = rows
    temperatures = [item.temperature_2m for item in rows]
    spreads = [max(item.temperature_2m - item.dew_point_2m, 0.0) for item in rows]
    speeds = [_speed(item.wind_speed_10m, item.wind_unit) for item in rows]
    gust = max(_speed(item.wind_gusts_10m, item.wind_unit) for item in rows)
    rain = max(max(item.precipitation, item.rain, item.showers) for item in rows)
    near_saturation = (
        _ramp(min(item.relative_humidity_2m for item in rows[-2:]), 88, 98)
        * (1 - _ramp(max(spreads[-2:]), .30, 1.50))
    )
    if near_saturation == 0 or rain >= 1 or any(item.weather_code >= 80 for item in rows):
        return []
    near_saturation *= 1 - _ramp(gust, 7, 13)
    base = row.estimated_cloud_base_ft
    low_cloud = 0
    if _number(base, 1, 50000):
        low_cloud = (_ramp(min(middle.cloud_cover_low, row.cloud_cover_low), 65, 90)
                     * (1 - _ramp(base * .3048, 90, 240)))

    support = _fog_inputs(row)
    evidence_wet_ground = any(_number(support.get(key), threshold, limit) for key, threshold, limit
                              in (("rain6", 1, 1800), ("rain24", 5, 7200), ("change", .02, 1)))
    skin = support.get("skin")
    cool_surface = _number(skin, -70, row.dew_point_2m - .1)
    northern = site.region in ("north", "north_central", "central_coast")
    cold_surge_signal = (
        northern and stamp.month in COOL_MONTHS and _in_sector(rows, (0, 80))
        and min(speeds) >= 1.0 and previous_day is not None
        and _number(row.surface_pressure, 750, 1085)
        and _number(previous_day.surface_pressure, 750, 1085)
        and _number(previous_day.temperature_2m, -60, 60)
        and row.surface_pressure - previous_day.surface_pressure >= 2.0
        and previous_day.temperature_2m - row.temperature_2m >= 1.5
    )
    marine = site.marine is not None and _in_sector(rows, site.marine)
    stable_wind = min(speeds) >= 1.5 and max(speeds) <= 7 and all(
        abs((item.wind_direction_10m - row.wind_direction_10m + 180) % 360 - 180) <= 45
        for item in rows
    )
    results = []

    night = stamp.hour <= 7 or stamp.hour >= 20
    if night and rain < .2:
        cooling = temperatures[0] - temperatures[-1]
        radiation = (
            near_saturation * _ramp(cooling, .25, 1.2)
            * (1 - _ramp(max(speeds), 1.4, 3.3))
            * (1 - _ramp(max(first.cloud_cover, middle.cloud_cover), 35, 75))
        )
        radiation *= RADIATION[terrain] * _season(site, stamp.month, "radiation")
        if evidence_wet_ground:
            radiation = min(1.0, radiation * 1.12)
        results.append((radiation, "Sương bức xạ", 360))

    if stable_wind and rain < .5:
        spring_inflow = (
            site.region in ("north", "north_central") and stamp.month in SPRING
            and _in_sector(rows, (75, 165)) and cool_surface
        )
        moist_inflow = row.dew_point_2m >= first.dew_point_2m - .2
        if moist_inflow and (marine or spring_inflow or cold_surge_signal):
            if cold_surge_signal:
                label = "Không khí lạnh ẩm"
            else:
                label = "Bình lưu ẩm" if cool_surface else "Gió ẩm ven biển"
            support_weight = max(low_cloud, 1.0 if cool_surface else 0.0)
            score = near_saturation * support_weight * _season(site, stamp.month, "inflow")
            results.append((score, label, 550 if cool_surface else 900))
        if terrain == "highland" and moist_inflow:
            # Mây thấp và gió ẩm ở cao nguyên, chưa suy diễn hướng sườn từ tọa độ trạm.
            score = near_saturation * low_cloud * .82 * _season(site, stamp.month, "inflow")
            results.append((score, "Mây thấp trong dòng ẩm cao nguyên", 700))

    wet_codes = DRIZZLE | FOG | {61}
    drizzle = (
        row.weather_code in wet_codes and middle.weather_code in wet_codes
        and (row.weather_code in DRIZZLE or middle.weather_code in DRIZZLE
             or (row.drizzle_risk and middle.drizzle_risk and rain > 0))
    )
    if drizzle and rain < .7 and max(speeds) <= 5:
        score = near_saturation * low_cloud * _season(site, stamp.month, "drizzle")
        label = "Mưa phùn · không khí lạnh ẩm" if cold_surge_signal else "Mưa phùn và mây thấp"
        results.append((score, label, 380))
    return results


def adjust_visibility(rows: list["HourlyForecast"], airport_cfg: dict) -> list["HourlyForecast"]:
    """Tính lại từ bản kho ban đầu, giữ nguyên dữ liệu gốc và các trường khác."""
    code = airport_cfg.get("code")
    site = SITES.get("VVPL" if code == "VVPK" else code)
    terrain = airport_cfg.get("terrain")
    if site is None or terrain not in RADIATION:
        return rows
    stamps = [_local_time(row.forecast_time) for row in rows]
    by_time = dict(zip(stamps, rows))
    output = []
    for stamp, row in zip(stamps, rows):
        output.append(row)
        baseline, raw = row.visibility_m, row.visibility_raw
        if not _number(baseline, 0, 200000):
            continue
        if _number(raw, 0, 200) and raw < min(200, baseline):
            output[-1] = replace(row, visibility_m=raw, vis_source="Dữ liệu gốc · dưới 200 m")
            continue
        if baseline < 200:
            continue
        window = [by_time.get(stamp - 2 * HOUR), by_time.get(stamp - HOUR), row]
        if not all(item is not None and _usable(item) for item in window):
            continue
        original_support = (
            _number(raw, 0, 5000) or baseline <= 5000
            or (baseline <= 10000 and all(item.weather_code in FOG | DRIZZLE for item in window[-2:]))
        )
        if not original_support:
            continue
        mechanisms = _mechanisms(stamp, window, by_time.get(stamp - 24 * HOUR), site, terrain)
        candidates = [(round(baseline - score * max(0, baseline - target)), label)
                      for score, label, target in mechanisms if score >= .45]
        if candidates:
            value, label = min(candidates)
            if value < baseline:
                output[-1] = replace(row, visibility_m=value, vis_source=f"Tho-xuan · {label}")
    return output
