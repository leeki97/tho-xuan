"""Versioned geographic samples copied from SANBAY_DATA. No invented terrain."""
from functools import lru_cache
from pathlib import Path
from math import isfinite
import json
from airports import AIRPORT_DATABASE
def number(x):return type(x) in (int,float) and isfinite(x)
@lru_cache(maxsize=1)
def load():
    try:
        obj=json.loads(Path(__file__).with_name("local_geography_v40.json").read_text(encoding="utf-8"))
        assert obj["schema"]==1 and obj["sectors"]==16
        assert set(obj["sites"])=={s["code"] for s in AIRPORT_DATABASE.values()}
        return obj
    except (OSError,AssertionError,KeyError,ValueError,TypeError):return None
def profile(site):
    obj=load()
    if not obj:return None
    try:
        p=obj["sites"][site["code"]]
        if p["lat"]!=site["lat"] or p["lon"]!=site["lon"] or len(p["sectors"])!=16:return None
        return p
    except (KeyError,ValueError,TypeError):return None
def direction(p,deg):
    if p is None or not number(deg):return {}
    try:
        # Interpolate neighboring directional samples rather than making
        # cliff-like jumps at a fixed compass bearing. Require coverage in both.
        k=(deg%360)/22.5;i=int(k);f=k-i
        a,b=p["sectors"][i],p["sectors"][(i+1)%16]
        result={}
        for field,coverage,minimum in [("near_water","near_n",20),("far_water","far_n",16),
                 ("near_trees","near_n",20),("near_built","near_n",20),("near_wet","near_n",20),
                 ("near_open","near_n",20),("rise_p90_m","dem_n",10),("water_fetch_min_km","near_n",20)]:
            x,y=a.get(field),b.get(field)
            if not (number(x) and number(y) and a.get(coverage,0)>=minimum and b.get(coverage,0)>=minimum):continue
            if field in ("rise_p90_m","water_fetch_min_km"):
                if min(x,y)<0:continue
            elif min(x,y)<0 or max(x,y)>1:continue
            result[field]=(1-f)*x+f*y
        return result
    except (KeyError,TypeError,IndexError):return {}
