"""Replay unpackable DATA rows in a directory. Optional private METAR JSON."""
import sys, json
from collections import Counter
from datetime import datetime
from pathlib import Path
from airports import AIRPORT_DATABASE
from meteorology import parse_local_dt
from independent_forecast import calculate_independent, V421_VERSION, V43_VERSION
from raw_source import unpack, station_key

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
        old, new = forecast(V421_VERSION), forecast(V43_VERSION)
        for a,b in zip(old,new,strict=True):
            d = b.physics_diagnostics
            v = b.visibility_m
            assert 0 <= d["visibility_low_scenario_m"] <= v
            assert d["member_m"] == {"ecmwf_ifs": b.visibility_raw}
            for k in ("forecast_time","temperature_2m","wind_speed_10m","weather_code","precipitation","rain","showers","visibility_raw"):
                assert getattr(a,k)==getattr(b,k), (code,k)
            ex = d["v42_dynamic"]
            totals.update(hours=1, changed=v!=a.visibility_m, pm="aerosol_source" in ex,
                          pbl="blh_m" in ex, inversion=d["v43_haze"]["inversion_c"] is not None,
                          old35=a.visibility_m>=35000, new35=v>=35000,
                          cross3=(a.visibility_m<3000)!=(v<3000),cross1=(a.visibility_m<1000)!=(v<1000))
            t = parse_local_dt(b.forecast_time)
            key = code,t
            if run.captured_at < t and (key not in pairs or pairs[key][0]<run.captured_at):
                pairs[key] = run.captured_at,a.visibility_m,v,"aerosol_source" in ex
    print(len(seen),totals)
    if not observations:
        assert seen == {s["code"] for s in sites.values()}
        return
    stats = {}
    for r in json.loads(Path(observations).read_text()):
        key = r["code"],datetime.fromisoformat(r["observed"])
        if key not in pairs:continue
        _,a,b,pm = pairs[key]
        y = min(10000,r["visibility_m"])
        for c in ("all",key[0]):
            s = stats.setdefault(c,Counter())
            s.update(n=1,pm=pm,old=abs(min(10000,a)-y),new=abs(min(10000,b)-y),changed=a!=b)
            for limit in (1000,3000):
                s[f"obs{limit}"]+=y<limit
                for k,v in (("a",a),("b",b)):
                    s[k+str(limit)+"hit"]+=v<limit and y<limit
                    s[k+str(limit)+"false"]+=v<limit<=y
    for k,s in stats.items():
        print(k,s["n"],s["old"]/s["n"],s["new"]/s["n"],+s)

if __name__=="__main__":
    replay(*sys.argv[1:])
