from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import streamlit as st
import shared_ifs
import saved_weather as store
import os
from central import Repository, SourceError, resolve
import logging
import streamlit.components.v1 as components

from airports import AIRPORT_DATABASE, TIMEZONE
from dashboard import merge_history, archive, build, last_snapshot
from history_store import init_history_db, save_forecast_snapshots_once_per_hour


st.set_page_config(page_title="SANBAY · Dự báo sân bay",layout="wide",initial_sidebar_state="collapsed")
st.markdown("""<style>
header[data-testid=stHeader], [data-testid=stToolbar], [data-testid=stStatusWidget]{display:none}
.stMainBlockContainer,.block-container{max-width:none!important;padding:0!important}
[data-testid=stElementContainer]:has(> .stMarkdown style){display:none}
[data-testid=stVerticalBlock]{gap:0!important}
iframe[title*="sanbay_panel"]{display:block;height:100vh!important;height:100dvh!important;width:100%!important;border:0}
</style>""",unsafe_allow_html=True)
panel = components.declare_component("sanbay_panel",path=str(Path(__file__).parent/"panel"))
sites = {v["code"]: dict(v, name=k.removeprefix("Sân bay ").split(" (")[0])
         for k,v in AIRPORT_DATABASE.items()}
now = datetime.now(ZoneInfo(TIMEZONE))
state = st.session_state
doc = Path(__file__).parent/"ui"/"presentation.py"
payload = dict(sites=sites,now=now.isoformat(),docs=doc.is_file())
def accept(event):
    if not isinstance(event,dict) or event.get("code") not in sites or event.get("id")==state.get("event_id"):
        return False
    state.active_site=event["code"]
    state.event_id=event["id"]
    state.command=event
    return True


accept(state.get("sb_dashboard"))
command=state.pop("command",{})
code=state.get("active_site")
def label(stamp):
    return stamp.strftime("%H:%M %d/%m/%Y")


def run_status(run, max_age_hours):
    return {
        "time": label(run.captured_at),
        "local": run.local,
        "stale": now - run.captured_at >= timedelta(hours=max_age_hours),
        "message": run.message,
    }


def setting(name):
    if os.getenv(name):
        return os.environ[name]
    try:
        return st.secrets[name]
    except (KeyError, FileNotFoundError):
        return ""


@st.cache_data(ttl=300, max_entries=48, show_spinner=False)
def cached(url, name, _key):
    return Repository(url, _key).latest(name)


@st.cache_data(ttl=86400, max_entries=64, show_spinner=False)
def prior_run(url, name, midnight, _key):
    return Repository(url, _key).latest(name, before=midnight)


def fetch(name):
    url = setting("SUPABASE_URL")
    key = setting("SUPABASE_PUBLISHABLE_KEY")
    if not key or key.startswith("sb_secret_"):
        raise SourceError("Cần cấu hình khóa đọc Supabase cho SANBAY.")
    if command.get("newAirport"):
        cached.clear(url, name, key)
    return cached(url, name, key)


if code in sites:
    site = sites[code]
    station_key = store.station_key(code, site)
    payload["code"] = code
    try:
        run = resolve(station_key, now, fetch)
        rows, stamp = run.data, run.captured_at
        saved, observations = {}, {}
        try:
            init_history_db()
            save_forecast_snapshots_once_per_hour(rows,code,"kmh",stamp)
            saved, observations = archive(code,now)
        except Exception:
            payload["historyError"] = True
        snapshots = [(rows, stamp)]
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if stamp >= midnight and not run.local:
            try:
                key = setting("SUPABASE_PUBLISHABLE_KEY")
                if key and not key.startswith("sb_secret_"):
                    prior = prior_run(setting("SUPABASE_URL"), station_key, midnight, key)
                    if prior and prior[1] < midnight:
                        snapshots.append(prior)
            except Exception:
                payload["historyError"] = True
        rows = merge_history(rows, saved, now, snapshots)
        hours, pairs = build(rows,site["lat"],now,saved,observations)
        for row in hours:
            if row["kind"]=="Dự báo":
                row["kind"]="Dự báo đã lưu"
        if not hours:
            raise SourceError("Bản dự báo chưa có số liệu theo giờ để hiển thị.")
        payload.update(hours=hours, pairs=pairs, stationRun=run_status(run, 3))
    except Exception as exc:
        logging.exception("Lỗi dữ liệu %s",code)
        reason=str(exc) if isinstance(exc,SourceError) else "Không xử lý được dự báo."
        payload["error"]=code+" · "+reason
        try:
            backup,stamp=last_snapshot(code,now)
            if backup:
                hours,_=build(backup,site["lat"],now,{}, {})
                for row in hours:
                    row["kind"]="Dự báo đã lưu"
                if hours:
                    payload.update(
                        hours=hours,
                        pairs=[],
                        stationRun={"time": stamp, "local": True, "message": reason},
                    )
                    payload.pop("error")
        except Exception:
            logging.warning("Không có bản lưu khả dụng",exc_info=True)

if payload.get("hours"):
    try:
        run = resolve(store.GRID, now, fetch)
        payload["regional"], payload["circulation"] = shared_ifs.report(run.data, site["lat"], site["lon"])
        payload["gridRun"] = run_status(run, 12)
    except Exception as exc:
        payload["regionalError"]=str(exc) if isinstance(exc, SourceError) else "Không xử lý được lưới."
        logging.warning("Thiếu trường IFS %s",code)

event=panel(**payload,key="sb_dashboard",default=None)
if accept(event):
    st.rerun()
if command.get("docs") and doc.is_file():
    from ui.presentation import show_model_presentation_modal
    show_model_presentation_modal()
