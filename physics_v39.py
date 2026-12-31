"""Coastal and marine corrections, V3.9. No runtime observation or GFS visibility.

Extinction scenarios are bounded residuals, not calibrated station MOS.
SST, BLH and profiles are optional exact-hour DATA inputs. Missing is not zero.
"""
from datetime import datetime,timedelta
from math import isfinite
from airport_physics import PROFILES,K,beta,ramp,clip,direction_in,FOG,DZ
from site_profiles import REGIMES
from airports import AIRPORT_DATABASE
from meteorology import parse_local_dt
from physics_v33 import FT
from physics_v38 import bracket,height,components
VERSION="dubaosanbay-physics-v3.9"
COAST_CODES=frozenset(s["code"] for s in AIRPORT_DATABASE.values() if s["terrain"]=="coastal")|{"VVCM"}
# Two seaward sectors at Ca Mau, not a fixed northeasterly regime.
def sectors(site):
    if site["code"]=="VVCM":return ((70,145),(200,315))
    if site["code"]=="VVPQ":return ((55,135),(175,325))
    p=PROFILES[site["code"]]
    return (p.marine,) if p.marine is not None else ()
def offshore(site):
    return site.get("cell_selection")=="nearest" and site.get("group") in ("Hoàng Sa","Trường Sa","Đảo và bán đảo")
def finite(x):return type(x) in (int,float) and isfinite(x)
def angle(a,b):return abs((a-b+180)%360-180)
def read(p,key,t,unit,lo,hi):
    try:
        if p["hourly_units"][key]!=unit:return None
        i=p["hourly"]["time"].index(t);v=p["hourly"][key][i]
        return v if finite(v) and lo<=v<=hi else None
    except (KeyError,ValueError,TypeError,IndexError,AttributeError):return None
def packet(inputs,site,cycle):
    p=inputs.get("coastal_v39")
    try:
        if p["schema"]!=1 or p["site"]!=site["code"]:return None
        fetched=datetime.fromisoformat(p["fetched_at"])
        if fetched.tzinfo is None:return None
        if cycle and not cycle-timedelta(hours=9)<=fetched<=cycle+timedelta(hours=24):return None
        return p
    except (KeyError,TypeError,ValueError,AttributeError):return None
def coastal_context(p,site,t,wind):
    result={}
    if not p:return result
    for item in p.get("sst",[]):
        raw=item.get("data",{});bearing=item.get("bearing")
        if not finite(bearing) or not 0<=bearing<=360:continue
        if not all(finite(raw.get(k)) for k in ("latitude","longitude")):continue
        if abs(raw["latitude"]-site["lat"])>.85 or abs(raw["longitude"]-site["lon"])>.85 or raw.get("utc_offset_seconds")!=25200:continue
        val=read(raw,"sea_surface_temperature",t,"°C",-3,40)
        if val is None:continue
        result["sst_available"]=True
        dist=0 if offshore(site) else angle(wind,bearing)
        if dist<=100 and ("sst_angle" not in result or dist<result["sst_angle"]):
            result.update(sst_c=val,sst_angle=dist)
    raw=p.get("boundary")
    if isinstance(raw,dict) and raw.get("utc_offset_seconds")==25200 and all(finite(raw.get(k)) for k in ("latitude","longitude")) and abs(raw["latitude"]-site["lat"])<=.5 and abs(raw["longitude"]-site["lon"])<=.5:
        z=read(raw,"boundary_layer_height",t,"m",0,6000)
        if z is not None:result.update(blh_m=z,blh_model=raw.get("_source_model","ecmwf_ifs"))
        u=read(raw,"wind_speed_100m",t,"m/s",0,80)
        deg=read(raw,"wind_direction_100m",t,"°",0,360)
        if u is not None and deg is not None:result.update(wind100_ms=u,wind100_deg=deg)
    return result

def inversion_cap(ctx):
    """A resolved dry sample above a cloudy sample plus observed NWP inversion.
    Do not infer inversion from RH alone or use BLH as a hard cloud top."""
    p=ctx.get("vertical_profile");e=ctx.get("grid_elevation")
    if not p or not finite(e):return None
    samples=p["samples"];levels=p["levels"]
    candidates=[]
    for a,b in zip(levels,levels[1:]):
        if a not in samples or b not in samples or a>=p["surface"]:continue
        z,c,t,h=samples[a];zz,cc,tt,hh=samples[b]
        if not all(finite(v) for v in (z,c,t,h,zz,cc,tt,hh)):continue
        if 0<=z-e<2500 and 0<zz-z<=1100 and c>=20 and h>=78 and cc<20 and hh<=75 and tt-t>=.5:
            candidates.append((zz-e)*FT)
    return min(candidates,default=None)

def apply(rows,records,site):
    p=PROFILES[site["code"]]; g=REGIMES[site["code"]]
    coast=site["code"] in COAST_CODES
    prev=None
    for r,(_,members,ctx) in zip(rows,records,strict=True):
        d=r.physics_diagnostics;d["version"]=VERSION
        d["visibility_named_models"]=list(members)
        d["coastal_v39"]=coast
        if not coast:continue
        t=parse_local_dt(r.forecast_time)
        rh=d["rh_raw_pct"];td=d["dewpoint_raw_c"];temp=d["temperature_raw_c"];gap=max(0,temp-td)
        w=d["wind_raw_kmh"]/3.6;direction=r.wind_direction_10m
        amount=max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])
        raw=float(r.visibility_raw);before=float(r.visibility_m)
        near=ramp(rh,87,98)*(1-ramp(gap,.3,2.4))
        onshore=any(direction_in(direction,s) for s in sectors(site))
        persistent=prev is not None and t-prev[0]==timedelta(hours=1) and prev[1] and onshore and prev[2]>=85 and angle(prev[3],direction)<=65
        sst=ctx.get("sst_c");blh=ctx.get("blh_m");skin=ctx.get("skin")
        sea_cooling=ramp(td-sst,-.25,1.6) if finite(sst) else 0.
        land_cooling=ramp(td-skin,-.25,1.6) if finite(skin) and not offshore(site) else 0.
        low=ramp(r.cloud_cover_low,25,85)
        moist=ramp(r.relative_humidity_850hPa,70,95)
        non_gfs_boundary=ctx.get("blh_model")!="gfs_global"
        shallow=1-ramp(blh,400,1300) if finite(blh) and non_gfs_boundary else 0.
        # Advection is not radiation fog: allow moderate/strong wind; very
        # strong mixing favors elevated layer instead of extra surface fog.
        transport=ramp(w,.5,2.)*(1-ramp(w,8,14))
        cold=max(sea_cooling,land_cooling)
        cool=near*transport*max(cold,.30*low*moist*(.6+.4*shallow)) if onshore else 0.
        # Corroborate lower-layer transport; a disagreement reduces support,
        # not a new arbitrary scalar wind correction.
        w100=ctx.get("wind100_ms");dir100=ctx.get("wind100_deg")
        flow100=any(direction_in(dir100,s) for s in sectors(site)) if finite(dir100) else None
        if non_gfs_boundary and flow100 is not None and finite(w100) and w100>=1.0:
            cool*=1. if flow100 else .60
        cool*=p.inflow*(1. if persistent else .70)
        # Existing residual is not applied twice. Heavy rain / squall optics
        # remain controlled by the named raw visibility; no guessed LWC.
        if amount>=2.5 or r.weather_code in {65,67,82,95,96,99}:cool=0.
        extra=.0020*clip(cool)*(1-ramp(amount,.35,2.5))*ramp(raw,700,5000)
        # Keep originally low named visibility as primary at coastal sites,
        # even when another model has better visibility. Also retain lower scenario.
        result=min(before,raw) if raw<3000 or r.weather_code in FOG else before
        if extra>0:
            result=min(result,K/(beta(raw)+extra))
        r.visibility_m=round(max(0,min(35000,result)))
        d["visibility_low_scenario_m"]=min(d["visibility_low_scenario_m"],r.visibility_m)
        if extra>0.00005 and r.visibility_m<before:r.vis_source="DUBAOSANBAY · bình lưu biển"
        d.update(visibility_pre_coastal_m=round(before),marine_sst_c=sst,marine_sst_available=bool(ctx.get("sst_available")),marine_blh_m=blh,marine_blh_model=ctx.get("blh_model"),
            marine_onshore=onshore,marine_persistent=persistent,marine_sea_cooling=round(sea_cooling,4),
            marine_land_cooling=round(land_cooling,4),marine_wind100_ms=w100,marine_wind100_deg=dir100,marine_advection_support=round(clip(cool),5),
            marine_residual_m_inv=round(extra,8),marine_input_quality="SST" if finite(sst) else "không có SST")
        # Stable shallow-cloud scenarios: use only a *sampled* inversion/dry
        # cap, never a hard cutoff from BLH or fixed altitude. Keep V3.8's
        # resolved geometry, deep convection and elevated layers untouched.
        # A surface-connected St/Sc layer under advective cooling has an
        # uncertain base even if the legacy surface-parcel formula emits a
        # point. Express a bounded scenario; never lower a resolved profile.
        base=r.estimated_cloud_base_ft;lcl=d.get("cloud_lcl_bolton_ft")
        profile_low=any(n.get("source")=="Hồ sơ DATA" and 0 in (n.get("band") or []) and height(n.get("base_ft"))
                        for n in d.get("cloud_v38_layers",[]))
        names=components((r.cloud_type_hint or "").split(" · ")[0])
        if (not profile_low and names and all(n in ("St","Sc","Cu fra") for n in names)
            and height(base) and height(lcl) and lcl<=800*FT and rh>=90
            and r.cloud_cover_low>=65 and cool>=.25 and r.cape<250
            and r.weather_code not in FOG):
            # Existing base and parcel lifting constrain the scenario.
            # Keep the prior lower endpoint; upper endpoint reflects uncertain
            # sub-grid thermal contrast. No forced zero cloud base.
            lower=max(0,min(base,lcl)*.55-40*FT)
            upper=max(base,lcl)+120*FT
            if r.estimated_cloud_top_ft is not None:upper=min(upper,r.estimated_cloud_top_ft)
            tb=bracket(d.get("cloud_top_band_ft"))
            if tb and tb[1] is not None:upper=min(upper,tb[1])
            if lower<=base<=upper and upper>lower:
                r.estimated_cloud_base_ft=None
                d["cloud_base_band_ft"]=[lower,upper]
                d["cloud_base_band_note"]="LCL + bình lưu biển (ước lượng)"
                for n in d.get("cloud_v38_layers",[]):
                    if n.get("source")!="Hồ sơ DATA" and 0 in (n.get("band") or []) and n.get("base_ft")==base:
                        n["base_ft"]=None;n["base_band_ft"]=[lower,upper]
                d["marine_base_scenario"]=True
        cap=inversion_cap(ctx)
        d["marine_inversion_cap_ft"]=cap
        d["marine_inversion_pbl_consistent"]=bool(cap is not None and finite(blh) and 0<=cap/FT-blh<=900)
        if cap is not None and r.cape<250 and r.weather_code not in {80,81,82,95,96,99}:
            lowband=bracket(d.get("low_deck_top_band_ft"))
            if lowband and lowband[1] is not None and lowband[0]<=cap<lowband[1]:
                d["low_deck_top_band_ft"]=[lowband[0],cap]
                tb=bracket(d.get("cloud_top_band_ft"))
                if r.cloud_cover_mid<10 and r.cloud_cover_high<10 and r.estimated_cloud_top_ft is None and tb and tb[1] is not None and tb[0]<=cap<tb[1]:
                    d["cloud_top_band_ft"]=[tb[0],cap];d["cloud_top_band_note"]="Mực nghịch nhiệt khô từ hồ sơ DATA (kịch bản)"
                for n in d.get("cloud_v38_layers",[]):
                    name=components(n.get("genus"));b=bracket(n.get("top_band_ft"))
                    if n.get("source")!="Hồ sơ DATA" and name and all(x in ("St","Sc","Cu fra","Cu hum") for x in name) and b and b[1] is not None and b[0]<=cap<b[1]:
                        n["top_band_ft"]=[b[0],cap]
        prev=(t,onshore,rh,direction)
    return rows
