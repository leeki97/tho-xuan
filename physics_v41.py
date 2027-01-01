"""Research candidate: constrained local MOS and independent cloud evidence.

Only aggregated offline coefficients, original DATA and local geographic
physics are used at inference. No live METAR lookup. Screening thresholds
remain on the V4.0 class; newly detected regimes are research watch flags,
not new numerical below-minimum forecasts.
"""
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from math import exp, log, log1p, isfinite
import json
from meteorology import parse_local_dt
from physics_v40 import FOG,HEAVY,FT,val,same_grid,range_ft
from local_geography import number
VERSION="dubaosanbay-physics-v4.1"
def clamp(x,lo,hi):return max(lo,min(hi,x))
def features(x,use_gfs=True):
    d=x["d"];q=d["v40_regimes"];members=d["member_m"]
    w=d["wind_raw_kmh"]/3.6;rh=d["rh_raw_pct"];gap=max(0,d["temperature_raw_c"]-d["dewpoint_raw_c"])
    v=clamp(x["vis"],100,10000);raw=clamp(x["raw"],100,10000)
    g=members.get("gfs_global")
    # Without the independent second member do not apply this trained MOS.
    if use_gfs and not number(g):return None
    a=[log(v/10000),log(raw/10000),log(clamp(g,100,24000)/10000) if use_gfs else 0.0,(rh-85)/15,clamp(gap,0,10)/5,
       clamp(w,0,12)/5,log1p(q["amount"]),x["lowcov"]/100,x["midcov"]/100,x["rh850"]/100,x["rh700"]/100,
       q["solar"],q["mixing"],q["shallow_mist"],max(q["rad"],q["drain"],q["deck"],q["sea"]),
       x["lowcov"]/100*(rh/100)*(1-min(1,w/5))]
    if not use_gfs:a.pop(2)
    return a if all(number(z) for z in a) else None
def eligible(x,use_gfs=True):
    return x["vis"]>=1000 and x["raw"]>=1000 and x["weather"] not in FOG|HEAVY and x["d"]["v40_regimes"]["amount"]<3 and features(x,use_gfs) is not None
@lru_cache(maxsize=1)
def models():
    try:
        p=json.loads(Path(__file__).with_name("local_mos_v41.json").read_text())
        return p["sites"] if p.get("schema")==1 else {}
    except (OSError,ValueError,KeyError,TypeError):return {}
def adjust(x,model):
    v=x["vis"]
    if not model or not eligible(x,model.get("use_gfs",True)):return v
    feat=features(x,model.get("use_gfs",True));w=model.get("coef",[])
    if len(w)!=len(feat) or not all(number(z) for z in w) or not number(model.get("intercept")):return v
    # Correction limited in magnitude and preserves threshold class until
    # temporal/prospective verification can support changing that class.
    z=v*exp(clamp(model["intercept"]+sum(a*b for a,b in zip(w,feat)), -log(2.5),log(2.5)))
    z=max(1000,min(200000,z))
    if v>=10000 and z>=10000:return v
    if v<3000:z=min(z,2999)
    else:z=max(z,3000)
    return round(z)
def watches(x):
    d=x["d"];q=d["v40_regimes"];w=d["wind_raw_kmh"]/3.6
    if x["pressure"]<=865:return ()
    a=[]
    # Physically plausible shallow saturated layer aloft capped by dry air;
    # model surface may be drier than runway. This is not a fog probability.
    if x["lowcov"]>=80 and x["rh850"]>=85 and x["rh700"]<=45 and w<=2 and q["amount"]<.5:
        a.append("Lớp ẩm nông, gió yếu")
    # Rain / extinction disagreement: do not infer poor visibility solely
    # from precipitation or substitute one member as observation.
    m=d["member_m"];ifs=m.get("ecmwf_ifs");gfs=m.get("gfs_global")
    if x["lowcov"]>=50 and x["rh850"]>=90 and x["rh700"]<=30 and .3<=q["amount"]<3 and number(ifs) and number(gfs) and gfs>2*max(1,ifs):
        a.append("Mưa tầng thấp, IFS–GFS phân kỳ")
    return tuple(a)
def row_features(r):
    return dict(d=r.physics_diagnostics,vis=r.visibility_m,raw=r.visibility_raw,weather=r.weather_code,
      lowcov=r.cloud_cover_low,midcov=r.cloud_cover_mid,rh850=r.relative_humidity_850hPa,rh700=r.relative_humidity_700hPa,pressure=r.surface_pressure)
def unresolved_cloud_labels(r,ctx):
    """Known layer cover is not unknown type merely because AGL datum is missing."""
    if number(ctx.get("grid_elevation")):return
    d=r.physics_diagnostics;layers=d.get("cloud_v40_layers",[])
    bands={i for l in layers for i in l.get("band",[])}
    added=False
    for i,cover,label in ((1,r.cloud_cover_mid,"As/Ac?"),(2,r.cloud_cover_high,"Ci/Cs/Cc?")):
        if cover>=10 and i not in bands:
            layers.append(dict(genus=label,base_ft=None,top_ft=None,base_band_ft=None,top_band_ft=None,source="Che phủ DATA; thiếu mốc cao độ",band=[i]))
            added=True
    if not added:return
    # Keep lowest supported geometry, but no exact highest top with
    # unresolved upper layers. Preserve known lower bound if available.
    top=r.estimated_cloud_top_ft;band=d.get("cloud_top_band_ft")
    floor=top if number(top) else band[0] if band else None
    r.estimated_cloud_top_ft=None
    d["cloud_top_band_ft"]=range_ft(floor,None) if number(floor) else None
    d["cloud_top_band_note"]="Có lớp trên từ DATA; chưa biết mốc AGL/đỉnh"
    d["cloud_v40_layers"]=d["cloud_v38_layers"]=layers
    labels=list(dict.fromkeys(l["genus"] for l in layers))
    d["cloud_genus_candidates"]=labels;r.cloud_type_hint=" · ".join(labels)
def fog_base(r,ctx):
    """FG is obscuration, not proof cloud base is below 500 m."""
    if r.weather_code not in FOG or r.visibility_m>=1000:return
    d=r.physics_diagnostics;layers=d.get("cloud_v40_layers") or []
    d["v41_fog_obscuration"]=True
    if not layers or 0 not in layers[0].get("band",[]):return
    low=layers[0]
    if low.get("source")=="Hồ sơ DATA":
        bracket=low.get("base_bracket_ft") or low.get("base_band_ft")
        if bracket and len(bracket)==2:bound=range_ft(*bracket)
        elif number(low.get("base_ft")):bound=range_ft(low["base_ft"],low["base_ft"])
        else:return
    else:
        e=ctx.get("grid_elevation")
        if not number(e) or e>=3000:return
        bound=range_ft(0,max(0,3000-e)*FT)
        low["top_ft"]=None;low["top_band_ft"]=range_ft(0,None)
        # Highest top also cannot be closed with a newly unresolved layer.
        if r.estimated_cloud_top_ft is None:
            top=d.get("cloud_top_band_ft")
            if top:d["cloud_top_band_ft"]=range_ft(top[0],None)
    low["base_ft"]=None;low["base_band_ft"]=bound
    r.estimated_cloud_base_ft=None
    d["cloud_base_band_ft"]=bound
    d["cloud_base_band_note"]="Sương mù che khuất; chân mây riêng chưa phân giải từ DATA"
def cloud_members(inputs,site,t,cycle):
    from datetime import datetime
    out={}
    p=inputs.get("microclimate_v40")
    if not isinstance(p,dict) or p.get("schema")!=1 or p.get("site")!=site["code"] or cycle is None:return out
    for key,model in (("cloud_ifs","ecmwf_ifs"),("cloud_gfs","gfs_global")):
        try:
            row=p[key];f=datetime.fromisoformat(row["fetched_at"]);raw=row["data"]
            if row["source_model"]!=model or not f.tzinfo or not cycle-timedelta(hours=9)<=f<=cycle+timedelta(hours=24) or not same_grid(raw,site,.5):continue
            vals=[val(raw,"cloud_cover_"+k,t,"%",0,100) for k in ("low","mid","high")]
            if all(number(z) for z in vals) and number(raw.get("elevation")):out[model]={"cover":vals,"elevation":raw["elevation"]}
        except (KeyError,TypeError,ValueError,AttributeError):pass
    return out
def cloud_disagreement(r,ctx,members):
    # Show competing model evidence, do not turn a % cloud-cover into an
    # invented cloud-base point. Require a strong alternative low layer.
    d=r.physics_diagnostics;d["v41_cloud_members"]=members
    if r.cloud_cover_low>=10:return
    alt=[(k,v) for k,v in members.items() if v["cover"][0]>=40 and v["elevation"]<3000]
    if not alt:return
    # Store the candidate separate from primary vertical geometry.
    d["v41_low_cloud_alt"]={"models":[k for k,v in alt],"base_band_ft":range_ft(0,max(3000-v["elevation"] for k,v in alt)*FT)}
def apply(rows,records,site,inputs,cycle):
    for r,(_,members,ctx) in zip(rows,records,strict=True):
        d=r.physics_diagnostics;x=row_features(r);t=parse_local_dt(r.forecast_time)
        d["v41_local_mos_applied"]=False
        # All paired samples were cool-season short-range; no extrapolation
        # into days 3–10 or other seasons. Use only station's own coefficients.
        m=models().get(site["code"])
        if m and cycle and t.month in (12,1,2) and timedelta(0)<=t-cycle<=timedelta(hours=48) and eligible(x,m.get("use_gfs",True)):
            v=adjust(x,m);r.visibility_m=v
            d["v41_local_mos_applied"]=v!=x["vis"];d["v41_vis_before_m"]=x["vis"]
            d["visibility_low_scenario_m"]=min(v,d["visibility_low_scenario_m"])
            if v!=x["vis"]:r.vis_source="DUBAOSANBAY V4.1 · hiệu chỉnh địa phương thử nghiệm"
        d["v41_watch"]=list(watches(x))
        unresolved_cloud_labels(r,ctx)
        fog_base(r,ctx)
        cloud_disagreement(r,ctx,cloud_members(inputs,site,t.strftime("%Y-%m-%dT%H:%M"),cycle))
        d["version"]=VERSION
    return rows
