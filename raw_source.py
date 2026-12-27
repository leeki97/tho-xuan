"""Read raw NWP from SANBAY_DATA only. No dependency on SANBAY product table."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo
import base64
import hashlib
import json
import sqlite3
import zlib

import requests
from airports import TIMEZONE

TZ = ZoneInfo(TIMEZONE)
RAW_DB = Path("tho_xuan_nwp_raw_v1.sqlite3")
PUBLIC_LATEST = "tho_xuan_nwp_latest"
PRIVATE_RAW = "sanbay_raw_runs"

class SourceError(Exception):
    pass

@dataclass(frozen=True)
class RawRun:
    inputs: dict
    captured_at: datetime
    cycle: datetime
    body_hash: str
    local: bool = False
    message: str = ""

    @property
    def core_captured_at(self):
        return core_capture(self)

def core_capture(run):
    """Compatible with RawRun objects cached before the new field existed."""
    try:
        revision=run.inputs["cloud_profile_revision_v36"]
        published=datetime.fromisoformat(revision["published_at"].replace("Z","+00:00"))
        original=datetime.fromisoformat(revision["core_captured_at"].replace("Z","+00:00"))
        if published.tzinfo and original.tzinfo and published==run.captured_at and run.cycle<=original<=published:
            return original.astimezone(TZ)
    except (KeyError,ValueError,TypeError,AttributeError):pass
    return run.captured_at

def station_key(code, site):
    return f"site-v1-{code}-{site['lat']}-{site['lon']}"

def unpack(row, *, local=False, message=""):
    try:
        body = row["body"]
        if not isinstance(body, str) or len(body) > 3_000_000:
            raise ValueError("body")
        inputs = json.loads(zlib.decompress(base64.b64decode(body, validate=True)))
        captured = datetime.fromisoformat(row["captured"].replace("Z", "+00:00"))
        cycle = datetime.fromisoformat(row["cycle"].replace("Z", "+00:00"))
        if captured.tzinfo is None or cycle.tzinfo is None:
            raise ValueError("timezone")
        if not isinstance(inputs, dict) or not isinstance(inputs.get("best_match"), dict):
            raise ValueError("raw inputs")
        return RawRun(inputs, captured.astimezone(TZ), cycle.astimezone(TZ),
                      hashlib.sha256(body.encode()).hexdigest(), local, message)
    except (KeyError, TypeError, ValueError, zlib.error) as exc:
        raise SourceError("Bản NWP gốc không hợp lệ.") from None

class RawRepository:
    def __init__(self, url, key, *, private=False):
        try:
            u = urlsplit(url)
            if u.scheme != "https" or not u.hostname or u.username or u.password or u.path not in ("", "/") or u.query or u.fragment or not key:
                raise ValueError()
        except (ValueError, TypeError):
            raise SourceError("Thiếu cấu hình đọc SANBAY_DATA gốc.") from None
        # A privileged key is used only in the Streamlit server, never exposed
        # to browser content. The default endpoint contains the public latest
        # raw mirror only, not the original historical archive.
        self.url = url.rstrip("/") + "/rest/v1/" + (PRIVATE_RAW if private else PUBLIC_LATEST)
        self.headers = {"apikey": key}
        if key.startswith("eyJ"):
            self.headers["Authorization"] = "Bearer " + key

    def latest(self, name):
        try:
            response = requests.get(self.url, headers=self.headers, params={
                "name": "eq." + name, "select": "name,captured,cycle,body",
                "order": "captured.desc", "limit": 1,
            }, timeout=(5, 20), allow_redirects=False)
            if response.status_code != 200:
                raise SourceError(f"Không đọc được kho gốc SANBAY_DATA (HTTP {response.status_code}). Kiểm tra quyền đọc.")
            rows = response.json()
            if not isinstance(rows,list) or not rows or rows[0].get("name") != name:
                raise SourceError("Chưa có bản NWP gốc của sân bay.")
            unpack(rows[0])
            return rows[0]
        except requests.RequestException:
            raise SourceError("Không kết nối được kho NWP gốc.") from None

def _get(name, db):
    if not Path(db).exists():
        return None
    with sqlite3.connect(db) as conn:
        if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='raw_cache'").fetchone():
            return None
        v=conn.execute("SELECT payload FROM raw_cache WHERE name=?", (name,)).fetchone()
        return json.loads(v[0]) if v else None

def _save(name, record, db):
    with sqlite3.connect(db) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS raw_cache(name TEXT PRIMARY KEY,payload TEXT NOT NULL)")
        conn.execute("INSERT OR REPLACE INTO raw_cache VALUES(?,?)", (name,json.dumps(record,separators=(",",":"))))

def covers(run, now):
    if run.captured_at > now + timedelta(minutes=5) or run.cycle > run.captured_at + timedelta(minutes=5):
        return False
    cutoff=now.replace(minute=0,second=0,microsecond=0)
    try:
        for t in run.inputs["best_match"]["hourly"]["time"]:
            dt=datetime.fromisoformat(t)
            dt=dt.replace(tzinfo=TZ) if dt.tzinfo is None else dt.astimezone(TZ)
            if dt>=cutoff:return True
    except (KeyError, ValueError, TypeError): pass
    return False

def resolve_raw(name, now, fetch, db=RAW_DB):
    old=None
    try:
        v=_get(name,db)
        if v:
            candidate=unpack(v,local=True,message="Đang dùng bản NWP gốc lưu trên máy chủ DUBAOSANBAY.")
            if covers(candidate,now):old=candidate
    except (OSError,sqlite3.Error,SourceError,ValueError,TypeError): pass
    try:
        record=fetch(name)
        run=unpack(record)
        if not covers(run,now):raise SourceError("Bản NWP gốc đã hết giờ dự báo hoặc sai thời điểm.")
        if old and old.captured_at>run.captured_at:return old
        if not old or old.body_hash!=run.body_hash or old.captured_at!=run.captured_at:
            try:_save(name,record,db)
            except (OSError,sqlite3.Error):pass
        return run
    except SourceError as exc:
        if old:return RawRun(old.inputs,old.captured_at,old.cycle,old.body_hash,True,str(exc)+" "+old.message)
        raise


def fetch_latest_many(repo, names):
    """Bounded chunks for public latest mirror; private archive uses bounded individual GET."""
    from concurrent.futures import ThreadPoolExecutor
    names = tuple(names)
    if repo.url.endswith("/"+PRIVATE_RAW):
        def one(name):
            try: return name, repo.latest(name)
            except SourceError: return name, None
        with ThreadPoolExecutor(max_workers=4) as pool:
            return {k:v for k,v in pool.map(one,names) if v}
    out={}; errors=[]
    # Bound URL and response length under the expanded network. Keep good chunks
    # if a different chunk fails, and never replace a missing station with another.
    for i in range(0,len(names),16):
        chunk=names[i:i+16]
        try:
            response=requests.get(repo.url,headers=repo.headers,params={
                "name":"in.("+",".join(chunk)+")",
                "select":"name,captured,cycle,body","order":"captured.desc",
                "limit":len(chunk),
            },timeout=(5,30),allow_redirects=False)
            if response.status_code!=200:
                raise SourceError(f"Không đọc được DATA gốc (HTTP {response.status_code}).")
            result=response.json()
            if not isinstance(result,list):raise SourceError("Phản hồi DATA gốc sai định dạng.")
            for row in result:
                if isinstance(row,dict) and row.get("name") in chunk:
                    out.setdefault(row["name"],row)
        except (requests.RequestException,ValueError,SourceError) as exc:
            errors.append(str(exc) if isinstance(exc,SourceError) else "Không kết nối được DATA gốc.")
    if errors and not out:raise SourceError(errors[0])
    return out

