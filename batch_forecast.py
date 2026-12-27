"""Calculate independent forecasts for every configured site, with isolated QC failures."""
from dataclasses import dataclass
from collections import OrderedDict
from threading import Lock
import json
from raw_source import SourceError, resolve_raw, station_key, fetch_latest_many, RAW_DB
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent, VERSION

@dataclass
class StationForecast:
    name: str
    config: dict
    run: object = None
    rows: tuple = ()
    qc: dict = None
    error: str = ""

# Keep only the latest calculated revision per site. A cloud-only revision
# changes body_hash too, so its forecast is recalculated rather than reused.
_calculated=OrderedDict()
_calculated_lock=Lock()

def calculate_cached(run,site):
    code=site["code"]
    revision=(VERSION,run.body_hash,run.cycle,json.dumps(site,sort_keys=True,default=str))
    with _calculated_lock:
        entry=_calculated.get(code)
        if entry and entry[0]==revision:
            _calculated.move_to_end(code)
            return entry[1],entry[2]
    rows,qc=calculate_independent(run.inputs,site,cycle=run.cycle)
    rows=tuple(rows)
    with _calculated_lock:
        _calculated[code]=(revision,rows,qc)
        _calculated.move_to_end(code)
        while len(_calculated)>45:
            _calculated.popitem(last=False)
    return rows,qc

def compute_batch(repo, now, *, db=RAW_DB, sites=None):
    sites=AIRPORT_DATABASE if sites is None else sites
    keys={station_key(site["code"],site):site for site in sites.values()}
    try:
        records=fetch_latest_many(repo,keys) if repo else {}
        error="Chưa có bản DATA gốc của sân bay."
    except SourceError as exc:
        records={}; error=str(exc)
    def fetch(key):
        if key not in records: raise SourceError(error)
        return records[key]
    out={}
    for name,site in sites.items():
        code=site["code"]
        item=StationForecast(name,site)
        try:
            run=resolve_raw(station_key(code,site),now,fetch,db)
            meta=run.inputs["best_match"]
            for k in ("latitude","longitude"):
                expected=site["lat" if k=="latitude" else "lon"]
                if k in meta and abs(float(meta[k])-expected)>1:
                    raise ValueError("Lưới NWP không khớp vị trí sân bay.")
            if "utc_offset_seconds" in meta and meta["utc_offset_seconds"]!=25200:
                raise ValueError("Múi giờ NWP không phải UTC+7.")
            rows,qc=calculate_cached(run,site)
            item.run,item.rows,item.qc=run,rows,qc
        except (SourceError,ValueError,KeyError,TypeError,OverflowError) as exc:
            item.error=str(exc) if isinstance(exc,SourceError) else "Dữ liệu gốc không qua kiểm tra chất lượng."
        out[code]=item
    return out
