"""Paired, exact-hour, pre-observation verification of raw DATA forecasts."""
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from pathlib import Path
from raw_source import station_key, unpack
from airports import AIRPORT_DATABASE
from independent_forecast import V45_VERSION,V44_VERSION,calculate_independent
from meteorology import parse_local_dt
import json,sys


def replay(folder, observations=None):
    sites = {station_key(s["code"],s):s for s in AIRPORT_DATABASE.values()}
    pairs = {}
    totals = Counter()
    seen = set()
    for path in sorted(Path(folder).glob("*.json")):
        data = json.loads(path.read_text())
        site = sites[data["name"]]
        code = site["code"]
        run = unpack(data)
        seen.add(code)
        def forecast(version):
            return calculate_independent(run.inputs, site, cycle=run.cycle, version=version)[0]
        rows = forecast(V45_VERSION)
        counts = Counter()
        if not observations:
            for a,b in zip(forecast(V44_VERSION),rows,strict=True):
                assert a.visibility_m == b.physics_diagnostics["v45_height"]["before_m"]
                for k in ("forecast_time","temperature_2m","wind_speed_10m","weather_code","precipitation","rain","showers","visibility_raw"):
                    assert getattr(a,k)==getattr(b,k), (code,k)
        for r in rows:
            d = r.physics_diagnostics
            old = d["v45_height"]["before_m"]
            new = r.visibility_m
            raw = r.visibility_raw
            assert d["member_m"] == {"ecmwf_ifs": raw}
            assert 0 <= d["visibility_low_scenario_m"] <= min(old,new,raw)
            h = d["v45_height"]
            counts[h["method"]] += 1
            totals[h["method"]] += 1
            if h.get("thermal_source")=="ifs_layer":totals["marine_layer"]+=1
            counts["changed"] += old!=new
            assert new >= 0 and h["delta_m"]==new-old
            assert all((old<k)==(new<k) for k in (1000,3000))
            if h["method"]=="scenario":
                assert d["visibility_low_scenario_m"]<=h["estimate_m"]
            if min(old,raw)<1000:
                assert new==old
            if h["ground_msl_m"] is not None:
                assert h["target_msl_m"]==h["ground_msl_m"]+2.5
            totals.update(n=1,changed=old!=new,up=old<3000<=new,down=new<3000<=old)
            t = parse_local_dt(r.forecast_time)
            key = code,t
            if run.captured_at < t and (key not in pairs or pairs[key][0]<run.captured_at):
                pairs[key] = run.captured_at,old,new,raw,h.get("estimate_m")
        if not observations:print(code,h["ground_msl_m"],counts,flush=True)
    print(len(seen),totals)
    if not observations:
        assert seen == {s["code"] for s in sites.values()}
        return
    obs = json.loads(Path(observations).read_text())
    split = min(datetime.fromisoformat(r["observed"]) for r in obs)+timedelta(days=1)
    stats = defaultdict(Counter)
    for r in obs:
        key = r["code"],datetime.fromisoformat(r["observed"])
        if key not in pairs or r["visibility_m"] is None:continue
        _,a,b,raw,estimate = pairs[key]
        y = min(10000,r["visibility_m"])
        period = "first24" if key[1]<split else "later"
        if key[0]=="VVTX":
            period = "after_MOS_fit" if key[1].astimezone(run.cycle.tzinfo).date().isoformat()>"2026-12-20" else "MOS_fit_period"
        for c in ("all",key[0],period):
            s = stats[c]
            if estimate is not None:
                s.update(profiles=1,profile_old=abs(min(10000,a)-y),
                         profile_estimate=abs(min(10000,estimate)-y),
                         profile_main=abs(min(10000,b)-y),profile_false=estimate<3000<=y,
                         profile_hit=estimate<3000 and y<3000)
            s.update(n=1,old=abs(min(10000,a)-y),new=abs(min(10000,b)-y),changed=a!=b,
                     raw_false=raw<3000<=y)
            for limit in (1000,3000):
                s[f"obs{limit}"]+=y<limit
                for k,v in (("a",a),("b",b)):
                    s[k+str(limit)+"hit"]+=v<limit and y<limit
                    s[k+str(limit)+"false"]+=v<limit<=y
    for k,s in stats.items():
        print(k,s["n"],round(s["old"]/s["n"],1),round(s["new"]/s["n"],1),+s)

if __name__=="__main__":
    replay(*sys.argv[1:])
