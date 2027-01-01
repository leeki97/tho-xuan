"""Experimental near-surface transfer of horizontal visibility. SI except hPa, C."""
from math import exp, log1p
from statistics import median
from airport_physics import ramp, FOG
from local_geography import profile, number
from physics_v42 import HEAVY
from physics_v44 import apply as previous

VERSION = "dubaosanbay-physics-v4.5"
G, RD = 9.80665, 287.05
TARGET = 2.5


def saturation(t):
    return 6.112 * exp(17.67*t/(t+243.5))


def surface(p, q, marine):
    """Use the local upwind sector, or all valid sectors in calm air."""
    def fraction(key):
        value = q["geo"].get(key)
        if number(value):
            return value
        samples = [s[key] for s in p["sectors"] if s.get("near_n",0)>=20
                   and number(s.get(key)) and 0<=s[key]<=1]
        return median(samples) if len(samples)>=8 else None

    water, trees, built = map(fraction, ("near_water","near_trees","near_built"))
    if marine:
        return .0002
    if None in (water, trees, built):
        return None
    # Effective scalar roughness lengths (m), sensitivity parameters.
    return .0002*water + .01*(1-water) + .04*min(1.,trees+built)


def layer(t, td, ps, ts, z0, mixing, z=TARGET, *, lapse=None):
    """Constant mixing ratio and a damped log temperature profile above 2 m."""
    e2 = saturation(td)
    tv = (t+273.15)/(1-.378*e2/ps)
    scale = RD*tv/G
    def at(h):
        # ps is local grid pressure, already representative of terrain height.
        ph = ps*exp(-h/scale)
        if lapse is not None:
            temp = t + lapse*(h-2)
        else:
            temp = t + (t-ts)*(1-mixing)*log1p((h-2)/(2+z0))/log1p(2/z0)
        rh = e2*exp(-(h-2)/scale)/saturation(temp)
        return rh,ph
    r10,_ = at(10.)
    rz,pz = at(z)
    return r10,rz,pz


def growth(rh):
    # Approximate hygroscopic cross section below activation, not fog LWC.
    return (1+.3*rh/(1-rh))**(2/3)


def marine_lapse(ctx,q,t,wind):
    """Weak-gradient fallback only within a ventilated marine mixed layer."""
    pr = ctx.get("vertical_profile") or {}
    depth = q["extra"].get("blh_m")
    if (wind < 5.5 or pr.get("model") != "ecmwf_ifs025" or not number(depth)
            or not number(pr.get("elevation")) or not number(pr.get("surface"))):
        return None
    levels = []
    for pressure,(z,cloud,temp,rh) in pr["samples"].items():
        if pressure >= pr["surface"] or not number(z) or not number(temp):
            continue
        h = z-pr["elevation"]
        if 10 <= h <= min(150,depth):
            levels.append((h,(temp-t)/(h-2)))
    if levels:
        slope = min(levels)[1]
        if -.015 <= slope <= .005:
            return slope
    return None


def transfer(x,q,v,low,row,record,p,marine):
    sources,members,ctx = record
    raw = members["ecmwf_ifs"]
    d = x["d"]
    ground = ctx.get("grid_elevation")
    diag = dict(before_m=v, ground_msl_m=ground, target_agl_m=TARGET,
                target_msl_m=None if ground is None else ground+TARGET,
                method="missing", delta_m=0)
    d["v45_height"] = diag
    if not p or ground is None or sources.get("surface_pressure")!="Best Match":
        return v,low
    ts = q["extra"].get("sst_c") if marine else ctx.get("skin")
    z0 = surface(p,q,marine)
    t,td = d["temperature_raw_c"],d["dewpoint_raw_c"]
    ps = row.surface_pressure
    lapse = None
    if marine and ts is None:
        lapse = marine_lapse(ctx,q,t,d["wind_raw_kmh"]/3.6)
    if (z0 is None or td>t or (lapse is None and (not number(ts) or abs(t-ts)>20))
            or any(sources.get(k)!="Best Match" for k in ("temperature_2m","dew_point_2m"))):
        return v,low
    # Reject an inconsistent MSL/grid pair instead of applying a second lapse correction.
    if not 830 <= ps*exp(G*ground/(RD*(t+273.15))) <= 1120:
        diag["method"]="height_mismatch"
        return v,low
    r10,rz,pz = layer(t,td,ps,ts,z0,q["mixing"],lapse=lapse)
    diag.update(rh10_pct=100*r10,rh25_pct=100*rz,pressure25_hpa=pz,
                z0_m=z0,thermal_source="ifs_layer" if lapse is not None else "sst" if marine else "soil_0cm")
    if (min(raw,v)<1000 or max(r10,rz)>=.98 or t<=0 or x["weather"] in FOG|HEAVY
            or q["amount"]>=.2):
        diag["method"]="unresolved"
        return v,low
    # Only part of total extinction is hygroscopic. Apply the difference
    # across heights, not a second absolute aerosol or fog correction.
    fraction = .25 * ramp(d["rh_raw_pct"],55,85) * (1-ramp(q["amount"],0,.2))
    ratio = 1 + fraction*(growth(rz)/growth(r10)-1)
    diag.update(method="profile",beta_ratio=ratio,ifs_25_m=round(raw/ratio))
    # Preserve the previously diagnosed non-hygroscopic extinction. Never
    # subtract more than the hygroscopic share of the weaker optical signal.
    result = round(v/(1+(ratio-1)*min(1.,v/raw)))
    diag["estimate_m"]=result
    # A proxy gradient alone cannot validate a change of alert category.
    # Expose the actual candidate independently, without clamping it.
    if any(result < limit <= v for limit in (1000,3000)):
        diag["method"]="scenario"
        return v,min(low,result)
    if min(v,raw)<3000 and result>v:
        result=v
        diag["method"]="protected"
    diag["delta_m"]=result-v
    return result,min(low,result)


def apply(rows,records,site,inputs,cycle):
    p = profile(site)
    marine = site.get("group") in ("Hoàng Sa","Trường Sa")
    def change(x,q,v,low,row,record):
        return transfer(x,q,v,low,row,record,p,marine)
    rows = previous(rows,records,site,inputs,cycle,height_transfer=change)
    for r in rows:
        r.physics_diagnostics["version"] = VERSION
        r.vis_source = "DUBAOSANBAY V4.5 · IFS 10 m + vi khí hậu"
    return rows
