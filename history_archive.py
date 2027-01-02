"""Shared, durable, raw-DATA-only forecast history. Not observations.

The worker records forecasts before their valid hour, independently of web sessions.
Initial history is recovered only from public, pre-hour comparison snapshots;
no private raw archive is published. Missing detail remains missing.
"""
from dataclasses import asdict, fields, replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from math import isfinite
import base64
import gzip
import io
import json
import requests
from airports import AIRPORT_DATABASE
from meteorology import HourlyForecast, convert_forecast_wind, parse_local_dt
from raw_source import core_capture
from forecast_snapshot import parse_snapshot, decode_row, encode_row
import subprocess

FILENAME="history.json.gz.b64"
URL="https://raw.githubusercontent.com/leeki97/tho-xuan/forecast-cache/"+FILENAME
SCHEMA=2
PAST_HOURS=48
FUTURE_HOURS=36
VIEW_HOURS=24
MAX_ENCODED=12_000_000
MAX_RAW=48_000_000
CODES={s["code"] for s in AIRPORT_DATABASE.values()}
FIELD_NAMES={f.name for f in fields(HourlyForecast)}
# Only diagnostics used by hourly UI / CSV are retained. Internal calibration
# working arrays are not published, nor are source API credentials or raw bodies.
DIAG_FIELDS={"version","prior_profile_hours","prior_profile_cycle","prior_profile_model","prior_structure_only","ceiling_state","ceiling_method","ceiling_bounds_ft","grid_elevation_msl_m","raw_cycle","visibility_low_scenario_m","cloud_physics_v34",
    "cloud_rain_regime","cloud_base_band_ft","cloud_top_band_ft","cloud_base_band_note",
    "cloud_top_band_note","marine_low_top_ft","marine_cloud_top_note","low_deck_top_band_ft",
    "cloud_v38_layers","cloud_v37_layers","wind_raw_kmh"}

def utc(value):
    if isinstance(value,str):value=datetime.fromisoformat(value.replace("Z","+00:00"))
    if value.tzinfo is None:raise ValueError("missing timezone")
    return value.astimezone(timezone.utc)

def stamp(value):return utc(value).isoformat()
def anchor(now):return utc(now).replace(minute=0,second=0,microsecond=0)

def empty_archive(now):
    return {"schema":SCHEMA,"generated_at":stamp(now),"sites":{c:{} for c in sorted(CODES)}}

def clean(value):
    if isinstance(value,float):return value if isfinite(value) else None
    if isinstance(value,dict):return {k:clean(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [clean(v) for v in value]
    return value

def pack(row):
    d=asdict(convert_forecast_wind(row,"kmh"))
    d["physics_diagnostics"]={k:v for k,v in (d.get("physics_diagnostics") or {}).items() if k in DIAG_FIELDS}
    # MOS is not used by DUBAOSANBAY, and no private inputs are exported.
    d["mos_values"]=None
    return clean(d)

def unpack_entry(entry,wind_unit):
    payload=entry["row"]
    d={k:v for k,v in payload.items() if k in FIELD_NAMES}
    diag=dict(d.get("physics_diagnostics") or {})
    diag.update(history_kind=entry["kind"],history_captured_at=entry["captured"],
                history_core_captured_at=entry["core_captured"],history_cycle=entry["cycle"],
                history_calculated_at=entry["calculated"])
    d["physics_diagnostics"]=diag
    return convert_forecast_wind(HourlyForecast(**d),wind_unit)

def parse_archive(encoded):
    if isinstance(encoded,str):encoded=encoded.encode("ascii")
    if len(encoded)>MAX_ENCODED:raise ValueError("history too large")
    compressed=base64.b64decode(encoded.strip(),validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as f:raw=f.read(MAX_RAW+1)
    if len(raw)>MAX_RAW:raise ValueError("history too large")
    obj=json.loads(raw)
    if obj.get("schema")!=SCHEMA or not isinstance(obj.get("sites"),dict) or set(obj["sites"])!=CODES:
        raise ValueError("history schema/site mismatch")
    published=utc(obj["generated_at"])
    for code,records in obj["sites"].items():
        if not isinstance(records,dict) or len(records)>PAST_HOURS+FUTURE_HOURS+2:raise ValueError("bad station history")
        for target_key,entry in records.items():
            target=utc(target_key)
            if target!=anchor(target) or not isinstance(entry,dict):raise ValueError("bad target")
            captured=utc(entry["captured"]);core=utc(entry["core_captured"]);cycle=utc(entry["cycle"]);calculated=utc(entry["calculated"])
            if not cycle<=core<=captured<=target or calculated>published or captured>calculated:
                raise ValueError("history temporal mismatch")
            if entry["kind"] not in ("recorded","public_snapshot") or calculated>target:
                raise ValueError("history kind mismatch")
            if entry["kind"]=="recorded":
                if utc(parse_local_dt(entry["row"]["forecast_time"]))!=target:raise ValueError("hour mismatch")
            else:
                packed=entry["packed"]
                if not isinstance(packed,list) or len(packed)!=4 or [len(x) for x in packed] not in ([10,2,2,10],[11,2,2,11],[12,2,2,12],[12,3,2,12]) or not isinstance(entry["version"],str):
                    raise ValueError("bad compact row")
                if any(v not in (-1,0,1,2,3) for v in packed[3]):raise ValueError("bad risk level")
    return obj

def read_file(path):
    try:return parse_archive(Path(path).read_bytes())
    except (OSError,ValueError,KeyError,TypeError,EOFError):return None

def read_remote():
    """Read public history, avoiding a stale CDN miss just after first publication."""
    import time
    try:
        r=requests.get(URL,params={"revision":int(time.time())//300},timeout=(3,12),allow_redirects=False)
        if r.status_code==200:return parse_archive(r.content)
    except (requests.RequestException,OSError,ValueError,KeyError,TypeError,EOFError):pass
    # Public GitHub Contents API fallback only if the raw CDN is unavailable.
    # No credentials or private DATA are sent.
    try:
        r=requests.get("https://api.github.com/repos/leeki97/tho-xuan/contents/"+FILENAME,
                       params={"ref":"forecast-cache"},headers={"Accept":"application/vnd.github+json"},
                       timeout=(3,12),allow_redirects=False)
        if r.status_code!=200:return None
        item=r.json()
        if item.get("encoding")!="base64":return None
        content=item["content"]
        if len(content)>MAX_ENCODED*2:return None
        return parse_archive(base64.b64decode("".join(content.split()),validate=True))
    except (requests.RequestException,OSError,ValueError,KeyError,TypeError,EOFError):return None

def read_seed():
    """First-publication fallback, containing only already public forecast outputs.

    Exact-hour lookups automatically expire; never synthesize missing times.
    """
    return read_file(Path(__file__).with_name("history_seed.json.gz.b64"))

def prune(archive,now):
    cut=anchor(now);lo=cut-timedelta(hours=PAST_HOURS);hi=cut+timedelta(hours=FUTURE_HOURS)
    for code,records in archive["sites"].items():
        archive["sites"][code]={k:v for k,v in records.items() if lo<=utc(k)<hi}
    archive["generated_at"]=stamp(now)

def preference(entry):
    # Prefer complete recorded detail over public compact fallback. Within
    # each kind keep the most recent pre-hour source/capture.
    return (entry["kind"]=="recorded",utc(entry["captured"]),utc(entry["calculated"]))

def merge_run(archive,code,run,rows,now):
    if code not in CODES or run.local:return 0
    now=utc(now);cut=anchor(now);lo=cut-timedelta(hours=PAST_HOURS);hi=cut+timedelta(hours=FUTURE_HOURS)
    captured=utc(run.captured_at);core=utc(core_capture(run));cycle=utc(run.cycle)
    if not cycle<=core<=captured<=now:return 0
    records=archive["sites"][code];count=0
    for row in rows:
        target=utc(parse_local_dt(row.forecast_time))
        if not lo<=target<hi or target<captured:continue
        if target<now:
            # Do not advertise a forecast calculated after the valid hour as recorded.
            continue
        key=stamp(target)
        entry={"kind":"recorded",
               "captured":stamp(captured),"core_captured":stamp(core),"cycle":stamp(cycle),
               "calculated":stamp(now),"row":pack(row)}
        old=records.get(key)
        if old and preference(old)>=preference(entry):continue
        records[key]=entry;count+=1
    return count

def save_archive(path,archive,now):
    prune(archive,now)
    data=json.dumps(archive,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    encoded=base64.b64encode(gzip.compress(data,compresslevel=6,mtime=0))
    parse_archive(encoded)
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp");tmp.write_bytes(encoded);tmp.replace(path)
    return len(encoded)

def past_rows(archive,code,now,wind_unit,*,hours=VIEW_HOURS):
    if not archive:return []
    cut=anchor(now);lo=cut-timedelta(hours=hours)
    out=[]
    for key,e in sorted(archive.get("sites",{}).get(code,{}).items()):
        target=utc(key)
        if lo<=target<cut and e["kind"]=="recorded":
            try:out.append(unpack_entry(e,wind_unit))
            except (ValueError,KeyError,TypeError,OverflowError):continue
    return out


def compact_seed(archive,snapshot,published,now):
    """Recover already published forecast values, never recreate past weather."""
    published=utc(published);now=utc(now);cut=anchor(now)
    lo=cut-timedelta(hours=VIEW_HOURS)
    try:
        calculated=utc(snapshot["generated_at"])
    except (ValueError,KeyError,TypeError):return 0
    if not calculated<=published<=now:return 0
    n=0
    for code,item in snapshot["sites"].items():
        if code not in CODES or not item.get("captured"):continue
        try:
            captured=utc(item["captured"]);cycle=utc(item["cycle"])
            core=utc(item.get("core_captured") or item["captured"])
        except (ValueError,KeyError,TypeError):continue
        if not cycle<=core<=captured<=published:continue
        for key,packed in item["hours"].items():
            target=utc(key)
            if not lo<=target<cut or published>target:continue
            target_key=stamp(target)
            entry={"kind":"public_snapshot","captured":stamp(captured),"core_captured":stamp(core),
                   "cycle":stamp(cycle),"calculated":stamp(published),"version":snapshot["version"],"packed":packed}
            old=archive["sites"][code].get(target_key)
            if old and preference(old)>=preference(entry):continue
            archive["sites"][code][target_key]=entry;n+=1
    return n

def seed_public_git(archive,path,now):
    """Use only past, public snapshot.json.gz commits on the cache branch."""
    if all(len(view_entries(archive,c,now))==VIEW_HOURS for c in CODES):return 0
    root=Path(path).parent
    try:
        result=subprocess.run(["git","-C",str(root),"log","-n","30","--format=%H%x09%cI","--","snapshot.json.gz"],
                              capture_output=True,check=True,text=True,timeout=15)
    except (OSError,subprocess.SubprocessError):return 0
    n=0
    for line in result.stdout.splitlines():
        sha,when=line.split("\t",1)
        try:
            if utc(when)>utc(now):continue
            blob=subprocess.run(["git","-C",str(root),"show",sha+":snapshot.json.gz"],
                                capture_output=True,check=True,timeout=20).stdout
            snap=parse_snapshot(blob,historical=True)
            n+=compact_seed(archive,snap,when,now)
        except (OSError,subprocess.SubprocessError,ValueError,KeyError,TypeError,EOFError):
            continue
        if all(len(view_entries(archive,c,now))==VIEW_HOURS for c in CODES):break
    return n

def view_entries(archive,code,now):
    if not archive:return {}
    cut=anchor(now);lo=cut-timedelta(hours=VIEW_HOURS)
    return {utc(k):e for k,e in archive.get("sites",{}).get(code,{}).items() if lo<=utc(k)<cut}

def raw_axis_coverage(run,now):
    """Count exact past-hour timestamps in the latest raw DATA, not filled outputs."""
    cut=anchor(now);lo=cut-timedelta(hours=VIEW_HOURS)
    exact=set()
    try:times=run.inputs["best_match"]["hourly"]["time"]
    except (AttributeError,KeyError,TypeError):return 0
    for value in times:
        try:
            t=utc(parse_local_dt(value))
            if t==anchor(t) and lo<=t<cut:exact.add(t)
        except (ValueError,TypeError,AttributeError):continue
    return len(exact)

def view_table(archive,code,now,wind_unit,cloud_unit,*,current_rows=(),current_run=None):
    """24 fixed local time slots; current exact-hour estimates first, archived forecast second."""
    entries=view_entries(archive,code,now)
    cut=anchor(now);start=cut-timedelta(hours=VIEW_HOURS)
    from airports import TIMEZONE
    from zoneinfo import ZoneInfo
    tz=ZoneInfo(TIMEZONE)
    current={}
    if current_run and utc(current_run.captured_at)<=utc(now):
        for r in current_rows:
            target=utc(parse_local_dt(r.forecast_time))
            if start<=target<cut:current[target]=r
    out=[]
    for i in range(VIEW_HOURS):
        target=start+timedelta(hours=i); e=entries.get(target); full=current.get(target)
        if full is not None:
            packed=encode_row(full)
            version=(full.physics_diagnostics or {}).get("version","")
            source="Tính lại từ DATA hiện tại";cap=utc(current_run.captured_at)
        elif e and e["kind"]=="recorded":
            full=unpack_entry(e,"kmh");packed=encode_row(full)
            version=(full.physics_diagnostics or {}).get("version","")
            source="Bản lưu đầy đủ";cap=utc(e["captured"])
        elif e:
            packed=e["packed"];version=e["version"]
            source="Bảng đã công bố";cap=utc(e["captured"])
        else:
            packed=None;version="";source="Chưa có bản lưu";cap=None
        values,_=decode_row(packed,wind_unit,cloud_unit)
        for k in (f"Chân mây ({cloud_unit})",f"Trần mây ({cloud_unit})",f"Đỉnh mây ({cloud_unit})"):
            if values[k] is not None:values[k]=str(values[k])
        diag=(full.physics_diagnostics or {}) if full is not None else {}
        extra={"Tầm nhìn gốc (m)":full.visibility_raw if full is not None else None,
               "Chỉ số mưa (0–100)":full.pop_calibrated if full is not None else None,
               "Điểm sương (°C)":full.dew_point_2m if full is not None else None,
               "Hướng gió (°)":full.wind_direction_10m if full is not None else None}
        row={"Giờ địa phương":target.astimezone(tz).strftime("%d/%m %H:%M"),
             **values,**extra,
             "DATA thu":cap.astimezone(tz).strftime("%d/%m %H:%M") if cap else "—",
             "Phiên bản":version.replace("dubaosanbay-physics-","") or "—",
             "Nguồn lịch sử":source}
        out.append(row)
    return out
