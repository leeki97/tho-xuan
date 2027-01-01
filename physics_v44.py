"""V4.4: corroborate marginal fog and delay unsupported rapid clearance."""
from collections import deque
from datetime import timedelta
from airport_physics import K, ramp, FOG
from local_geography import number
from meteorology import parse_local_dt
from physics_v42 import HEAVY, eligible, adjust
from physics_v421 import apply as base
from physics_v43 import visibility as original, haze

VERSION = "dubaosanbay-physics-v4.4"


def dry_check(inputs):
    """Only ICON temperature and dewpoint, never another visibility member."""
    p = inputs.get("extra") or {}
    if p.get("utc_offset_seconds") != 25200:
        return {}
    keys = ("temperature_2m_icon_global", "dew_point_2m_icon_global")
    if not all(p.get("hourly_units", {}).get(k) == "°C" for k in keys):
        return {}
    h = p.get("hourly", {})
    times, ts, tds = (h.get(k) for k in ("time", *keys))
    if not all(isinstance(a, list) for a in (times, ts, tds)):
        return {}
    if not len(times) == len(ts) == len(tds) or not all(isinstance(t,str) for t in times):
        return {}
    if len(set(times)) != len(times):
        return {}
    return {t: a-b for t,a,b in zip(times,ts,tds)
            if number(a) and number(b) and -75 <= b <= a <= 65}


def revise(x, q, v, gap2, history, m=None, residual=0.):
    d = x["d"]
    raw = d["member_m"]["ecmwf_ifs"]
    gap = d["temperature_raw_c"] - d["dewpoint_raw_c"]
    wind = d["wind_raw_kmh"] / 3.6
    cover = x["lowcov"]
    wet = q["amount"] >= .35 or x["weather"] in FOG | HEAVY | {56,57,66,67}
    if min(v,raw) < 1000 or wet:
        return v, "protected"
    # The fitted MOS and shallow_mist both use RH, cloud and wind.
    # Shrink overlapping night-time extinction when there is no strong
    # saturation or independently supported radiation/sea/drainage fog.
    if (m and eligible(x) and residual > 0 and raw >= 3000
            and q["shallow_mist"] > max(q["rad"], q["drain"], q["sea"], q["deck"])
            and adjust(x,m,raw,uncapped=True) < raw):
        overlap = .5 * (1-ramp(x["solar"],-.1,.1)) * ramp(gap,.5,2.)
        # Reduce the correction in stagnant air where mist can persist.
        overlap *= ramp(wind,0.,1.2)
        if overlap > 0:
            physical = K/(K/raw + residual*(1-overlap))
            candidate = adjust(x,m,physical,uncapped=True)
            revised, _ = haze(candidate,x["weather"],d["rh_raw_pct"],q)
            return max(v,int(revised)), "overlap"
    # A shallow, clear humid layer alone is weak evidence of surface fog.
    # Remove only part of the extra extinction, never the CAMS signal.
    if raw >= 3000 and v < raw and cover < 60 and q["amount"] == 0:
        weight = (1-ramp(cover,20,60)) * (1-max(q["drain"],q["sea"]))
        if gap2 is not None:
            weight *= .5+.5*ramp(gap2,.5,2.)
        else:
            weight *= .5
        clean, _ = haze(raw, x["weather"], d["rh_raw_pct"], q)
        if clean > v and weight > 0:
            return round(1/((1-weight)/v+weight/clean)), "weak_fog"
    # Cross-model dryness is corroboration, not a second visibility.
    # Limit the change when the station is sheltered or a wet deck persists.
    if (1000 <= raw < 3000 and v < 5000 and gap2 is not None
            and q["amount"] < .2 and cover < 80):
        dry = ramp(gap2,.7,2.) * max(ramp(gap,.3,1.2),ramp(wind,1.,3.))
        dry *= (1-.6*(q["obstruction"] or 0)) * (1-ramp(q["amount"],0,.2))
        if dry > 0:
            candidate = v + dry*(5000-v)
            revised, _ = haze(candidate,x["weather"],d["rh_raw_pct"],q)
            return max(v,round(revised)), "dry_support"
    # Use only adjacent earlier hours from this same forecast. Optical
    # persistence after sustained low visibility under a continuous deck.
    if (len(history)==2 and v>=3000 and cover>=80 and gap<=3
            and wind<3 and q["amount"]<.2 and d["rh_raw_pct"]>=80
            and all(c>=80 and 0<r<3000 and a<.2 for r,c,a in history)):
        # Carry partial extinction, without perpetuating revised values.
        w = .6*(1-ramp(wind,2,3))*(1-ramp(gap,2.5,3))
        inverse = sum(1/max(1000,r) for r,_,_ in history)/2
        return min(v,round(1/((1-w)/v+w*inverse))), "slow_clearance"
    return v, "unchanged"


def apply(rows, records, site, inputs, cycle, *, height_transfer=None):
    gaps = dry_check(inputs)
    entries = iter(zip(rows, records, strict=True))
    history = deque(maxlen=2)
    previous = None

    def visibility(x,q,m):
        nonlocal previous
        row,record = next(entries)
        t = parse_local_dt(row.forecast_time)
        if previous is None or t-previous != timedelta(hours=1):
            history.clear()
        previous = t
        gap = gaps.get(t.strftime("%Y-%m-%dT%H:%M"))
        v,low,b = original(x,q,m)
        result,reason = revise(x,q,v,gap,history,m,b)
        d = x["d"]
        history.append((d["member_m"]["ecmwf_ifs"],x["lowcov"],q["amount"]))
        d["v44_visibility"] = dict(before_m=v,method=reason,icon_gap_c=gap)
        low = min(low,v,result)
        if height_transfer:
            result,low = height_transfer(x,q,result,low,row,record)
        return result,low,b

    rows = base(rows,records,site,inputs,cycle,visibility_method=visibility)
    for r in rows:
        r.physics_diagnostics["version"] = VERSION
        r.vis_source = "DUBAOSANBAY V4.4 · IFS + vi khí hậu"
    return rows
