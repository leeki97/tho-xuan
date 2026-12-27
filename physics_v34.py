"""V3.4 Cloud–Rain: raw-only, layer-resolved screening for every DATA site.
Coverage is instantaneous; precipitation is accumulation in the preceding hour.
All thresholds and parcel/cap estimates are hypotheses, not calibrated probabilities
or cloud observations. No cloud height is inferred from upper coverage alone.
"""
from datetime import timedelta
from math import exp, floor
from airport_physics import PROFILES, FOG, ramp, finite
from meteorology import parse_local_dt
from physics_v33 import PRESSURES, FT, CONVECTIVE, approx_height_ft, profile_layers, marine

VERSION="dubaosanbay-physics-v3.4"
RAIN_CODES={51,53,55,56,57,61,63,65,66,67,80,81,82,95,96,99}
DRIZZLE={51,53,55,56,57}
THUNDER={95,96,99}
FROZEN={56,57,66,67,71,73,75,77,85,86}
LOW_LIMIT=3000*FT

def valid_low(v):return finite(v) and 0<v<=LOW_LIMIT

def apply(rows,records,site):
    prior=PROFILES[site["code"]]
    previous=None
    for r,(_,_,context) in zip(rows,records,strict=True):
        d=r.physics_diagnostics
        old_base,old_ceil,old_top=r.estimated_cloud_base_ft,r.estimated_ceiling_ft,r.estimated_cloud_top_ft
        old_candidate=d.get("ceiling_low_scenario_ft")
        old_pop=r.pop_calibrated
        # Restore exact raw water amounts. Do not add component accumulations.
        r.precipitation=d["precipitation_raw_mm"]
        r.rain=d["rain_raw_mm"];r.showers=d["showers_raw_mm"]
        amount=max(r.precipitation,r.rain,r.showers)
        rain=amount>0 or r.weather_code in RAIN_CODES
        low,mid,high=r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high
        L,M,H=(v>=10 for v in (low,mid,high))
        upper=M or H
        t=parse_local_dt(r.forecast_time)
        consecutive=previous is not None and t-previous[0]==timedelta(hours=1)
        persist=consecutive and previous[1]>=65
        previous_lower=consecutive and max(previous[1:])>=10
        previous=(t,low,mid)
        # The rain code or showers are stronger evidence than CAPE alone.
        active=(r.weather_code in CONVECTIVE or r.showers>=.1 or
                (r.cape>=500 and r.vertical_velocity_700hPa>=.08 and r.thunder_probability>=40))
        deep=active or r.cape>=500 or amount>=3
        names=[]
        if L:
            names.append("Cu/Sc" if active else "St/Sc" if low>=45 and r.relative_humidity_850hPa>=70 else "Mây thấp")
        if M:names.append("As/Ac" if not active else "Mây trung")
        if H:names.append("Mây cao" if rain or active else "Ci/Cs/Cc")
        if r.weather_code in THUNDER or (active and r.cape>=800 and r.thunder_probability>=50):
            names.append("Cb?")
        if not names:names=["Mây chưa rõ tầng" if r.cloud_cover>=5 or rain else "Quang mây"]
        if rain and not (L or M):
            names.append("Chưa rõ tầng mưa" if not previous_lower else "Mưa giờ trước; chưa rõ tầng")
        r.cloud_type_hint=" · ".join(names)
        # Bounded rain-screening score. No upper-cloud-area enhancement.
        wet=(.5*ramp(r.relative_humidity_850hPa,55,85)+.3*ramp(d["rh_raw_pct"],65,90)+
             .2*ramp(r.relative_humidity_700hPa,45,80))
        pop=r.precipitation_probability_model
        if amount>0:
            score=pop+(100-pop)*.20*(1-exp(-amount/.6))*(.5+.5*wet)
        elif rain:score=pop
        else:score=max(0,pop-12*(1-wet)*(not (L or M)))
        r.pop_calibrated=round(max(0,min(100,score)),1)
        r.drizzle_risk=(r.weather_code in DRIZZLE or
                        (0<amount<.35 and r.showers==0 and r.weather_code not in FROZEN|CONVECTIVE
                         and low>=65 and wet>=.7 and not active))
        r.rain_level=("Mưa phùn" if r.drizzle_risk else "Rất cao" if score>=80 else
                      "Cao" if score>=60 else "Trung bình" if score>=40 else "Thấp")

        obscured=r.weather_code in FOG and r.visibility_m is not None and r.visibility_m<1000
        base=ceiling=top=low_top=candidate=None
        interval=None
        lcl=max(20.,122*max(0,d["temperature_raw_c"]-d["dewpoint_raw_c"])*prior.lcl)*FT
        z850=approx_height_ft(850,r.surface_pressure,d["temperature_raw_c"])
        z700=approx_height_ft(700,r.surface_pressure,d["temperature_raw_c"])
        cap=(z850 if z850 is not None and r.relative_humidity_850hPa<=60 else
             min(z700,LOW_LIMIT) if z700 is not None and r.relative_humidity_700hPa<=55 else None)
        if r.cloud_cover>=5 and low>=20:
            if valid_low(old_base) and (low>=35 or marine(site)):base=old_base
            elif lcl<LOW_LIMIT:base=lcl
            if base is not None:
                # Never retain an upper-cloud-derived top as a low deck top.
                old_low=d.get("marine_low_top_ft") if marine(site) else old_top if not upper else None
                if not deep:
                    if valid_low(old_low) and old_low>=base:low_top=old_low
                    if cap is not None and cap>base+200:
                        proxy=base+.35*(cap-base)
                        low_top=proxy if low_top is None else min(proxy,low_top)
                if low>=65 and not obscured:
                    candidate=min(base,old_candidate) if valid_low(old_candidate) else base
                    if valid_low(old_ceil):ceiling=max(base,old_ceil)
                    elif low>=80 or (persist and r.relative_humidity_850hPa>=75):
                        ceiling=base
                    if ceiling is not None and site["code"]!="VVTX" and low>=85 and not deep and (persist or cap is not None or r.relative_humidity_850hPa>=80):
                        ceiling=base+.5*(ceiling-base)
                    if low_top is not None and ceiling is not None:
                        # The ceiling is within its own deck, not the top of an upper layer.
                        ceiling=min(ceiling,low_top)
                    if ceiling is not None:interval=[candidate,max(ceiling,low_top or ceiling)]
        # Use pressure-level geometry only when the DATA same-grid profile is
        # consistent with the independent layer fractions; never bridge a gap.
        profile=context.get("cloud_profile",{})
        elev=context.get("grid_elevation")
        layers=profile_layers(profile,elev,r.surface_pressure)
        complete=bool(profile) and all(p in profile for p in PRESSURES if p<r.surface_pressure)
        used=False
        if layers and r.cloud_cover>=5:
            # Layer bands are approximate MSL; all published heights remain AGL.
            lo_lim=max(0,(3000-elev)*FT);mid_lim=max(lo_lim,(8000-elev)*FT)
            resolved=[(b,u,c) for b,u,c in layers if b is not None]
            low_layers=[(b,u,c) for b,u,c in resolved if b<lo_lim]
            if low>=20 and low_layers:
                b,u,c=low_layers[0]
                if u is not None and u<=lo_lim and b<=u:
                    base=b;low_top=u;used=True
                    candidate=min(b,candidate) if candidate is not None else b if low>=65 else None
                    if low>=65 and c>=65 and not obscured:ceiling=b
                    elif ceiling is not None:ceiling=max(b,min(ceiling,u))
                    interval=[candidate if candidate is not None else b,max(ceiling,u)] if ceiling is not None else None
            if complete and all(u is not None for b,u,c in layers):
                highest=max(u for b,u,c in layers)
                expected=mid_lim if H else lo_lim if M else 0
                if highest>=expected and (upper or deep or highest<=lo_lim) and highest>=max(base or 0,ceiling or 0,low_top or 0):
                    top=highest;used=True
                    if not L and upper and len(resolved)==len(layers) and resolved[0][0]>=lo_lim:
                        base=resolved[0][0]
                        dense=next((b for b,u,c in resolved if c>=65),None)
                        if dense is not None and max(mid,high)>=65 and not obscured:
                            ceiling=dense;interval=[dense,dense]
        if top is None and not upper and not deep:top=low_top
        if obscured:ceiling=candidate=interval=None
        # Do not erase a severe low scenario merely because another higher
        # layer was present in the old system. It still needs raw low coverage.
        def rnd(v):return max(100,round(v/100)*100) if v is not None else None
        def conservative(v):return max(100,floor(v/100)*100) if v is not None else None
        r.estimated_cloud_base_ft=rnd(base)
        r.estimated_ceiling_ft=rnd(ceiling)
        r.estimated_cloud_top_ft=rnd(top)
        r.ceiling_range_ft=[conservative(interval[0]),rnd(interval[1])] if interval else None
        r.ceiling_note=("Có thể che khuất; chưa có tầm nhìn thẳng đứng" if obscured else
            "Ước lượng từ DATA; không phải quan trắc tại sân bay" if ceiling is not None else "Chưa đủ dữ liệu xác định trần mây")
        r.ceiling_risk=("che khuất" if obscured else "có khả năng dưới 500 ft" if candidate is not None and candidate<500 else
            "có khả năng dưới 1000 ft" if candidate is not None and candidate<1000 else
            "chưa đủ dữ liệu" if ceiling is None else "chưa có dấu hiệu")
        upper_name="trung/cao" if M and H else "cao" if H else "trung" if M else ""
        note=("Đỉnh từ hồ sơ mây DATA" if top is not None and used else
              "Đỉnh lớp thấp (ước lượng)" if top is not None else
              "Có mây "+upper_name+"; chưa rõ đỉnh" if upper else
              "Đối lưu; chưa rõ đỉnh" if deep else "Chưa xác định đỉnh")
        # Legacy UI diagnostic aliases retained so charts and comparison share
        # exactly the same results; the marine scope flag remains fifteen sites.
        d.update(version=VERSION,cloud_physics_v34=True,cloud_profile_used=used,
                 cloud_base_v33_ft=old_base,ceiling_v33_ft=old_ceil,cloud_top_v33_ft=old_top,
                 cloud_layers_detected=tuple(names),rain_index_v33=old_pop,rain_index_raw_pop=pop,
                 rain_accumulation_window="preceding hour",rain_moisture_support=round(wet,3),
                 marine_low_top_ft=rnd(low_top),marine_upper_cloud=upper_name,
                 marine_convective=deep,marine_cloud_top_note=note,
                 low_deck_ceiling_candidate_ft=conservative(candidate),ceiling_range_ft=r.ceiling_range_ft,
                 ceiling_low_scenario_ft=conservative(candidate),ceiling_high_scenario_ft=r.ceiling_range_ft[1] if r.ceiling_range_ft else None)
    return rows
