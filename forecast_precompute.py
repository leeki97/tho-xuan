"""Scheduled raw-DATA-only forecasts, comparison cache and shared history."""
from datetime import datetime, timezone
from pathlib import Path
import argparse
import gzip
import json
import os
import tempfile
import requests
from airports import AIRPORT_DATABASE
from raw_source import RawRepository, station_key, core_capture
from batch_forecast import compute_batch
from forecast_snapshot import SCHEMA, VERSION, fingerprint, parse_snapshot, encode_row
from meteorology import parse_local_dt
import history_archive as ha

def utc(value):
    d=datetime.fromisoformat(value.replace("Z","+00:00")) if isinstance(value,str) else value
    if d.tzinfo is None:raise ValueError("Missing timezone")
    return d.astimezone(timezone.utc).isoformat()

def metadata(repo,keys):
    out={}
    keys=list(keys)
    for i in range(0,len(keys),15):
        chunk=keys[i:i+15]
        response=requests.get(repo.url,headers=repo.headers,params={
            "name":"in.("+",".join(chunk)+")","select":"name,captured,cycle","limit":len(chunk)
        },timeout=(5,30),allow_redirects=False)
        response.raise_for_status()
        for row in response.json():
            if row["name"] in chunk:
                out[row["name"]]=(utc(row["captured"]),utc(row["cycle"]))
    return out

def previous_snapshot(path):
    try:return parse_snapshot(path.read_bytes())
    except (OSError,ValueError,TypeError,KeyError,EOFError):return None

def build(path,repo,now,*,clock=None):
    registry={s["code"]:(n,s) for n,s in AIRPORT_DATABASE.items()}
    keys={station_key(c,s):c for c,(n,s) in registry.items()}
    revisions=metadata(repo,keys)
    if not revisions:raise RuntimeError("Raw mirror empty; keeping last snapshot")
    old=previous_snapshot(path)
    previous=old["sites"] if old else {}
    archive_path=Path(path).with_name(ha.FILENAME)
    archive=ha.read_file(archive_path)
    missing_archive=archive is None
    if missing_archive and archive_path.exists():raise RuntimeError("Invalid shared history; preserving previous files")
    if missing_archive:archive=ha.empty_archive(now)
    seeded=ha.seed_public_git(archive,path,now)
    changed={}
    for key,code in keys.items():
        prior=previous.get(code,{})
        if key in revisions and (missing_archive or not prior.get("hours") or (prior.get("captured"),prior.get("cycle"))!=revisions[key]):
            name,config=registry[code];changed[name]=config
    if old and not changed:
        if seeded:ha.save_archive(archive_path,archive,now)
        print(f"Checked {len(revisions)}/{len(keys)} raw points; no new revision; seeded {seeded} historical rows.")
        return bool(seeded)
    result={}
    # Temporary raw cache cannot introduce earlier snapshots into a new product.
    with tempfile.TemporaryDirectory() as tmp:
        if changed:result=compute_batch(repo,now,db=Path(tmp)/"worker_raw.sqlite",sites=changed)
    recorded_at=clock() if clock else now
    sites={}
    saved=0;history_saved=0
    for code in registry:
        prior=previous.get(code)
        item=result.get(code)
        if item and item.run and not item.run.local and item.rows:
            run=item.run
            if prior and prior.get("captured") and utc(run.captured_at)<prior["captured"]:
                sites[code]=prior;continue
            hours={parse_local_dt(row.forecast_time).isoformat():encode_row(row) for row in item.rows}
            sites[code]={"captured":utc(run.captured_at),"core_captured":utc(core_capture(run)),
                         "cycle":utc(run.cycle),"raw_hash":run.body_hash,"hours":hours}
            history_saved+=ha.merge_run(archive,code,run,item.rows,recorded_at)
            saved+=1
        elif prior:
            sites[code]=prior
        else:
            sites[code]={"captured":None,"core_captured":None,"cycle":None,"hours":{},
                         "error":"Chưa có bản dự báo tính sẵn hợp lệ"}
    if saved==0:
        raise RuntimeError("No new forecast could be calculated; keeping last snapshot")
    snapshot={"schema":SCHEMA,"version":VERSION,"fingerprint":fingerprint(),
              "generated_at":utc(now),"sites":sites}
    data=json.dumps(snapshot,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    compressed=gzip.compress(data,compresslevel=6,mtime=0)
    parse_snapshot(compressed)
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(".tmp")
    tmp.write_bytes(compressed)
    ha.save_archive(archive_path,archive,recorded_at)
    tmp.replace(path)
    valid=sum(bool(x["hours"]) for x in sites.values())
    print(f"Snapshot: {valid}/{len(sites)} valid, {saved} newly calculated, {len(compressed)} bytes.")
    print(f"Shared history: {seeded} recovered public records, {history_saved} full pre-hour records.")
    return True

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--file",required=True,type=Path)
    args=parser.parse_args()
    url=os.environ["SANBAY_RAW_SUPABASE_URL"]
    key=os.environ["SANBAY_RAW_SUPABASE_READ_KEY"]
    # This worker has read-only authority, and never writes Supabase.
    if key.startswith("sb_secret_"):raise RuntimeError("Use publishable/read-only key")
    build(args.file,RawRepository(url,key,private=False),datetime.now(timezone.utc),clock=lambda:datetime.now(timezone.utc))

if __name__=="__main__":main()
