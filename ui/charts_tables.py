# -*- coding: utf-8 -*-
"""Bảng số liệu từng giờ, kéo chuột ngang và biểu đồ khí tượng hàng không."""

from __future__ import annotations
from cloud_display import cloud_height_label, cloud_height_detail, readable_cloud_hint, cloud_layer_detail, sky_class

import html
import json
import math
from datetime import datetime
from typing import Dict, List, Tuple
from zoneinfo import ZoneInfo

import streamlit as st
import streamlit.components.v1 as components

from airports import TIMEZONE
from meteorology import (
    HourlyForecast,
    convert_cloud_ft,
    format_temp_signed,
    parse_local_dt,
    wind_deg_to_dir,
)


def cover_pct(value):
    return "&lt;1%" if 0<value<1 else f"{value:.0f}%"

def _cloud_ft_or_none(value: object) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        parsed = float(value)
    except (TypeError, ValueError):
        return None
    return parsed if math.isfinite(parsed) else None


_RP5_TABLE_CSS = """<style>
div.rp5-container {
    --rp5-label-width: clamp(108px, 25vw, 148px);
    --rp5-day-height: 34px;
    width: 100%;
    max-height: min(590px, 72vh);
    overflow: auto;
    border: 1px solid #dbe3ed;
    border-radius: 10px;
    background: #fff;
    box-shadow: none;
}
div.rp5-container:focus-visible {
    outline: 2px solid #2563eb;
    outline-offset: 2px;
}
.rp5-container .rp5-table {
    width: max-content;
    min-width: 100%;
    margin: 0;
    border: 0;
    border-spacing: 0;
    border-collapse: separate;
    color: #172b44;
    font-size: 12px;
    font-variant-numeric: tabular-nums;
    line-height: 1.3;
    text-align: center;
}
.rp5-container .rp5-table th,
.rp5-container .rp5-table td {
    box-sizing: border-box;
    padding: 5px 7px;
    border: 0;
    border-right: 1px solid #edf2f7;
    border-bottom: 1px solid #edf2f7;
    text-align: center;
    vertical-align: middle;
    white-space: nowrap;
}
.rp5-container .rp5-table td,
.rp5-container .rp5-table th.hour-cell {
    min-width: 57px;
}
.rp5-container .rp5-table .sticky-col {
    position: sticky; left: 0; z-index: 2;
    width: var(--rp5-label-width);
    min-width: var(--rp5-label-width);
    max-width: var(--rp5-label-width);
    padding-inline: 10px;
    border-right: 1px solid #d8e2ee !important;
    background: #f5f8fc !important;
    color: #233b55;
    text-align: left !important;
    white-space: normal;
}
.rp5-container .rp5-table .rp5-unit {
    color: #526880;
    font-size: 10px;
    font-weight: 450;
    white-space: nowrap;
}
.rp5-container .rp5-table .sticky-top-day {
    position:sticky; top:0; z-index:3;
    height: var(--rp5-day-height);
}
.rp5-container .rp5-table .sticky-top-hour {
    position:sticky; z-index:3;
    top: var(--rp5-day-height);
    border-bottom: 1px solid #cddbeb !important;
}
.rp5-container .rp5-table .sticky-col.sticky-top-day, .rp5-container .rp5-table .sticky-col.sticky-top-hour {z-index:4;}
.rp5-container .rp5-table .day-header {
    background: #143457;
    color: #fff;
    font-size: 12px;
    text-align: left;
}
.rp5-container .rp5-table .day-header.day-selected {
    background: #1d4ed8;
}
.rp5-container .rp5-table .day-label {
    position: sticky;
    left: calc(var(--rp5-label-width) + 8px);
    display: inline-block;
}
.rp5-container .rp5-table .day-start-col {
    border-left: 2px solid #b5c7db !important;
}
.rp5-container .rp5-table .hour-cell {
    background: #edf3fa;
    color: #233b55;
    font-weight: 650;
}
.rp5-container .rp5-table .hour-current {
    background: #dbeafe;
    color: #1745a0;
    box-shadow: inset 0 -2px #2563eb;
}
.rp5-container .rp5-table .hour-tag {
    display: block;
    margin-top: 2px;
    font-size: 9px;
    font-weight: 600;
}
.rp5-container .rp5-table .hour-cell.past-hour-col {
    color: #526880;
}
.rp5-container .rp5-table tbody tr:nth-child(even) td {
    background: #f7faff;
}
.rp5-container .rp5-table tbody .section-start > * {
    border-top: 2px solid #cddbeb;
}
.rp5-container .rp5-table td.cloud-hint-cell {
    min-width: 79px;
    max-width: 104px;
    white-space: normal;
    overflow-wrap: anywhere;
    font-size: 11px;
}
/* Show a single responsive representation, independently of legacy styles. */
.sb-list { display:none; }
@media (max-width:760px) {
  div.rp5-container {display:none!important}
  .sb-list {display:block;}
  .sb-labels {background:#edf4fa;border-radius:8px;box-shadow:0 1px #d4e2ef}
  .sb-labels small {display:block;font-size:11px;font-weight:400;color:#496380}
  .sb-list {font:14px/1.35 system-ui,sans-serif;color:#123450;font-variant-numeric:tabular-nums}
  .sb-list details.sb-day {margin:0 0 12px;border:1px solid #d4e2ef;border-radius:13px;background:#fff}
  .sb-labels {position:sticky;top:calc(3.75rem + 44px);z-index:3;background:#edf4fa;border-radius:12px 12px 0 0;box-shadow:0 1px #d4e2ef}
  .sb-list summary.sb-date {position:relative;z-index:4;display:flex;align-items:center;justify-content:space-between;height:44px;background:#133859;color:white;font-weight:650;font-size:14px;padding:9px 12px;border-radius:12px 12px 0 0}
  .sb-list .sb-grid {display:grid;grid-template-columns:1fr 1.25fr 1.3fr .94fr .91fr 15px;align-items:center;text-align:center;padding:0 6px;min-height:48px}
  .sb-list .sb-labels {font-weight:600;font-size:clamp(10px,3vw,13px);min-height:44px}
  .sb-labels small {display:block;font-size:11px;font-weight:400;color:#496380}
  .sb-list details {border-bottom:1px solid #e4ebf1}
  .sb-list summary {cursor:pointer;list-style:none;touch-action:manipulation;font-size:clamp(12px,3.65vw,16px)}
  .sb-list summary::-webkit-details-marker {display:none}
  .sb-list summary::after {content:"+";font-size:18px;color:#39718b}
  .sb-list details[open]>summary::after {content:"−"}
  .sb-list summary.sb-date::after {content:"Mở ngày ＋";font-weight:450;color:#d1e9fc;font-size:12px}
  .sb-list details[open]>summary.sb-date::after {content:"Thu gọn −"}
  .sb-list details.sb-day:not([open]) summary.sb-date {border-radius:12px}
  .sb-list .now summary {background:#dcf6f3;box-shadow:inset 3px 0 #117a78}
  .sb-list .past summary {color:#687889;background:#f8fafc}
  .sb-list summary b {display:inline-block;padding:4px;border-radius:6px;color:#133451}
  .sb-list dl {margin:0;padding:6px 12px 12px;background:#f1f6fa;font-size:13px}
  .sb-list dl>div {padding:6px 0;display:flex;justify-content:space-between;gap:10px;border-bottom:1px solid #dbe7ef}
  .sb-list dt {font-weight:450;color:#456076}
  .sb-list dd {margin:0;text-align:right;max-width:56%;overflow-wrap:anywhere;font-weight:600}
  .sb-list dd div {display:inline-block;margin-left:5px}
  .sb-list .rp5-unit {color:#536b80;font-weight:400}
}
</style>"""


def get_selected_day_from_query() -> str | None:
    try:
        val = st.query_params.get("rp5_day", None)
        if isinstance(val, list):
            val = val[0] if val else None
        return str(val).strip() if val else None
    except Exception:
        return None


def get_available_days_24h(forecasts: List[HourlyForecast]) -> List[Tuple[str, str]]:
    """Trả về danh sách (dd/mm, 'Thứ X, dd/mm') theo thứ tự xuất hiện."""
    seen: List[Tuple[str, str]] = []
    viet_days = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
    existing_keys = set()
    for fc in forecasts:
        dt = parse_local_dt(fc.forecast_time)
        day_key = dt.strftime("%d/%m")
        if day_key not in existing_keys:
            existing_keys.add(day_key)
            seen.append((day_key, f"{viet_days[dt.weekday()]}, {day_key}"))
    return seen


def filter_forecasts_by_day_24h(
    forecasts: List[HourlyForecast], day_str: str | None
) -> List[HourlyForecast]:
    if not day_str:
        return forecasts
    matched = [
        fc for fc in forecasts if parse_local_dt(fc.forecast_time).strftime("%d/%m") == day_str
    ]
    return matched if matched else forecasts


def get_weather_icon(fc: HourlyForecast) -> str:
    if fc.weather_code in (95,96,99) or fc.thunder_probability >= 45:
        return "⛈️"
    if fc.weather_code in (45,48) or ((fc.physics_diagnostics or {}).get("version") in ("dubaosanbay-physics-v3.1","dubaosanbay-physics-v3.2","dubaosanbay-physics-v3.3","dubaosanbay-physics-v3.4","dubaosanbay-physics-v3.5") and fc.visibility_m is not None and fc.visibility_m<=5000 and fc.relative_humidity_2m>=88 and fc.temperature_2m-fc.dew_point_2m<=1.6):
        return "🌫️"
    if fc.weather_code in (51,53,55,56,57) or fc.drizzle_risk:
        return "🌦️"
    if (fc.physics_diagnostics or {}).get("cloud_physics_v34"):
        if fc.weather_code in (71,73,75,77,85,86):return "🌨️"
        if fc.weather_code in (56,57,66,67):return "🌧️"
        if fc.weather_code in (61,63,65,80,81,82) or max(fc.precipitation,fc.rain,fc.showers)>0:
            return "🌧️" if max(fc.precipitation,fc.rain,fc.showers)>=.5 else "🌦️"
        sky=sky_class(fc)
        return "☁️" if sky==3 else "⛅" if sky else "☀️"
    if fc.pop_calibrated >= 60 or max(fc.precipitation, fc.rain) >= 0.5:
        return "🌧️"
    if fc.pop_calibrated >= 35 or max(fc.precipitation, fc.rain) >= 0.1:
        return "🌦️"
    sky=sky_class(fc)
    return "☁️" if sky==3 else "⛅" if sky else "☀️"


def get_temp_bg(temp: float) -> str:
    if temp >= 35:
        return "#fee2e2; color:#7f1d1d;"
    if temp >= 30:
        return "#ffedd5; color:#7c2d12;"
    if temp >= 25:
        return "#fef9c3; color:#713f12;"
    if temp >= 20:
        return "#e0f2fe; color:#0c4a6e;"
    return "#dbeafe; color:#1e3a8a;"


def get_pop_bg(pop: float) -> str:
    if pop >= 75:
        return "#fecaca; font-weight:700; color:#7f1d1d;"
    if pop >= 50:
        return "#fed7aa; font-weight:600; color:#7c2d12;"
    if pop >= 30:
        return "#fef9c3; color:#713f12;"
    return "#ffffff; color:#64748b;"


def format_visibility_m(value):
    """User-facing visibility in metres; preserve missing data."""
    return "—" if value is None or not math.isfinite(value) else f"{value:,.0f}".replace(",", " ")


def get_vis_bg(vis_km: float | None) -> str:
    if vis_km is None:
        return "#f1f5f9"
    if vis_km < 1.0:
        return "#fecaca; font-weight:700; color:#7f1d1d;"
    if vis_km < 3.0:
        return "#fed7aa; font-weight:700; color:#7c2d12;"
    if vis_km < 5.0:
        return "#fef08a; font-weight:600; color:#713f12;"
    return "#ffffff; color:#0f172a;"


def get_gust_bg(gust: float, wind_unit_text: str) -> str:
    gust_kmh = gust * 3.6 if wind_unit_text == "m/s" else gust
    if gust_kmh >= 50:
        return "#fecaca; font-weight:700; color:#7f1d1d;"
    if gust_kmh >= 35:
        return "#ffedd5; font-weight:700; color:#9a3412;"
    return "#ffffff; color:#334155;"


def get_ceiling_bg(base_ft: float | None) -> str:
    if base_ft is None:
        return "#f8fafc; color:#64748b;"
    if base_ft < 500:
        return "#fecaca; font-weight:700; color:#7f1d1d;"
    if base_ft < 1000:
        return "#fef08a; font-weight:600; color:#713f12;"
    return "#f8fafc; color:#0f172a;"


def _portrait_hours(forecasts, groups, labels, cells, cutoff, wind_unit, cloud_unit, group_filter):
    """Danh sách dọc. Dùng cùng các ô dữ liệu đã định dạng của bảng rộng."""
    rain_mode = group_filter == "Mưa & Dông"
    cloud_mode = group_filter == "Mây, Tầm nhìn & Gió"
    titles = ("Giờ", "Mưa|0–100", "Dông|0–100", "Mưa|mm", "Ẩm 850|%") if rain_mode else (
        "Giờ", "Tầm nhìn|m", f"Đáy / đỉnh|{cloud_unit}", f"Gió|{wind_unit}",
        f"Giật|{wind_unit}" if cloud_mode else "Mưa|mm")
    headings = "".join(f'<span>{t.partition("|")[0]}<small>{t.partition("|")[2]}</small></span>' for t in titles)
    parts = ['<div class="sb-list">']
    previous = None
    wind_fmt = ".1f" if wind_unit == "m/s" else ".0f"
    for i, fc in enumerate(forecasts, 1):
        dt = parse_local_dt(fc.forecast_time)
        if previous != dt.date():
            if previous:
                parts.append('</details>')
            previous = dt.date()
            weekday = "Chủ nhật" if dt.weekday() == 6 else f"Thứ {dt.weekday()+2}"
            opened = ' open' if i == 1 else ''
            parts.append(f'<details class="sb-day"{opened}><summary class="sb-date">{weekday} · {dt:%d/%m}</summary>'
                         f'<div class="sb-grid sb-labels">{headings}</div>')
        rain = max(fc.precipitation, fc.rain, fc.showers)
        if rain_mode:
            nums = [f"{fc.pop_calibrated:.0f}", f"{fc.thunder_probability:.0f}",
                    f"{rain:.1f}", f"{fc.relative_humidity_850hPa:.0f}"]
        else:
            km = None if fc.visibility_m is None else fc.visibility_m / 1000
            vis = format_visibility_m(fc.visibility_m)
            if (getattr(fc, "station_calibrated", False) or getattr(fc, "vvtx_calibrated", False)) and km is not None and km >= 10:
                vis = "≥10 000"
            base_ft = fc.estimated_cloud_base_ft
            diag=fc.physics_diagnostics or {}
            base_str = html.escape(cloud_height_label(base_ft,diag,"base",cloud_unit))
            base_str = f'<b style="background:{get_ceiling_bg(base_ft)}">{base_str}</b>'
            top_ft = _cloud_ft_or_none(fc.estimated_cloud_top_ft)
            top_str = html.escape(cloud_height_label(top_ft,diag,"top",cloud_unit))
            base_str += f'<small style="display:block;color:#496380">{top_str}</small>' 
            nums = [f'<b style="background:{get_vis_bg(km)}">{vis}</b>',
                    base_str,
                    f"{fc.wind_speed_10m:{wind_fmt}}",
                    f"{fc.wind_gusts_10m:{wind_fmt}}" if cloud_mode else f"{rain:.1f}"]
        state = "now" if dt == cutoff else "past" if dt < cutoff else ""
        parts.append(f'<details class="sb-hour {state}"><summary class="sb-grid"><strong>{dt:%H:%M}</strong>'
                     + "".join(f"<span>{v}</span>" for v in nums) + '</summary><dl>')
        for group in groups:
            for key in group:
                label, unit = labels[key]
                value = cells[key][i].split(">", 1)[1].removesuffix("</td>")
                parts.append(f'<div><dt>{label} <small>{unit}</small></dt><dd>{value}</dd></div>')
        parts.append('</dl></details>')
    return "".join(parts) + '</details></div>'


def render_rp5_horizontal_table(
    forecasts: List[HourlyForecast],
    wind_unit_text: str,
    cloud_unit: str = "m",
    group_filter: str = "Tất cả thông số",
    selected_day: str | None = None,
    reference_now: datetime | None = None,
    show_past_hours: bool = False,
) -> str:
    if not forecasts:
        return "<p>Không có dữ liệu hiển thị.</p>"

    local_tz = ZoneInfo(TIMEZONE)
    now_local = reference_now or datetime.now(local_tz)
    if now_local.tzinfo is None:
        now_local = now_local.replace(tzinfo=local_tz)
    else:
        now_local = now_local.astimezone(local_tz)

    past_cutoff = now_local.replace(minute=0, second=0, microsecond=0)

    display_forecasts = forecasts
    if not show_past_hours:
        # Giữ dữ liệu của ngày đã chọn nếu cả ngày chỉ có giờ đã qua.
        display_forecasts = [
            fc for fc in forecasts if parse_local_dt(fc.forecast_time) >= past_cutoff
        ] or forecasts

    days_map: Dict[str, List[HourlyForecast]] = {}
    viet_days = ["Thứ 2", "Thứ 3", "Thứ 4", "Thứ 5", "Thứ 6", "Thứ 7", "Chủ nhật"]
    for fc in display_forecasts:
        dt = parse_local_dt(fc.forecast_time)
        day_label = f"{viet_days[dt.weekday()]}, {dt.strftime('%d/%m')}"
        days_map.setdefault(day_label, []).append(fc)

    unit_label_pair = cloud_unit
    wind_unit = html.escape(wind_unit_text)
    active_day = selected_day if selected_day is not None else get_selected_day_from_query()

    header_days = ['<th class="sticky-col sticky-top-day row-title">Ngày</th>']
    for idx_day, (day_label, items) in enumerate(days_map.items()):
        day_sep = " day-start-col" if idx_day > 0 else ""
        day_key = parse_local_dt(items[0].forecast_time).strftime("%d/%m")
        is_sel = " day-selected" if day_key == active_day else ""
        header_days.append(
            f'<th scope="colgroup" colspan="{len(items)}" data-day-key="{day_key}" '
            f'class="day-header sticky-top-day{day_sep}{is_sel}">'
            f'<span class="day-label">{html.escape(day_label)}</span></th>'
        )

    row_labels = {
        "icon": ("Hiện tượng", ""),
        "cloud_hint": ("Dạng mây", ""),
        "pop": ("Chỉ số mưa", "0–100"),
        "thunder": ("Chỉ số dông", "0–100"),
        "rain": ("Lượng mưa", "mm"),
        "temp": ("Nhiệt độ 2 m", "°C"),
        "dew": ("Điểm sương", "°C"),
        "cloud_base": ("Chân mây", unit_label_pair),
        "cloud_top": ("Đỉnh mây", unit_label_pair),
        "wind": ("Gió duy trì", wind_unit),
        "gust": ("Gió giật", wind_unit),
        "rh": ("Độ ẩm 2 m", "%"),
        "vis_cal": ("Tầm nhìn", "m"),
        "vis_raw": ("Tầm nhìn gốc", "m"),
        "vis_low": ("Nguy cơ giảm tầm nhìn", "m"),
        "cloud_total": ("Mây tổng", "%"),
        "cloud_low": ("Mây thấp (dưới 3 km)", "%"),
        "cloud_mid": ("Mây trung (3–8 km)", "%"),
        "cloud_high": ("Mây cao (từ 8 km)", "%"),
        "rh850": ("Độ ẩm 850 hPa", "%"),
        "press": ("Áp suất", "hPa"),
    }
    has_prob = any("vis_p3000_pct" in (r.physics_diagnostics or {}) for r in display_forecasts)
    if has_prob:
        row_labels["p3"]=("Xác suất &lt;3.000 m","%")
        row_labels["p1"]=("Xác suất &lt;1.000 m","%")
    has_height = any("v45_height" in (r.physics_diagnostics or {}) for r in display_forecasts)
    show_delta = any((r.physics_diagnostics or {}).get("v45_height",{}).get("main_method")
                     for r in display_forecasts)
    if show_delta:
        row_labels["vis_ref"] = ("Mốc 10 m địa phương", "m")
        row_labels["vis_delta"] = ("Chênh do độ cao", "m")
    if has_height:
        row_labels["vis_25"] = ("Ước tính 2,5 m", "m")
        if all("v45_height" in (r.physics_diagnostics or {}) for r in display_forecasts):
            row_labels["vis_raw"] = ("IFS gốc 10 m", "m")
    rows_by_key: Dict[str, List[str]] = {}
    for key, (label, unit) in row_labels.items():
        unit_label = f' <span class="rp5-unit">({unit})</span>' if unit else ""
        rows_by_key[key] = [f'<th scope="row" class="sticky-col">{label}{unit_label}</th>']
    hour_headers = ['<th class="sticky-col sticky-top-hour row-title">Giờ địa phương</th>']

    fmt_wind = ".1f" if wind_unit_text == "m/s" else ".0f"
    prev_day_str: str | None = None

    for fc in display_forecasts:
        dt = parse_local_dt(fc.forecast_time)
        curr_day_str = dt.strftime("%d/%m")
        sep_cls = " day-start-col" if (prev_day_str is not None and curr_day_str != prev_day_str) else ""
        prev_day_str = curr_day_str

        is_past = dt < past_cutoff
        past_cls = " past-hour-col" if is_past else ""
        cell_cls = f"{sep_cls}{past_cls}".strip()

        rain_val = max(fc.precipitation, fc.rain, fc.showers)
        vis_km = None if fc.visibility_m is None else fc.visibility_m / 1000.0
        wind_dir = wind_deg_to_dir(fc.wind_direction_10m)

        base_ft = _cloud_ft_or_none(fc.estimated_cloud_base_ft)
        top_ft = _cloud_ft_or_none(fc.estimated_cloud_top_ft)

        diag=fc.physics_diagnostics or {}
        base_main=html.escape(cloud_height_label(base_ft,diag,"base",cloud_unit))
        top_main=html.escape(cloud_height_label(top_ft,diag,"top",cloud_unit))
        base_detail=html.escape(cloud_height_detail(diag,"base",cloud_unit),quote=True)
        top_detail=html.escape(cloud_height_detail(diag,"top",cloud_unit),quote=True)

        if "Cb cao" in fc.convection_alert:
            hint_bg = "#fee2e2; color:#7f1d1d; font-weight:600;"
        elif "Đối lưu mạnh" in fc.convection_alert:
            hint_bg = "#ffedd5; color:#9a3412; font-weight:600;"
        else:
            hint_bg = "#f8fafc; color:#334155;"

        current_cls = " hour-current" if dt == past_cutoff else ""
        hour_badge = '<span class="hour-tag">Dự báo đã lưu</span>' if is_past else ""
        if current_cls:
            hour_badge = '<span class="hour-tag">Hiện tại</span>'
        hour_headers.append(
            f'<th scope="col" class="hour-cell sticky-top-hour{current_cls} {cell_cls}">'
            f'{dt:%H:%M}{hour_badge}</th>'
        )
        regime=diag.get("cloud_rain_regime")
        wet_labels={"mưa tầng":"Mưa tầng?","mưa rào":"Mưa rào","mưa phùn":"Mưa phùn","mưa":"Mưa","dông":"Dông","đóng băng/tuyết":"Giáng thủy lạnh"}
        label=wet_labels.get(regime)
        regime_html=f'<div class="rp5-unit">{html.escape(label)}</div>' if label else ""
        rows_by_key["icon"].append(f'<td class="{cell_cls}" style="font-size:17px;">{get_weather_icon(fc)}{regime_html}</td>')
        cloud_label=readable_cloud_hint(fc.cloud_type_hint,base_ft)
        if diag.get("v41_low_cloud_alt"):cloud_label+=" + Mây thấp?"
        cloud_detail=" · ".join(x for x in (cloud_layer_detail(diag,cloud_unit),diag.get("v421_cloud_conflict_note")) if x)
        if diag.get("v421_cloud_conflict_note"):cloud_label+=" *"
        rows_by_key["cloud_hint"].append(
            f'<td class="cloud-hint-cell {cell_cls}" style="background:{hint_bg}" title="{html.escape(cloud_detail,quote=True)}">{html.escape(cloud_label)}</td>'
        )
        rows_by_key["pop"].append(f'<td class="{cell_cls}" style="background:{get_pop_bg(fc.pop_calibrated)}">{fc.pop_calibrated:.0f}</td>')
        rows_by_key["thunder"].append(
            f'<td class="{cell_cls}" style="background:{get_pop_bg(fc.thunder_probability)}">{fc.thunder_probability:.0f}</td>'
        )
        rows_by_key["rain"].append(
            f'<td class="{cell_cls}" style="font-weight:600;color:#0f172a;">{rain_val:.1f}</td>'
            if rain_val > 0
            else f'<td class="{cell_cls}" style="color:#94a3b8;">0.0</td>'
        )
        rows_by_key["temp"].append(
            f'<td class="{cell_cls}" style="background:{get_temp_bg(fc.temperature_2m)};font-weight:600;">{format_temp_signed(fc.temperature_2m).replace("°C", "")}</td>'
        )
        rows_by_key["dew"].append(f'<td class="{cell_cls}">{fc.dew_point_2m:.1f}</td>')
        rows_by_key["cloud_base"].append(
            f'<td class="{cell_cls}" style="background:{get_ceiling_bg(base_ft)}" title="{base_detail}">{base_main}</td>'
        )
        rows_by_key["cloud_top"].append(
            f'<td class="{cell_cls}" style="background:#f8fafc;color:#0f172a;" title="{top_detail}">{top_main}</td>'
        )
        rows_by_key["wind"].append(f'<td class="{cell_cls}">{wind_dir} {fc.wind_speed_10m:{fmt_wind}}</td>')
        rows_by_key["gust"].append(
            f'<td class="{cell_cls}" style="background:{get_gust_bg(fc.wind_gusts_10m, wind_unit_text)}">{fc.wind_gusts_10m:{fmt_wind}}</td>'
        )
        rows_by_key["rh"].append(f'<td class="{cell_cls}">{fc.relative_humidity_2m:.0f}%</td>')
        vis_text = format_visibility_m(fc.visibility_m)
        source = html.escape(getattr(fc, "vis_source", "Best Match"))
        if "v43_haze" in diag:
            change = diag.get("v44_visibility", {})
            if change and change["before_m"] != fc.visibility_m:
                reason = {"weak_fog":"Sương chưa đủ bằng chứng",
                          "dry_support":"Không khí khô hơn theo đối chiếu nhiệt ẩm",
                          "slow_clearance":"Mây thấp kéo dài, tầm nhìn phục hồi chậm",
                          "overlap":"Giảm hiệu chỉnh trùng giữa MOS và mù ẩm"}
                source += " · " + reason.get(change["method"], "Hiệu chỉnh địa phương")
            haze = diag["v43_haze"]
            extra = diag["v42_dynamic"]
            for key, label, unit in (("pm2_5_ugm3","PM2.5","µg/m³"),("pm10_ugm3","PM10","µg/m³"),("blh_m","Lớp biên","m")):
                if key in extra:
                    source += f" · {label} {extra[key]:.1f} {unit}"
            if "aerosol_source" not in extra:
                source += " · thiếu bụi CAMS"
            if haze["inversion_c"] is not None:
                source += f" · nghịch nhiệt {haze['inversion_c']:.1f} °C"
            if haze["added_per_m"]:
                source += " · đã hiệu chỉnh bụi"
        elif getattr(fc, "station_calibrated", False):
            source += " · tại trạm · giới hạn 10 000 m"
            if getattr(fc, "vvtx_site", False):
                source += " · ngày 6–10 chưa kiểm định"
            if vis_km is not None and vis_km >= 10:
                vis_text = "≥10 000"
        else:
            source += " · công thức độc lập DUBAOSANBAY"
        rows_by_key["vis_cal"].append(
            f'<td class="{cell_cls}" title="{source}" style="background:{get_vis_bg(vis_km)};font-weight:600;">{vis_text}</td>'
        )
        if has_height:
            h = diag.get("v45_height", {})
            hint = {"budget":"Ước tính quang học thử nghiệm",
                    "profile":"Ước tính theo độ cao trên mặt đất",
                    "scenario":"Chỉ dùng trong nguy cơ giảm tầm nhìn",
                    "protected":"Giữ tín hiệu thấp trong dự báo chính",
                    "unresolved":"Không đủ căn cứ suy ra tầm nhìn theo chiều cao",
                    "height_mismatch":"Cao độ và áp suất thiếu nhất quán"}
            title = hint.get(h.get("method"),"Thiếu dữ liệu")
            value = format_visibility_m(h.get("estimate_m"))
            rows_by_key["vis_25"].append(f'<td class="{cell_cls}" title="{title}">{value}</td>')
            if show_delta:
                ref = format_visibility_m(h.get("before_m"))
                delta = h.get("transfer_delta_m")
                diff = "—" if delta is None else ("+" if delta>0 else "")+format_visibility_m(delta)
                rows_by_key["vis_ref"].append(f'<td class="{cell_cls}">{ref}</td>')
                rows_by_key["vis_delta"].append(f'<td class="{cell_cls}" title="2,5 m trừ mốc 10 m địa phương">{diff}</td>')
        vis_raw_text = format_visibility_m(fc.visibility_raw)
        rows_by_key["vis_raw"].append(f'<td class="{cell_cls}" style="color:#64748b;">{vis_raw_text}</td>')
        rows_by_key["cloud_total"].append(f'<td class="{cell_cls}">{fc.cloud_cover:.0f}%</td>')
        rows_by_key["cloud_low"].append(f'<td class="{cell_cls}">{cover_pct(fc.cloud_cover_low)}</td>')
        rows_by_key["cloud_mid"].append(f'<td class="{cell_cls}">{cover_pct(fc.cloud_cover_mid)}</td>')
        rows_by_key["cloud_high"].append(f'<td class="{cell_cls}">{cover_pct(fc.cloud_cover_high)}</td>')
        rows_by_key["rh850"].append(f'<td class="{cell_cls}" style="font-weight:600;">{fc.relative_humidity_850hPa:.0f}%</td>')
        rows_by_key["press"].append(f'<td class="{cell_cls}">{fc.surface_pressure:.0f}</td>')

        low = (fc.physics_diagnostics or {}).get("visibility_low_scenario_m",fc.visibility_m)
        low_km = None if low is None else low/1000
        low_text = format_visibility_m(low)
        if has_prob:
            for key,threshold in (("p3",3000),("p1",1000)):
                value = diag.get(f"vis_p{threshold}_pct")
                pct = "—" if value is None else "&lt;0,1%" if 0<value<.1 else f"{value:.1f}%".replace(".",",")
                rows_by_key[key].append(f'<td class="{cell_cls}">{pct}</td>')
        watch=diag.get("v41_watch",[])
        watch_title=html.escape(" · ".join(watch)+" · tín hiệu nghiên cứu" if watch else "",quote=True)
        marker=" ?" if watch else ""
        rows_by_key["vis_low"].append(f'<td class="{cell_cls}" title="{watch_title}" style="background:{get_vis_bg(low_km)}">{low_text}{marker}</td>')

    rain_rows = ("pop", "thunder", "rain")
    aviation_rows = ("vis_cal", "vis_raw", "vis_low", "cloud_base", "cloud_top", "wind", "gust")
    if has_height:
        aviation_rows = ("vis_cal","vis_25",*aviation_rows[1:])
    if show_delta:
        aviation_rows = ("vis_cal","vis_raw","vis_ref","vis_25","vis_delta",*aviation_rows[3:])
    if has_prob:
        aviation_rows = (*aviation_rows[:-4],"p3","p1",*aviation_rows[-4:])
    cloud_rows = ("cloud_total", "cloud_low", "cloud_mid", "cloud_high")
    surface_rows = ("temp", "dew", "rh", "rh850", "press")
    if group_filter == "Mưa & Dông":
        row_groups = (("icon", "cloud_hint", *rain_rows), ("rh850",))
    elif group_filter == "Mây, Tầm nhìn & Gió":
        row_groups = (("icon", "cloud_hint"), aviation_rows, cloud_rows, ("temp", "dew"))
    else:
        row_groups = (
            ("icon", "cloud_hint", *rain_rows),
            aviation_rows,
            cloud_rows,
            surface_rows,
        )

    body_rows = []
    for group_index, group in enumerate(row_groups):
        for row_index, key in enumerate(group):
            row_class = ' class="section-start"' if group_index and row_index == 0 else ""
            body_rows.append(f'<tr{row_class}>{"".join(rows_by_key[key])}</tr>')

    return (
        f"{_RP5_TABLE_CSS}"
        + _portrait_hours(display_forecasts, row_groups, row_labels, rows_by_key,
                          past_cutoff, wind_unit, cloud_unit, group_filter)
        + '<div class="rp5-container" role="region" aria-label="Bảng dự báo theo giờ" tabindex="0">'
        '<table class="rp5-table">'
        f'<thead><tr>{"".join(header_days)}</tr><tr>{"".join(hour_headers)}</tr></thead>'
        f'<tbody>{"".join(body_rows)}</tbody>'
        '</table></div>'
    )


def enable_horizontal_drag_scroll(
    container_class: str = "rp5-container",
    render_nonce: str = "",
) -> None:
    """Kích hoạt kéo chuột trái để cuộn ngang trên bảng dự báo."""
    container_json = json.dumps(container_class or "rp5-container").replace("<", "\\u003c")
    nonce_json = json.dumps(render_nonce or "").replace("<", "\\u003c")
    components.html(
        f"""
        <script>
        (() => {{
            const parentWindow = window.parent;
            const doc = parentWindow.document;
            const selector = "." + parentWindow.CSS.escape({container_json});
            const nonce = {nonce_json};
            const bindingKey = parentWindow.Symbol.for("sanbay.dragScroll");
            const boundContainers = new WeakSet();

            function bindContainers() {{
                doc.querySelectorAll(selector).forEach((el) => {{
                    if (boundContainers.has(el)) return;
                    boundContainers.add(el);

                    // Streamlit có thể giữ bảng khi tạo lại iframe chứa bộ xử lý kéo.
                    el[bindingKey]?.abort();
                    const binding = new parentWindow.AbortController();
                    el[bindingKey] = binding;
                    const listenerOptions = {{ signal: binding.signal }};
                    el.dataset.renderNonce = nonce;
                    el.dataset.dragScrollBound = "1";
                    el.style.cursor = "grab";

                    let pointerId = null;
                    let startX = 0;
                    let startScrollLeft = 0;

                    function stopDragging(e) {{
                        if (e.pointerId !== pointerId) return;
                        pointerId = null;
                        el.style.cursor = "grab";
                    }}

                    el.addEventListener("pointerdown", (e) => {{
                        if (e.pointerType !== "mouse" || e.button !== 0 || pointerId !== null) return;
                        if (el.scrollWidth <= el.clientWidth || e.target === el) return;
                        if (e.target.closest("a, button, input, select, textarea, [contenteditable]")) return;

                        // Chặn trình duyệt chọn hoặc kéo chữ ngay khi nhấn vào ô.
                        e.preventDefault();
                        pointerId = e.pointerId;
                        startX = e.clientX;
                        startScrollLeft = el.scrollLeft;
                        el.setPointerCapture(pointerId);
                        el.style.cursor = "grabbing";
                        if (el.tabIndex >= 0) el.focus({{ preventScroll: true }});
                    }}, listenerOptions);
                    el.addEventListener("dragstart", (e) => {{
                        if (pointerId !== null) e.preventDefault();
                    }}, listenerOptions);
                    el.addEventListener("pointerup", stopDragging, listenerOptions);
                    el.addEventListener("pointercancel", stopDragging, listenerOptions);
                    el.addEventListener("lostpointercapture", stopDragging, listenerOptions);
                    el.addEventListener("pointermove", (e) => {{
                        if (e.pointerId !== pointerId) return;
                        el.scrollLeft = startScrollLeft - (e.clientX - startX) * 1.15;
                    }}, listenerOptions);
                }});
            }}

            bindContainers();
            const observer = new MutationObserver(bindContainers);
            observer.observe(doc.body || doc.documentElement, {{ childList: true, subtree: true }});
            window.addEventListener("unload", () => observer.disconnect(), {{ once: true }});
        }})();
        </script>
        """,
        height=0,
    )


_CURSOR_HTML = r"""<!doctype html><html lang="vi"><head><meta charset="utf-8">
<style>
*{box-sizing:border-box}body{margin:0;font:13px system-ui,sans-serif;color:#193b56;background:#fff;border-radius:10px;font-variant-numeric:tabular-nums}
header{display:flex;align-items:center;justify-content:space-between;background:#edf5fb;border-radius:10px;padding:4px;gap:3px}
button{border:1px solid #ccdee9;background:white;color:#174f70;width:42px;height:44px;font-size:24px;border-radius:9px;cursor:pointer;touch-action:manipulation}
button:disabled{opacity:.4;cursor:default}button:focus-visible,svg:focus-visible{outline:2px solid #3577ba;outline-offset:-2px}
output{text-align:center;line-height:1.5}#stamp{font-size:12px;color:#385975}
#readings{display:flex;justify-content:center;gap:10px;font-weight:700;font-size:15px}
svg{display:block;width:100%;height:210px;cursor:crosshair;touch-action:pan-y pinch-zoom;user-select:none;-webkit-user-select:none}
text{font-size:11px;fill:#475e74}
footer{text-align:center;font-size:12px;color:#546d82}
</style></head><body>
<header><button id="prev" aria-label="Giờ trước">‹</button>
<output><div id="stamp"></div><div id="readings"></div></output>
<button id="next" aria-label="Giờ sau">›</button></header>
<svg role="slider" tabindex="0" aria-label="Giờ dự báo" aria-valuemin="0"></svg>
<footer>Chạm hoặc rê ngang để xem từng giờ</footer>
<script>
const {times,series,unit,bars,labels,ticks,initial}=__DATA__;
const svg=document.querySelector("svg"),stamp=document.querySelector("#stamp"),
 readings=document.querySelector("#readings"),prev=document.querySelector("#prev"),next=document.querySelector("#next");
const n=times.length, left=35,topY=15,bottom=178;
let selected=initial, xs=[],cursor;
svg.setAttribute("aria-valuemax",n-1);
function add(tag,attrs,txt="",parent=svg){
 const el=document.createElementNS("http://www.w3.org/2000/svg",tag);
 for(const [k,v] of Object.entries(attrs))el.setAttribute(k,v);
 el.textContent=txt;parent.appendChild(el);return el;
}
const values=series.flatMap(s=>s.values).filter(v=>v!==null);
const min=unit==="°C"?Math.min(...values):0,max=Math.max(...values);
const range=Math.max(max-min,unit==="mm" ? .1 : 1);
const power=10**Math.floor(Math.log10(range/4));
const step=power*[1,2,2.5,5,10].find(k=>k*power>=range/4-1e-10);
const low=Math.floor(min/step)*step,high=Math.max(low+step,Math.ceil(max/step)*step);
const y=v=>bottom-(v-low)*(bottom-topY)/(high-low);
function select(i){
 selected=Math.max(0,Math.min(n-1,i));
 const x=xs[selected];if(x===undefined)return;
 prev.disabled=selected===0;next.disabled=selected===n-1;
 stamp.textContent=times[selected].label;readings.replaceChildren();cursor.replaceChildren();
 add("line",{x1:x,x2:x,y1:topY-4,y2:bottom+3,stroke:"#254967","stroke-width":1.6,"stroke-dasharray":"4 3"},"",cursor);
 for(const s of series){
  const v=s.values[selected],span=document.createElement("span");
  span.textContent=s.strings[selected];span.style.color=s.ink;span.title=s.name;readings.append(span);
  if(v!==null)add("circle",{cx:x,cy:y(v),r:5.4,fill:s.color,stroke:"white","stroke-width":2},"",cursor);
 }
 svg.setAttribute("aria-valuenow",selected);
 svg.setAttribute("aria-valuetext",stamp.textContent+" "+series.map(s=>s.name+" "+s.strings[selected]).join(", "));
}
function draw(){
 const w=svg.clientWidth;if(w<90)return;
 svg.replaceChildren();
 const span=times[n-1].offset,right=w-17,dx=(right-left)/Math.max(1,span+(bars?1:0));
 xs=times.map(t=>span?left+(t.offset+(bars ? .5 : 0))*dx:(left+right)/2);
 for(let j=0;j<=Math.round((high-low)/step);j++){
  const v=low+j*step,py=y(v);
  add("line",{x1:left,x2:right,y1:py,y2:py,stroke:"#dce7ef"});
  add("text",{x:left-6,y:py+4,"text-anchor":"end"},String(+v.toFixed(4)));
 }
 for(const i of ticks){
  const x=Math.min(w-22,Math.max(xs[i],22));
  add("text",{x,y:197,"text-anchor":"middle"},labels[i]);
 }
 for(const s of series){
  if(bars)s.values.forEach((v,i)=>add("rect",{x:xs[i]-dx*.37,y:y(v),width:Math.max(.65,dx*.74),height:Math.max(0,bottom-y(v)),fill:s.color}));
  else add("path",{d:s.values.map((v,i)=>v===null?"":(i&&s.values[i-1]!==null&&times[i].offset-times[i-1].offset<=1?"L":"M")+xs[i]+","+y(v)).join(" "),
    fill:"none",stroke:s.color,"stroke-width":2.45,"stroke-linejoin":"round","stroke-dasharray":s.dash?"6 4":"none"});
 }
 cursor=add("g",{});select(selected);
}
function track(e){
 const px=e.clientX-svg.getBoundingClientRect().left;
 let k=0;for(let i=1;i<n;i++)if(Math.abs(xs[i]-px)<Math.abs(xs[k]-px))k=i;
 if(k!==selected)select(k);
}
svg.addEventListener("pointerdown",e=>{if(e.isPrimary){svg.setPointerCapture(e.pointerId);track(e)}});
svg.addEventListener("pointermove",e=>{if(e.isPrimary&&(e.pointerType==="mouse"||svg.hasPointerCapture(e.pointerId)))track(e)});
prev.onclick=()=>select(selected-1);next.onclick=()=>select(selected+1);
svg.onkeydown=e=>{
 const i={ArrowLeft:selected-1,ArrowRight:selected+1,Home:0,End:n-1}[e.key];
 if(i!==undefined){e.preventDefault();select(i)}
};
new ResizeObserver(draw).observe(svg);draw();
</script></body></html>"""


def render_aviation_charts(
    forecasts: List[HourlyForecast],
    airport_name: str = "",
) -> None:
    """Mỗi thẻ dùng một đơn vị. Bộ lọc ngày chỉ tác động đến biểu đồ."""
    if not forecasts:
        st.info("Không có dữ liệu biểu đồ.")
        return
    series = sorted(((parse_local_dt(fc.forecast_time).replace(tzinfo=None), fc)
                     for fc in forecasts), key=lambda pair: pair[0])
    days = sorted({dt.date() for dt, _ in series})
    if len(days) > 1:
        options = [d.strftime("%d/%m/%Y") for d in days] + ["Toàn kỳ"]
        chosen = st.selectbox("Ngày trên biểu đồ", options, key="sb_chart_dates_" + days[0].isoformat())
        if chosen != "Toàn kỳ":
            series = [(dt, fc) for dt, fc in series if dt.strftime("%d/%m/%Y") == chosen]

    hours = [dt for dt, _ in series]
    vis = [fc.visibility_m for _, fc in series]
    visibility_values = [(value, i) for i, value in enumerate(vis) if value is not None]
    rain = [max(fc.precipitation, fc.rain, fc.showers) for _, fc in series]
    temp = [fc.temperature_2m for _, fc in series]
    dew = [fc.dew_point_2m for _, fc in series]
    multi = hours[0].date() != hours[-1].date()
    def when(index):
        return hours[index].strftime("%H:%M · %d/%m" if multi else "%H:%M")

    def plot(lines, unit, bars=False):
        n = min(len(hours), 4 if multi else 5)
        ticks = [round(i*(len(hours)-1)/max(1,n-1)) for i in range(n)]
        if not multi and len(hours) == 24:
            ticks = [0, 6, 12, 18, 23]

        def reading(i, v):
            if v is None:
                return "—"
            if unit == "m":
                if v >= 10000 and (getattr(series[i][1], "station_calibrated", False) or getattr(series[i][1], "vvtx_calibrated", False)):
                    return "≥10 000 m"
                return format_visibility_m(v) + " m"
            return f"{v:.1f} °C" if unit == "°C" else f"{v:.2f}".rstrip("0").rstrip(".") + " mm"

        payload = dict(
            times=[dict(label=dt.strftime("%H:%M · %d/%m"), offset=(dt-hours[0]).total_seconds()/3600)
                   for dt in hours],
            labels=[dt.strftime("%d/%m") if multi and len(days)>4 else
                    dt.strftime("%Hh %d/%m") if multi else dt.strftime("%Hh") for dt in hours],
            ticks=ticks, unit=unit, bars=bars,
            initial=min(visibility_values)[1] if unit=="m" else rain.index(max(rain)) if bars else 0,
            series=[dict(name=name, values=values, strings=[reading(i,v) for i,v in enumerate(values)],
                         color=color, dash=dash=="dash",
                         ink={"#dc592b":"#ab3d12","#3473cb":"#205da7","#3485d2":"#185793"}.get(color, "#09675d"))
                    for name, values, color, dash in lines],
        )
        data = json.dumps(payload, ensure_ascii=False, allow_nan=False).replace("<", "\\u003c")
        components.html(_CURSOR_HTML.replace("__DATA__", data), height=294)

    def stat(label, value, detail):
        st.markdown(f'<div class="sb-stat"><span>{label}</span><strong>{value}</strong>'
                    f'<span>{detail}</span></div>', unsafe_allow_html=True)

    visibility, rainfall, temperature = st.tabs(["Tầm nhìn", "Mưa", "Nhiệt độ"])
    with visibility:
        if visibility_values:
            lowest, low = min(visibility_values)
            value = format_visibility_m(lowest) + " m"
            if lowest >= 10000 and all(series[i][1].station_calibrated or series[i][1].vvtx_calibrated
                                    for _, i in visibility_values):
                value = "≥10 000 m"
            stat("Thấp nhất", value, when(low))
            plot([("Tầm nhìn", vis, "#098078", "solid")], "m")
        else:
            st.info("Thiếu số liệu tầm nhìn.")
    with rainfall:
        peak = rain.index(max(rain))
        stat("Tổng mưa", f"{sum(rain):.2f}".rstrip("0").rstrip(".")+" mm",
             f"Đỉnh {rain[peak]:.2f} mm · {when(peak)}" if rain[peak] else "Không mưa")
        plot([("Mưa", rain, "#3485d2", "solid")], "mm", bars=True)
    with temperature:
        stat("Nhiệt độ", f"{min(temp):.1f} – {max(temp):.1f} °C", "")
        st.markdown('<div class="sb-lines"><span>Nhiệt độ</span><span>Điểm sương</span></div>',
                    unsafe_allow_html=True)
        plot([("Nhiệt độ", temp, "#dc592b", "solid"),
              ("Điểm sương", dew, "#3473cb", "dash")], "°C")



