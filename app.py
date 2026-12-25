#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Entrypoint ứng dụng web dự báo mưa, dông & khí tượng sân bay Việt Nam."""

from __future__ import annotations

from datetime import datetime, timedelta
import os
import sqlite3
from zoneinfo import ZoneInfo

import pandas as pd
import streamlit as st

from airports import (
    AIRPORT_DATABASE,
    CLOUD_UNIT_OPTIONS,
    HORIZON_OPTIONS,
    TABLE_GROUP_OPTIONS,
    TIMEZONE,
)
from history_store import (
    get_seamless_24h_forecasts,
    init_history_db,
    save_forecast_snapshots_once_per_hour,
)
from raw_source import RawRepository, SourceError, resolve_raw, station_key
from independent_forecast import calculate_independent, VERSION
from meteorology import (
    convert_cloud_ft,
    convert_forecast_wind,
    format_cloud_height,
    format_temp_signed,
    generate_synoptic_outlook,
    parse_local_dt,
    slugify_airport_filename,
    wind_deg_to_dir,
)
from ui.charts_tables import (
    enable_horizontal_drag_scroll,
    filter_forecasts_by_day_24h,
    get_available_days_24h,
    get_selected_day_from_query,
    render_aviation_charts,
    render_rp5_horizontal_table,
)
from ui.presentation import show_model_presentation_modal
from ui.styles import inject_app_styles

st.set_page_config(
    page_title="Thời tiết Sân bay Việt Nam",
    page_icon="✈️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

inject_app_styles()


def _setting(name: str) -> str:
    value = os.getenv(name)
    if value:
        return value
    try:
        return st.secrets.get(name, "")
    except FileNotFoundError:
        return ""


@st.cache_data(ttl=300, max_entries=48, show_spinner=False)
def _read_station(url: str, name: str, private: bool, _key: str):
    return RawRepository(url, _key, private=private).latest(name)


now_vn = datetime.now(ZoneInfo(TIMEZONE))

airport_list = list(AIRPORT_DATABASE.keys())
if "selected_airport" not in st.session_state or st.session_state["selected_airport"] not in AIRPORT_DATABASE:
    st.session_state["selected_airport"] = airport_list[0]
if "page_section" not in st.session_state:
    st.session_state["page_section"] = "intro"
if "show_past_hours" not in st.session_state:
    st.session_state["show_past_hours"] = False


# ==============================================================================
# PHẦN 1: PHẦN MỞ ĐẦU (GIỚI THIỆU & CHỌN SÂN BAY)
# ==============================================================================
if st.session_state["page_section"] == "intro":
    _, col_center, _ = st.columns([0.6, 2.8, 0.6])
    with col_center:
        st.markdown(
            """
            <div class="hero-card">
                <div class="hero-badge">✈️ HỆ THỐNG KHÍ TƯỢNG HÀNG KHÔNG VIỆT NAM • THO-XUAN · ĐỘC LẬP</div>
                <div class="hero-heading">Dự báo thời tiết sân bay</div>
                <p class="hero-subtext">
                    Cung cấp bản tin dự báo chi tiết từng giờ về mưa, dông đối lưu, tầm nhìn,
                    trần mây và gió bề mặt phục vụ khai thác bay tại các cảng hàng không
                    trên toàn quốc.
                </p>
                <div class="hero-prompt">Chọn sân bay</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        default_idx = airport_list.index(st.session_state["selected_airport"])
        picked_airport = st.selectbox(
            "Chọn sân bay / khu vực",
            options=airport_list,
            format_func=lambda name: name.replace("(VVPL)", "(VVPK)"),
            index=default_idx,
            label_visibility="collapsed",
            key="intro_airport_select",
        )

        if st.button("Xem dự báo ngay", type="primary", use_container_width=True, key="btn_enter_forecast"):
            st.session_state["selected_airport"] = picked_airport
            st.session_state["page_section"] = "forecast"
            st.rerun()

    st.stop()


# ==============================================================================
# PHẦN 2: PHẦN DỰ BÁO CHỌN SÂN BAY
# ==============================================================================
with st.container(key="sb_heading"):
    col_hdr, col_switch, col_doc = st.columns([2.4, 2.0, 1.3])
with col_hdr:
    st.title("Thời tiết sân bay")
    st.caption(f"Giờ địa phương · {now_vn.strftime('%H:%M %d/%m/%Y')} (UTC+7)")
with col_switch:
    current_idx = airport_list.index(st.session_state["selected_airport"])
    switched_airport = st.selectbox(
        "Đổi sân bay dự báo",
        options=airport_list,
        format_func=lambda name: name.replace("(VVPL)", "(VVPK)"),
        index=current_idx,
        key="forecast_airport_switcher",
    )
    if switched_airport != st.session_state["selected_airport"]:
        st.session_state["selected_airport"] = switched_airport
        st.rerun()
with col_doc:
    if st.button("📚 KHÍ TƯỢNG KHÔNG QUÂN", use_container_width=True, key="btn_top_doc"):
        show_model_presentation_modal()

selected_airport = st.session_state["selected_airport"]

with st.container(key="sb_units"):
    col_f1, col_f2, col_f3 = st.columns([1.4, 1.1, 1.2])
with col_f1:
    horizon_label = st.selectbox(
        "Thời hạn",
        options=list(HORIZON_OPTIONS.keys()),
        index=1,
    )
with col_f2:
    wind_unit_label = st.selectbox(
        "Gió",
        options=["m/s", "km/h"],
        index=0,
    )
with col_f3:
    cloud_unit_label = st.selectbox(
        "Mây",
        options=["Mét (m)", "Feet (ft)"],
        index=0,
    )

cloud_unit = CLOUD_UNIT_OPTIONS.get(cloud_unit_label, "m")
airport_cfg = AIRPORT_DATABASE[selected_airport]
lat = float(airport_cfg["lat"])
airport_code = str(airport_cfg.get("code", "VN"))
api_wind_unit = "ms" if wind_unit_label == "m/s" else "kmh"

# Only the raw-data project is used. The existing URL/key is a valid
# read-only default when the owner enables the restricted latest raw mirror.
url = _setting("SANBAY_RAW_SUPABASE_URL") or _setting("SUPABASE_URL")
private_key = _setting("SANBAY_RAW_SUPABASE_SECRET_KEY")
private = bool(private_key)
key = private_key or _setting("SANBAY_RAW_SUPABASE_READ_KEY") or _setting("SUPABASE_PUBLISHABLE_KEY")
name = station_key(airport_code, airport_cfg)

def _fetch_station(series: str):
    if not key or (not private and key.startswith("sb_secret_")):
        raise SourceError("Cần cấu hình quyền đọc SANBAY_DATA gốc. Không dùng sản phẩm SANBAY.")
    return _read_station(url, series, private, key)

@st.fragment(run_every="5m")
def _refresh_when_newer(displayed_at: datetime | None, body_hash: str = "") -> None:
    try:
        latest = resolve_raw(name, datetime.now(ZoneInfo(TIMEZONE)), _fetch_station)
    except SourceError:
        return
    if (displayed_at is None or latest.captured_at > displayed_at
            or (not latest.local and latest.captured_at == displayed_at and latest.body_hash != body_hash)):
        st.rerun()

try:
    with st.spinner(f"Đang tải NWP gốc và tự tính dự báo {selected_airport}..."):
        run = resolve_raw(name, now_vn, _fetch_station)
        independent, qc_report = calculate_independent(run.inputs, airport_cfg, cycle=run.cycle)
except (SourceError, ValueError) as exc:
    st.error(f"{airport_code} · {exc}")
    if st.button("Thử lại"):
        _read_station.clear(url, name, private, key)
        st.rerun()
    _refresh_when_newer(None)
    st.stop()

_refresh_when_newer(run.captured_at, run.body_hash)
all_forecasts = [convert_forecast_wind(fc, api_wind_unit) for fc in independent]

if not all_forecasts:
    st.warning("Không có dữ liệu dự báo hợp lệ.")
    st.stop()

# The runtime may preserve Streamlit's resource cache across a code reload,
# even after the DB filename changes. Ensure the independent history schema
# exists on this run. History is optional; never suppress a valid raw forecast.
history_ready = False
try:
    init_history_db()
    save_forecast_snapshots_once_per_hour(
        forecasts=all_forecasts,
        airport_code=airport_code,
        wind_unit=api_wind_unit,
        captured_at=run.captured_at,
        record_type="snapshot",
    )
    history_ready = True
except sqlite3.Error:
    st.warning("Chưa lưu được lịch sử riêng của THO-XUAN. Dự báo NWP hiện tại vẫn hoạt động; giờ đã qua có thể thiếu.")


def _day_forecasts(day_str: str):
    if history_ready:
        try:
            return get_seamless_24h_forecasts(
                airport_code=airport_code,
                wind_unit=api_wind_unit,
                day_str=day_str,
                now_dt=now_vn,
                live_forecasts=all_forecasts,
            )
        except (sqlite3.Error, pd.errors.DatabaseError):
            st.warning("Không đọc được lịch sử riêng. Chỉ hiển thị dự báo NWP hiện tại.")
    # Never read old SANBAY data, and never pretend past forecasts are observations.
    hour_start = now_vn.replace(minute=0, second=0, microsecond=0)
    return sorted((fc for fc in all_forecasts
                   if parse_local_dt(fc.forecast_time).strftime("%Y-%m-%d") == day_str
                   and parse_local_dt(fc.forecast_time) >= hour_start),
                  key=lambda fc: parse_local_dt(fc.forecast_time))

st.caption(
    f"🕒 SANBAY_DATA gốc · thu **{run.captured_at:%H:%M %d/%m/%Y}** (UTC+7) "
    f"· Phiên {run.cycle:%H:%M %d/%m} · {VERSION} · THO-XUAN tự tính, không đọc sản phẩm SANBAY. "
    "Chân/trần mây là ước lượng NWP, không thay thế METAR/AWOS/TAF."
)
if run.message:
    st.caption(run.message)

if (now_vn - run.captured_at).total_seconds() >= 10800:
    st.warning("Bản NWP gốc đã thu từ 3 giờ trở lên.")
if st.button("Tải lại số liệu gốc", key="refresh_nwp_raw"):
    _read_station.clear(url, name, private, key)
    st.rerun()
st.caption(f"Kiểm tra chất lượng: {qc_report['valid_hours']}/{qc_report['raw_hours']} giờ đủ biến. "
           f"{qc_report['skipped_hours']} giờ không đủ điều kiện tính.")
with st.expander("Nguồn dự báo theo giờ"):
    from collections import Counter
    for title, field in (("Nhiệt độ", "temp_source"), ("Gió", "wind_source"), ("Tầm nhìn", "vis_source")):
        counts = Counter(getattr(fc, field, "Best Match") for fc in all_forecasts)
        st.write(title + " · " + " · ".join(f"{k} ({v} giờ)" for k, v in counts.items()))
    st.caption("Best Match và các thành viên IFS/ICON/GFS có cùng giờ: bổ sung biến thiếu, tổ hợp tầm nhìn có kiểm soát. "
               "Hiệu chỉnh quang học và địa phương riêng; không đọc kết quả SANBAY. "
               "Tầm nhìn là ước tính tại sân bay; không phải bản tin chính thức.")
    cycles = run.inputs.get("_model_cycles") or {}
    if cycles:
        st.write("Phiên nguồn", cycles)
    st.write("Mã SHA256 bản NWP gốc:", run.body_hash[:16])

horizon_hours = HORIZON_OPTIONS[horizon_label]
today_str = now_vn.strftime("%Y-%m-%d")

today_24h_forecasts = _day_forecasts(today_str)
current_hour = now_vn.replace(minute=0, second=0, microsecond=0)
end_hour = current_hour + timedelta(hours=horizon_hours)
past_today = [fc for fc in today_24h_forecasts if parse_local_dt(fc.forecast_time) < current_hour]
future = sorted((fc for fc in all_forecasts if current_hour <= parse_local_dt(fc.forecast_time) < end_hour),
                key=lambda fc: parse_local_dt(fc.forecast_time))
filtered_forecasts = past_today + future
if not future:
    st.warning("Không có giờ NWP đủ điều kiện trong thời hạn dự báo đã chọn.")
    st.stop()
current_fc = future[0]

wind_fmt = f"{current_fc.wind_speed_10m:.1f}" if wind_unit_label == "m/s" else f"{current_fc.wind_speed_10m:.0f}"
gust_fmt = f"{current_fc.wind_gusts_10m:.1f}" if wind_unit_label == "m/s" else f"{current_fc.wind_gusts_10m:.0f}"

with st.container(key="sb_summary"):
    m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric(
    "Nhiệt độ",
    format_temp_signed(current_fc.temperature_2m),
    f"Điểm sương {current_fc.dew_point_2m:.1f}°C",
    delta_color="off",
)
current_visibility = current_fc.visibility_m
calibrated = current_fc.station_calibrated or current_fc.vvtx_calibrated
if current_visibility is None:
    visibility_label = "—"
elif calibrated and current_visibility >= 10000:
    visibility_label = "≥10 km"
elif current_visibility < 1000:
    visibility_label = f"{current_visibility:.0f} m"
elif current_visibility < 5000:
    visibility_label = f"{current_visibility / 1000:.3f}".rstrip("0").rstrip(".")+" km"
else:
    visibility_label = f"{current_visibility / 1000:.1f} km"
m2.metric(
    "Tầm nhìn", visibility_label,
    f"Giờ {parse_local_dt(current_fc.forecast_time):%H:%M}",
    delta_color="off",
)
m3.metric(
    "Chân mây",
    "—" if current_fc.estimated_cloud_base_ft is None else format_cloud_height(current_fc.estimated_cloud_base_ft, cloud_unit),
    "Đỉnh —" if current_fc.estimated_cloud_top_ft is None else f"Đỉnh {format_cloud_height(current_fc.estimated_cloud_top_ft, cloud_unit)}",
    delta_color="off",
)
m4.metric(
    "Gió 10m",
    f"{wind_deg_to_dir(current_fc.wind_direction_10m)} {wind_fmt} {wind_unit_label}",
    f"Giật {gust_fmt} {wind_unit_label}",
    delta_color="off",
)
m5.metric(
    "Xác suất mưa",
    f"{current_fc.pop_calibrated:.0f}%",
    f"Mức: {current_fc.rain_level}",
    delta_color="off",
)
m6.metric(
    "Nguy cơ dông",
    f"{current_fc.thunder_probability:.0f}%",
    f"CAPE {current_fc.cape:.0f} J/kg",
    delta_color="off",
)

ceiling_range = current_fc.ceiling_range_ft
if ceiling_range:
    lo, hi = (convert_cloud_ft(v, cloud_unit) for v in ceiling_range)
    st.caption(f"Trần mây BKN/OVC ước lượng (dải kịch bản, không phải khoảng tin cậy): **{lo:.0f}–{hi:.0f} {cloud_unit}** · {current_fc.ceiling_risk}.")
else:
    st.caption(f"Trần mây: {current_fc.ceiling_note}. Không có số đo trần mây.")
near48=[fc for fc in future if parse_local_dt(fc.forecast_time) < current_hour+timedelta(hours=48)]
if near48:
    n3=sum(fc.visibility_m is not None and fc.visibility_m<3000 for fc in near48)
    n1=sum(fc.visibility_m is not None and fc.visibility_m<1000 for fc in near48)
    ncl=sum(fc.ceiling_range_ft is not None and fc.ceiling_range_ft[0]<1000 for fc in near48)
    st.caption(f"Trong {len(near48)} giờ có dữ liệu (tối đa 48h): VIS < 3 km **{n3} giờ** · VIS < 1 km **{n1} giờ** · khả năng trần < 1000 ft **{ncl} giờ**. *Trần thấp là cận dưới của dải kịch bản.*")
if horizon_hours > 48:
    st.caption("Hạn trên 48 giờ chưa kiểm định thực đo cho công thức V2; độ bất định tăng.")

outlook_md = generate_synoptic_outlook(
    filtered_forecasts,
    lat=lat,
    airport_name=selected_airport,
    horizon_label=horizon_label,
)
outlook_html = outlook_md.replace("\r\n", "\n").replace("\n", "<br>")
with st.expander("Nhận định thời tiết", expanded=False):
    st.markdown(f'<div class="summary-box">{outlook_html}</div>', unsafe_allow_html=True)

available_days_24h = get_available_days_24h(filtered_forecasts)
query_day = get_selected_day_from_query()
day_options = ["Tất cả ngày"] + [f"24h ngày {d_key}" for d_key, _ in available_days_24h]

default_day_idx = 0
if query_day:
    target_opt = f"24h ngày {query_day}"
    if target_opt in day_options:
        default_day_idx = day_options.index(target_opt)

with st.container(key="sb_filter"):
    col_tbl_hdr, col_day_flt, col_tbl_flt = st.columns([2.2, 1.3, 1.3])
with col_tbl_hdr:
    st.subheader("Dự báo từng giờ")
    st.markdown('<div class="sb-help">Chạm vào ngày để mở hoặc thu gọn. Chạm vào giờ để xem chi tiết.</div>'
                '<div class="sb-wide-help">Giữ và kéo ngang trên bảng để xem thêm giờ.</div>',
                unsafe_allow_html=True)
with col_day_flt:
    selected_day_choice = st.selectbox(
        "Ngày",
        options=day_options,
        index=default_day_idx,
        key="rp5_day_24h_select",
    )
with col_tbl_flt:
    table_group = st.selectbox(
        "Nhóm số liệu",
        options=TABLE_GROUP_OPTIONS,
        index=0,
    )

if selected_day_choice == "Tất cả ngày":
    selected_day_24h = None
    if "rp5_day" in st.query_params:
        st.query_params.pop("rp5_day", None)
    table_forecasts = filtered_forecasts
else:
    selected_day_24h = selected_day_choice.replace("24h ngày ", "").strip()
    if st.query_params.get("rp5_day") != selected_day_24h:
        st.query_params["rp5_day"] = selected_day_24h

    try:
        day_part, month_part = [int(x) for x in selected_day_24h.split("/")]
        iso_day_str = next((parse_local_dt(fc.forecast_time).strftime("%Y-%m-%d") for fc in filtered_forecasts if parse_local_dt(fc.forecast_time).strftime("%d/%m") == selected_day_24h), f"{now_vn.year:04d}-{month_part:02d}-{day_part:02d}")
        day_seamless = _day_forecasts(iso_day_str)
        table_forecasts = day_seamless if day_seamless else filter_forecasts_by_day_24h(filtered_forecasts, selected_day_24h)
    except Exception:
        table_forecasts = filter_forecasts_by_day_24h(filtered_forecasts, selected_day_24h)

active_horizon_label = f"24h ngày {selected_day_24h}" if selected_day_24h else horizon_label

col_past_toggle, _ = st.columns([1.5, 3.5])
with col_past_toggle:
    past_btn_text = "🙈 Ẩn giờ đã qua" if st.session_state["show_past_hours"] else "🕒 Hiện giờ đã qua"
    if st.button(past_btn_text, key="btn_toggle_past_hours"):
        st.session_state["show_past_hours"] = not st.session_state["show_past_hours"]
        st.rerun()

with st.expander("Chú thích màu", expanded=False):
    st.markdown(
        '<div class="legend-strip">'
        '<span class="legend-pill" style="background:#fef08a;">Tầm nhìn &lt; 5.0 km</span>'
        '<span class="legend-pill" style="background:#fed7aa;">Tầm nhìn &lt; 3 km</span>'
        '<span class="legend-pill" style="background:#fecaca;">Tầm nhìn &lt; 1 km / Khả năng trần &lt; 500 ft / Cb cao</span>'
        '<span class="legend-pill" style="background:#ffedd5;">Gió giật / Đối lưu mạnh</span>'
        '</div>',
        unsafe_allow_html=True,
    )

st.markdown(
    render_rp5_horizontal_table(
        table_forecasts,
        wind_unit_text=wind_unit_label,
        cloud_unit=cloud_unit,
        group_filter=table_group,
        selected_day=selected_day_24h,
        reference_now=now_vn,
        show_past_hours=st.session_state["show_past_hours"],
    ),
    unsafe_allow_html=True,
)
drag_nonce = (
    f"{airport_code}-{horizon_hours}-{selected_day_24h or 'all'}-"
    f"{wind_unit_label}-{cloud_unit}-{table_group}-{st.session_state['show_past_hours']}"
)
enable_horizontal_drag_scroll("rp5-container", render_nonce=drag_nonce)

st.subheader("Diễn biến theo giờ")
render_aviation_charts(table_forecasts, airport_name=selected_airport)

with st.expander("Công thức độc lập THO-XUAN"):
    st.caption("Nhiệt độ / độ ẩm / gió / tầm nhìn mô hình gốc đọc từ SANBAY_DATA. "
               "Tính lại bằng vật lý địa phương của repo tho-xuan; không nạp hiệu chỉnh SANBAY. "
               "Tầm nhìn: hệ số tắt dần quang học 2,996/V và phần dư mù ẩm, bức xạ, bình lưu, mưa phùn. "
               "22 hồ sơ vật lý tiên nghiệm, không phải hệ số MOS đã học riêng đủ 22 sân bay. "
               "Chân mây LCL không đồng nghĩa với trần mây BKN/OVC. Dải trần là kịch bản, không phải xác suất đã hiệu chuẩn. "
               "Hồi cứu METAR VVTX 15–22/12/2026, không có mẫu thực đo dưới 1000 m. Chưa kiểm chứng thống kê ở 21 sân bay còn lại.")
df_export = pd.DataFrame([
    {
        "thoi_gian": fc.forecast_time,
        "nguon_nhiet_do": fc.temp_source,
        "nguon_gio": fc.wind_source,
        "nguon_tam_nhin": fc.vis_source,
        "nguon_du_lieu": "SANBAY_DATA raw",
        "phien_cong_thuc": VERSION,
        "raw_cycle": (fc.physics_diagnostics or {}).get("raw_cycle"),
        "nhiet_do_c": fc.temperature_2m,
        "diem_suong_c": fc.dew_point_2m,
        "do_am_2m_pct": fc.relative_humidity_2m,
        "do_am_850hpa_pct": fc.relative_humidity_850hPa,
        "pop_hieu_chinh_pct": fc.pop_calibrated,
        "nguy_co_dong_pct": fc.thunder_probability,
        "luong_mua_mm": max(fc.precipitation, fc.rain, fc.showers),
        "tran_may_diem_thu_nghiem_ft": fc.estimated_ceiling_ft,
        "tran_may_kich_ban_thap_ft": fc.ceiling_range_ft[0] if fc.ceiling_range_ft else None,
        "tran_may_kich_ban_cao_ft": fc.ceiling_range_ft[1] if fc.ceiling_range_ft else None,
        "nguy_co_tran_may": fc.ceiling_risk,
        "ghi_chu_tran_may": fc.ceiling_note,
        f"chan_may_{cloud_unit}": convert_cloud_ft(fc.estimated_cloud_base_ft, cloud_unit) if fc.estimated_cloud_base_ft is not None else None,
        f"dinh_may_{cloud_unit}": convert_cloud_ft(fc.estimated_cloud_top_ft, cloud_unit) if fc.estimated_cloud_top_ft is not None else None,
        "dang_may_goi_y": fc.cloud_type_hint,
        "canh_bao_doi_luu": fc.convection_alert,
        "tam_nhin_goc_m": fc.visibility_raw,
        "tam_nhin_hieu_chinh_m": fc.visibility_m,
        "tam_nhin_duoi_3000": fc.visibility_m < 3000 if fc.visibility_m is not None else None,
        "tam_nhin_duoi_1000": fc.visibility_m < 1000 if fc.visibility_m is not None else None,
        "beta_du_m_nghich_dao": (fc.physics_diagnostics or {}).get("residual_extinction_m_inv"),
        "tam_nhin_hieu_chinh_km": fc.visibility_m / 1000.0 if fc.visibility_m is not None else None,
        f"gio_{wind_unit_label}": fc.wind_speed_10m,
        f"gio_giat_{wind_unit_label}": fc.wind_gusts_10m,
    }
    for fc in table_forecasts
])

csv_filename = slugify_airport_filename(
    selected_airport,
    airport_code,
    len(table_forecasts) if selected_day_24h else horizon_hours,
)

st.write("")
st.download_button(
    label=f"⬇️ Tải dữ liệu CSV ({active_horizon_label})",
    data=df_export.to_csv(index=False).encode("utf-8-sig"),
    file_name=csv_filename,
    mime="text/csv",
    use_container_width=True,
)

