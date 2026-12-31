"""Shared, durable, raw-DATA-only forecast history. Not observations.

The worker records forecasts before their valid hour, independently of web sessions.
Backfilled rows are explicitly tagged as reconstructions from pre-hour raw releases.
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

FILENAME="history.json.gz.b64"
URL="https://raw.githubusercontent.com/leeki97/tho-xuan/forecast-cache/"+FILENAME
SCHEMA=1
PAST_HOURS=48
FUTURE_HOURS=36
VIEW_HOURS=24
MAX_ENCODED=12_000_000
MAX_RAW=48_000_000
CODES={s["code"] for s in AIRPORT_DATABASE.values()}
FIELD_NAMES={f.name for f in fields(HourlyForecast)}
# Only diagnostics used by hourly UI / CSV are retained. Internal calibration
# working arrays are not published, nor are source API credentials or raw bodies.
DIAG_FIELDS={"version","raw_cycle","visibility_low_scenario_m","cloud_physics_v34",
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
            if entry["kind"] not in ("recorded","reconstructed") or (entry["kind"]=="recorded" and calculated>target):
                raise ValueError("history kind mismatch")
            if utc(parse_local_dt(entry["row"]["forecast_time"]))!=target:
                raise ValueError("hour mismatch")
    return obj

def read_file(path):
    try:return parse_archive(Path(path).read_bytes())
    except (OSError,ValueError,KeyError,TypeError,EOFError):return None

def read_remote():
    try:
        r=requests.get(URL,timeout=(3,12),allow_redirects=False)
        if r.status_code!=200:return None
        return parse_archive(r.content)
    except (requests.RequestException,OSError,ValueError,KeyError,TypeError,EOFError):return None

def prune(archive,now):
    cut=anchor(now);lo=cut-timedelta(hours=PAST_HOURS);hi=cut+timedelta(hours=FUTURE_HOURS)
    for code,records in archive["sites"].items():
        archive["sites"][code]={k:v for k,v in records.items() if lo<=utc(k)<hi}
    archive["generated_at"]=stamp(now)

def preference(entry):
    # Never replace a real pre-hour record by a reconstruction, even when the
    # reconstruction uses a newer DATA capture. Within each kind use newest
    # source, and then latest calculation made before the target if recorded.
    return (entry["kind"]=="recorded",utc(entry["captured"]),utc(entry["calculated"]))

def merge_run(archive,code,run,rows,now,*,reconstructed=False):
    if code not in CODES or run.local:return 0
    now=utc(now);cut=anchor(now);lo=cut-timedelta(hours=PAST_HOURS);hi=cut+timedelta(hours=FUTURE_HOURS)
    captured=utc(run.captured_at);core=utc(core_capture(run));cycle=utc(run.cycle)
    if not cycle<=core<=captured<=now:return 0
    records=archive["sites"][code];count=0
    for row in rows:
        target=utc(parse_local_dt(row.forecast_time))
        if not lo<=target<hi or target<captured:continue
        if reconstructed:
            if target>cut:continue
        elif target<now:
            # Do not advertise a forecast calculated after the valid hour as recorded.
            continue
        key=stamp(target)
        entry={"kind":"reconstructed" if reconstructed else "recorded",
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
        if lo<=target<cut:
            try:out.append(unpack_entry(e,wind_unit))
            except (ValueError,KeyError,TypeError,OverflowError):continue
    return out
