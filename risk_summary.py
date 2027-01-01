"""Threshold screening (not operational flight-category guidance)."""
from datetime import timedelta
from meteorology import parse_local_dt

def select_hours(rows, now, horizon):
    start=now.replace(minute=0,second=0,microsecond=0)
    end=start+timedelta(hours=horizon)
    return [r for r in rows if start<=parse_local_dt(r.forecast_time)<end]

def low_scenario(r):
    return (r.physics_diagnostics or {}).get("visibility_low_scenario_m",r.visibility_m)

def ceiling_possible(r):
    if r.ceiling_range_ft and r.ceiling_range_ft[0] is not None:
        return r.ceiling_range_ft[0]
    candidate=(r.physics_diagnostics or {}).get("low_deck_ceiling_candidate_ft")
    if ((r.physics_diagnostics or {}).get("marine_physics") or (r.physics_diagnostics or {}).get("cloud_physics_v34")) and candidate is not None:return candidate
    return r.estimated_ceiling_ft

def risks(r):
    v=r.visibility_m; low=low_scenario(r); c=r.estimated_ceiling_ft; cl=ceiling_possible(r)
    out=[]
    if v is not None and v<1000: out.append("Tầm nhìn <1.000 m")
    elif v is not None and v<3000: out.append("Tầm nhìn <3.000 m")
    if low is not None and low<1000 and (v is None or v>=1000): out.append("Nguy cơ giảm tầm nhìn <1.000 m")
    elif low is not None and low<3000 and (v is None or v>=3000): out.append("Nguy cơ giảm tầm nhìn <3.000 m")
    if c is not None and c<500: out.append("Trần mây <500 ft")
    elif c is not None and c<1000: out.append("Trần mây <1.000 ft")
    elif cl is not None and cl<1000: out.append("Kịch bản trần <1.000 ft")
    if c is None and ("che khuất" in str(r.ceiling_note).lower() or "mù" in str(r.ceiling_note).lower()): out.append("Có thể che khuất bầu trời")
    return out

def windows(rows):
    active={}; out=[]
    for r in rows:
        dt=parse_local_dt(r.forecast_time)
        for label in risks(r):
            if label in active and dt-active[label][1]==timedelta(hours=1):
                active[label][1]=dt
            else:
                if label in active: out.append((label,*active[label]))
                active[label]=[dt,dt]
    out.extend((label,*times) for label,times in active.items())
    return sorted(out,key=lambda it:(it[1],it[0]))

def summarize(rows):
    v=[r.visibility_m for r in rows if r.visibility_m is not None]
    vs=[low_scenario(r) for r in rows if low_scenario(r) is not None]
    c=[r.estimated_ceiling_ft for r in rows if r.estimated_ceiling_ft is not None]
    cl=[ceiling_possible(r) for r in rows if ceiling_possible(r) is not None]
    flags=windows(rows)
    severe=any(x<1000 for x in v) or any(x<500 for x in c)
    risk=any(x<3000 for x in v) or any(x<1000 for x in c)
    watch=bool(flags)
    return dict(vis=min(v,default=None),low=min(vs,default=None),ceiling=min(c,default=None),
        ceiling_low=min(cl,default=None),known_ceiling=len(c),windows=flags,
        rank=3 if severe else 2 if risk else 1 if watch else 0)

