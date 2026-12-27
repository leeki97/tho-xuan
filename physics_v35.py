"""V3.5: cloud genera candidates, vertical geometry and precipitation coherence.

WMO genera/species describe morphology; NWP grid fields do not observe morphology.
Every genus/species label is a candidate ("?"), never a METAR diagnosis. Height
bands are constraints from raw model altitude bands and/or dry-layer geometry,
not point cloud heights or calibrated intervals. All heights are feet AGL.
"""
from datetime import timedelta
from math import exp, floor, ceil
from airport_physics import PROFILES, FOG, ramp, finite
from meteorology import parse_local_dt
from physics_v33 import FT, PRESSURES, approx_height_ft, profile_layers
from physics_v34 import RAIN_CODES, DRIZZLE, THUNDER, FROZEN, CONVECTIVE

VERSION="dubaosanbay-physics-v3.5"
GENERA=("Ci","Cc","Cs","Ac","As","Ns","Sc","St","Cu","Cb")
CU_SPECIES=("Cu fra","Cu hum","Cu med","Cu con")
# DATA supplier's altitude bands: low up to 3 km MSL, middle 3–8 km,
# high >=8 km. WMO genus envelopes overlap these model categories.
STEADY_CODES={61,63,65}
SHOWER_CODES={80,81,82}

def amount(r):return max(r.precipitation,r.rain,r.showers)
def positive(r):return amount(r)>0 or r.weather_code in RAIN_CODES
def contiguous(s,t):return abs((parse_local_dt(s.forecast_time)-parse_local_dt(t.forecast_time)).total_seconds())==3600
def near(rows,i):
    return [rows[j] for j in (i-1,i+1) if 0<=j<len(rows) and contiguous(rows[i],rows[j])]

def rounded(x):return None if x is None else max(100,round(x/100)*100)
def lower_round(x):return None if x is None else max(0,floor(x/100)*100)
def upper_round(x):return None if x is None else max(100,ceil(x/100)*100)
def band(a,b):
    if a is None or not finite(a) or a<0 or (b is not None and (not finite(b) or b<a)):return None
    return [lower_round(a),upper_round(b)]
def valid_height(x):return finite(x) and x>=0

def aligned_profile(r,ctx):
    """Only a coherent, same-grid vertical section of the original DATA."""
    samples=ctx.get("cloud_profile",{})
    elevation=ctx.get("grid_elevation")
    if not samples or not finite(elevation):return [],False
    ls=profile_layers(samples,elevation,r.surface_pressure)
    complete=bool(ls) and all(p in samples for p in PRESSURES if p<r.surface_pressure)
    return ls,complete

def classify(r,neighbors,ctx,base,ls,low_limit,mid_limit):
    """Return candidates for each independent layer, rainfall regime, and flags.
    Coverage, persistence, lift, humidity, precipitation form and available
    vertical depth constrain candidates; none can resolve morphology precisely.
    """
    low,mid,high=r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high
    L,M,H=(v>=10 for v in (low,mid,high))
    rain=positive(r)
    rh=r.physics_diagnostics["rh_raw_pct"]
    spread=max(0,r.physics_diagnostics["temperature_raw_c"]-r.physics_diagnostics["dewpoint_raw_c"])
    humid850=r.relative_humidity_850hPa
    humid700=r.relative_humidity_700hPa
    lift=r.vertical_velocity_700hPa
    showers=(r.weather_code in SHOWER_CODES|THUNDER or (r.showers>=.2 and r.weather_code not in DRIZZLE)
             or (r.showers>=.3 and r.cape>=500 and lift>=.07))
    def steady(x):
        return (x.weather_code not in DRIZZLE|FROZEN|CONVECTIVE|FOG and x.showers<.1
                and (x.weather_code in STEADY_CODES or x.rain>=.1)
                and x.cape<500)
    sustained=sum(steady(x) for x in neighbors)
    # Ns: precipitating deep stratiform layer; never infer from drizzle alone
    # or from a high cloud fraction, and never create a lower cloud layer.
    ns=(M and mid>=30 and r.cloud_cover>=65 and humid850>=78 and humid700>=75
        and steady(r) and sustained>=1 and (low>=25 or mid>=65))
    cb=(r.weather_code in THUNDER or (L and showers and r.cape>=1500 and lift>=.15
        and humid700>=65 and r.thunder_probability>=50))
    low_resolved=[(b,t,c) for b,t,c in ls if valid_height(b) and b<low_limit and valid_height(t) and t>=b]
    depth=max((t-b for b,t,c in low_resolved),default=None)
    if not valid_height(base):
        base=max(20,122*spread)*FT
    cu_support=(L and not cb and (showers or (r.weather_code not in DRIZZLE and
                    ((r.cape>=120 and lift>=.015 and low<85) or (r.cape>=80 and low<50 and humid850>=55 and humid700<=65)))))
    names=[]
    # Ragged low cloud can be St fractus or Cu fractus (pannus). The coarse
    # forecast cannot distinguish them; give Cu fra/St as alternatives.
    ragged=(L and low<40 and rain and not cb and not showers and rh>=80 and humid850>=75
            and base<=550*FT and (ns or r.wind_speed_10m>=16 or any(x.cloud_cover_low>=35 for x in neighbors)))
    if L:
        if cb:names.append("Cb?")
        elif ragged:names.append("Cu fra/St?")
        elif cu_support:
            if ((showers and ((r.cape>=700 and (amount(r)>=.3 or r.weather_code in SHOWER_CODES)) or (depth is not None and depth>=2200*FT)))
                  or (r.cape>=900 and lift>=.08 and humid700>=70)):
                names.append("Cu con?")
            elif ((depth is not None and depth>=900*FT) or r.cape>=350 or
                  (showers and r.cape>=180) or (lift>=.07 and humid700>=65)):
                names.append("Cu med?")
            elif not showers and ((depth is not None and depth<900*FT) or
                    (r.cape<350 and humid700<=65 and lift<.08)):
                names.append("Cu hum?")
            elif showers:names.append("Cu med/con?")
            else:names.append("Cu hum/med?")
        elif (not showers and base<=500*FT and rh>=84 and humid850>=70 and r.cape<250):
            names.append("St?" if low>=60 or r.weather_code in DRIZZLE else "St/Sc?")
        elif r.cape<500 and low>=40 and humid850>=65:names.append("Sc?")
        else:names.append("St/Sc?" if rain or humid850>=75 else "Sc/Cu?")
    if M:
        if ns:names.append("Ns?")
        elif mid>=65 and (any(x.cloud_cover_mid>=50 for x in neighbors) or humid700>=75) and not cb:names.append("As?")
        elif 10<=mid<55 and not rain and (r.cape<500 or humid700<75):names.append("Ac?")
        else:names.append("As/Ac?")
    if H:
        # These are weak shape candidates, not recognition from optical imagery.
        high_resolved=[(b,t,c) for b,t,c in ls if valid_height(b) and b>=mid_limit and valid_height(t)]
        shallow_high=any(t-b<=1500*FT for b,t,c in high_resolved)
        if high>=75 and any(x.cloud_cover_high>=65 for x in neighbors) and not cb:names.append("Cs/Ci?")
        elif high<25 and not cb:names.append("Ci?")
        elif shallow_high and high<65 and not cb:names.append("Cc/Ci?")
        else:names.append("Ci/Cs/Cc?")
    if cb and not L:names.insert(0,"Cb?")
    if not names:names=["Mây chưa rõ tầng" if r.cloud_cover>=5 or rain else "Quang mây"]
    if rain and not (L or M or cb):
        names.append("Mưa trước; chưa rõ tầng" if any(x.cloud_cover_low>=10 or x.cloud_cover_mid>=10 for x in neighbors if parse_local_dt(x.forecast_time)<parse_local_dt(r.forecast_time)) else "Chưa rõ tầng mưa")
    regime=("dông" if r.weather_code in THUNDER else "đóng băng/tuyết" if r.weather_code in FROZEN else
            "mưa rào" if r.weather_code in SHOWER_CODES or (r.showers>=.1 and r.weather_code not in DRIZZLE) else
            "mưa phùn" if r.weather_code in DRIZZLE else "mưa tầng" if ns else
            "mưa" if rain else "khả năng mưa" if r.precipitation_probability_model>=60 else "khô")
    return tuple(names),regime,ns,cb,cu_support,ragged,depth

def apply(rows,records,site):
    prior=PROFILES[site["code"]]
    for i,(r,(_,_,ctx)) in enumerate(zip(rows,records,strict=True)):
        d=r.physics_diagnostics
        old_base,old_ceiling,old_top=r.estimated_cloud_base_ft,r.estimated_ceiling_ft,r.estimated_cloud_top_ft
        old_candidate=d.get("ceiling_low_scenario_ft")
        old_low_top=d.get("marine_low_top_ft")
        old_pop=r.pop_calibrated
        # Original accumulation and weather codes are immutable.
        r.precipitation=d["precipitation_raw_mm"];r.rain=d["rain_raw_mm"];r.showers=d["showers_raw_mm"]
        low,mid,high=r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high
        L,M,H=(v>=10 for v in (low,mid,high))
        nbr=near(rows,i)
        rh=d["rh_raw_pct"];humid850=r.relative_humidity_850hPa;humid700=r.relative_humidity_700hPa
        spread=max(0,d["temperature_raw_c"]-d["dewpoint_raw_c"])
        elevation=ctx.get("grid_elevation")
        lo=max(0,(3000-elevation)*FT) if finite(elevation) else None
        hi=max(lo,(8000-elevation)*FT) if lo is not None else None
        lo_eval=lo if lo is not None else 3000*FT
        hi_eval=hi if hi is not None else 8000*FT
        ls,complete=aligned_profile(r,ctx)
        names,regime,ns,cb,cu,ragged,depth=classify(r,nbr,ctx,old_base,ls,lo_eval,hi_eval)
        r.cloud_type_hint=" · ".join(names)
        d["cloud_layers_detected"]=names
        # Use raw Pop with small bounded strengthening for sustained wet
        # stratiform or shower evidence; preserve all positive rain/codes.
        wet=.50*ramp(humid850,55,88)+.30*ramp(rh,65,92)+.20*ramp(humid700,45,83)
        pop=r.precipitation_probability_model
        a=amount(r);rain=positive(r)
        sustained=sum(positive(x) for x in nbr)/max(1,len(nbr))
        if a>0 and r.weather_code not in FROZEN:
            support=(.15+.08*ns*sustained+.03*(regime=="mưa rào"))*(.5+.5*wet)
            score=pop+(100-pop)*support*(1-exp(-a/.6))
        elif rain:score=pop
        else:score=max(0,pop-12*(1-wet)*(not (L or M)))
        r.pop_calibrated=round(max(0,min(100,score)),1)
        # Drizzle source WMO wins. Only a conservative moist, shallow,
        # non-showery trace with a low cloud candidate can add DZ risk.
        drizzle=(r.weather_code in DRIZZLE or (0<a<=.2 and r.showers==0 and not ns and not cb
                 and r.weather_code not in FROZEN|CONVECTIVE|STEADY_CODES
                 and ("St?" in names or "St/Sc?" in names) and low>=65 and wet>=.75))
        r.drizzle_risk=drizzle
        if drizzle and regime not in ("đóng băng/tuyết","dông"):regime="mưa phùn"
        r.rain_level=regime if rain else ("Rất cao" if score>=80 else "Cao" if score>=60 else "Trung bình" if score>=40 else "Thấp")
        obscured=r.weather_code in FOG and r.visibility_m is not None and r.visibility_m<1000
        base=old_base if valid_height(old_base) else None
        ceiling=old_ceiling if valid_height(old_ceiling) else None
        top=old_top if valid_height(old_top) else None
        low_top=old_low_top if valid_height(old_low_top) else None
        candidate=old_candidate if valid_height(old_candidate) else None
        # Distinguish numerical geometry vs a broad interval. Elevated parcels
        # cannot be given an LCL derived from a surface parcel.
        base_band=ceil_band=top_band=low_top_band=None
        base_band_note=ceiling_band_note=top_band_note=""
        lcl=max(20,122*spread*prior.lcl)*FT
        z850=approx_height_ft(850,r.surface_pressure,d["temperature_raw_c"])
        z700=approx_height_ft(700,r.surface_pressure,d["temperature_raw_c"])
        # At high-elevation sites below-ground levels are never used.
        cap=z850 if z850 is not None and humid850<=60 else z700 if z700 is not None and humid700<=55 else None
        if cap is not None and lo is not None:cap=min(cap,lo)
        persistent_low=any(x.cloud_cover_low>=65 for x in nbr)
        cloud_present=r.cloud_cover>=5 and (L or M or H)
        # A sparse low layer may be real without being a ceiling. Require a
        # plausible boundary-layer parcel before expanding the base coverage.
        if cloud_present and L and base is None and low>=15 and lcl<lo_eval and (rh>=82 or humid850>=80) and not obscured:
            base=lcl
        # Resolved layer boundaries: allow a low layer to extend into mid/high.
        # Require the profile's corresponding reported layer to be present.
        def matching(b,u):
            if not valid_height(b):return False
            return (b<lo_eval and L) or (lo_eval<=b<hi_eval and M) or (b>=hi_eval and H)
        resolved=[(b,u,c) for b,u,c in ls if matching(b,u)]
        if cloud_present and resolved:
            b,u,c=resolved[0]
            if b<lo_eval and L:
                # Preserve the lower existing safety scenario; profile is grid.
                base=b
                if valid_height(u) and u>=b and u<=lo_eval:low_top=u
                elif low_top is not None and low_top<base:low_top=None
            elif not L and not (M and b>=hi_eval) and all(valid_height(x[0]) for x in ls):
                base=b
            dense=next((b for b,u,c in resolved if c>=65 and ((b<lo_eval and low>=65) or (lo_eval<=b<hi_eval and mid>=65) or (b>=hi_eval and high>=65))),None)
            if dense is not None and base is not None and dense>=base and not obscured:
                ceiling=dense
                if dense<lo_eval:candidate=min(dense,candidate) if candidate is not None else dense
        # Highest boundary from complete profile only, including a clear level
        # above every cloudy layer and matching the highest model band.
        profile_top=complete and bool(ls) and all(valid_height(t) for b,t,c in ls)
        if profile_top and cloud_present:
            highest=max(t for b,t,c in ls)
            expected=hi_eval if H else lo_eval if M else 0
            if highest>=expected and (M or H or cb or cu or highest<=lo_eval) and highest>=max(base or 0,ceiling or 0,low_top or 0):top=highest
        # Reduce ceiling gaps only for a dense continuous moist shallow deck.
        if cloud_present and L and base is not None and low>=65 and not obscured:
            candidate=min(candidate,base) if candidate is not None else base
            coupled=low>=80 or (low>=70 and persistent_low and humid850>=78 and (ns or "St?" in names or "Sc?" in names))
            if coupled and not cb:
                if ceiling is None:ceiling=base
                elif (site["code"]!="VVTX" and low>=95 and persistent_low and "St?" in names and
                      humid850>=85 and rh>=90 and r.cape<120 and not cu):
                    # Promote only the newly classified very dense stable St
                    # deck to the central estimate; avoid applying another
                    # generic gap multiplier on top of V3.4.
                    ceiling=base
            if ceiling is not None:ceiling=max(base,ceiling)
        if not obscured and candidate is None and base is not None and L and 55<=low<65 and persistent_low and humid850>=85 and rh>=85 and (ns or drizzle):
            # A conditional low-deck scenario, never a central ceiling value.
            candidate=base
        # Low top: a dry pressure level provides a cap scenario, not a
        # measurement. Convection with large CAPE cannot be capped this way.
        shallow=not cb and not (cu and ("Cu con?" in names or "Cu med/con?" in names)) and not ns and r.cape<600
        if base is not None and L and base<lo_eval and shallow and not obscured:
            if cap is not None and cap>base+200 and (low>=20 or (low>=15 and rh>=85)):
                bound=max(base,cap)
                if low_top is None:low_top=base+.40*(bound-base)
                low_top=min(bound,max(base,low_top))
                low_top_band=band(base,bound)
            elif low_top is not None and low_top<base:low_top=None
            elif lo is not None and lo>=base:low_top_band=band(base,lo)
        if low_top is not None and base is not None and low_top<base:low_top=None
        if ceiling is not None and low_top is not None and L and ceiling<lo_eval and ceiling>low_top:
            # A previously identified top cannot lie below its own ceiling.
            if profile_top:low_top=None
            else:low_top=ceiling
        if top is None and cloud_present and L and not (M or H or cb) and shallow:top=low_top
        # Do not invent a numeric height from area coverage only. Report the
        # DATA model band for unresolved base/ceiling/top, clearly marked as
        # a band rather than a calibrated confidence interval.
        if cloud_present and lo is not None:
            if base is None:
                if L:base_band=band(0,lo);base_band_note="Dải tầng thấp; chưa rõ chân"
                elif M:base_band=band(lo,hi);base_band_note="Dải tầng trung; chưa rõ chân"
                elif H:base_band=band(hi,None);base_band_note="Dải tầng cao; chưa rõ chân"
            if not obscured and ceiling is None:
                if candidate is not None and L:
                    bound=low_top_band[1] if low_top_band and low_top_band[1] is not None else lo
                    if bound>=candidate:ceil_band=band(candidate,bound);ceiling_band_note="Kịch bản trần thấp"
                elif low>=65:
                    ceil_band=band(0,lo);ceiling_band_note="Tầng thấp có thể là trần"
                elif mid>=65:
                    ceil_band=band(lo,hi);ceiling_band_note="Tầng trung có thể là trần"
                elif high>=65 and not rain and not (L or M):
                    ceil_band=band(hi,None);ceiling_band_note="Tầng cao có thể là trần"
                elif rain:
                    ceiling_band_note="Có mưa; chưa rõ trần"
            if top is None:
                if H:top_band=band(hi,None);top_band_note="Tầng cao; chưa rõ đỉnh"
                elif cb or (cu and ("Cu con?" in names or "Cu med/con?" in names)):
                    top_band=None;top_band_note="Đối lưu sâu; chưa rõ đỉnh"
                elif M:top_band=band(lo,hi);top_band_note="Tầng trung; chưa rõ đỉnh"
                elif L and shallow:
                    top_band=low_top_band or band(base if base is not None else 0,lo)
                    top_band_note="Kịch bản lớp thấp" if low_top_band else "Dải tầng thấp; chưa rõ đỉnh"
        if obscured:
            ceiling=candidate=ceil_band=None
            ceiling_band_note="Có thể che khuất; chưa rõ tầm nhìn thẳng đứng"
        if base is not None and ceiling is not None and ceiling<base:ceiling=base
        if top is not None and max(base or 0,ceiling or 0,low_top or 0)>top:
            # Conflicting independent estimates: abstain from numeric top.
            top=None
        if top is not None and (M or H) and not profile_top and not d.get("cloud_profile_used"):
            top=None
        r.estimated_cloud_base_ft=rounded(base);r.estimated_ceiling_ft=rounded(ceiling);r.estimated_cloud_top_ft=rounded(top)
        low_scenario=max(100,lower_round(candidate)) if candidate is not None else None
        # Retain separated safety scenario only when there is low-deck evidence.
        r.ceiling_range_ft=([low_scenario,max(rounded(ceiling),low_scenario)] if low_scenario is not None and ceiling is not None else None)
        r.ceiling_risk=("che khuất" if obscured else "có khả năng dưới 500 ft" if low_scenario is not None and low_scenario<500 else
            "có khả năng dưới 1000 ft" if low_scenario is not None and low_scenario<1000 else
            "chưa đủ dữ liệu" if ceiling is None else "chưa có dấu hiệu")
        r.ceiling_note=("Có thể che khuất; chưa có tầm nhìn thẳng đứng" if obscured else
                        "Trần ước lượng từ DATA, không phải quan trắc" if ceiling is not None else
                        ceiling_band_note or "Chưa đủ dữ liệu xác định trần")
        upper="trung/cao" if M and H else "cao" if H else "trung" if M else ""
        note=("Đỉnh từ hồ sơ DATA" if top is not None and profile_top else "Đỉnh lớp thấp (ước lượng)" if top is not None else
              top_band_note or ("Có mây "+upper+"; chưa rõ đỉnh" if upper else "Đối lưu; chưa rõ đỉnh" if cb or cu else "Chưa xác định đỉnh"))
        d.update(version=VERSION,cloud_physics_v35=True,cloud_genus_candidates=names,
                 cloud_genus_evidence="Ứng viên hình thái, không phải quan trắc",
                 cloud_v35_profile_used=bool(resolved or (profile_top and top is not None)),
                 cloud_base_band_ft=base_band,cloud_ceiling_band_ft=ceil_band,cloud_top_band_ft=top_band,
                 cloud_base_band_note=base_band_note,cloud_ceiling_band_note=ceiling_band_note,
                 cloud_top_band_note=top_band_note,low_deck_top_band_ft=low_top_band,
                 cloud_base_v34_ft=old_base,ceiling_v34_ft=old_ceiling,cloud_top_v34_ft=old_top,
                 cloud_rain_regime=regime,cloud_ns_candidate=ns,cloud_cb_candidate=cb,
                 cloud_cu_candidate=cu,cloud_ragged_candidate=ragged,rain_index_v34=old_pop,rain_moisture_support=round(wet,3),
                 marine_low_top_ft=rounded(low_top),marine_upper_cloud=upper,marine_convective=cb or cu,
                 marine_cloud_top_note=note,low_deck_ceiling_candidate_ft=low_scenario,
                 ceiling_range_ft=r.ceiling_range_ft,ceiling_low_scenario_ft=low_scenario,
                 ceiling_high_scenario_ft=r.ceiling_range_ft[1] if r.ceiling_range_ft else None)
    return rows
