"""Offline paired replay. Provide authorised raw row JSONL and observation JSONL.

Observation format: {"code":"VVTX","observed":"...+07:00","visibility_m":2500,
"cloud_base_m":150}. Missing is null. No METAR or SANBAY forecasts fetched.
Only raw rows captured strictly before observation valid time are eligible.
Splits and metrics are descriptive; keep untouched future episodes for release.
"""
import argparse,json,statistics
from collections import defaultdict,Counter
from datetime import datetime
from pathlib import Path
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,V381_VERSION,V40_VERSION as VERSION
from meteorology import parse_local_dt
from raw_source import unpack,station_key
S={s["code"]:s for s in AIRPORT_DATABASE.values()}
KEYS={station_key(c,s):c for c,s in S.items()}
def read(path):
    with open(path,encoding="utf-8") as f:
        for line in f:
            if line.strip():yield json.loads(line)
def time(s):
    t=datetime.fromisoformat(s.replace("Z","+00:00"))
    if t.tzinfo is None:raise ValueError("Observation must have timezone")
    return t
def evaluate(raw_paths,observation_path,max_lead=48):
    observations=defaultdict(list)
    for o in read(observation_path):
        if o["code"] in S:
            t=time(o["observed"])
            if t.minute==0 and t.second==0:observations[o["code"]].append((t,o))
    pairs={}
    for path in raw_paths:
        for row in read(path):
            c=KEYS.get(row["name"])
            if c not in observations:continue
            run=unpack(row)
            relevant=[(t,o) for t,o in observations[c] if 0<(t-run.captured_at).total_seconds()<=max_lead*3600]
            if not relevant:continue
            rr={}
            for version in (V381_VERSION,VERSION):
                hours,_=calculate_independent(run.inputs,S[c],cycle=run.cycle,version=version)
                rr[version]={parse_local_dt(r.forecast_time):r for r in hours}
            for t,o in relevant:
                key=(c,t);previous=pairs.get(key)
                if all(t in x for x in rr.values()) and (previous is None or run.captured_at>previous[0]):
                    pairs[key]=(run.captured_at,o,rr[V381_VERSION][t],rr[VERSION][t])
    output={}
    for c in observations:
        cohort=[x for (code,t),x in pairs.items() if code==c]
        if not cohort:continue
        output[c]={}
        for tag,j in ((V381_VERSION,2),(VERSION,3)):
            data=[(x[1],x[j]) for x in cohort];vis=[(o["visibility_m"],r.visibility_m) for o,r in data if isinstance(o.get("visibility_m"),(int,float)) and o["visibility_m"]>=0]
            base=[(o["cloud_base_m"],r.estimated_cloud_base_ft*.3048) for o,r in data if isinstance(o.get("cloud_base_m"),(int,float)) and r.estimated_cloud_base_ft is not None]
            result={"n":len(vis),"vis_mae_m":statistics.mean(abs(min(10000,a)-min(10000,b)) for a,b in vis) if vis else None,
                    "base_n":len(base),"base_mae_m":statistics.mean(abs(a-b) for a,b in base) if base else None}
            for th in (3000,1000):
                result[str(th)]=dict(Counter("hit" if a<th and b<th else "miss" if a<th else "false" if b<th else "correct_negative" for a,b in vis))
            output[c][tag]=result
    return output
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--raw",nargs="+",required=True);p.add_argument("--obs",required=True);p.add_argument("--max-lead",type=float,default=48)
    a=p.parse_args()
    print(json.dumps(evaluate(a.raw,a.obs,a.max_lead),ensure_ascii=False,indent=2))
