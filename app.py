#!/usr/bin/env python3
"""DUBAOSANBAY V4.0 thử nghiệm: raw-only airport forecast dashboard."""
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
import os
from concurrent.futures import ThreadPoolExecutor
import pandas as pd
import streamlit as st
from airports import AIRPORT_DATABASE,TIMEZONE,TABLE_GROUP_OPTIONS
from site_profiles import display_name
from expanded_sites import GROUPS
from independent_forecast import VERSION,V40_VERSION,V41_VERSION,V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION
PREVIEW=VERSION in (V40_VERSION,V41_VERSION,V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION)
DISPLAY_VERSION="V4.12" if VERSION==V412_VERSION else "V4.11" if VERSION==V411_VERSION else "V4.10" if VERSION==V410_VERSION else "V4.9.1" if VERSION==V491_VERSION else "V4.9" if VERSION==V49_VERSION else "V4.8" if VERSION==V48_VERSION else "V4.7.2" if VERSION==V472_VERSION else "V4.7.1" if VERSION==V471_VERSION else "V4.7" if VERSION==V47_VERSION else "V4.6" if VERSION==V46_VERSION else "V4.5" if VERSION==V45_VERSION else "V4.4" if VERSION==V44_VERSION else "V4.3" if VERSION==V43_VERSION else "V4.2.1" if VERSION==V421_VERSION else "V4.2" if VERSION==V42_VERSION else "V4.1 thử nghiệm" if VERSION==V41_VERSION else "V4.0 thử nghiệm" if PREVIEW else "V3.8.1"
from raw_source import RawRepository,SourceError
try:
    from raw_source import core_capture
except ImportError:
    # Streamlit can retain the previously imported helper module on hot reload.
    def core_capture(run):
        try:
            marker=run.inputs["cloud_profile_revision_v36"]
            published=datetime.fromisoformat(marker["published_at"].replace("Z","+00:00"))
            original=datetime.fromisoformat(marker["core_captured_at"].replace("Z","+00:00"))
            if published.tzinfo and original.tzinfo and published==run.captured_at and run.cycle<=original<=published:
                return original.astimezone(run.captured_at.tzinfo)
        except (KeyError,ValueError,TypeError,AttributeError):pass
        return run.captured_at
from batch_forecast import compute_batch
from risk_summary import select_hours, low_scenario
from comparison import forecast_slots, exact_at, screen, RISK_SORT, RISK_FILTERS, risk_matches, sort_airports
from forecast_snapshot import read_remote, decode_row, exact_packed
from cloud_display import readable_cloud_hint
from ui.comparison_table import render_table, color_legend
from meteorology import convert_forecast_wind,parse_local_dt,generate_synoptic_outlook,wind_deg_to_dir
from history_archive import read_remote as read_history, read_seed as read_history_seed, view_table, raw_axis_coverage
from ui.charts_tables import render_rp5_horizontal_table,enable_horizontal_drag_scroll
from ui.presentation import show_model_presentation_modal
from ui.v3_charts import charts

st.set_page_config(page_title=f"DUBAOSANBAY {DISPLAY_VERSION} · Khí tượng sân bay",page_icon="✈️",layout="wide",initial_sidebar_state="collapsed")
TZ=ZoneInfo(TIMEZONE)
SITES={s["code"]:(n,s) for n,s in AIRPORT_DATABASE.items()}
NAV=["Hình thế","Dự báo giờ","Biểu đồ","So sánh sân bay"]
COUNT=len(SITES)
def label(code):return display_name(*SITES[code])
def selected_label(code):return label(code)
def comparison_label(code):return label(code).split(" · ",1)[0]
def saved_comparison():
    value=st.query_params.get("compare","all")
    if value=="all":return "Tất cả",[]
    return "Chọn riêng",[c for c in dict.fromkeys(value.split(",")) if c in SITES]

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
def tm(dt):return dt.astimezone(TZ).strftime("%H:%M %d/%m") if dt.tzinfo else dt.strftime("%H:%M %d/%m")
def ts(r):return tm(parse_local_dt(r.forecast_time))
def age(run,now):return max(0,(now-core_capture(run)).total_seconds()/3600)
def stamp(item):return tm(core_capture(item.run)) if item.run else "—"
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
    .summary-box{{background:var(--v3-panel);border:1px solid var(--v3-line);border-radius:10px;padding:17px;line-height:1.65;color:var(--v3-fg)}}
    .st-key-v3_nav [role="radiogroup"]{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:5px}}
    .st-key-v3_nav [data-testid="stMarkdownContainer"] p{{font-size:.83rem;font-weight:650}}
    @media(max-width:600px){{.block-container{{padding:.7rem .85rem 7rem}}
    .v3-head{{font-size:1.35rem}}
    .st-key-v3_nav{{position:fixed;bottom:0;left:0;right:0;z-index:999;background:var(--v3-bg);
    padding:8px 12px max(8px,env(safe-area-inset-bottom));border-top:1px solid var(--v3-line);box-shadow:0 -4px 14px #0002}}
    .st-key-v3_nav [role="radiogroup"]{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:3px}}
    #MainMenu{{visibility:hidden}}}}
    </style>""",unsafe_allow_html=True)

url=setting("SANBAY_RAW_SUPABASE_URL") or setting("SUPABASE_URL")
private_key=setting("SANBAY_RAW_SUPABASE_SECRET_KEY")
key=private_key or setting("SANBAY_RAW_SUPABASE_READ_KEY") or setting("SUPABASE_PUBLISHABLE_KEY")
@st.cache_resource(ttl=300,max_entries=8,show_spinner=False)
def get_batch(url,private,_key,slot,formula_version,codes):
    now=datetime.now(TZ)
    try:
        repo=RawRepository(url,_key,private=private) if _key and (private or not _key.startswith("sb_secret_")) else None
    except SourceError:repo=None
    sites={name:site for name,site in AIRPORT_DATABASE.items() if site["code"] in codes}
    return compute_batch(repo,now,sites=sites)

now=datetime.now(TZ)
def slot(now):return int(now.timestamp())//300
# Persistent URL choices: independent of a browser session and shareable.
wu=["m/s","km/h"]; themes=["Theo thiết bị","Sáng","Tối"]
if st.session_state.get("v3_site") not in SITES:
    st.session_state.v3_site=default("site",SITES,"VVTX")
for key_,param,options,fallback in [("v3_w","wind",wu,"m/s"),("v3_theme","theme",themes,"Theo thiết bị")]:
    if key_ not in st.session_state:st.session_state[key_]=default(param,options,fallback)
css(st.session_state.v3_theme)
st.markdown(f'<div class="v3-head">DUBAOSANBAY <span style="font-size:.75rem;color:#2c9cc0">{DISPLAY_VERSION}</span></div>',unsafe_allow_html=True)
if VERSION in (V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION):
    st.warning(f"{DISPLAY_VERSION} · Dự báo tham khảo, không thay thế METAR/TAF và bản tin khí tượng hàng không chính thức. Tầm nhìn: IFS riêng, hiệu chỉnh theo vi khí hậu và bụi CAMS khi đủ dữ liệu; mây: hồ sơ DATA khi có, khoảng/— khi chưa đủ dữ liệu.")
elif PREVIEW:st.warning(f"{DISPLAY_VERSION} đang kiểm chứng — không thay thế dự báo khí tượng hàng không chính thức. Dấu ? là tín hiệu cần kiểm tra, không phải dự báo xác nhận.")
a,b=st.columns([3,1])
with a:
    code=st.selectbox("Sân bay",list(SITES),format_func=selected_label,key="v3_site")
with b:
    st.write("")
    if st.button("Tài liệu",use_container_width=True):show_model_presentation_modal()
persist("site",code)
if "fav" in st.query_params: del st.query_params["fav"]
st.session_state.pop("v3_fav",None)
# Metres only for all cloud heights. Migrate saved ft URLs and old sessions.
st.session_state.pop("v3_c",None)
cloud_unit="m"
persist("cloud",cloud_unit)
with st.expander("Đơn vị · giao diện",expanded=False):
    a,b,c=st.columns(3)
    wind=a.selectbox("Gió",wu,key="v3_w")
    b.caption("Độ cao mây: m")
    theme=c.selectbox("Giao diện thẻ",themes,key="v3_theme")
    for p,v in [("wind",wind),("theme",theme)]:persist(p,v)
h=240; persist("h","240"); unit="ms" if wind=="m/s" else "kmh"
if st.session_state.get("v3_nav") not in NAV:st.session_state["v3_nav"]=NAV[0]
nav=st.radio("Trang",NAV,horizontal=True,key="v3_nav",label_visibility="collapsed")
# A shared non-blocking job: calculate 9 sites per group, two groups at once.
# The public latest mirror contains the same raw records as the private archive.
# Private reads are used only for missing/unavailable mirror records.
@st.cache_resource(ttl=600,max_entries=2,show_spinner=False)
def network_job(url,private,_key,window,formula_version):
    def group(codes):
        sites={name:site for name,site in AIRPORT_DATABASE.items() if site["code"] in codes}
        repo=None
        try:
            if _key and (private or not _key.startswith("sb_secret_")):
                repo=RawRepository(url,_key,private=False)
        except SourceError:pass
        current=datetime.now(TZ)
        result=compute_batch(repo,current,sites=sites)
        if private and _key:
            missing={name:site for name,site in sites.items() if site["code"] not in result or
                not result[site["code"]].run or result[site["code"]].run.local}
            if missing:
                try:
                    direct=compute_batch(RawRepository(url,_key,private=True),current,sites=missing)
                    for c,x in direct.items():
                        if x.run or c not in result:result[c]=x
                except SourceError:pass
        return {c:result[c] for c in codes if c in result}
    ordered=tuple(SITES)
    # VVTX appears early even if its registry order changes.
    ordered=tuple(sorted(ordered,key=lambda c:c!="VVTX"))
    pool=ThreadPoolExecutor(max_workers=2,thread_name_prefix="compare-data")
    parts=[ordered[i:i+9] for i in range(0,len(ordered),9)]
    futures=tuple((part,pool.submit(group,part)) for part in parts)
    pool.shutdown(wait=False)
    return futures

def network_snapshot(futures):
    done={};pending=set();failed=set()
    for codes,future in futures:
        if not future.done():
            pending.update(codes)
            continue
        try:
            records=future.result()
            for c in codes:
                x=records.get(c)
                if x is None or (x.rows and (x.rows[0].physics_diagnostics or {}).get("version")!=VERSION):
                    failed.add(c)
                else:done[c]=x
        except Exception:
            failed.update(codes)
    return done,pending,failed

def network_signature(window,completed,pending,failed):
    return (window,tuple(sorted(completed)),tuple(sorted(pending)),tuple(sorted(failed)))

@st.fragment(run_every="5s")
def monitor_network(shown):
    current=datetime.now(TZ)
    window=slot(current)
    completed,pending,failed=network_snapshot(network_job(url,bool(private_key),key,window,VERSION))
    if network_signature(window,completed,pending,failed)!=shown:
        st.rerun()
    st.caption("Tự kiểm tra DATA 5 phút/lần.")

@st.cache_resource(ttl=300,max_entries=2,show_spinner=False)
def get_precomputed(window,formula_version):
    return read_remote()

@st.fragment(run_every="5m")
def monitor_precomputed(shown,shown_hour):
    current=datetime.now(TZ)
    latest=get_precomputed(slot(current),VERSION)
    version=latest.get("generated_at") if latest else None
    if version!=shown or current.replace(minute=0,second=0,microsecond=0)!=shown_hour:st.rerun()

def render_precomputed(snapshot,selected_codes,target,zone,fil,sort,wind,cloud_unit):
    current=datetime.now(TZ)
    sites=snapshot["sites"]
    valid=sum(bool(x.get("hours")) for x in sites.values())
    generated=datetime.fromisoformat(snapshot["generated_at"]).astimezone(TZ)
    st.caption(f"DATA · {valid}/{COUNT} điểm có bản tính sẵn · tính nền {tm(generated)} · tự kiểm tra mỗi 5 phút")
    monitor_precomputed(snapshot["generated_at"],current.replace(minute=0,second=0,microsecond=0))
    table=[];available=0
    for c in selected_codes:
        if zone!="Tất cả" and SITES[c][1]["group"]!=zone:continue
        x=sites[c]
        packed=exact_packed(x,target)
        values,levels=decode_row(packed,wind,cloud_unit)
        if not risk_matches(values,fil):continue
        if fil=="Có tín hiệu theo dõi" and max(levels.values())<1:continue
        if fil=="Thiếu dữ liệu" and packed is not None:continue
        if packed is not None:available+=1
        captured=datetime.fromisoformat(x["core_captured"]).astimezone(TZ) if x.get("core_captured") else None
        note=tm(captured) if captured else "Chưa có DATA gốc"
        if packed is None and captured:note="Thiếu giờ · "+note
        if captured and (current-captured).total_seconds()>12*3600:note+=" · Bản cũ"
        table.append((comparison_label(c),note,values,levels))
    sort_airports(table,sort)
    st.subheader(f"So sánh tại {tm(target)}")
    st.caption(f"{available}/{len(table)} điểm hiển thị có dữ liệu đúng giờ đã chọn · không nội suy giờ thiếu. Kéo ngang để xem đủ cột.")
    if table:render_table(table,list(screen(None,wind,cloud_unit)[0]))
    else:st.info("Không có sân bay phù hợp bộ lọc.")

def render_network(selected_codes,target,zone,fil,sort,wind,cloud_unit):
    snapshot=get_precomputed(slot(datetime.now(TZ)),VERSION)
    if snapshot is not None:
        render_precomputed(snapshot,selected_codes,target,zone,fil,sort,wind,cloud_unit)
        return
    current=datetime.now(TZ)
    futures=network_job(url,bool(private_key),key,slot(current),VERSION)
    completed,pending,failed=network_snapshot(futures)
    previous=st.session_state.get("network_last",{})
    batch={c:x for c,x in previous.items() if c in pending and x.rows and
           (x.rows[0].physics_diagnostics or {}).get("version")==VERSION}
    batch.update(completed)
    st.session_state["network_last"]=batch
    if pending:
        st.progress((COUNT-len(pending))/COUNT,text=f"Đang tải nền · {COUNT-len(pending)}/{COUNT} điểm đã kiểm tra")
        st.caption("Điểm đang cập nhật có thể hiện bản trước, được ghi rõ trong cột Bản DATA.")
    else:
        st.caption(f"DATA · {sum(bool(x.rows) for x in completed.values())}/{COUNT} điểm có bản hợp lệ · tự kiểm tra mỗi 5 phút")
    if failed:st.warning(f"{len(failed)} điểm chưa xử lý được; thử lại ở lần kiểm tra tiếp theo.")
    monitor_network(network_signature(slot(current),completed,pending,failed))
    table=[];available=0
    for c in selected_codes:
        if zone!="Tất cả" and SITES[c][1]["group"]!=zone:continue
        x=batch.get(c)
        row=exact_at(x.rows,target) if x else None
        values,levels=screen(row,wind,cloud_unit)
        if not risk_matches(values,fil):continue
        if fil=="Có tín hiệu theo dõi" and max(levels.values())<1:continue
        if fil=="Thiếu dữ liệu" and (row is not None or c in pending):continue
        if row is not None:available+=1
        note=stamp(x) if x and x.run else "—"
        if c in pending:
            note=("Đang cập nhật · "+note) if x and x.run else "Đang tải"
        elif row is None:
            note=("Thiếu giờ · "+note) if x and x.run else ("Lỗi đọc DATA" if c in failed else "Chưa có DATA gốc")
        elif x.run.local or age(x.run,current)>12:note+=" · Bản cũ"
        table.append((comparison_label(c),note,values,levels))
    sort_airports(table,sort)
    st.subheader(f"So sánh tại {tm(target)}")
    st.caption(f"{available}/{len(table)} điểm hiển thị có dữ liệu đúng giờ đã chọn · không nội suy giờ thiếu. Kéo ngang để xem đủ cột.")
    if table:render_table(table,list(screen(None,wind,cloud_unit)[0]))
    else:st.info("Đang chờ kết quả phù hợp bộ lọc." if pending else "Không có sân bay phù hợp bộ lọc.")

if VERSION in (V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION) and nav in ("Dự báo giờ","Biểu đồ","So sánh sân bay"):
    st.warning("Trần mây thử nghiệm có thể bỏ sót trần thấp dưới 1.000 ft (305 m). Cả giá trị cao và trạng thái chưa rõ đều không loại trừ trần thấp. Đối chiếu METAR/TAF chính thức.")
    st.caption("Chân mây là đáy lớp thấp nhất. Trần mây là đáy lớp thấp nhất ước tính phủ từ 5/8 bầu trời. Độ cao tính từ mặt đất tại lưới DATA. Khi thiếu hồ sơ theo lớp, trần là ước tính thử nghiệm theo độ ẩm và độ phủ mây thấp. Che khuất hoặc — nghĩa là chưa đủ căn cứ.")
    st.caption("↺ là ước tính từ hồ sơ kỳ trước đã hiệu chỉnh. ~ là ước tính thử nghiệm theo lớp mây, độ ẩm và địa hình lưới. ≈ là độ cao nội suy. Chân và đỉnh mây dùng hai mực DATA liền kề hoặc hai giờ dự báo bao quanh khoảng trống 1–2 giờ khi lớp mây ổn định. Trần chỉ nội suy một giờ. Khoảng trần là dải nhạy cảm với độ ẩm, không phải giới hạn chắc chắn. Chưa rõ nghĩa là không đủ căn cứ để điền số.")
    st.caption("Nguy cơ giảm tầm nhìn (m) là mức tầm nhìn thấp có thể xảy ra tại giờ đã chọn. Số càng nhỏ, tầm nhìn có thể càng kém. Dấu — là thiếu dữ liệu.")
if nav=="So sánh sân bay":
    if "network_choice_mode" not in st.session_state or "network_chosen" not in st.session_state:
        saved_mode,saved_codes=saved_comparison()
        st.session_state.setdefault("network_choice_mode",saved_mode)
        st.session_state.setdefault("network_chosen",saved_codes if saved_mode=="Chọn riêng" else list(SITES))
    cleaned=[c for c in st.session_state.network_chosen if c in SITES]
    if cleaned!=st.session_state.network_chosen:st.session_state.network_chosen=cleaned
    with st.expander("Cài đặt sân bay hiển thị",expanded=st.session_state.network_choice_mode=="Chọn riêng"):
        mode=st.radio("Danh sách",["Tất cả","Chọn riêng"],horizontal=True,key="network_choice_mode")
        if mode=="Chọn riêng":
            a,b=st.columns(2)
            if a.button("Chọn tất cả",use_container_width=True):st.session_state.network_chosen=list(SITES)
            if b.button("Bỏ chọn hết",use_container_width=True):st.session_state.network_chosen=[]
            chosen=st.multiselect("Chọn sân bay",list(SITES),format_func=selected_label,key="network_chosen")
            persist("compare",",".join(chosen) if chosen else "none")
        else:
            chosen=list(SITES)
            persist("compare","all")
        st.caption("Lựa chọn được lưu trong liên kết đang mở; các bộ lọc bên dưới chỉ lọc danh sách này.")
    selected_codes=[c for c in SITES if c in chosen]
    st.caption(f"Đang chọn {len(selected_codes)}/{COUNT} điểm dự báo.")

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
    zone=a.selectbox("Khu vực",["Tất cả"]+GROUPS,key="network_region")
    fil=b.selectbox("Lọc",["Tất cả","Có tín hiệu theo dõi",*RISK_FILTERS,"Thiếu dữ liệu"])
    sort=st.radio("Sắp xếp",["Thứ tự sân bay","Mức theo dõi",RISK_SORT],horizontal=True,key="network_sort")
    render_network(selected_codes,target,zone,fil,sort,wind,cloud_unit)
    st.caption("Dạng mây là ước lượng: / là các dạng khó phân biệt, + là các nhóm cùng có tín hiệu. Chân thấp nhất, đỉnh cao nhất có thể khác lớp. Khoảng độ cao từ dữ liệu thẳng đứng hoặc điều kiện nhiệt ẩm, chưa hiệu chuẩn; ≥ chỉ có giới hạn dưới; — là chưa xác định.")
    color_legend(wind,cloud_unit)
    st.caption("Dự báo nghiên cứu · không thay thế METAR/TAF chính thức hoặc quyết định an toàn bay.")
    st.stop()

# Single-site pages remain synchronous; history uses the shared scheduled archive.
active_codes=(code,)
with st.spinner("Đọc DATA gốc và tính dự báo…"):
    batch=get_batch(url,bool(private_key),key,slot(now),VERSION,active_codes)
    if any(x.rows and (x.rows[0].physics_diagnostics or {}).get("version")!=VERSION for x in batch.values()):
        get_batch.clear()
        batch=get_batch(url,bool(private_key),key,slot(now),VERSION,active_codes)
    if any(x.rows and (x.rows[0].physics_diagnostics or {}).get("version")!=VERSION for x in batch.values()):
        st.error("Bộ tính chưa nạp đúng phiên bản. Không hiển thị kết quả phiên bản cũ.")
        st.stop()
def signature(batch):
    return tuple((k,x.run.body_hash if x.run else None,x.run.captured_at if x.run else None,x.run.local if x.run else None, (x.rows[0].physics_diagnostics or {}).get("version") if x.rows else None) for k,x in batch.items())
@st.fragment(run_every="5m")
def refresh(shown,shown_hour,codes):
    current=datetime.now(TZ)
    updated=get_batch(url,bool(private_key),key,slot(current),VERSION,codes)
    if signature(updated)!=shown or current.replace(minute=0,second=0,microsecond=0)!=shown_hour:st.rerun()
    st.caption(f"Kiểm tra DATA lúc {current:%H:%M} · tự kiểm tra mỗi 5 phút khi mở trang")
refresh(signature(batch),now.replace(minute=0,second=0,microsecond=0),active_codes)
item=batch[code];rows=select_hours(item.rows,now,h)
st.caption(f"DATA gốc duy nhất · {sum(bool(x.rows) for x in batch.values())}/{len(active_codes)} điểm đang xem có bản hợp lệ · 10 ngày (240 giờ) · UTC+7")
profile_count=sum(any(r.physics_diagnostics.get("cloud_v36_profile_available") for r in x.rows) for x in batch.values())
from physics_v36 import supplemental
def full_levels(item):
    if not item.run:return False
    profile=supplemental(item.run.inputs,item.config,item.run.cycle)
    return bool(profile and set(profile[2])==set(profile[3]) and any(r.physics_diagnostics.get("cloud_v36_profile_available") for r in item.rows))
profile_full=sum(full_levels(x) for x in batch.values())
st.caption(f"Hồ sơ mây theo độ cao: {profile_count}/{len(active_codes)} điểm đang xem có mẫu hợp lệ · {profile_full}/{len(active_codes)} điểm đủ danh sách mực của mô hình · DATA gốc")
if not rows:
    st.warning(f"{label(code)} · {item.error or 'Không có giờ dự báo trong thời hạn đã chọn.'}")
    if st.button("Đọc lại DATA"):get_batch.clear();st.rerun()
    st.stop()
run=item.run; converted=[convert_forecast_wind(r,unit) for r in rows]
st.markdown(f"**{label(code)}**")
if VERSION in (V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION):
    ground=(rows[0].physics_diagnostics or {}).get("grid_elevation_msl_m")
    if ground is not None:
        st.caption(f"Cao độ lưới DATA ≈ {ground:g} m so với mực biển".replace(".",","))
    st.caption("Tầm nhìn ngang ở 10 m trên mặt đất, hiệu chỉnh theo điều kiện địa phương.")
if item.config.get("kind") and item.config["kind"]!="Dân dụng":
    st.caption(item.config["kind"]+" · "+item.config.get("coordinate_kind",""))
if item.config.get("group") in ("Hoàng Sa","Trường Sa"):
    st.info("Điểm dự báo địa lý trên Biển Đông; lưới NWP không phân giải quy mô đảo nhỏ, không phải METAR/TAF hay thông tin khai thác sân bay.")
st.caption("Mây: chân thấp nhất và đỉnh cao nhất có thể thuộc các lớp khác nhau. Ký hiệu dạng mây là ước lượng từ độ cao, bề dày, nhiệt ẩm và đối lưu; / chỉ các dạng khó phân biệt, + chỉ các nhóm cùng có tín hiệu; Khoảng độ cao từ dữ liệu thẳng đứng hoặc điều kiện nhiệt ẩm, chưa hiệu chuẩn; ≥ chỉ có giới hạn dưới. Độ cao AGL; — là chưa xác định. Lượng mây DATA phân tầng theo độ cao MSL (<3 km, 3–8 km, ≥8 km); không bổ sung lớp có 0%; * là bất đồng nguồn mây. Ns không tự gán. Mưa DATA tích lũy giờ liền trước; chỉ số mưa chưa hiệu chuẩn.")
st.caption(f"Bản DATA cơ bản {stamp(item)} · cycle {tm(run.cycle)} · tuổi {age(run,now):.1f} h · {len(rows)}/{h} giờ")
if core_capture(run)!=run.captured_at:
    st.caption(f"Phiên bổ sung hồ sơ mây {tm(run.captured_at)} · không thay đổi thời điểm thu DATA cơ bản")
prior_rows=[r.physics_diagnostics for r in rows if r.physics_diagnostics.get("prior_profile_hours")]
if prior_rows:
    first=prior_rows[0]
    st.caption(f"↺ Hồ sơ kỳ trước {first['prior_profile_hours']} giờ · {first['prior_profile_model']} · đã hiệu chỉnh ở {len(prior_rows)}/{len(rows)} giờ. Chỉ tham khảo chân và đỉnh mây, không phân mức. Sai lệch đỉnh có thể tới vài km. Không dùng hồ sơ cũ để ước tính chân dưới 1.000 ft.")
elif any(r.physics_diagnostics.get("prior_structure_only") for r in rows):
    st.caption("Hồ sơ cách 18 giờ chỉ dùng tham khảo cấu trúc lớp mây, không dùng để tính độ cao.")
profile_rows=[r for r in rows if r.physics_diagnostics.get("cloud_v36_profile_available")]
if profile_rows:
    pm=", ".join(sorted({r.physics_diagnostics["cloud_v36_profile_model"] for r in profile_rows}))
    complete=sum(bool(r.physics_diagnostics.get("cloud_v36_profile_complete")) for r in profile_rows)
    st.caption(f"Hồ sơ mây {pm}: {len(profile_rows)}/{len(rows)} giờ có mẫu, {complete} giờ đủ chuỗi mực hợp lệ.")
else:
    st.caption("Kỳ hiện tại chưa có hồ sơ mây chi tiết. Khi đủ dữ liệu, lớp thấp được ước tính từ mực ngưng kết hoặc lớp ẩm quanh 850 hPa. Không suy đỉnh mây cao từ độ ẩm tầng thấp. Trần mây suy từ độ ẩm và mưa chỉ ở mức thử nghiệm, có thể bỏ sót trần thấp. Trần dưới 305 m từ nhánh mưa cần tín hiệu ở cả hai giờ liền kề.")
if run.local or age(run,now)>12:st.warning("Đang dùng bản DATA gốc lưu lại hoặc đã quá 12 giờ; không coi là cập nhật mới.")
if len(rows)<h:st.warning("Thiếu một số giờ; không suy diễn giờ bị thiếu.")

if nav=="Dự báo giờ":
    # All-airport historical output is independent of open web sessions.
    past=st.checkbox("Hiện 24 giờ đã qua",value=True,key="v3_past")
    if past:
        @st.cache_data(ttl=300,show_spinner=False)
        def history_for_slot(window):
            found=read_history()
            if found is None:raise RuntimeError("Chưa đọc được kho lịch sử")
            return found
        with st.spinner("Đọc lịch sử dùng chung của 45 điểm…"):
            try:
                archive=history_for_slot(slot(now)); seed_used=False
            except RuntimeError:
                archive=read_history_seed(); seed_used=archive is not None
        history_rows=view_table(archive,code,now,wind,cloud_unit,current_rows=item.rows,current_run=item.run)
        current_count=sum(r["Nguồn lịch sử"]=="Tính lại từ DATA hiện tại" for r in history_rows)
        saved_count=sum(r["Nguồn lịch sử"] in ("Bản lưu đầy đủ","Bảng đã công bố") for r in history_rows)
        st.subheader("Dự báo đã qua · 24 giờ")
        st.caption(f"{current_count+saved_count}/24 giờ có dữ liệu · {current_count} tính lại từ DATA hiện tại · {saved_count} từ bản dự báo đã lưu · UTC+7")
        if archive is not None:
            st.caption(f"Kho lịch sử {'dự phòng' if seed_used else 'dùng chung'} · cập nhật {tm(datetime.fromisoformat(archive['generated_at']))} (UTC+7)")
        st.caption(f"DATA gốc: {raw_axis_coverage(item.run,now)}/24 mốc giờ đã qua · {current_count}/24 giờ đủ trường để tính lại.")
        st.caption("Giờ đã qua ưu tiên bản DATA mới nhất cùng mốc giờ; không phải METAR hoặc dự báo đã phát hành trước giờ hiệu lực. Bảng đã công bố cũ có thể thiếu một số trường chi tiết.")
        if current_count+saved_count<24:
            st.caption("Giờ thiếu dữ liệu để trống. Tác vụ DATA định kỳ bổ sung lịch sử cho mọi sân bay, không cần mở web.")
        past_df=pd.DataFrame(history_rows)
        st.dataframe(past_df,hide_index=True,use_container_width=True)
        st.download_button("Tải CSV 24 giờ đã qua",past_df.to_csv(index=False).encode("utf-8-sig"),
                           file_name=f"{code}-24h-history.csv",mime="text/csv")
    displayed=list(converted)
    days=sorted({parse_local_dt(r.forecast_time).strftime("%Y-%m-%d") for r in displayed})
    st.subheader("Dự báo từng giờ")
    a,b=st.columns(2)
    day=a.selectbox("Ngày",["Tất cả ngày"]+days,format_func=lambda d:d if d=="Tất cả ngày" else "24h ngày "+datetime.fromisoformat(d).strftime("%d/%m/%Y"),key="v3_table_day")
    group=b.selectbox("Nhóm số liệu",TABLE_GROUP_OPTIONS,key="v3_table_group")
    daily=displayed if day=="Tất cả ngày" else [r for r in displayed if r.forecast_time.startswith(day)]
    selected_day=None if day=="Tất cả ngày" else datetime.fromisoformat(day).strftime("%d/%m")
    st.caption("Máy tính: kéo ngang bảng để xem giờ. Điện thoại: chạm ngày và giờ để mở chi tiết.")
    with st.expander("Chú thích màu",expanded=False):
        st.markdown("🟨 Tầm nhìn dưới 5 000 m · 🟧 dưới 3 000 m · 🟥 dưới 1 000 m. Đáy mây thấp và chỉ số mưa/dông, gió giật được tô theo ngưỡng sàng lọc, không phải giới hạn khai thác.")
    st.markdown(render_rp5_horizontal_table(daily,wind,cloud_unit,group_filter=group,selected_day=selected_day,reference_now=now,show_past_hours=False),unsafe_allow_html=True)
    enable_horizontal_drag_scroll("rp5-container",render_nonce=f"{code}-{day}-{wind}-{cloud_unit}-{group}-{past}")
    export=[]
    def metres(ft):
        if ft is None:return None
        if isinstance(ft,(list,tuple)):return [metres(v) for v in ft]
        return round(ft*.3048,1)
    def layers_metres(diag):
        layers=diag.get("cloud_v38_layers",diag.get("cloud_v37_layers"))
        if layers is None:return None
        return [{(k[:-3]+"_m" if k.endswith("_ft") else k):
                 (metres(v) if k.endswith("_ft") else v) for k,v in layer.items()} for layer in layers]
    for r in daily:
        # Historical rows are marked; do not attach the current capture to old forecasts.
        historical=parse_local_dt(r.forecast_time)<now.replace(minute=0,second=0,microsecond=0)
        export.append({"airport":code,"version":(r.physics_diagnostics or {}).get("version",None if historical else VERSION),"source":"DATA gốc","captured":None if historical else run.captured_at.isoformat(),"core_captured":None if historical else core_capture(run).isoformat(),
            "cycle":(r.physics_diagnostics or {}).get("raw_cycle"),"historical_forecast":historical,
            "grid_elevation_msl_m":(r.physics_diagnostics or {}).get("grid_elevation_msl_m"),
            "time_utc7":r.forecast_time,"visibility_raw_m":r.visibility_raw,"visibility_corrected_m":r.visibility_m,"visibility_low_scenario_m":low_scenario(r),
            "Nguy cơ giảm tầm nhìn (m)":low_scenario(r),
            "prior_cloud_cycle":r.physics_diagnostics.get("prior_profile_cycle"),"prior_cloud_model":r.physics_diagnostics.get("prior_profile_model"),"prior_cloud_gap_h":r.physics_diagnostics.get("prior_profile_hours"),"prior_structure_only":r.physics_diagnostics.get("prior_structure_only"),"cloud_base_method":(r.physics_diagnostics or {}).get("cloud_base_band_note"),"ceiling_bounds_m":metres((r.physics_diagnostics or {}).get("ceiling_bounds_ft")),"ceiling_method":(r.physics_diagnostics or {}).get("ceiling_method"),"ceiling_m":metres(r.estimated_ceiling_ft),"ceiling_state":(r.physics_diagnostics or {}).get("ceiling_state"),
            "cloud_type":readable_cloud_hint(r.cloud_type_hint, r.estimated_cloud_base_ft),"cloud_morphology_layers":layers_metres(r.physics_diagnostics or {}),"rain_regime":(r.physics_diagnostics or {}).get("cloud_rain_regime"),"cloud_base_band_m":metres((r.physics_diagnostics or {}).get("cloud_base_band_ft")),"cloud_top_method":(r.physics_diagnostics or {}).get("cloud_top_band_note"),"cloud_top_band_m":metres((r.physics_diagnostics or {}).get("cloud_top_band_ft")),"cloud_base_band_note":(r.physics_diagnostics or {}).get("cloud_base_band_note"),"cloud_top_band_note":(r.physics_diagnostics or {}).get("cloud_top_band_note"),"raw_model_pop":r.precipitation_probability_model,"rain_raw_mm":r.rain,"showers_raw_mm":r.showers,"cloud_base_m":metres(r.estimated_cloud_base_ft),"cloud_top_m":metres(r.estimated_cloud_top_ft),"marine_low_top_m":metres((r.physics_diagnostics or {}).get("marine_low_top_ft")),"marine_cloud_top_note":(r.physics_diagnostics or {}).get("marine_cloud_top_note"),
            f"wind_{wind}":r.wind_speed_10m,f"gust_{wind}":r.wind_gusts_10m,"wind_deg":r.wind_direction_10m,"temperature_c":r.temperature_2m,
            "dewpoint_c":r.dew_point_2m,"rain_mm":max(r.precipitation,r.rain,r.showers),"precipitation_raw_mm":r.precipitation,"rain_index":r.pop_calibrated,"thunder_index":r.thunder_probability})
    st.download_button("Tải CSV bảng đang xem",pd.DataFrame(export).to_csv(index=False).encode("utf-8-sig"),file_name=f"{code}-DUBAOSANBAY.csv",mime="text/csv")
elif nav=="Biểu đồ":
    st.caption("Biểu đồ tách dự báo chính và nguy cơ giảm tầm nhìn. Đáy và đỉnh mây là ước lượng riêng, không phải số đo hay xác suất đã hiệu chuẩn. Đường bị ngắt nếu thiếu giờ; dải tầng (nét chấm) không phải độ cao xác định.")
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

