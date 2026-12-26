#!/usr/bin/env python3
"""THO-XUAN V3: raw-only airport forecast dashboard."""
from dataclasses import asdict
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from html import escape
import os
import sqlite3
import pandas as pd
import streamlit as st
from airports import AIRPORT_DATABASE,TIMEZONE
from airport_physics import PROFILES
from site_profiles import REGIMES,display_code,display_name
from physics_v3 import VERSION
from raw_source import RawRepository,SourceError
from batch_forecast import compute_batch
from risk_summary import select_hours, summarize, risks, low_scenario, ceiling_possible
from meteorology import convert_forecast_wind,parse_local_dt,generate_synoptic_outlook,wind_deg_to_dir
from history_store import init_history_db,save_forecast_snapshots_once_per_hour,get_seamless_24h_forecasts
from ui.charts_tables import render_rp5_horizontal_table
from ui.presentation import show_model_presentation_modal
from ui.v3_charts import charts

st.set_page_config(page_title="THO-XUAN V3 · Khí tượng sân bay",page_icon="✈️",layout="wide",initial_sidebar_state="collapsed")
TZ=ZoneInfo(TIMEZONE)
SITES={s["code"]:(n,s) for n,s in AIRPORT_DATABASE.items()}
NAV=["Tổng quan","22 sân bay","Bảng giờ","Biểu đồ","Hình thế","Chuyên gia"]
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
def state(item,rows,summary,now,horizon):
    if not rows:return "Thiếu dữ liệu"
    prefix=["Chưa thấy ngưỡng thấp","Theo dõi kịch bản","Ngưỡng thấp","Ngưỡng rất thấp"][summary["rank"]]
    if item.run.local or age(item.run,now)>12:prefix+=" · Bản cũ"
    if len(rows)<horizon:prefix+=" · Thiếu giờ"
    return prefix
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
hd=["24","48","72","120","240"]; wu=["m/s","km/h"]; cu=["m","ft"]; themes=["Theo thiết bị","Sáng","Tối"]
if "v3_site" not in st.session_state:
    st.session_state.v3_site=default("site",SITES,"VVTX")
for key_,param,options,fallback in [("v3_h","h",hd,"48"),("v3_w","wind",wu,"m/s"),("v3_c","cloud",cu,"ft"),("v3_theme","theme",themes,"Theo thiết bị")]:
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
with st.expander("Thời hạn · đơn vị · giao diện",expanded=False):
    a,b,c,d=st.columns(4)
    h=a.selectbox("Thời hạn (giờ)",hd,key="v3_h")
    wind=b.selectbox("Gió",wu,key="v3_w")
    cloud_unit=c.selectbox("Mây",cu,key="v3_c")
    theme=d.selectbox("Giao diện thẻ",themes,key="v3_theme")
    for p,v in [("h",h),("wind",wind),("cloud",cloud_unit),("theme",theme)]:persist(p,v)
    fav=st.multiselect("Sân bay ưu tiên",list(SITES),format_func=label,default=[v for v in st.query_params.get("fav","VVTX").split(",") if v in SITES],key="v3_fav")
    persist("fav",",".join(fav))
h=int(h); unit="ms" if wind=="m/s" else "kmh"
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

summaries={c:(select_hours(x.rows,now,h),summarize(select_hours(x.rows,now,h))) for c,x in batch.items()}
item=batch[code];rows,summary=summaries[code]
st.caption(f"DATA gốc duy nhất · {sum(bool(x.rows) for x in batch.values())}/22 sân bay có bản hợp lệ · giờ Việt Nam (UTC+7)")
if nav=="22 sân bay":
    fil,region=st.columns(2)
    filter_=fil.selectbox("Lọc",["Tất cả","Có ngưỡng thấp / kịch bản","Thiếu dữ liệu / giờ","Sân bay ưu tiên"])
    zone=region.selectbox("Khu vực",["Tất cả"]+sorted({p.region for p in REGIMES.values()}))
    table=[]
    for c in SITES:
        x=batch[c];rs,s=summaries[c]
        if zone!="Tất cả" and REGIMES[c].region!=zone:continue
        if filter_=="Có ngưỡng thấp / kịch bản" and not s["rank"]:continue
        if filter_=="Thiếu dữ liệu / giờ" and len(rs)==h and x.run and not x.run.local and age(x.run,now)<=12:continue
        if filter_=="Sân bay ưu tiên" and c not in fav:continue
        table.append({"Sân bay":label(c),"Trạng thái":state(x,rs,s,now,h),"Tầm nhìn thấp (m)":s["vis"],
            "Kịch bản thấp (m)":s["low"],f"Trần thấp ({cloud_unit})":None if s["ceiling"] is None else round(s["ceiling"]*(.3048 if cloud_unit=="m" else 1)),
            "Có giờ":f"{len(rs)}/{h}","Bản DATA":stamp(x),"_sort":4 if not rs else s["rank"]})
    st.subheader(f"Toàn mạng · {h} giờ")
    if table:
        df=pd.DataFrame(table).sort_values("_sort",ascending=False,kind="stable").drop(columns="_sort")
        st.dataframe(df,hide_index=True,use_container_width=True)
        st.caption("Dấu — hoặc ô trống: chưa xác định. Không phải xác nhận điều kiện khai thác.")
    else:st.info("Không có sân bay phù hợp bộ lọc.")
    st.caption("Dự báo nghiên cứu · không thay thế METAR/TAF chính thức hoặc quyết định an toàn bay.")
    st.stop()
if not rows:
    st.warning(f"{label(code)} · {item.error or 'Không có giờ dự báo trong thời hạn đã chọn.'}")
    if st.button("Đọc lại DATA"):get_batch.clear();st.rerun()
    st.stop()
run=item.run; converted=[convert_forecast_wind(r,unit) for r in rows];first=converted[0]
status=state(item,rows,summary,now,h)
st.markdown(f"**{label(code)} · {status}**")
st.caption(f"Bản DATA {stamp(item)} · cycle {tm(run.cycle)} · tuổi {age(run,now):.1f} h · {len(rows)}/{h} giờ")
if run.local or age(run,now)>12:st.warning("Đang dùng bản DATA gốc lưu lại hoặc đã quá 12 giờ; không coi là cập nhật mới.")
if len(rows)<h:st.warning("Thiếu một số giờ; không suy diễn giờ bị thiếu.")
if not history:st.caption("Lịch sử cục bộ chưa lưu được; dự báo hiện tại vẫn độc lập.")

def render_cards(entries):
    parts=[]
    for k,v,d,level in entries:
        parts.append(f'<div class="v3-card {level}"><div class="v3-k">{escape(k)}</div><div class="v3-val">{escape(v)}</div><div class="v3-detail">{escape(d)}</div></div>')
    st.markdown('<div class="v3-grid">'+''.join(parts)+'</div>',unsafe_allow_html=True)
def show_windows(s,limit=8):
    if not s["windows"]:
        st.info("Không phát hiện vượt ngưỡng trong các giờ có dữ liệu. Trần chưa xác định không đồng nghĩa trời quang.")
    for why,start,end in s["windows"][:limit]:
        st.markdown(f'<div class="v3-alert"><b>{escape(why)}</b> · {escape(tm(start))} – {escape(tm(end))}</div>',unsafe_allow_html=True)
    if len(s["windows"])>limit:
        with st.expander(f"Thêm {len(s['windows'])-limit} khoảng giờ"):
            for why,start,end in s["windows"][limit:]:st.write(f"{why} · {tm(start)} – {tm(end)}")
if nav=="Tổng quan":
    st.caption("Giờ dự báo gần nhất: "+ts(first)+" · không phải quan trắc")
    render_cards([
        ("Tầm nhìn",fmt(first.visibility_m," m"),"Gốc "+fmt(first.visibility_raw," m"),"v3-danger" if first.visibility_m<1000 else "v3-watch" if first.visibility_m<3000 else ""),
        ("Trần mây",cloud(first.estimated_ceiling_ft,cloud_unit),"Ước lượng BKN/OVC","v3-watch" if first.estimated_ceiling_ft is not None and first.estimated_ceiling_ft<1000 else ""),
        ("Đáy mây",cloud(first.estimated_cloud_base_ft,cloud_unit),"Không đồng nhất trần",""),
        ("Gió 10 m",fmt(first.wind_speed_10m," "+wind,1),f"{first.wind_direction_10m:.0f}° · giật {first.wind_gusts_10m:.1f}",""),
        ("Mưa / dông",fmt(first.precipitation," mm",1),f"Chỉ số dông {first.thunder_probability:.0f}/100",""),
        ("Nhiệt độ",fmt(first.temperature_2m,"°C",1),f"Điểm sương {first.dew_point_2m:.1f}°C · RH {first.relative_humidity_2m:.0f}%","")])
    st.subheader(f"Khoảng giờ cần theo dõi · {h}h")
    show_windows(summary)
    st.subheader("6 giờ tiếp theo")
    cols=[]
    for r in converted[:6]:
        cols.append(f'<div class="v3-card"><div class="v3-k">{escape(ts(r))}</div><b>{escape(fmt(r.visibility_m," m"))}</b><div class="v3-detail">Trần {escape(cloud(r.estimated_ceiling_ft,cloud_unit))}</div><div class="v3-detail">{r.temperature_2m:.0f}°C · {r.wind_speed_10m:.1f} {wind}</div></div>')
    st.markdown('<div class="v3-strip">'+''.join(cols)+'</div>',unsafe_allow_html=True)
    st.caption("Mưa/dông là chỉ số mô hình chưa hiệu chuẩn; kịch bản thấp không phải khoảng tin cậy thống kê.")
elif nav=="Bảng giờ":
    past=st.checkbox("Xem dự báo lịch sử đã lưu trong ngày (không phải quan trắc)")
    if past and history:
        try:converted=get_seamless_24h_forecasts(code,unit,now.strftime("%Y-%m-%d"),now,list(converted))
        except (sqlite3.Error,pd.errors.DatabaseError):st.warning("Không đọc được lịch sử.")
    days=sorted({parse_local_dt(r.forecast_time).strftime("%Y-%m-%d") for r in converted})
    day=st.selectbox("Ngày",days,format_func=lambda s:datetime.fromisoformat(s).strftime("%d/%m/%Y"))
    daily=[r for r in converted if r.forecast_time.startswith(day)]
    st.markdown(render_rp5_horizontal_table(daily,wind,cloud_unit,selected_day=day,reference_now=now,show_past_hours=past),unsafe_allow_html=True)
    export=[]
    for r in rows:
        export.append({"airport":code,"version":VERSION,"source":"DATA gốc","captured":run.captured_at.isoformat(),"cycle":run.cycle.isoformat(),
            "time_utc7":r.forecast_time,"visibility_raw_m":r.visibility_raw,"visibility_v3_m":r.visibility_m,"visibility_low_scenario_m":low_scenario(r),
            "ceiling_ft":r.estimated_ceiling_ft,"ceiling_lower_ft":ceiling_possible(r),"ceiling_note":r.ceiling_note,"cloud_base_ft":r.estimated_cloud_base_ft,
            "wind_kmh":r.wind_speed_10m,"gust_kmh":r.wind_gusts_10m,"wind_deg":r.wind_direction_10m,"temperature_c":r.temperature_2m,
            "dewpoint_c":r.dew_point_2m,"rain_mm":r.precipitation,"thunder_index":r.thunder_probability})
    st.download_button("Tải CSV toàn thời hạn",pd.DataFrame(export).to_csv(index=False).encode("utf-8-sig"),file_name=f"{code}-V3.csv",mime="text/csv")
elif nav=="Biểu đồ":
    st.caption("Đường đứt do thiếu dữ liệu. Trần BKN/OVC ước lượng; đáy mây không phải trần.")
    for chart in charts(converted,wind,cloud_unit):st.plotly_chart(chart,use_container_width=True)
elif nav=="Hình thế":
    st.caption("Nhận định từ trường NWP tại sân bay, không phải phân tích bản đồ synop chính thức.")
    days=sorted({r.forecast_time[:10] for r in converted})
    day=st.selectbox("Ngày nhận định",days,format_func=lambda s:datetime.fromisoformat(s).strftime("%d/%m/%Y"))
    selected=[r for r in converted if r.forecast_time.startswith(day)]
    syn=generate_synoptic_outlook(selected,item.config["lat"],label(code),"ngày đã chọn")
    st.markdown(syn.replace("\n","  \n"),unsafe_allow_html=True)
    show_windows(summarize(selected))
else:
    st.subheader("Hồ sơ vật lý và nguồn")
    profile=REGIMES[code]
    st.write(f"**{profile.region} · {profile.terrain}** — {profile.evidence}")
    st.caption("Tham số theo địa hình/mùa là tiên nghiệm; không phải MOS đã hiệu chuẩn cho từng sân bay.")
    st.json({**asdict(profile),"wet":sorted(profile.wet),"convective":sorted(profile.convective),"cold":sorted(profile.cold),
        "optical_profile":asdict(PROFILES[code]),"data_key":code,"display_code":display_code(code)},expanded=False)
    st.write("**Nguồn và QC**")
    st.json({"version":VERSION,"captured":run.captured_at.isoformat(),"cycle":run.cycle.isoformat(),"hash":run.body_hash,
             "local_cache":run.local,"qc":item.qc,"model_cycles":run.inputs.get("_model_cycles") or {}},expanded=False)
    r=converted[st.selectbox("Giờ phân tích",range(len(converted)),format_func=lambda i:ts(converted[i]))]
    st.json(r.physics_diagnostics or {},expanded=True)
    st.caption("Không dùng METAR thường xuyên hoặc dự báo SANBAY. Không được dùng ứng dụng thay cho METAR/TAF chính thức hoặc quyết định an toàn bay.")
st.caption("Dự báo nghiên cứu · không thay thế METAR/TAF chính thức hoặc quyết định an toàn bay.")
