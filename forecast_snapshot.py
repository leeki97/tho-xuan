"""Compact, independently calculated comparison snapshot shared by worker and web."""
from datetime import datetime, timezone, timedelta
from pathlib import Path
import gzip
import hashlib
import io
import json
import requests
from comparison import screen
from independent_forecast import VERSION
from airports import AIRPORT_DATABASE
from meteorology import parse_local_dt

SCHEMA=1
CACHE_URL="https://raw.githubusercontent.com/leeki97/tho-xuan/forecast-cache/snapshot.json.gz"
MAX_BYTES=24_000_000
CODES={s["code"] for s in AIRPORT_DATABASE.values()}

def fingerprint():
    root=Path(__file__).resolve().parent
    names=["airport_physics.py","airports.py","expanded_sites.py","site_profiles.py","independent_forecast.py","meteorology.py","comparison.py","cloud_display.py","raw_source.py","batch_forecast.py","visibility_context.py","forecast_snapshot.py","forecast_precompute.py","local_geography.py","local_geography_v40.json","local_mos_v41.json","local_mos_v42.json"]
    files=sorted({root/name for name in names if (root/name).is_file()} | set(root.glob("physics_v*.py")))
    h=hashlib.sha256()
    for path in files:
        h.update(path.name.encode());h.update(b"\0");h.update(path.read_bytes());h.update(b"\0")
    return h.hexdigest()

def encode_row(row):
    base,levels=screen(row,"m/s","ft")
    metric,_=screen(row,"m/s","m")
    fast,_=screen(row,"km/h","ft")
    v=list(base.values())
    return [v,list(metric.values())[3:5]+[list(metric.values())[-1]],list(fast.values())[5:7],list(levels.values())]

def decode_row(packed,wind,cloud):
    if packed is None:return screen(None,wind,cloud)
    base,metric,fast,levels=packed
    vals=list(base)
    labels=list(screen(None,wind,cloud)[0])
    # Three metric cells distinguish V4.8 from the old two probabilities.
    if len(metric)==2:
        n=11 if len(vals)==11 else 10
        vals=vals[:n]+[None]*(12-n)
        levels=list(levels[:n])+[-1]*(12-n)
    if cloud=="m":
        vals[3:5]=metric[:2]
        if len(metric)==3:vals[-1]=metric[-1]
    if wind=="km/h":vals[5:7]=fast
    return dict(zip(labels,vals)),dict(zip(labels,levels))

def parse_snapshot(data, *, historical=False):
    if len(data)>MAX_BYTES:raise ValueError("snapshot too large")
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as f:
        raw=f.read(MAX_BYTES+1)
    if len(raw)>MAX_BYTES:raise ValueError("snapshot too large")
    obj=json.loads(raw)
    if obj.get("schema")!=SCHEMA:raise ValueError("snapshot schema mismatch")
    if not historical and (obj.get("version")!=VERSION or obj.get("fingerprint")!=fingerprint()):raise ValueError("snapshot version mismatch")
    if historical and (not isinstance(obj.get("version"),str) or not obj["version"].startswith("dubaosanbay-physics-v")):raise ValueError("historical version mismatch")
    if not isinstance(obj.get("sites"),dict) or set(obj["sites"])!=CODES:raise ValueError("snapshot site mismatch")
    if datetime.fromisoformat(obj["generated_at"]).tzinfo is None:raise ValueError("invalid capture")
    for code,item in obj["sites"].items():
        if not isinstance(item,dict) or not isinstance(item.get("hours"),dict):raise ValueError("invalid site")
        for name in ("captured","core_captured","cycle"):
            if item.get(name) and datetime.fromisoformat(item[name]).tzinfo is None:raise ValueError("invalid time")
        if len(item["hours"])>1000:raise ValueError("too many hours")
        for p in item["hours"].values():
            if not isinstance(p,list) or len(p)!=4 or any(not isinstance(x,list) for x in p) or [len(x) for x in p] not in ([10,2,2,10],[11,2,2,11],[12,2,2,12],[12,3,2,12]) or any(v not in (-1,0,1,2,3) for v in p[3]):raise ValueError("invalid row")
    return obj

def read_remote():
    try:
        response=requests.get(CACHE_URL,timeout=(2,5),allow_redirects=False)
        if response.status_code!=200:return None
        obj=parse_snapshot(response.content)
        if datetime.now(timezone.utc)-datetime.fromisoformat(obj["generated_at"])>timedelta(hours=24):return None
        return obj
    except (requests.RequestException,ValueError,KeyError,TypeError,OSError,EOFError):return None

def exact_packed(item,target):
    return item.get("hours",{}).get(target.isoformat())
