"""Calculate independent forecasts for every configured site, with isolated QC failures."""
from dataclasses import dataclass
from raw_source import SourceError, resolve_raw, station_key, fetch_latest_many, RAW_DB
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent

@dataclass
class StationForecast:
    name: str
    config: dict
    run: object = None
    rows: tuple = ()
    qc: dict = None
    error: str = ""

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
            rows,qc=calculate_independent(run.inputs,site,cycle=run.cycle)
            item.run,item.rows,item.qc=run,tuple(rows),qc
        except (SourceError,ValueError,KeyError,TypeError,OverflowError) as exc:
            item.error=str(exc) if isinstance(exc,SourceError) else "Dữ liệu gốc không qua kiểm tra chất lượng."
        out[code]=item
    return out
