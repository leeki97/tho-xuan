"""V4.0 observation-informed coastal postprocessing, runtime DATA only.

Local corrections are small pilot residuals, selected from limited December
paired observations. Annual METAR cloud priors are weak fallback climatology,
not real-time observations or hard cloud floors. Do not extrapolate quantitative
station bias to unobserved sites or open-ocean points.
"""
from math import isfinite
from airport_physics import K,beta,FOG
from physics_v31 import saturation_pressure
from physics_v38 import height,bracket,envelope,shallow_top,pair
from physics_v33 import FT
from meteorology import parse_local_dt

VERSION="dubaosanbay-physics-v4.0"
# The annual cloud base anchors are Jan–Nov METAR medians (metres AGL),
# conditioned on observed rain/no rain. They are not limits.
# Dry/wet, shrink weight, wind speed factor, T and Td additive bias (°C).
# Only the two sites with paired forecast evaluation get speed/T offsets.
LOCAL={
    "VVCA": (609.6,365.76,.25,1.20,0.,0.),
    "VVPB": (609.6,243.84,.25,.80,.50,.50),
    "VVDN": (609.6,457.20,.10,1.,0.,0.),
    "VVTH": (518.16,335.28,.10,1.,0.,0.),
}
PAIRED=frozenset(("VVCA","VVPB"))
# Qualitative transfer only to mainland counterparts, no numeric METAR bias
# transfer and no upward threshold crossing for the unpaired group.
TRANSFER=frozenset(("VVVH","VVDH","X-NUOCMAN","VVPC","VVPR","VVPT","VVCR"))
TARGETS=frozenset(LOCAL)|TRANSFER
DRY_CODES=frozenset((0,1,2,3))

def number(x):return type(x) in (int,float) and isfinite(x)

def preserve_upward_crossing(old,new,thresholds):
    for th in thresholds:
        if old<th<=new:new=min(new,th-1.)
    return new

def correct_visibility(r,site):
    d=r.physics_diagnostics;code=site["code"];raw=r.visibility_raw;old=r.visibility_m
    if code not in TARGETS or not number(raw) or not number(old) or raw<3000 or old<1000 or old>=raw:return
    amount=max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])
    dry=r.weather_code in DRY_CODES and amount<.1
    # Light continuous drizzle can coexist with good horizontal visibility.
    # Leave moderate/heavy drizzle, showers, thunderstorms and fog unchanged.
    trace=(r.weather_code==51 and amount<.35 and d["rh_raw_pct"]<97
           and d["temperature_raw_c"]-d["dewpoint_raw_c"]>.5)
    if not (dry or trace):return
    # Explicit or severe independent IFS/ICON evidence must not be diluted.
    if any(number(v) and v<3000 for v in d.get("member_m",{}).values()):return
    # Retain independently supported fog, especially sheltered nocturnal
    # cooling and measured-in-model marine surface cooling. RH alone does
    # not establish local fog where the named visibility stays good.
    if d.get("radiation",0)>=.45 or d.get("advection",0)>=.45:return
    if d.get("marine_residual_m_inv",0)>.00005:return
    if (d["rh_raw_pct"]>=98 and d["temperature_raw_c"]-d["dewpoint_raw_c"]<=.4
        and d["wind_raw_kmh"]<=5.4 and d.get("solar_sine",1)<-.06
        and d.get("stable_pooling",0)>=.35):return
    # Directly paired stations: remove unsupported extra *dry* extinction
    # only; never touch raw visibility or the original lower risk scenario.
    # Others: weaker physics-only change, no upward screening threshold
    # crossing, which is important until their own forecast pairs exist.
    weight=(0. if dry else .35) if code in PAIRED else (.65 if dry else .80)
    corrected=min(35000.,raw,max(old,K/((1-weight)*beta(raw)+weight*beta(old))))
    if code not in PAIRED:
        corrected=max(old,preserve_upward_crossing(old,corrected,(1000,3000,5000)))
    r.visibility_m=max(old,round(corrected))
    if r.visibility_m>old:
        d["v40_extinction_weight"]=weight
        d["v40_extinction_regime"]="khô" if dry else "mưa phùn nhẹ"
        r.vis_source="DUBAOSANBAY · IFS/ICON + dư tắt sáng có điều kiện"

def correct_base(r,ctx,site,config):
    d=r.physics_diagnostics;code=site["code"];old=r.estimated_cloud_base_ft
    if (not height(old) or r.weather_code in FOG or r.cloud_cover_low<10
        or d.get("cloud_v36_profile_used") or d.get("cloud_profile_used")):return
    layers=d.get("cloud_v38_layers") or []
    if not layers:return
    n=layers[0]
    if n.get("source")=="Hồ sơ DATA" or n.get("band")!=[0] or n.get("base_ft")!=old:return
    if any(x.get("source")=="Hồ sơ DATA" and 0 in (x.get("band") or []) for x in layers):return
    env=envelope(n.get("genus"),0)
    if not env:return
    dry,wet,w,*_=config
    target=wet if max(r.precipitation,r.rain,r.showers)>=.1 else dry
    new=(1-w)*old+w*target*FT
    # Never force the measured/climatological median into a cloud class
    # that cannot plausibly support it. Keep unusual old bases untouched
    # rather than clipping them to a generic morphology envelope.
    if env[1] is not None and (old>env[1]*FT or new>env[1]*FT):return
    new=preserve_upward_crossing(old,new,tuple(a*FT for a in (150,300,500)))
    # Main UI thresholds are in canonical ft as well as physical metres.
    new=preserve_upward_crossing(old,new,(500,1000,2000))
    if code not in PAIRED:
        # Untested site: preserve categorical risk in both directions.
        for th in (150*FT,300*FT,500*FT,500,1000,2000):
            if new<th<=old:new=max(new,th)
    new=round(new,2)
    if abs(new-old)<1:return
    if height(r.estimated_ceiling_ft) and new>r.estimated_ceiling_ft:return
    if height(r.estimated_cloud_top_ft) and new>r.estimated_cloud_top_ft:return
    # The next distinct layer must still be above this one.
    if any(height(l.get("base_ft")) and l["base_ft"]<new for l in layers[1:]):return
    # Recompute the shallow deck envelope from the *same* base and context,
    # preserving a preexisting DATA dry/inversion cap. Never invent a top.
    elev=ctx.get("grid_elevation")
    limit=max(0.,(3000-elev)*FT) if number(elev) else 3000*FT
    tb,reason=shallow_top(r,ctx,n.get("genus"),(new,new),limit,ceiling=r.estimated_ceiling_ft if r.cloud_cover_mid<10 and r.cloud_cover_high<10 else None)
    old_tb=bracket(n.get("top_band_ft"))
    if old_tb:
        if tb:
            top_lo=max(new,tb[0],old_tb[0])
            top_hi=min(x for x in (tb[1],old_tb[1]) if x is not None) if tb[1] is not None or old_tb[1] is not None else None
            if top_hi is not None and top_hi<top_lo:return
            tb=(top_lo,top_hi)
        else:return
    elif tb:
        # Previously unresolved top stays unresolved without new data.
        tb=None
    if height(n.get("top_ft")) and n["top_ft"]<new:return
    aggregate=bracket(d.get("cloud_top_band_ft"))
    if aggregate and aggregate[1] is not None and aggregate[1]<new:return
    low_top=d.get("marine_low_top_ft")
    if height(low_top) and low_top<new:return
    r.estimated_cloud_base_ft=new
    n["base_ft"]=new
    if tb:
        n["top_band_ft"]=pair(*tb)
        n["geometry_source"]="Lớp thấp: DATA + tiên nghiệm METAR địa phương"
        if bracket(d.get("low_deck_top_band_ft")):d["low_deck_top_band_ft"]=pair(*tb)
        if r.cloud_cover_mid<10 and r.cloud_cover_high<10 and not height(r.estimated_cloud_top_ft) and aggregate:
            # Do not shrink aggregate top evidence to a lower independent layer.
            alo=max(new,aggregate[0],tb[0]);ahi=min(x for x in (aggregate[1],tb[1]) if x is not None) if aggregate[1] is not None or tb[1] is not None else None
            if ahi is None or alo<=ahi:d["cloud_top_band_ft"]=pair(alo,ahi)
    if aggregate and d.get("cloud_top_band_ft")==list(aggregate) and aggregate[0]<new:
        d["cloud_top_band_ft"]=pair(new,aggregate[1])
    d["v40_base_prior_m"]=round(target,2)
    d["v40_base_prior_weight"]=w
    d["v40_base_before_ft"]=old
    # This is a point estimate, not an observed cloud. Previous lower
    # scenario and threshold protection remain explicit in diagnostics.
    d["v40_base_low_scenario_ft"]=min(old,new)
    d["cloud_base_band_note"]="Chân mây ước lượng DATA + khí hậu METAR địa phương"

def seasonal_weight(month):
    # Offsets were tested in December only. Gradually withdraw the local
    # near-term bias corrections outside the adjacent cool-season regime.
    return {10:.25,11:.5,12:1.,1:.5,2:.25}.get(month,0.)

def apply(rows,records,site,cycle=None):
    code=site["code"];config=LOCAL.get(code)
    for r,(_,_,ctx) in zip(rows,records,strict=True):
        d=r.physics_diagnostics
        d["version"]=VERSION
        d["v40_mode"]="hồi cứu METAR giới hạn" if code in PAIRED else "tiên nghiệm METAR; chưa có cặp DATA" if config else "cơ chế tương tự; chưa kiểm chứng METAR" if code in TRANSFER else "vật lý địa phương V3.9"
        d["v40_visibility_before_m"]=r.visibility_m
        correct_visibility(r,site)
        d["visibility_low_scenario_m"]=min(d["visibility_low_scenario_m"],d["v40_visibility_before_m"],r.visibility_m)
        if not config:continue
        correct_base(r,ctx,site,config)
        _,_,_,factor,tbias,tdbias=config
        t=parse_local_dt(r.forecast_time)
        weight=seasonal_weight(t.month)
        if cycle is not None and cycle.tzinfo is not None:
            lead=(t-cycle).total_seconds()/3600.
            # Long-range station bias is not tested; taper from +48–120 h.
            weight*=max(0.,min(1.,(120.-lead)/72.))
        factor=1.+(factor-1.)*weight
        tbias*=weight;tdbias*=weight
        d["v40_bias_weight"]=round(weight,3)
        if factor!=1:
            d["v40_wind_before_kmh"]=r.wind_speed_10m
            revised=round(r.wind_speed_10m*factor,2)
            # Do not fabricate gust values; sustained wind is constrained by
            # the named forecast gust. Protect elevated winds from weakening
            # beyond the observed pilot regime by retaining raw gust.
            r.wind_speed_10m=min(r.wind_gusts_10m,revised)
            d["v40_wind_factor"]=factor
        if tbias or tdbias:
            d["v40_temperature_before_c"]=r.temperature_2m
            d["v40_dewpoint_before_c"]=r.dew_point_2m
            r.temperature_2m=round(r.temperature_2m+tbias,2)
            r.dew_point_2m=round(min(r.temperature_2m,r.dew_point_2m+tdbias),2)
            r.relative_humidity_2m=round(min(100.,100*saturation_pressure(r.dew_point_2m)/saturation_pressure(r.temperature_2m)),2)
            d["v40_temperature_offset_c"]=tbias;d["v40_dewpoint_offset_c"]=tdbias
        # No observed evidence to recalibrate rain amount, wind direction,
        # gust, deep cloud top or thunder probabilities. Preserve DATA.
    return rows
