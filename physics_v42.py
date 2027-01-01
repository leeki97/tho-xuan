"""V4.2: named IFS visibility; separately sourced vertical cloud geometry.

No GFS member, legacy forecast, GFS boundary layer, or GFS profile enters
the visibility branch. Best Match non-visibility fields are original DATA,
but its model identity is not guaranteed. Cloud heights AGL of DATA grid;
threshold crossings are model estimates, not observed heights.
"""
from datetime import timedelta
from functools import lru_cache
from pathlib import Path
from math import exp, log, log1p
import json
from airport_physics import K,beta,ramp,FOG,solar_sine
from physics_v40 import (FT,HEAVY,packet,extra_at,supplementary_at,regimes,
                         rain,range_ft,geo_profile,direction,number)
from physics_v36 import lcl_m,geometry,genres_layer
from physics_v34 import CONVECTIVE,DRIZZLE,THUNDER
from physics_v41 import cloud_members,cloud_disagreement
from meteorology import parse_local_dt
VERSION="dubaosanbay-physics-v4.2"
def clamp(x,a,b):return max(a,min(b,x))

def features(x):
    d=x["d"];raw=d["member_m"].get("ecmwf_ifs")
    if not number(raw):return None
    rh=d["rh_raw_pct"];w=d["wind_raw_kmh"]/3.6
    gap=max(0,d["temperature_raw_c"]-d["dewpoint_raw_c"])
    amount=max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])
    a=[log(clamp(raw,100,10000)/10000),(rh-85)/15,clamp(gap,0,10)/5,
       clamp(w,0,12)/5,log1p(amount),x["lowcov"]/100,x["midcov"]/100,
       x["rh850"]/100,x["rh700"]/100,x["solar"],
       x["lowcov"]/100*rh/100*(1-min(1,w/5))]
    return a if all(number(v) for v in a) else None

def eligible(x):
    d=x["d"];raw=d["member_m"].get("ecmwf_ifs")
    return (number(raw) and raw>=1000 and x["weather"] not in FOG|HEAVY
            and max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])<8
            and features(x) is not None)

@lru_cache(maxsize=1)
def models():
    try:
        p=json.loads(Path(__file__).with_name("local_mos_v42.json").read_text())
        return p["sites"] if p.get("schema")==1 else {}
    except (OSError,ValueError,KeyError,TypeError):return {}

def adjust(x,m,v=None,*,uncapped=False):
    raw=x["d"]["member_m"]["ecmwf_ifs"]
    v=raw if v is None else v
    if m and eligible(x):
        a=features(x);c=m.get("coef",[])
        if len(a)==len(c) and all(number(z) for z in c) and number(m.get("intercept")):
            z=v*exp(clamp(m["intercept"]+sum(a*b for a,b in zip(a,c)),-log(2.5),log(2.5)))
            if not (v>=10000 and z>=10000):v=z
    # Preserve severe and low named-model signal. A proxy does not create
    # an unverified <1 km forecast, nor erase a raw <3 km warning.
    if raw<1000:return raw
    v=max(1000,v)
    # Only station-trained improvement with a ventilated/moisture-deficit
    # signature may revise 1–3 km upward; raw remains the low scenario.
    d=x["d"];gap=d["temperature_raw_c"]-d["dewpoint_raw_c"]
    amount=max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])
    w=d["wind_raw_kmh"]/3.6
    ventilated=(w>=3.5 and gap>=.8 and d["rh_raw_pct"]<=96 and amount<8) or (w>=1.5 and gap>=2 and amount<.35)
    if raw<3000 and not (m and eligible(x) and ventilated):v=min(v,2999)
    return v if uncapped else min(200000,v)

def physics_visibility(x,q,m=None,*,uncapped=False):
    d=x["d"];raw=d["member_m"]["ecmwf_ifs"]
    amount=max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])
    independent=max(q["rad"],q["drain"],q["sea"],q["deck"],q["shallow_mist"])
    b=0.
    v=raw
    if raw>=1000 and amount<.35 and x["weather"] not in FOG|HEAVY and independent>.25:
        b=(K/3000-K/10000)*independent**2
        v=K/(beta(raw)+b)
    a=adjust(x,m,v,uncapped=uncapped)
    if raw<1000 or x["weather"] in FOG|HEAVY or amount>=8:a=min(raw,a)
    # Saturated rainy low-visibility signal is not lifted by a statistical
    # correction. For fluent clear-air drizzle no automatic extinction.
    if raw<3000 and amount>=.3 and d["rh_raw_pct"]>=96 and d["wind_raw_kmh"]/3.6<3.5 and x["lowcov"]>=70:a=min(a,raw)
    # Independent aerosol/terrain/moisture stress scenario; no alternate
    # visibility member and no legacy low output.
    scenario=max(independent,q.get("aerosol_support") or 0.)
    low=raw
    if amount<.35 and raw>=1000 and scenario>.25:
        low=K/(beta(raw)+(K/2000-K/10000)*scenario**2)
    return int(a if uncapped else min(200000,a)),int(min(a,raw,low)),b

def row_features(r,s,t):
    return dict(d=r.physics_diagnostics,weather=r.weather_code,
                lowcov=r.cloud_cover_low,midcov=r.cloud_cover_mid,
                rh850=r.relative_humidity_850hPa,rh700=r.relative_humidity_700hPa,
                solar=solar_sine(t,s["lat"],s["lon"]))

def actual(r,ctx):
    pr=ctx.get("vertical_profile")
    if not pr:return [],False,set()
    e=pr["elevation"];d=r.physics_diagnostics
    lcl=lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])
    ls,complete=geometry(pr,e,lcl*FT,d["rh_raw_pct"])
    edges=(max(0,3000-e)*FT,max(0,8000-e)*FT)
    out=[];covered=set()
    ns=r.precipitation>=.3 and r.weather_code not in CONVECTIVE and r.cloud_cover_mid>=40 and r.cloud_cover_low>=50
    cb=r.weather_code in THUNDER or (r.showers>=.4 and r.cape>=600)
    for l in ls:
        first=l["first"];last=l["samples"][-1][0]
        br=l["base_range"] or (0,first)
        tr=l["top_range"] or (last,None)
        # The cloudy samples bound both intervals. Interpolation is shown
        # as a point only when adjacent levels meaningfully resolve it.
        b=l["base"];t=l["top"]
        if not number(b) or br[0]==0 or (br[1]-br[0])/FT>400:b=None
        if not number(t) or tr[1] is None or (tr[1]-tr[0])/FT>1000:t=None
        bands={i for i,(a,z) in enumerate(((0,edges[0]),(edges[0],edges[1]),(edges[1],float("inf"))))
               if first<z and last>=a}
        if not bands:continue
        covered|=bands
        # Only a resolved base or a sufficiently narrow bracket supports
        # a specific height-based genus. A broad interval does not.
        bname=b if b is not None else (br[0]+br[1])/2 if br[1]-br[0]<=800*FT else None
        name=genres_layer(r,l,bname,(),ns,cb) or ("Mây thấp?" if min(bands)==0 else "As/Ac?" if min(bands)==1 else "Ci/Cs/Cc?")
        out.append(dict(genus=name,base_ft=round(b) if number(b) else None,top_ft=round(t) if number(t) else None,
                        base_band_ft=range_ft(*br) if b is None else None,top_band_ft=range_ft(*tr) if t is None else None,
                        source="Hồ sơ DATA · "+pr["model"],band=sorted(bands),
                        base_bracket_ft=range_ft(*br),top_bracket_ft=range_ft(*tr),first_cloudy_ft=round(first),last_cloudy_ft=round(last)))
    return out,complete,covered

def fallback(r,ctx,q,i,site):
    d=r.physics_diagnostics;e=ctx.get("grid_elevation")
    if not number(e):lo=hi=None
    else:lo=max(0,3000-e)*FT;hi=max(0,8000-e)*FT
    lcl=lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])*FT
    bb=None;name=None;base=None;br=None
    if i==0:
        conv=r.weather_code in CONVECTIVE or r.showers>=.1 or (r.cape>=300 and r.vertical_velocity_700hPa>=.05)
        name="Cb?" if r.weather_code in THUNDER else "Cu con?" if conv and r.cape>=500 and r.showers>=.2 else "Cu?" if conv else "St/Sc?" if r.cloud_cover_low>=65 and d["rh_raw_pct"]>=85 else "Sc/Cu?"
        if lo is not None:
            if conv and lcl<lo and d["rh_raw_pct"]>=70:bb=range_ft(max(0,lcl-200*FT),min(lo,lcl+300*FT))
            elif (d["rh_raw_pct"]>=85 and r.cloud_cover_low>=45 and lcl<=min(lo,1200*FT) and
                  ((r.surface_pressure>865 and r.relative_humidity_850hPa>=75) or r.weather_code in DRIZZLE)
                  and not (r.weather_code in FOG and r.visibility_m<1000)):
                # Conditional surface-coupled LCL estimate. Only VVTX
                # retained sufficient local historical support for a point value;
                # elsewhere report the range, not an unverified exact base.
                bb=range_ft(max(0,lcl-200*FT),min(lo,lcl+400*FT))
                if site["code"]=="VVTX" and bb:
                    base=round(lcl);br=bb;bb=None
            elif d["rh_raw_pct"]>=85 and lcl<lo and max(q["deck"],q["rad"],q["sea"],q["drain"])>=.16:bb=range_ft(max(0,lcl-150*FT),min(lo,lcl+300*FT))
            else:bb=range_ft(0,lo)
    elif i==1:
        name="Ns?" if r.precipitation>=.3 and r.cloud_cover_low>=50 and r.weather_code not in CONVECTIVE else "As/Ac?"
        if lo is not None:bb=range_ft(lo,hi)
    else:
        name="Ci/Cs/Cc?"
        if hi is not None:bb=range_ft(hi,None)
    # Cover alone gives no resolved top or thickness; only a lower bound
    # from the possible base of that band (not an assumed genus depth).
    tb=range_ft(bb[0],None) if bb and bb[0]>0 else None
    return dict(genus=name,base_ft=base,top_ft=None,base_band_ft=bb,top_band_ft=tb,
                base_bracket_ft=br,source="LCL DATA · ước lượng" if base is not None else "Che phủ/nhiệt ẩm DATA; thiếu biên thẳng đứng",band=[i])

def clouds(r,ctx,q,site):
    d=r.physics_diagnostics
    r.estimated_cloud_base_ft=r.estimated_cloud_top_ft=r.estimated_ceiling_ft=r.ceiling_range_ft=None
    r.ceiling_risk="Chưa đánh giá";r.ceiling_note=""
    for k in ("cloud_base_band_ft","cloud_top_band_ft","low_deck_top_band_ft","marine_low_top_ft","marine_cloud_top_note","cloud_base_band_note","cloud_top_band_note"):d[k]=None
    layers,complete,covered=actual(r,ctx)
    expected={i for i,x in enumerate((r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)) if x>=10}
    pr=ctx.get("vertical_profile")
    if pr and pr.get("cover") is not None:expected|={i for i,x in enumerate(pr["cover"]) if x>=10}
    for i in sorted(expected-covered):layers.append(fallback(r,ctx,q,i,site))
    def bottom(l):
        b=l["base_ft"];bb=l["base_band_ft"]
        return (b if number(b) else bb[0] if bb else 0,min(l["band"]))
    layers.sort(key=bottom)
    if layers:
        low=layers[0];b=low["base_ft"];bb=low["base_band_ft"]
        if r.weather_code in FOG and r.visibility_m<1000:
            if number(b):bb=low.get("base_bracket_ft");b=None
            low["base_ft"]=b;low["base_band_ft"]=bb
            r.ceiling_risk="che khuất";r.ceiling_note="Sương che khuất, chưa xác định chân mây"
        r.estimated_cloud_base_ft=b;d["cloud_base_band_ft"]=bb if b is None else None
        if bb:d["cloud_base_band_note"]="Khoảng giới hạn từ DATA, không phải độ cao quan trắc."
        elif low.get("source","").startswith("LCL"):d["cloud_base_band_note"]="Ước lượng LCL, chưa phân giải hồ sơ mây."
        # A lower actual layer may be fully resolved even with an unknown
        # higher layer. Preserve it separately; highest top needs all layers.
        if 0 in low["band"] and low["source"].startswith("Hồ sơ"):
            d["low_deck_top_band_ft"]=low["top_band_ft"];d["marine_low_top_ft"]=low["top_ft"]
        tops=[]
        for l in layers:
            t=l["top_ft"];tb=l["top_band_ft"]
            if number(t):tops.append((t,t))
            elif tb:tops.append(tuple(tb))
        if complete and expected<=covered and all(number(l["top_ft"]) for l in layers):
            r.estimated_cloud_top_ft=max(l["top_ft"] for l in layers)
        elif tops:
            floor=max([a for a,b in tops]+([r.estimated_cloud_base_ft] if number(r.estimated_cloud_base_ft) else []))
            upper=max(b for a,b in tops) if complete and expected<=covered and len(tops)==len(layers) and all(b is not None for a,b in tops) else None
            d["cloud_top_band_ft"]=range_ft(floor,upper)
        d["cloud_top_band_note"]="Đỉnh cao nhất; chỉ khép khoảng khi có mẫu mây và mẫu quang phía trên."
        labels=list(dict.fromkeys(l["genus"] for l in layers));r.cloud_type_hint=" · ".join(labels)
    else:
        labels=[];r.cloud_type_hint="Quang mây" if max(r.cloud_cover,r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)<5 else "Mây chưa rõ tầng"
    d["cloud_v42_layers"]=d["cloud_v40_layers"]=d["cloud_v38_layers"]=layers
    if max(r.precipitation,r.rain,r.showers)>=.1 and not any(set(l["band"]) & {0,1} for l in layers):
        labels.append("Chưa rõ tầng mưa");r.cloud_type_hint=" · ".join(labels)
    d["cloud_genus_candidates"]=labels;d["v42_profile_model"]=pr.get("model") if pr else None
    d["v42_profile_complete"]=bool(complete and expected<=covered)
    # Existing dashboard/export use these compatibility diagnostics.
    d["cloud_v36_profile_available"]=bool(pr)
    d["cloud_v36_profile_model"]=pr.get("model") if pr else None
    d["cloud_v36_profile_complete"]=bool(complete)

def apply(rows,records,site,inputs,cycle,*,cloud_method=None,visibility_method=physics_visibility):
    p=geo_profile(site);pack=packet(inputs,site,cycle);prev=prevcloud=None
    for r,(_,members,ctx) in zip(rows,records,strict=True):
        d=r.physics_diagnostics;d["member_m"]={"ecmwf_ifs":members["ecmwf_ifs"]}
        t=parse_local_dt(r.forecast_time);ts=t.strftime("%Y-%m-%dT%H:%M")
        wind=ctx.get("raw_wind_dir",r.wind_direction_10m);geo=direction(p,wind)
        ctx["local_extra"]=extra_at(pack,site,ts,wind,geo)
        ctx["local_extra"].update(supplementary_at(inputs,site,ts,cycle))
        # Explicitly exclude any unattributed or GFS-sourced PBL/pressure
        # profile from the visibility branch. Cloud calculation is separate.
        vctx=dict(ctx);vctx.pop("cloud_profile",None)
        if (vctx.get("vertical_profile") or {}).get("model")!="ecmwf_ifs025":vctx.pop("vertical_profile",None)
        ex=dict(ctx["local_extra"])
        if ex.get("blh_source") not in ("ecmwf_ifs","ecmwf_ifs025"):
            for k in ("blh_m","blh_source","wind100_ms","wind100_deg"):ex.pop(k,None)
        vctx["local_extra"]=ex
        q,prev=regimes(r,vctx,site,p,prev)
        x=row_features(r,site,t);m=None
        if cycle and t.month in (12,1,2) and timedelta(0)<=t-cycle<=timedelta(hours=48):m=models().get(site["code"])
        v,low,b=visibility_method(x,q,m)
        r.visibility_m=v;r.visibility_raw=members["ecmwf_ifs"]
        r.vis_source="DUBAOSANBAY V4.2 · IFS + vi khí hậu"
        d.update(visibility_low_scenario_m=low,v42_visibility_source="ecmwf_ifs",v42_extinction_residual=b,
                 v42_local_mos_applied=bool(m and eligible(x)),v42_lower_member_retained=bool(low<3000<=v),v42_regimes={k:v for k,v in q.items() if k not in ("extra","geo","vertical")},
                 v42_dynamic=ex,v42_geo=geo,v42_visibility_profile_model=(vctx.get("vertical_profile") or {}).get("model"))
        # Reset pre-V4 cloud/rain outputs before geometry/type inference.
        qc,prevcloud=regimes(r,ctx,site,p,prevcloud)
        rain(r,qc);(cloud_method or clouds)(r,ctx,qc,site)
        cloud_disagreement(r,ctx,cloud_members(inputs,site,ts,cycle))
        d["version"]=VERSION
    return rows
