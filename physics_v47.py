"""Near-surface extinction budget. SI except pressure (hPa), T (C), PM (ug/m3).
Partition weights, saturation width and vertical scales are hypotheses.
No second visibility member and no observed fog water are assumed.
"""
from math import exp, hypot
from airport_physics import K, FOG, ramp
from local_geography import profile
from physics_v44 import apply as base
from physics_v45 import transfer
from physics_v46 import probabilities
from meteorology import parse_local_dt

VERSION = "dubaosanbay-physics-v4.7"


def wet_area(rh):
    # Approximate kappa growth in area, regularized near activation.
    return (1 + .3*min(rh,1)/hypot(max(0,1-rh),.035))**(2/3)


def estimate(h,q,weather,trapped,t,raw):
    v=h["before_m"]
    if "rh10_pct" not in h or min(raw,v)<=0 or t<=0 or weather in (56,57,66,67,71,73,75,77,85,86):
        return None
    a,b=h["rh10_pct"]/100,h["rh25_pct"]/100
    # Allocate the existing extinction, do not add CAMS absolute extinction twice.
    beta=K/v
    air=min(beta,1.2e-5*(h["pressure25_hpa"]/1013.25)*288.15/(273.15+t))
    rain=min(beta-air,3.6e-4*q["amount"]**.67)
    free=beta-air-rain
    support=max(q["rad"],q["drain"],q["sea"],q["deck"])
    mist=max(support,float(weather in FOG),1-ramp(raw,1000,5000))
    fog=free*mist*ramp(max(a,b),.90,.99)
    residual=free-fog
    ex=q["extra"]
    fine,total=ex.get("pm2_5_ugm3"),ex.get("pm10_ugm3")
    measured=ex.get("aerosol_source")=="cams_global" and (fine is not None or total is not None)
    if measured:
        dry=(3*(fine or 0)+.6*max(0,(total or 0)-(fine or 0)))*1e-6
        aerosol=min(residual,dry*wet_area(a))
    else:
        # Humidity response only. No inferred PM concentration gradient.
        aerosol=residual*ramp(a,.55,.90)*(1-mist)
    depth=ex.get("blh_m")
    stagnant=trapped*max(q["obstruction"] or 0,q["drain"],1-q["mixing"])
    dust_ratio=exp(7.5*stagnant/max(40,depth)) if measured and depth else 1.
    # Treat near-saturation response as a proxy for changing fog water,
    # holding effective droplet radius fixed. No new fog from RH alone.
    fog_ratio=exp((ramp(b,.92,1.)-ramp(a,.92,1.))*
                  (1-q["mixing"])*max(trapped,support,float(weather in FOG)))
    dry10=aerosol/wet_area(a)
    dry25=dry10*dust_ratio
    fixed=residual-aerosol
    beta25=air+rain+fixed+dry25*wet_area(b)+fog*fog_ratio
    result=round(K/beta25)
    h.update(method="budget",estimate_m=result,transfer_delta_m=result-v,
             beta_ratio=beta25/beta,pm_profile=measured,
             # per metre, order: molecules, rain, dry particles, water uptake,
             # fog droplets, unresolved background. First level is local 10 m.
             extinction10=[air,rain,dry10,aerosol-dry10,fog,fixed],
             extinction25=[air,rain,dry25,dry25*(wet_area(b)-1),fog*fog_ratio,fixed])
    return result


def apply(rows,records,site,inputs,cycle):
    p=profile(site)
    marine=site.get("group") in ("Hoàng Sa","Trường Sa")
    def change(x,q,v,low,row,record):
        main=transfer(x,q,v,low,row,record,p,marine)
        d=x["d"]
        h=d["v45_height"]
        raw=d["member_m"]["ecmwf_ifs"]
        # Retain the verified production path. Replace only the experimental
        # profile and record its reference separately from unadjusted IFS.
        h["main_method"]=h["method"]
        for key in ("estimate_m","beta_ratio","ifs_25_m"):
            h.pop(key,None)
        result=estimate(h,q,x["weather"],d["v43_haze"]["trapped"],d["temperature_raw_c"],raw)
        if result is None:
            if "rh10_pct" in h:
                h["method"]="unresolved"
        return main
    rows=base(rows,records,site,inputs,cycle,height_transfer=change)
    for r in rows:
        p3,p1=probabilities(site["code"],parse_local_dt(r.forecast_time).hour,
                            r.visibility_m,r.cloud_cover_low,max(r.rain,r.showers,r.precipitation))
        r.physics_diagnostics.update(version=VERSION,vis_p3000_pct=p3,vis_p1000_pct=p1)
        r.vis_source="DUBAOSANBAY V4.7 · IFS + vi khí hậu"
    return rows
