#!/usr/bin/env python3
"""THO-XUAN V3: raw-only airport forecast dashboard."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from html import escape
import os
import sqlite3
import pandas as pd
import streamlit as st
from airports import AIRPORT_DATABASE,TIMEZONE,TABLE_GROUP_OPTIONS
from site_profiles import REGIMES,display_name
from physics_v3 import VERSION
from raw_source import RawRepository,SourceError
from batch_forecast import compute_batch
from risk_summary import select_hours, low_scenario
from comparison import forecast_slots, exact_at, screen, basic_cloud_vis_windows, COLORS
from ui.comparison_table import render_table, color_legend
from meteorology import convert_forecast_wind,parse_local_dt,generate_synoptic_outlook,wind_deg_to_dir
from history_store import init_history_db,save_forecast_snapshots_once_per_hour,get_seamless_24h_forecasts
from ui.charts_tables import render_rp5_horizontal_table,enable_horizontal_drag_scroll
from ui.presentation import show_model_presentation_modal
from ui.v3_charts import charts

st.set_page_config(page_title="THO-XUAN V3 · Khí tượng sân bay",page_icon="✈️",layout="wide",initial_sidebar_state="collapsed")
TZ=ZoneInfo(TIMEZONE)
SITES={s["code"]:(n,s) for n,s in AIRPORT_DATABASE.items()}
NAV=["Tổng quan","22 sân bay","Bảng giờ","Biểu đồ","Hình thế"]
def label(code):return display_name(*SITES[code])
def setting(name):
    try:return os.getenv(name) or st.secrets.get(name,"")
    except (FileNotFoundError,KeyError):return ""
def default(param,choices,fallback):
    v=st.query_params.get(param,fallback)
    return v if v in choices else fallback
def persist(param,v):
    if st.query_params.get(param)!=v:st.query_params[param]=v
def fmt(v,unit="",digits=0):return "—" if v is None else f"{v:,.{digits}f}{unit}".replace(","," ")
def cloud(v,unit):return fmt(None if v is None else v*(.3048 if unit=="m" else 1),f" {unit}")
def tm(dt):return dt.strftime("%H:%M %d/%m")
def ts(r):return tm(parse_local_dt(r.forecast_time))
def age(run,now):return max(0,(now-run.captured_at).total_seconds()/3600)
def stamp(item):return tm(item.run.captured_at) if item.run else "—"
def css(theme):
    fixed="" if theme=="Theo thiết bị" else (
        "--v3-bg:#101923;--v3-panel:#172635;--v3-fg:#eaf2fa;--v3-muted:#a5b9c7;--v3-line:#304557;" if theme=="Tối" else
        "--v3-bg:#f5f8fc;--v3-panel:#fff;--v3-fg:#172b40;--v3-muted:#4e6378;--v3-line:#dbe5ef;")
    # Native Streamlit widgets follow its device/theme; custom cards adapt.
    st.markdown(f"""<style>
    :root{{--v3-bg:var(--background-color,#fff);--v3-panel:var(--secondary-background-color,#f1f5fa);
    --v3-fg:var(--text-color,#172b40);--v3-muted:var(--text-color,#64758a);--v3-line:#7b8da344;{fixed}}}
    .block-container{{max-width:1440px;padding:1.2rem 2rem 3rem}}
    [data-testid="stHeader"]{{background:transparent}}
    .v3-head{{font-size:1.65rem;font-weight:750;letter-spacing:-.04em;margin:.25rem 0}}
    .v3-grid{{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:10px}}
    .v3-card{{background:var(--v3-panel);border:1px solid var(--v3-line);border-radius:10px;padding:12px;min-width:0;color:var(--v3-fg)}}
    .v3-k{{font-size:.76rem;color:var(--v3-muted)}} .v3-val{{font-size:1.5rem;font-weight:750;line-height:1.3;overflow-wrap:anywhere}}
    .v3-detail{{font-size:.72rem;line-height:1.4;color:var(--v3-muted)}}
    .v3-danger{{border-left:4px solid #da574e}} .v3-watch{{border-left:4px solid #df9c35}}
    .v3-strip{{display:grid;grid-template-columns:repeat(6,minmax(105px,1fr));gap:8px;overflow-x:auto;padding-bottom:5px}}
    .summary-box{{background:var(--v3-panel);border:1px solid var(--v3-line);border-radius:10px;padding:17px;line-height:1.65;color:var(--v3-fg)}}
    .v3-alert{{padding:10px 12px;border:1px solid #e4aa5866;border-radius:9px;margin:5px 0;background:#d5a45c12}}
    .st-key-v3_nav [role="radiogroup"]{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:5px}}
    .st-key-v3_nav [data-testid="stMarkdownContainer"] p{{font-size:.83rem;font-weight:650}}
    @media(max-width:920px){{.v3-grid{{grid-template-columns:repeat(3,minmax(0,1fr))}}}}
    @media(max-width:600px){{.block-container{{padding:.7rem .85rem 7rem}}
    .v3-grid{{grid-template-columns:repeat(2,minmax(0,1fr));gap:7px}} .v3-card{{padding:10px}}
    .v3-head{{font-size:1.35rem}} .v3-val{{font-size:1.3rem}}
    .st-key-v3_nav{{position:fixed;bottom:0;left:0;right:0;z-index:999;background:var(--v3-bg);
    padding:8px 12px max(8px,env(safe-area-inset-bottom));border-top:1px solid var(--v3-line);box-shadow:0 -4px 14px #0002}}
    .st-key-v3_nav [role="radiogroup"]{{display:grid;grid-template-columns:repeat(3,1fr);gap:3px}}
    #MainMenu{{visibility:hidden}}}}
    </style>""",unsafe_allow_html=True)

url=setting("SANBAY_RAW_SUPABASE_URL") or setting("SUPABASE_URL")
private_key=setting("SANBAY_RAW_SUPABASE_SECRET_KEY")
key=private_key or setting("SANBAY_RAW_SUPABASE_READ_KEY") or setting("SUPABASE_PUBLISHABLE_KEY")
@st.cache_resource(ttl=300,max_entries=3,show_spinner=False)
def get_batch(url,private,_key,slot):
    now=datetime.now(TZ)
    try:
        repo=RawRepository(url,_key,private=private) if _key and (private or not _key.startswith("sb_secret_")) else None
    except SourceError:repo=None
    return compute_batch(repo,now)

now=datetime.now(TZ)
def slot(now):return int(now.timestamp())//300
# Persistent URL choices: independent of a browser session and shareable.
wu=["m/s","km/h"]; cu=["m","ft"]; themes=["Theo thiết bị","Sáng","Tối"]
if "v3_site" not in st.session_state:
    st.session_state.v3_site=default("site",SITES,"VVTX")
for key_,param,options,fallback in [("v3_w","wind",wu,"m/s"),("v3_c","cloud",cu,"ft"),("v3_theme","theme",themes,"Theo thiết bị")]:
    if key_ not in st.session_state:st.session_state[key_]=default(param,options,fallback)
css(st.session_state.v3_theme)
st.markdown('<div class="v3-head">THO-XUAN <span style="font-size:.75rem;color:#2c9cc0">V3.0</span></div>',unsafe_allow_html=True)
a,b=st.columns([3,1])
with a:
    code=st.selectbox("Sân bay",list(SITES),format_func=label,key="v3_site")
with b:
    st.write("")
    if st.button("Tài liệu",use_container_width=True):show_model_presentation_modal()
persist("site",code)
with st.expander("Đơn vị · giao diện · sân bay ưu tiên",expanded=False):
    a,b,c=st.columns(3)
    wind=a.selectbox("Gió",wu,key="v3_w")
    cloud_unit=b.selectbox("Mây",cu,key="v3_c")
    theme=c.selectbox("Giao diện thẻ",themes,key="v3_theme")
    for p,v in [("wind",wind),("cloud",cloud_unit),("theme",theme)]:persist(p,v)
    fav=st.multiselect("Sân bay ưu tiên",list(SITES),format_func=label,default=[v for v in st.query_params.get("fav","VVTX").split(",") if v in SITES],key="v3_fav")
    persist("fav",",".join(fav))
h=240; persist("h","240"); unit="ms" if wind=="m/s" else "kmh"
if st.session_state.get("v3_nav") not in NAV:st.session_state["v3_nav"]=NAV[0]
nav=st.radio("Trang",NAV,horizontal=True,key="v3_nav",label_visibility="collapsed")
with st.spinner("Đọc DATA gốc và tính độc lập 22 sân bay…"):
    batch=get_batch(url,bool(private_key),key,slot(now))
def signature(batch):
    return tuple((k,x.run.body_hash if x.run else None,x.run.captured_at if x.run else None,x.run.local if x.run else None) for k,x in batch.items())
@st.fragment(run_every="5m")
def refresh(shown,shown_hour):
    current=datetime.now(TZ)
    updated=get_batch(url,bool(private_key),key,slot(current))
    if signature(updated)!=shown or current.replace(minute=0,second=0,microsecond=0)!=shown_hour:st.rerun()
    st.caption(f"Kiểm tra DATA lúc {current:%H:%M} · tự kiểm tra mỗi 5 phút khi mở trang")
refresh(signature(batch),now.replace(minute=0,second=0,microsecond=0))
# Store independent canonical forecasts for every airport, never products.
history=True
try:
    init_history_db()
    for c,item in batch.items():
        if item.run and item.rows:
            save_forecast_snapshots_once_per_hour([r for r in item.rows if item.run.captured_at<=parse_local_dt(r.forecast_time)<=item.run.captured_at+timedelta(hours=48)],c,"kmh",item.run.captured_at)
except (sqlite3.Error,OSError):history=False

item=batch[code];rows=select_hours(item.rows,now,h)
st.caption(f"DATA gốc duy nhất · {sum(bool(x.rows) for x in batch.values())}/22 sân bay có bản hợp lệ · 10 ngày (240 giờ) · UTC+7")
if nav=="22 sân bay":
    slots=forecast_slots(now,h)
    days=sorted({t.date() for t in slots})
    a,b=st.columns(2)
    day=a.selectbox("Ngày dự báo",days,format_func=lambda d:d.strftime("%d/%m/%Y"),key="network_day")
    hour_options=[t.hour for t in slots if t.date()==day]
    if st.session_state.get("network_hour") not in hour_options:
        st.session_state["network_hour"]=hour_options[0]
    hour=b.selectbox("Giờ dự báo (UTC+7)",hour_options,format_func=lambda t:f"{t:02d}:00",key="network_hour")
    target=next(t for t in slots if t.date()==day and t.hour==hour)
    a,b=st.columns(2)
    zone=a.selectbox("Khu vực",["Tất cả"]+sorted({p.region for p in REGIMES.values()}))
    fil=b.selectbox("Lọc",["Tất cả","Có tín hiệu theo dõi","Thiếu dữ liệu","Sân bay ưu tiên"])
    sort=st.radio("Sắp xếp",["Mức theo dõi","Thứ tự sân bay"],horizontal=True,key="network_sort")
    table=[];available=0
    for c in SITES:
        x=batch[c]
        row=exact_at(x.rows,target)
        if row is not None:available+=1
        values,levels=screen(row,wind,cloud_unit)
        if zone!="Tất cả" and REGIMES[c].region!=zone:continue
        if fil=="Có tín hiệu theo dõi" and max(levels.values())<1:continue
        if fil=="Thiếu dữ liệu" and row is not None:continue
        if fil=="Sân bay ưu tiên" and c not in fav:continue
        note=stamp(x) if x.run else "—"
        if row is None:note="Thiếu giờ"+(" · "+note if x.run else "")
        elif x.run.local or age(x.run,now)>12:note+=" · Bản cũ"
        table.append((label(c),note,values,levels))
    if sort=="Mức theo dõi":table.sort(key=lambda t:max(t[3].values()),reverse=True)
    st.subheader(f"So sánh tại {tm(target)}")
    st.caption(f"{available}/22 sân bay có dữ liệu đúng giờ đã chọn · không nội suy giờ thiếu. Kéo ngang để xem đủ cột.")
    if table:render_table(table,list(screen(None,wind,cloud_unit)[0]))
    else:st.info("Không có sân bay phù hợp bộ lọc.")
    color_legend(wind,cloud_unit)
    st.caption("Dự báo nghiên cứu · không thay thế METAR/TAF chính thức hoặc quyết định an toàn bay.")
    st.stop()
if not rows:
    st.warning(f"{label(code)} · {item.error or 'Không có giờ dự báo trong thời hạn đã chọn.'}")
    if st.button("Đọc lại DATA"):get_batch.clear();st.rerun()
    st.stop()
run=item.run; converted=[convert_forecast_wind(r,unit) for r in rows];first=converted[0]
st.markdown(f"**{label(code)}**")
st.caption(f"Bản DATA {stamp(item)} · cycle {tm(run.cycle)} · tuổi {age(run,now):.1f} h · {len(rows)}/{h} giờ")
if run.local or age(run,now)>12:st.warning("Đang dùng bản DATA gốc lưu lại hoặc đã quá 12 giờ; không coi là cập nhật mới.")
if len(rows)<h:st.warning("Thiếu một số giờ; không suy diễn giờ bị thiếu.")
if not history:st.caption("Lịch sử cục bộ chưa lưu được; dự báo hiện tại vẫn độc lập.")

def render_cards(entries):
    parts=[]
    for k,v,d,level in entries:
        parts.append(f'<div class="v3-card {level}"><div class="v3-k">{escape(k)}</div><div class="v3-val">{escape(v)}</div><div class="v3-detail">{escape(d)}</div></div>')
    st.markdown('<div class="v3-grid">'+''.join(parts)+'</div>',unsafe_allow_html=True)
def show_windows(rs,limit=8):
    windows=basic_cloud_vis_windows(rs)
    if not windows:
        st.info("Chưa phát hiện ngưỡng tầm nhìn/chân mây thấp trong các giờ có dữ liệu. Không phải xác nhận an toàn.")
    for why,start,end in windows[:limit]:
        st.markdown(f'<div class="v3-alert"><b>{escape(why)}</b> · {escape(tm(start))} – {escape(tm(end))}</div>',unsafe_allow_html=True)
    if len(windows)>limit:
        with st.expander(f"Thêm {len(windows)-limit} khoảng giờ"):
            for why,start,end in windows[limit:]:st.write(f"{why} · {tm(start)} – {tm(end)}")
if nav=="Tổng quan":
    st.caption("Giờ dự báo gần nhất: "+ts(first)+" · không phải quan trắc")
    render_cards([
        ("Tầm nhìn",fmt(first.visibility_m," m"),"Gốc "+fmt(first.visibility_raw," m"),"v3-danger" if first.visibility_m<1000 else "v3-watch" if first.visibility_m<3000 else ""),
        ("Chân mây",cloud(first.estimated_cloud_base_ft,cloud_unit),"Ước lượng","v3-watch" if first.estimated_cloud_base_ft is not None and first.estimated_cloud_base_ft<1000 else ""),
        ("Đỉnh mây",cloud(first.estimated_cloud_top_ft,cloud_unit),"Ước lượng",""),
        ("Gió 10 m",fmt(first.wind_speed_10m," "+wind,1),f"{first.wind_direction_10m:.0f}° · giật {first.wind_gusts_10m:.1f}",""),
        ("Mưa / dông",fmt(first.precipitation," mm",1),f"Chỉ số dông {first.thunder_probability:.0f}/100",""),
        ("Nhiệt độ",fmt(first.temperature_2m,"°C",1),f"Điểm sương {first.dew_point_2m:.1f}°C · RH {first.relative_humidity_2m:.0f}%","")])
    st.subheader(f"Khoảng giờ cần theo dõi · {h}h")
    show_windows(rows)
    st.subheader("6 giờ tiếp theo")
    cols=[]
    for r in converted[:6]:
        cols.append(f'<div class="v3-card"><div class="v3-k">{escape(ts(r))}</div><b>{escape(fmt(r.visibility_m," m"))}</b><div class="v3-detail">Chân mây {escape(cloud(r.estimated_cloud_base_ft,cloud_unit))}</div><div class="v3-detail">{r.temperature_2m:.0f}°C · {r.wind_speed_10m:.1f} {wind}</div></div>')
    st.markdown('<div class="v3-strip">'+''.join(cols)+'</div>',unsafe_allow_html=True)
    st.caption("Mưa/dông là chỉ số mô hình chưa hiệu chuẩn; kịch bản thấp không phải khoảng tin cậy thống kê.")
elif nav=="Bảng giờ":
    # Restore V2: full horizon, optional 24-hour day, group filter, past-hour toggle.
    past=st.checkbox("Hiện giờ đã qua (chỉ dự báo lịch sử đã lưu)",key="v3_past")
    displayed=list(converted)
    if past and history:
        try:
            archived=get_seamless_24h_forecasts(code,unit,now.strftime("%Y-%m-%d"),now,list(converted))
            cutoff=now.replace(minute=0,second=0,microsecond=0)
            displayed=[r for r in archived if parse_local_dt(r.forecast_time)<cutoff]+displayed
        except (sqlite3.Error,pd.errors.DatabaseError):st.warning("Không đọc được lịch sử.")
    days=sorted({parse_local_dt(r.forecast_time).strftime("%Y-%m-%d") for r in displayed})
    st.subheader("Dự báo từng giờ")
    a,b=st.columns(2)
    day=a.selectbox("Ngày",["Tất cả ngày"]+days,format_func=lambda d:d if d=="Tất cả ngày" else "24h ngày "+datetime.fromisoformat(d).strftime("%d/%m/%Y"),key="v3_table_day")
    group=b.selectbox("Nhóm số liệu",TABLE_GROUP_OPTIONS,key="v3_table_group")
    daily=displayed if day=="Tất cả ngày" else [r for r in displayed if r.forecast_time.startswith(day)]
    selected_day=None if day=="Tất cả ngày" else datetime.fromisoformat(day).strftime("%d/%m")
    st.caption("Máy tính: kéo ngang bảng để xem giờ. Điện thoại: chạm ngày và giờ để mở chi tiết.")
    with st.expander("Chú thích màu",expanded=False):
        st.markdown("🟨 Tầm nhìn dưới 5 km · 🟧 dưới 3 km · 🟥 dưới 1 km. Chân mây thấp và chỉ số mưa/dông, gió giật được tô theo ngưỡng sàng lọc, không phải giới hạn khai thác.")
    st.markdown(render_rp5_horizontal_table(daily,wind,cloud_unit,group_filter=group,selected_day=selected_day,reference_now=now,show_past_hours=past),unsafe_allow_html=True)
    enable_horizontal_drag_scroll("rp5-container",render_nonce=f"{code}-{day}-{wind}-{cloud_unit}-{group}-{past}")
    export=[]
    for r in daily:
        # Historical rows are marked; do not attach the current capture to old forecasts.
        historical=parse_local_dt(r.forecast_time)<now.replace(minute=0,second=0,microsecond=0)
        export.append({"airport":code,"version":VERSION,"source":"DATA gốc","captured":None if historical else run.captured_at.isoformat(),
            "cycle":(r.physics_diagnostics or {}).get("raw_cycle"),"historical_forecast":historical,
            "time_utc7":r.forecast_time,"visibility_raw_m":r.visibility_raw,"visibility_v3_m":r.visibility_m,"visibility_low_scenario_m":low_scenario(r),
            "cloud_base_ft":r.estimated_cloud_base_ft,"cloud_top_ft":r.estimated_cloud_top_ft,
            f"wind_{wind}":r.wind_speed_10m,f"gust_{wind}":r.wind_gusts_10m,"wind_deg":r.wind_direction_10m,"temperature_c":r.temperature_2m,
            "dewpoint_c":r.dew_point_2m,"rain_mm":r.precipitation,"rain_index":r.pop_calibrated,"thunder_index":r.thunder_probability})
    st.download_button("Tải CSV bảng đang xem",pd.DataFrame(export).to_csv(index=False).encode("utf-8-sig"),file_name=f"{code}-V3.csv",mime="text/csv")
elif nav=="Biểu đồ":
    st.caption("Đường đứt do thiếu dữ liệu. Chân mây và trần mây là hai ước lượng riêng.")
    # V2-style all days / per-day control, with V3 charts.
    days=sorted({r.forecast_time[:10] for r in converted})
    day=st.selectbox("Ngày biểu đồ",["Tất cả ngày"]+days,format_func=lambda d:d if d=="Tất cả ngày" else datetime.fromisoformat(d).strftime("%d/%m/%Y"),key="v3_chart_day")
    selected=converted if day=="Tất cả ngày" else [r for r in converted if r.forecast_time.startswith(day)]
    for chart in charts(selected,wind,cloud_unit):st.plotly_chart(chart,use_container_width=True)
elif nav=="Hình thế":
    # Same V2 formatter and whole-horizon input structure, using current V3 output.
    st.subheader("Nhận định thời tiết")
    st.caption(f"Nhận định kiểu V2 cho toàn bộ {len(converted)}/240 giờ NWP hợp lệ. Chỉ số mưa/dông trong bản tin chưa hiệu chuẩn; không phải phân tích bản đồ synop chính thức.")
    syn=generate_synoptic_outlook(converted,lat=item.config["lat"],airport_name=item.name,horizon_label="10 ngày tới (240h)")
    outlook_html=syn.replace("\r\n","\n").replace("\n","<br>")
    st.markdown(f'<div class="summary-box">{outlook_html}</div>',unsafe_allow_html=True)
st.caption("Dự báo nghiên cứu · không thay thế METAR/TAF chính thức hoặc quyết định an toàn bay.")
