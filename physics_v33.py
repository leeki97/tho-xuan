"""V3.3 Marine Physics: separate the low deck from upper-layer cloud signals.

Raw-only experimental scenarios, not measurements or calibrated sky coverage.
No numeric high-layer height from a grid cloud fraction. Pressure-level coverage
may be used if the same DATA Best Match payload contains a resolved profile.
"""
from datetime import timedelta
from math import log
from airport_physics import PROFILES, FOG, ramp, finite
from meteorology import parse_local_dt

VERSION = "dubaosanbay-physics-v3.3"
MARINE_GROUPS = frozenset(("Đảo và bán đảo", "Hoàng Sa", "Trường Sa"))
PRESSURES = (1000,975,950,925,900,850,800,700,600,500,400,300,250,200,150,100)
FT = 1/.3048
CONVECTIVE = {80,81,82,95,96,99}

def marine(site):
    return site.get("group") in MARINE_GROUPS

def approx_height_ft(pressure, surface, temp):
    """Hypsometric AGL proxy, not an observed geopotential height.
    Assumed mean lapse correction of 4 K (850) / 9 K (700) only."""
    if surface <= pressure+15:
        return None
    mean = max(230., min(315., temp+273.15-(4 if pressure==850 else 9)))
    return 287.05*mean/9.80665*log(surface/pressure)*FT

def profile_layers(profile, elevation, surface):
    """Return sample-based cloud-layer scenarios if contiguous, same-grid
    raw cloud fractions and geopotential heights are available.
    A cloud-covered last sample without a clear sample above has unknown top.
    No interpolation across missing levels; no extrapolation below ground.
    """
    if not finite(elevation) or not profile:
        return []
    points=[]
    for p in PRESSURES:
        if p>=surface:continue
        v=profile.get(p)
        if v is None:
            points.append(None);continue
        z,c=v
        z=(z-elevation)*FT
        if z<0:continue
        if points and points[-1] is not None and z<=points[-1][0]:
            return []
        points.append((z,c))
    layers=[]; prev=None; active=None
    for point in points+[None]:
        if point is None:
            if active:
                layers.append((active[0],None,active[1]))
                active=None
            prev=None;continue
        z,c=point
        if c>=20:
            if active is None:
                # A first cloudy sample is not a resolved cloud base.
                b=(prev[0]+(z-prev[0])*(20-prev[1])/(c-prev[1])) if prev is not None and prev[1]<20 else None
                active=[b,c]
            else:active[1]=max(active[1],c)
        elif active:
            top=prev[0]+(z-prev[0])*(prev[1]-20)/(prev[1]-c)
            layers.append((active[0],top,active[1]))
            active=None
        prev=point
    return layers

def apply(rows,records,site):
    """Only cloud fields/diagnostics change after the V3.2 phenom pipeline."""
    is_marine=marine(site)
    p=PROFILES[site["code"]]
    previous=None
    for r,(_,_,context) in zip(rows,records,strict=True):
        d=r.physics_diagnostics
        d["version"]=VERSION
        if not is_marine:continue
        old=(r.estimated_cloud_base_ft,r.estimated_ceiling_ft,r.estimated_cloud_top_ft)
        low,mid,high=r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high
        # The exact old forecast for visibility, weather, wind and rain remains.
        spread=max(0.,d["temperature_raw_c"]-d["dewpoint_raw_c"])
        temp=d["temperature_raw_c"]
        z850=approx_height_ft(850,r.surface_pressure,temp)
        z700=approx_height_ft(700,r.surface_pressure,temp)
        cap=None;cap_level=None
        # A dry pressure sample supports a *possible* shallow cap; without
        # upper air temperatures this is not a diagnosis of an inversion.
        if z850 and r.relative_humidity_850hPa<=60:
            cap=z850;cap_level=850
        elif z700 and r.relative_humidity_700hPa<=55:
            cap=min(z700,3000*FT);cap_level=700
        conv=(r.weather_code in CONVECTIVE or r.cape>=500 or
              max(d["rain_raw_mm"],d["showers_raw_mm"],d["precipitation_raw_mm"])>=3)
        t=parse_local_dt(r.forecast_time)
        persistent=previous is not None and t-previous[0]==timedelta(hours=1) and previous[1]>=65
        previous=(t,low)
        obscured=r.weather_code in FOG and r.visibility_m is not None and r.visibility_m<1000
        upper="cao" if high>=20 else "trung" if mid>=20 else ""
        # Keep sparse low cloud distinct from upper coverage. The LCL is a
        # parcel proxy with the site prior, not a measured elevated cloud base.
        lcl=max(20.,122.*spread*p.lcl)*FT
        base=ceiling=top=low_top=low_candidate=None; ceiling_range=None
        if r.cloud_cover>=5 and low>=20:
            if low>=35 and finite(old[0]) and old[0]<3000*FT:
                base=old[0]
            elif lcl<3000*FT:
                base=lcl
        if base is not None:
            # Layer top from a plausible dry-level cap, NOT cloud area.
            # The old top may be influenced by unrelated mid/high cloud.
            # Use a central scenario 35% of the distance to the dry sample
            # with the entire interval as uncertainty; no cap in convection.
            if not conv and cap is not None and cap>base+200:
                low_top=min(cap,base+.35*(cap-base))
            elif not conv and not upper and finite(old[2]) and base<=old[2]<=3000*FT:
                # Explicitly label the V3.2 fallback (no dry layer evidence).
                low_top=old[2]
            # Conditional ceiling of the same low deck; no artificial offset
            # for a continuous layer. Grid area fraction is not BKN/OVC.
            if low>=65 and not obscured:
                low_candidate=base
                support=low>=80 or (persistent and (cap is not None or r.relative_humidity_850hPa>=75))
                if support and not conv:
                    ceiling=base
                    ceiling_range=[base,max(base,low_top if low_top is not None else min(3000*FT,max(base,old[1] or base)))]
                elif finite(old[1]) and old[1]>=base and low>=65:
                    # preserve the old low-ceiling estimate in active weather;
                    # no mixing a high-layer number into the low cloud range.
                    ceiling=max(base,min(old[1],3000*FT))
                    ceiling_range=[base,ceiling]
        # A resolved raw pressure-level profile replaces scenarios only when
        # it resolves all cloud layer boundaries that are reported. A gap or
        # open layer stays unknown instead of manufacturing a high top.
        layers=profile_layers(context.get("cloud_profile"),context.get("grid_elevation"),r.surface_pressure)
        profile_used=False
        if layers and r.cloud_cover>=5:
            low_layers=[(b,u,c) for b,u,c in layers if b is not None and b<3000*FT]
            if low>=20 and low_layers:
                b,u,c=low_layers[0]
                base=b
                low_top=u if u is not None and u<=3000*FT else None
                low_candidate=b if c>=65 and low>=65 else None
                ceiling=b if c>=65 and low>=65 and not obscured else None
                ceiling_range=[b,max(b,low_top or b)] if ceiling is not None else None
                profile_used=True
            # Only estimate an upper top if it has a clear sample above and
            # is consistent with the reported upper layer category.
            complete=all(p in context.get("cloud_profile",{}) for p in PRESSURES if p<r.surface_pressure)
            if upper and complete and all(u is not None for b,u,c in layers):
                highest=max(u for b,u,c in layers)
                expected=(8000 if upper=="cao" else 3000)*FT
                if highest>=max(expected,base or 0):
                    top=highest;profile_used=True
                    if low<20 and all(b is not None for b,u,c in layers):
                        b,u,c=layers[0]
                        if b>=3000*FT:
                            base=b
                            dense=next((b for b,u,c in layers if c>=65),None)
                            if dense is not None and max(mid,high)>=65 and not obscured:
                                ceiling=dense;ceiling_range=[dense,dense]
        if top is None and not upper and not conv:
            top=low_top
        # Do not turn modeled obscuration into an invented vertical visibility.
        if obscured:
            ceiling=low_candidate=None;ceiling_range=None
        def rnd(v):return max(100,round(v/100)*100) if v is not None else None
        r.estimated_cloud_base_ft=rnd(base)
        r.estimated_ceiling_ft=rnd(ceiling)
        r.estimated_cloud_top_ft=rnd(top)
        r.ceiling_range_ft=[rnd(v) for v in ceiling_range] if ceiling_range else None
        r.ceiling_note=("Có thể che khuất; chưa có tầm nhìn thẳng đứng" if obscured else
                        "Ước lượng lớp thấp từ DATA; không phải lượng mây tại sân bay" if ceiling is not None else
                        "Chưa đủ dữ liệu xác định trần mây")
        r.ceiling_risk=("che khuất" if obscured else "có khả năng dưới 500 ft" if low_candidate is not None and low_candidate<500 else
                        "có khả năng dưới 1000 ft" if low_candidate is not None and low_candidate<1000 else
                        "chưa đủ dữ liệu" if ceiling is None else "chưa có dấu hiệu")
        if conv:
            top_note="Đối lưu có thể phát triển; chưa rõ đỉnh" if top is None else "Đỉnh từ hồ sơ mây DATA"
        elif upper:
            top_note=f"Có mây {upper}; chưa rõ đỉnh" if top is None else "Đỉnh từ hồ sơ mây DATA"
        else:
            top_note="Đỉnh lớp thấp (ước lượng)" if top is not None else "Chưa xác định đỉnh"
        # Keep all old data as diagnostics for audit, not displayed as real heights.
        d.update(marine_physics=True,cloud_base_v32_ft=old[0],ceiling_v32_ft=old[1],cloud_top_v32_ft=old[2],
                 marine_upper_cloud=upper,marine_convective=conv,marine_cap_pressure_hpa=cap_level,
                 marine_cap_proxy_ft=rnd(cap),marine_profile_used=profile_used,marine_cloud_top_note=top_note,
                 marine_low_top_ft=rnd(low_top),marine_low_base_ft=rnd(base) if low>=20 else None,marine_lcl_proxy_ft=rnd(lcl),
                 low_deck_ceiling_candidate_ft=rnd(low_candidate),ceiling_range_ft=r.ceiling_range_ft,
                 ceiling_low_scenario_ft=rnd(low_candidate),ceiling_high_scenario_ft=r.ceiling_range_ft[1] if r.ceiling_range_ft else None)
    return rows
