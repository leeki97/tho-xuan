"""V4.0 candidate: evidence-conditioned local micrometeorology.

Primary visibility starts from original NWP, not legacy site multipliers.
Directional geographic samples and same-hour original DATA are optional,
never imputed as observed by the system. No operational MOS/probability claim.
All numeric thresholds are bounded research hypotheses requiring holdout
evaluation. Rain accumulations remain raw.
"""
from datetime import datetime,timedelta
from math import exp,log,sqrt
from statistics import median
from airport_physics import K,beta,ramp,clip,solar_sine,FOG
from physics_v33 import FT
from physics_v34 import RAIN_CODES,DRIZZLE,THUNDER,CONVECTIVE
from physics_v36 import lcl_m,geometry,genres_layer
from physics_v38 import components,envelope,refine_name
from meteorology import parse_local_dt
from local_geography import profile as geo_profile,direction,number
VERSION="dubaosanbay-physics-v4.0"
NOMINAL_FT=1/.3048
HEAVY={65,67,82,95,96,99}
def angle(a,b):return abs((a-b+180)%360-180)
def val(p,k,t,u,a,b):
    try:
        if p["utc_offset_seconds"]!=25200 or p["hourly_units"][k]!=u:return None
        i=p["hourly"]["time"].index(t)
        x=p["hourly"][k][i]
        return x if number(x) and a<=x<=b else None
    except (KeyError,ValueError,TypeError,IndexError,AttributeError):return None
def packet(inputs,site,cycle):
    p=inputs.get("coastal_v39")
    if not p:return None
    try:
        if p["schema"]!=1 or p["site"]!=site["code"]:return None
        fetched=datetime.fromisoformat(p["fetched_at"])
        if fetched.tzinfo is None:return None
        if cycle and not cycle-timedelta(hours=9)<=fetched<=cycle+timedelta(hours=24):return None
        return p
    except (TypeError,ValueError,KeyError):return None
def same_grid(p,site,tolerance):
    return all(number(p.get(k)) for k in ("latitude","longitude")) and abs(p["latitude"]-site["lat"])<=tolerance and abs(p["longitude"]-site["lon"])<=tolerance
def extra_at(p,site,t,wind,geo):
    out={}
    if not p:return out
    raw=p.get("boundary")
    if isinstance(raw,dict) and same_grid(raw,site,.5):
        for k,u,a,b,dest in (("boundary_layer_height","m",0,6000,"blh_m"),("wind_speed_100m","m/s",0,80,"wind100_ms"),("wind_direction_100m","°",0,360,"wind100_deg")):
            v=val(raw,k,t,u,a,b)
            if v is not None:out[dest]=v
        if "blh_m" in out:out["blh_source"]=raw.get("_source_model","named DATA")
    # SST only when direction has measured water evidence, or a representative
    # offshore coordinate has actual SST in the sampled grid. Not a land proxy.
    offshore=site.get("group") in ("Hoàng Sa","Trường Sa")
    if max(geo.get("near_water",0),geo.get("far_water",0))<.45 and not offshore:return out
    candidates=[]
    for item in p.get("sst",[]):
        raw=item.get("data",{});bearing=item.get("bearing")
        if not number(bearing) or not same_grid(raw,site,.85):continue
        dist=0 if offshore else angle(wind,bearing)
        x=val(raw,"sea_surface_temperature",t,"°C",-3,40)
        if x is not None and dist<=90:candidates.append((dist,x))
    if candidates:
        distance,sst=min(candidates);out.update(sst_c=sst,sst_direction_difference=distance)
    return out
def supplementary_at(inputs,site,t,cycle):
    out={};p=inputs.get("microclimate_v40")
    if not isinstance(p,dict) or p.get("schema")!=1 or p.get("site")!=site["code"]:return out
    for key,models in (("pbl",{"ecmwf_ifs","gfs_global"}),("aerosol",{"cams_global"})):
        try:
            item=p[key];model=item["source_model"];f=datetime.fromisoformat(item["fetched_at"])
            if model not in models or f.tzinfo is None or cycle and not cycle-timedelta(hours=9)<=f<=cycle+timedelta(hours=24):continue
            raw=item["data"]
            if not same_grid(raw,site,.5):continue
            if key=="pbl":
                x=val(raw,"boundary_layer_height",t,"m",0,6000)
                if number(x):out.update(blh_m=x,blh_source=model)
            else:
                for field,high in (("pm2_5",3000),("pm10",5000)):
                    unit=raw.get("hourly_units",{}).get(field)
                    if unit not in ("μg/m³","µg/m³"):continue
                    x=val(raw,field,t,unit,0,high)
                    if number(x):out[field+"_ugm3"]=x
                if "pm2_5_ugm3" in out or "pm10_ugm3" in out:out["aerosol_source"]=model
        except (KeyError,ValueError,TypeError,AttributeError):continue
    return out
def vertical_context(ctx,temperature):
    """Actual profile temperatures above the surface; no 850-hPa shortcut."""
    q=ctx.get("vertical_profile")
    if not q:return {}
    e=q["elevation"];sp=q["surface"]
    samples=[]
    for pressure,(z,c,t,rh) in q["samples"].items():
        if pressure>=sp or z<=e or not all(number(v) for v in (z,t,rh)):continue
        h=z-e
        if h<=1600:samples.append((h,t,rh,c))
    samples.sort()
    if not samples:return {}
    inv=[]
    if samples[0][0]<=700:
        inv.append((samples[0][1]-temperature,samples[0][0]))
    for a,b in zip(samples,samples[1:]):
        if b[0]-a[0]<=800:inv.append((b[1]-a[1],b[0]))
    out={"profile_nearest_m":samples[0][0],"profile_near_rh":samples[0][2]}
    if inv:
        v,h=max(inv)
        if v>=.2:out.update(inversion_c=v,inversion_height_m=h)
    return out
def regimes(r,ctx,site,p,prev):
    d=r.physics_diagnostics
    t=parse_local_dt(r.forecast_time);temperature=d["temperature_raw_c"];td=d["dewpoint_raw_c"];rh=d["rh_raw_pct"];gap=max(0,temperature-td)
    w=d["wind_raw_kmh"]/3.6;wind=ctx.get("raw_wind_dir",r.wind_direction_10m)
    geo=direction(p,wind) if w>=.25 else {}
    # Calm: bowl context uses all adequately sampled directions, not arbitrary wind.
    all_rises=[s.get("rise_p90_m") for s in (p or {}).get("sectors",[]) if s.get("dem_n",0)>=10 and number(s.get("rise_p90_m"))]
    bowl=median(all_rises) if len(all_rises)>=8 else None
    extra=ctx.get("local_extra",{})
    vert=vertical_context(ctx,temperature)
    sun=solar_sine(t,site["lat"],site["lon"])
    sat=ramp(rh,90,99)*(1-ramp(gap,.25,1.7))
    shallow=1-ramp(extra["blh_m"],150,1100) if "blh_m" in extra else None
    inv=ramp(vert.get("inversion_c",0),.15,2.)
    # Thermal cooling is independent of relative humidity, requires actual
    # skin/air difference or observed same-source one-hour temperature fall.
    skin=ctx.get("skin");cool=ramp(td-skin,-.2,1.5) if number(skin) else 0.
    consecutive=bool(prev and t-prev[0]==timedelta(hours=1))
    fall=ramp(prev[1]-temperature,.1,1.2) if consecutive else 0.
    wet_values=[]
    if number(ctx.get("soil_moisture")):wet_values.append(ramp(ctx["soil_moisture"],.17,.40))
    if number(ctx.get("rain6")):wet_values.append(ramp(ctx["rain6"],.5,6.))
    if number(ctx.get("rain24")):wet_values.append(ramp(ctx["rain24"],2,15.))
    wet=max(wet_values,default=0.)
    # Actual directional obstruction in relation to available mixing depth.
    # Missing topography or BLH doesn't become measured zero.
    shelter=None
    if number(geo.get("rise_p90_m")) and number(extra.get("blh_m")):
        shelter=ramp(geo["rise_p90_m"]/max(100.,extra["blh_m"]),.1,1.)
    elif number(bowl):shelter=ramp(bowl,30,200)
    # Directional surface fractions are measured samples, not building
    # heights or PM. Open/water and rough built/tree surfaces have different
    # near-surface ventilation potential, conditional on actual wind/PBL.
    openness=None;roughness=None
    if number(geo.get("near_open")) and number(geo.get("near_water")):
        openness=clip(geo["near_open"]+geo["near_water"])
    if number(geo.get("near_trees")) and number(geo.get("near_built")):
        roughness=clip(geo["near_trees"]+geo["near_built"])
    mixing=ramp(w,1.2,5.5)
    if shelter is not None:mixing*=1-.6*shelter
    if roughness is not None and openness is not None and shallow is not None:
        # Roughness affects surface transport only when the boundary layer
        # is shallow; it may also generate turbulent mixing aloft. Keep a
        # bounded susceptibility rather than an invented wind correction.
        mixing*=1-.25*roughness*shallow
        mixing=clip(mixing+.15*openness*ramp(w,2,7)*(1-mixing))
    moisture_supply=None
    if wet_values and number(geo.get("near_trees")) and number(geo.get("near_wet")):
        moisture_supply=wet*max(geo["near_trees"],geo["near_wet"])

    clear=1-ramp(r.cloud_cover,45,95)
    rad=sat*(1-ramp(sun,-.08,.10))*(1-mixing)*max(cool,fall)*(.45+.55*max(clear,inv,shallow or 0.))
    # Moist surfaces can sustain the cooling mechanism only when the actual
    # thermal evidence and local land-cover evidence both exist.
    if moisture_supply is not None:rad=clip(rad*(1+.25*moisture_supply))
    drain=0.
    if number(bowl):drain=sat*ramp(bowl,25,250)*(1-mixing)*max(inv,cool,fall)*(1-ramp(sun,-.2,.25))
    # No assumption that all coastal points are humid/foggy; SST must actually
    # be available in the wind sector; allow advection in moderate winds.
    sea=0.
    if number(extra.get("sst_c")):
        ocean=1. if site.get("group") in ("Hoàng Sa","Trường Sa") else (.65*geo["near_water"]+.35*geo["far_water"] if number(geo.get("near_water")) and number(geo.get("far_water")) else 0.)
        sea=sat*ocean*ramp(td-extra["sst_c"],-.3,1.5)*ramp(w,.5,2.5)*(1-ramp(w,10,16))
    # Shallow moist deck: low cloud and humidity, backed by profile or BLH.
    deck=sat*ramp(r.cloud_cover_low,45,90)*max(inv,shallow or 0.)*(1-ramp(r.cape,200,900))
    # Regional aerosol is not local measured PM or a calibrated optical
    # coefficient. Use only as corroboration of the low member, not an
    # additive extinction on top of NWP aerosol/rain.
    aerosol=None
    if number(extra.get("pm2_5_ugm3")) or number(extra.get("pm10_ugm3")):
        concentration=max(ramp(extra.get("pm2_5_ugm3",0),20,100),ramp(extra.get("pm10_ugm3",0),40,180))
        aerosol=concentration*(.5+.5*ramp(rh,60,90))*(1-mixing)
    # Moist shallow overcast with weak ventilation and light rain is
    # a separate mechanism from saturated radiation fog. A pressure-level
    # moisture contrast is only corroboration when that level is above ground.
    shallow_mist=0.
    if r.surface_pressure>865:
        shallow_mist=ramp(r.cloud_cover_low,65,95)*ramp(rh,75,92)*(1-ramp(w,1.5,4.))
        shallow_mist*=ramp(r.relative_humidity_850hPa,70,92)*(1-ramp(r.relative_humidity_700hPa,55,85))*(1-ramp(r.cape,75,500))
        if consecutive:shallow_mist*=.5+.5*ramp(prev[3],55,90)
    support=max(rad,drain,sea,deck,shallow_mist,aerosol or 0.)
    if consecutive:support=.8*support+.2*prev[2]
    amount=max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])
    # Contiguous rain already in model extinction; no additional rain factor.
    rain_gate=ramp(amount,.2,3.)
    # Local rain mechanism only: directional relief on the downwind side is
    # a potential ascent indicator, not a measured uplift or rainfall amount.
    down=direction(p,(wind+180)%360) if w>=.25 else {}
    upstream=geo.get("rise_p90_m");downstream=down.get("rise_p90_m")
    orographic=None
    if number(upstream) and number(downstream):
        orographic=max(0,downstream-upstream)*w/8000
    out=dict(saturation=sat,rad=rad,drain=drain,sea=sea,deck=deck,support=support,mixing=mixing,
             shallow_mist=shallow_mist,wet=wet,wet_available=bool(wet_values),aerosol_support=aerosol,rain_gate=rain_gate,geo=geo,extra=extra,vertical=vert,
             bowl_m=bowl,obstruction=shelter,solar=sun,orographic_proxy_ms=orographic,amount=amount,openness=openness,roughness=roughness,moisture_supply=moisture_supply,urban_fraction=geo.get("near_built"))
    return out,(t,temperature,support,r.cloud_cover_low)
def visibility(r,members,q):
    d=r.physics_diagnostics;raw=float(r.visibility_raw);legacy=float(r.visibility_m)
    ifs=members.get("ecmwf_ifs");gfs=members.get("gfs_global")
    low=min([raw,legacy,d.get("visibility_low_scenario_m",raw)]+[x for x in members.values() if number(x) and x>=0])
    support=q["support"];rain=q["amount"]
    raw_match=None;other=None
    if number(ifs) and number(gfs) and ifs>=0 and gfs>=0:
        if abs(raw-ifs)<=max(20,.02*ifs):raw_match="IFS";other=gfs
        elif abs(raw-gfs)<=max(20,.02*gfs):raw_match="GFS";other=ifs
    result=raw;weight=0.;added=0.
    protected=raw<1000 or r.weather_code in FOG or r.weather_code in HEAVY or rain>=3
    if not protected and other is not None and other>0 and raw>0:
        # Log-space compromise between genuinely independent members.
        # High alternate improves primary only if subgrid fog/rain support
        # is weak; low alternate gets influence only when weather corroborates.
        if other>=raw:
            weight=.5*(1-support)*(1-ramp(rain,1.2,4.5))*(.65+.35*q["mixing"])
        else:
            weight=.5*max(support,q["rain_gate"],.15*q["saturation"])
        result=exp((1-weight)*log(max(1,raw))+weight*log(max(1,other)))
    if protected:
        if raw<1000 or r.weather_code in FOG:result=min(raw,legacy) # clear severe evidence, preserve prior alarm
    else:
        # Bounded *subgrid screening* extinction only for independently
        # supported cooling/transport/inversion, never repeat precipitation.
        # Primary cannot introduce a new <1000m alarm from a humidity proxy.
        independent=max(q["rad"],q["drain"],q["sea"],q["deck"],q["shallow_mist"])
        if independent>.25 and raw>=1000 and rain<.35:
            added=(K/3000-K/10000)*independent**2
            result=K/(beta(result)+added)
        # Transitional guard: if the earlier output predicted a localized
        # <3 km event, do not erase it solely because GFS is high when original
        # DATA independently supports a persistent weakly mixed moist deck.
        # No per-airport scalar; record provenance and retain raw low scenario.
        if legacy<3000<=result and raw>=1000 and r.cloud_cover_low>=75 and d["rh_raw_pct"]>=78 and d["wind_raw_kmh"]/3.6<=3 and rain<.35 and r.surface_pressure>865 and r.relative_humidity_850hPa>=75:
            result=legacy
            d["v40_moist_deck_guard"]=True
    if raw>=1000 and r.weather_code not in FOG and not any(number(x) and x<1000 for x in members.values()):
        result=max(1000,result)
    # Rounding must not cross a safety screening threshold accidentally.
    rounded=max(0,round(min(200000,result)))
    for threshold in (1000,3000):
        if result<threshold:rounded=min(rounded,threshold-1)
    r.visibility_m=rounded
    d.update(v40_legacy_vis_m=legacy,v40_reference=raw_match,v40_member_weight=round(weight,4),
             v40_extinction_residual=round(added,8),v40_regimes={k:v for k,v in q.items() if k not in ("extra","geo","vertical")},
             v40_directional_geo=q["geo"],v40_dynamic=q["extra"],v40_vertical=q["vertical"],
             visibility_low_scenario_m=round(min(low,r.visibility_m)))
    r.vis_source="DUBAOSANBAY V4.0 · NWP + bằng chứng vi khí hậu"
def range_ft(a,b):
    if not number(a) or a<0 or (b is not None and (not number(b) or b<a)):return None
    return [round(a),None if b is None else round(b)]
def actual_layers(r,ctx,lcl):
    pr=ctx.get("vertical_profile")
    if not pr:return [],False
    # Keep pressure samples referenced to their own grid. Do not shift by
    # DSM centre height (not a surveyed airport altitude).
    layers,complete=geometry(pr,pr["elevation"],lcl*FT,r.physics_diagnostics["rh_raw_pct"])
    edges=[max(0,3000-pr["elevation"])*FT,max(0,8000-pr["elevation"])*FT]
    flags=[x>=10 for x in (r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)]
    cover=pr.get("cover")
    out=[];expected={i for i,f in enumerate(flags) if f}
    rain=max(r.precipitation,r.rain,r.showers)
    ns=rain>=.3 and r.weather_code not in CONVECTIVE and r.cloud_cover_mid>=40 and r.cloud_cover_low>=50
    cb=r.weather_code in THUNDER or (r.showers>=.4 and r.cape>=600)
    for l in layers:
        b,t=l["base"],l["top"];first=l["first"];last=l["samples"][-1][0]
        floor=b if number(b) else first;ceiling=t if number(t) else last
        spans={i for i,(a,z) in enumerate(((0,edges[0]),(edges[0],edges[1]),(edges[1],float("inf")))) if floor<z and ceiling>=a}
        matched=spans&expected
        if cover is not None:matched={i for i in matched if cover[i]>=10}
        if not matched:continue
        name=genres_layer(r,l,b,(),ns,cb) or ("Mây thấp?" if min(matched)==0 else "As/Ac?" if min(matched)==1 else "Ci/Cs/Cc?")
        # geometry() may use parcel LCL when no lower clear sample. Do not
        # present that as a resolved numerical boundary.
        br=l["base_range"];tr=l["top_range"]
        if br and (br[0]==0 or not complete and min(matched)>0):b=None
        item=dict(genus=name,base_ft=round(b) if number(b) else None,top_ft=round(t) if number(t) else None,
                  base_band_ft=range_ft(*(br if br else (0,first))) if not number(b) else None,
                  top_band_ft=range_ft(last,None) if not number(t) else None,source="Hồ sơ DATA",band=sorted(matched),
                  first_cloudy_ft=round(first),last_cloudy_ft=round(last),base_bracket_ft=br,top_bracket_ft=tr)
        item["genus"]=refine_name(r,item)
        out.append(item)
    return out,complete
def fallback(r,ctx,q,lcl,i,lo,hi):
    d=r.physics_diagnostics;rh=d["rh_raw_pct"];low=r.cloud_cover_low
    conv=r.weather_code in CONVECTIVE or r.showers>=.1 or (r.cape>=300 and r.vertical_velocity_700hPa>=.05)
    name=None;base=None;top=None;bb=None;tb=None
    if i==0:
        # Lower layer needs thermodynamic support. A parcel estimate is used
        # only for coupled Cu or moist surface deck; no fixed site LCL factor.
        if r.weather_code in THUNDER:name="Cb?"
        elif conv:name="Cu con?" if r.cape>=500 and r.showers>=.2 else "Cu med/hum?"
        elif r.weather_code in DRIZZLE and rh>=85:name="St/Sc?"
        elif low>=65 and q["deck"]>=.15:name="St/Sc?"
        else:name="Sc/Cu?"
        if r.weather_code in FOG and r.visibility_m<1000:
            bb=range_ft(0,min(lo,500*FT))
        elif conv and lcl*FT<lo:
            base=lcl*FT;bb=range_ft(max(0,base-200*FT),min(lo,base+300*FT))
            # LCL remains a conditional estimate rather than a resolved point.
            base=None # range only without supporting cloud sample
        elif rh>=85 and lcl*FT<lo and max(q["deck"],q["rad"],q["sea"],q["drain"])>=.16:
            bb=range_ft(max(0,lcl*FT-150*FT),min(lo,lcl*FT+300*FT))
        else:
            # Do not infer very low base just from grid low cloud %, or rain.
            env=envelope(name,0);bb=range_ft(0,min(lo,env[1]*FT)) if env else range_ft(0,lo)
        # Bound shallow top only with actual inversion/dry cap, and retain
        # uncertain/deep upper bounds. No numeric top guessed from cloud class.
        dep=envelope(name,1)
        if bb and dep and dep[1] is not None:
            top_min=bb[0]+dep[0]*FT;top_max=bb[1]+dep[1]*FT
            cap=q["vertical"].get("inversion_height_m")
            if number(cap) and cap*FT>=top_min and not conv:top_max=min(top_max,cap*FT)
            tb=range_ft(top_min,top_max)
        elif bb:tb=range_ft(bb[0],None)
    elif i==1:
        name="Ns?" if r.precipitation>=.3 and r.cloud_cover_low>=50 and not conv else "As/Ac?"
        bb=range_ft(lo,hi);tb=range_ft(lo,None)
    else:
        name="Ci/Cs/Cc?";bb=range_ft(hi,None);tb=range_ft(hi,None)
    return dict(genus=name,base_ft=None,top_ft=None,base_band_ft=bb,top_band_ft=tb,source="Kịch bản nhiệt ẩm DATA",band=[i])
def clouds(r,ctx,q):
    d=r.physics_diagnostics
    stable_base=r.estimated_cloud_base_ft
    r.estimated_cloud_base_ft=None;r.estimated_cloud_top_ft=None
    r.estimated_ceiling_ft=None;r.ceiling_range_ft=None;r.ceiling_risk="che khuất" if r.weather_code in FOG and r.visibility_m<1000 else "Chưa đánh giá"
    for k in ("cloud_base_band_ft","cloud_top_band_ft","low_deck_top_band_ft","marine_low_top_ft","marine_cloud_top_note","cloud_base_band_note","cloud_top_band_note"):d[k]=None
    d["cloud_v38_layers"]=[]
    d["cloud_v40_layers"]=[]
    if max(r.cloud_cover,r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)<5:
        r.cloud_type_hint="Quang mây";d["cloud_genus_candidates"]=[];return
    lcl=lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])
    d["cloud_lcl_bolton_ft"]=lcl*FT
    layers,complete=actual_layers(r,ctx,lcl)
    expected={i for i,x in enumerate((r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)) if x>=10}
    covered={i for layer in layers for i in layer["band"]}
    elev=ctx.get("grid_elevation");elev=elev if number(elev) else None
    if elev is None:
        # Unknown grid elevation: no arbitrary band boundary based on MSL.
        lo=3000*FT;hi=8000*FT
    else:lo=max(0,3000-elev)*FT;hi=max(0,8000-elev)*FT
    for i in sorted(expected-covered):
        if elev is not None or i==0:layers.append(fallback(r,ctx,q,lcl,i,lo,hi))
    def bottom(l):
        b=l.get("base_ft");bb=l.get("base_band_ft")
        return b if number(b) else bb[0] if bb else float("inf")
    layers.sort(key=bottom)
    if layers:
        low=layers[0];b=low["base_ft"];bb=low["base_band_ft"]
        # A low parcel estimate is justified only with wide low cover and
        # near-surface moisture; require a corroborating low sample, actual
        # inversion/BLH or a coupled drizzle deck. Keep the full bracket.
        if b is None and 0 in low["band"] and bb and bb[1] is not None and r.cloud_cover_low>=35:
            rh=d["rh_raw_pct"];v=q["vertical"];lcl_ft=lcl*FT
            cloudy_sample=number(low.get("first_cloudy_ft")) and low["first_cloudy_ft"]<=1200*FT
            shallow_support=(q["deck"]>=.12 or q["rad"]>=.12 or q["sea"]>=.12 or q["drain"]>=.12)
            drizzle=r.weather_code in DRIZZLE and r.cloud_cover_low>=70 and rh>=86
            if rh>=82 and lcl<=1000 and bb[0]<=lcl_ft<=bb[1] and (cloudy_sample or shallow_support or drizzle):
                b=round(lcl_ft);low["base_ft"]=b;low["base_bracket_ft"]=bb
                low["base_source"]="LCL có lớp thấp hỗ trợ; ước lượng"
        # When an unresolved new interval still contains a previously
        # available low-cloud estimate, retain it as a transitional estimate
        # only if original low-cloud coverage supports that layer. A new
        # directly resolved boundary always takes precedence. This is an
        # evidence-based fallback, not an independently measured base.
        if b is None and 0 in low["band"] and bb and number(stable_base) and r.cloud_cover_low>=20:
            if stable_base>=bb[0] and (bb[1] is None or stable_base<=bb[1]) and stable_base<=lo:
                b=round(stable_base);low["base_ft"]=b;low["base_bracket_ft"]=bb
                low["base_source"]="Giữ ước lượng V3.8.1 trong khoảng DATA chưa phân giải"
                d["v40_base_legacy_fallback"]=True
        r.estimated_cloud_base_ft=b if number(b) and not (r.weather_code in FOG and r.visibility_m<1000) else None
        d["cloud_base_band_ft"]=bb if r.estimated_cloud_base_ft is None else None
        if r.estimated_cloud_base_ft is None and r.weather_code in FOG and r.visibility_m<1000:d["cloud_base_band_ft"]=range_ft(0,min(lo,500*FT)) if 0 in low["band"] else None
        if bb:d["cloud_base_band_note"]="Mực mây/điều kiện nhiệt ẩm DATA; khoảng chưa hiệu chuẩn"
        all_tops=bool(complete and covered>=expected and all(number(n.get("top_ft")) for n in layers))
        if all_tops:
            r.estimated_cloud_top_ft=max(n["top_ft"] for n in layers)
        else:
            tops=[]
            for n in layers:
                if number(n.get("top_ft")):tops.append([n["top_ft"],n["top_ft"]])
                elif n.get("top_band_ft"):tops.append(n["top_band_ft"])
            if tops:
                floor=max(x[0] for x in tops)
                upper=max(x[1] for x in tops) if len(tops)==len(layers) and all(x[1] is not None for x in tops) else None
                d["cloud_top_band_ft"]=range_ft(floor,upper)
                d["cloud_top_band_note"]="Đỉnh cao nhất ước lượng từ các lớp DATA"
        # Lowest resolved layer is distinct from aggregate top; ensure geometry.
        floor=bottom(low)
        if number(r.estimated_cloud_base_ft):floor=max(floor,r.estimated_cloud_base_ft)
        if number(r.estimated_cloud_top_ft) and r.estimated_cloud_top_ft<floor:r.estimated_cloud_top_ft=None
        tb=d["cloud_top_band_ft"]
        if tb and tb[0]<floor:d["cloud_top_band_ft"]=range_ft(floor,tb[1])
        d["cloud_v40_layers"]=d["cloud_v38_layers"]=layers
        labels=list(dict.fromkeys(n["genus"] for n in layers))
        r.cloud_type_hint=" · ".join(labels);d["cloud_genus_candidates"]=labels
    else:
        r.cloud_type_hint="Mây chưa rõ tầng";d["cloud_genus_candidates"]=[]
def rain(r,q):
    d=r.physics_diagnostics
    r.precipitation=d["precipitation_raw_mm"];r.rain=d["rain_raw_mm"];r.showers=d["showers_raw_mm"]
    # Raw model POP is transparent, not inflated based on static site factor.
    r.pop_calibrated=round(r.precipitation_probability_model,1)
    r.drizzle_risk=r.weather_code in DRIZZLE
    r.rain_level="Mưa phùn" if r.drizzle_risk else "Rất cao" if r.pop_calibrated>=80 else "Cao" if r.pop_calibrated>=60 else "Trung bình" if r.pop_calibrated>=40 else "Thấp"
    d["v40_rain_regime"]="đối lưu" if r.weather_code in CONVECTIVE or r.showers>=.1 else "mưa phùn" if r.drizzle_risk else "mưa tầng/địa hình có khả năng" if q["amount"]>=.1 and number(q["orographic_proxy_ms"]) and q["orographic_proxy_ms"]>.05 else "mưa tầng/chưa rõ cơ chế" if q["amount"]>=.1 else "không có lượng mưa giờ"
def apply(rows,records,site,inputs,cycle):
    p=geo_profile(site);pack=packet(inputs,site,cycle);previous=None
    for r,(_,members,ctx) in zip(rows,records,strict=True):
        d=r.physics_diagnostics
        wind=ctx.get("raw_wind_dir",r.wind_direction_10m)
        geo=direction(p,wind)
        t=parse_local_dt(r.forecast_time).strftime("%Y-%m-%dT%H:%M")
        ctx["local_extra"]=extra_at(pack,site,t,wind,geo)
        ctx["local_extra"].update(supplementary_at(inputs,site,t,cycle))
        q,previous=regimes(r,ctx,site,p,previous)
        visibility(r,members,q);clouds(r,ctx,q);rain(r,q)
        d.update(version=VERSION,v40_geography_present=bool(p and p.get("cover_valid",0) and p.get("dem_valid",0)),v40_geo_complete=bool(q["geo"]),v40_source="DATA only; uncalibrated candidate")
    return rows
