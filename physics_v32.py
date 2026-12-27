"""Raw-only DUBAOSANBAY V3.2: regime-conditioned optics and cloud layers.

None of the bounded gates is a trained probability or a measured cloud profile.
Keep raw severe visibility and a conservative low scenario; do not use live METAR.
"""
from datetime import timedelta
from math import log
from statistics import median
from airport_physics import PROFILES, K, beta, ramp, clip, FOG, DZ
from meteorology import parse_local_dt
from physics_v31 import prepare as v31_prepare
from site_profiles import REGIMES

VERSION = "dubaosanbay-physics-v3.2"
SHOWERS={80,81,82,95,96,99}
HEAVY={65,67,82,95,96,99}

def prepare(rows, records, site, cycle=None):
    rows=v31_prepare(rows,records,site,cycle=cycle)
    p=PROFILES[site["code"]]; g=REGIMES[site["code"]]
    prev=None; prev_time=None; prev_fog=0.; prev_deck=0.
    for r,(_,members,context) in zip(rows,records,strict=True):
        d=r.physics_diagnostics; now=parse_local_dt(r.forecast_time)
        consecutive=prev_time is not None and now-prev_time==timedelta(hours=1)
        rh=d["rh_raw_pct"]; spread=max(0.,d["temperature_raw_c"]-d["dewpoint_raw_c"])
        wind=d["wind_raw_kmh"]/3.6; amount=max(d["precipitation_raw_mm"],d["rain_raw_mm"],d["showers_raw_mm"])
        raw=float(r.visibility_raw); old=float(r.visibility_m)
        vals=sorted(float(v) for v in members.values() if isinstance(v,(int,float)) and v>=0)
        # ECMWF already diagnoses fog, precipitation and aerosol extinction.
        # Work on the existing output once, not an additive correction for rain.
        saturated=ramp(rh,93,99)*(1-ramp(spread,.25,1.2))
        mixing=ramp(wind,2.0,5.5)
        dry=ramp(spread,.45,1.5)*(1-ramp(rh,94,99))
        wet_rain=1-ramp(amount,2.5,7.0)
        agreement_low=sum(v<1000 for v in vals)
        # Maintain a low scenario even when the primary estimate can reasonably
        # recover. Severe raw visibility / fog and heavy precipitation are protected.
        low=min(round(raw),round(old),d["visibility_low_scenario_m"])
        recovery=0.; consensus=0.; candidate=old
        valley_mist=0.
        if site["code"]!="VVTX" and raw>=1000 and r.weather_code not in FOG|HEAVY and amount<7:
            # A weak rain/mist residual in unsaturated, ventilated air should not
            # turn an otherwise good model estimate into an automatic fog alarm.
            baseline=max(1.,float(d["baseline_m"]))
            if baseline>old and raw>=3000 and amount<.35:
                weaken=.65*ramp(spread,.8,2.8)*(1-ramp(rh,88,98))*(.55+.45*mixing)
                # Reduce the existing extinction residual, not raw rain extinction.
                candidate=max(candidate,K/(beta(baseline)+(beta(old)-beta(baseline))*(1-weaken)))
                recovery=weaken
            # During mixed coastal/ventilated rain, a genuinely different NWP
            # member may disagree with Best Match. This is a bounded ensemble
            # compromise, not a correction of observed rain. Keep the low scenario.
            high=[v for v in vals if v>=max(6000,2.5*raw)]
            if len(vals)>=2 and high and 1000<=raw<5000:
                alt=median(high)
                # Lower influence in sheltered basins, near saturation, or heavy rain.
                trust=(.52+.20*(1-g.shelter))*mixing*(.45+.55*dry)*wet_rain
                if len(high)==1 and len(vals)>=3:trust*=.8
                trust*=ramp(alt/raw,2.5,4.5)
                # No reliance on a single outlier without a true second model.
                if trust>0:
                    blend=K/((1-trust)*beta(raw)+trust*beta(alt))
                    candidate=max(candidate,min(raw*2.2,alt,blend))
                    consensus=trust
            # Do not increase visibility without physical support beyond old or raw.
            r.visibility_m=round(min(35000,max(old,candidate)))
        # A moist shallow layer capped by much drier midlevels may retain local
        # mist despite the coarse surface RH. This is only a scenario: there
        # is no aerosol or subgrid inversion measurement in the raw archive.
        if r.surface_pressure>865 and raw>=3000 and r.weather_code not in FOG|HEAVY and amount<.35 and consecutive:
            valley_mist=ramp(r.cloud_cover_low,80,98)*ramp(r.relative_humidity_850hPa,85,96)
            valley_mist*=(1-ramp(r.relative_humidity_700hPa,35,60))*(1-ramp(r.cape,100,450))
            valley_mist*=(1-ramp(wind,1.2,3.5))*ramp(rh,80,92)*(.45+.55*g.shelter)
            valley_mist*=ramp(prev.cloud_cover_low,70,95)
            if valley_mist>0:
                # Max residual, not double counting a humid-layer extinction.
                low=min(low,round(K/(beta(raw)+max(0.0012*valley_mist,beta(old)-beta(raw)))))
        # Persisted saturated fog risk: use actual severe member evidence. No
        # speculative LWC or probabilistic extrapolation from just surface RH.
        fog_support=saturated*max(d.get("radiation",0.),d.get("advection",0.),
                                   d.get("stratus",0.),1. if r.weather_code in FOG else 0.)
        fog_support=clip(fog_support)
        if consecutive: fog_support=.7*fog_support+.3*prev_fog
        if raw>=1000 and agreement_low>=2 and saturated>=.65 and consecutive and prev_fog>=.35:
            serious=median(vals[:agreement_low])
            low=min(low,round(serious))
        # Never relax a severe raw forecast or explicit fog.
        if raw<1000 or r.weather_code in FOG:
            r.visibility_m=min(round(raw),round(old))
        low=min(low,r.visibility_m)
        # No false assertion of measured cloud layer. For convective rain
        # with a dry subcloud layer undo the inherited fixed 50–150 m rain cap.
        base=r.estimated_cloud_base_ft; top=r.estimated_cloud_top_ft
        old_base=base; old_top=top; old_ceil=r.estimated_ceiling_ft
        primary_deck=0.; low_deck_candidate=None
        lcl_ft=max(20.,122.*max(0.,r.temperature_2m-r.dew_point_2m)*p.lcl)/.3048
        shower_signal=1. if r.weather_code in SHOWERS else ramp(d["showers_raw_mm"],.3,2.)
        base_gate=shower_signal*ramp(spread,2.,5.)*(1-ramp(r.cloud_cover_low,65,95))
        if base is not None and top is not None and 20<=r.cloud_cover_low and lcl_ft>base and base_gate>0:
            # LCL is a parcel estimate, not a blanket lower bound for elevated layers.
            base=round(min(top,(1-.7*base_gate)*base+.7*base_gate*lcl_ft))
            r.estimated_cloud_base_ft=base
        # Estimate how strongly a broad low deck is tied to the surface.
        # 850-hPa RH is not usable for a layer below ground on elevated sites.
        valid850=r.surface_pressure>865
        column=ramp(r.relative_humidity_850hPa,80,96) if valid850 else 0.
        deck=ramp(r.cloud_cover_low,75,98)*ramp(rh,78,89)*column
        deck*=1-ramp(r.cape,100,800)
        deck*=1-.65*shower_signal
        if consecutive: deck*=.65+.35*prev_deck
        else: deck*=.75
        deck=clip(deck)
        # A dry 850-hPa layer over a shallow, nonconvective deck constrains a
        # possible top, while moist/convective/multilayer cases retain V3.1.
        # Hypsometric height uses only a rough layer temperature; not a sounding.
        top_gate=0.; z850=None
        if valid850 and base is not None and top is not None and r.cloud_cover_low>=35:
            tmean=max(230.,min(315.,d["temperature_raw_c"]+273.15-4.0))
            z850=287.05*tmean/9.80665*log(r.surface_pressure/850.)/.3048
            top_gate=(1-ramp(r.relative_humidity_850hPa,55,80))*ramp(r.cloud_cover_low,35,85)
            top_gate*= (1-ramp(r.cape,100,500))*(1-ramp(max(r.cloud_cover_mid,r.cloud_cover_high),10,35))
            if z850>base+200 and top_gate>0:
                target=min(top,max(base+200,.9*z850))
                top=round(max(base,(1-.65*top_gate)*top+.65*top_gate*target))
                r.estimated_cloud_top_ft=top
        if base is not None and top is not None and old_ceil is not None and r.ceiling_range_ft:
            old_gap=max(0.,old_ceil-old_base)
            # The broad, wet, nearly solid low deck may itself be the ceiling.
            # This conditional candidate avoids a universal ~1–2 kft offset.
            # A fragmented underdeck can coexist with a higher ceiling even at
            # 100% grid low-cloud fraction. Only promote the shallow-deck
            # candidate into the central estimate with extra corroboration.
            drizzle_deck=(r.weather_code in DZ or (r.weather_code in {61,63} and amount<.8))
            shallow_evidence=(1-ramp(max(r.cloud_cover_mid,r.cloud_cover_high),15,45))*(1-ramp(r.cape,40,150))*ramp(wind,1.4,2.7)
            primary_deck=deck*shallow_evidence if drizzle_deck else 0.
            low_deck_candidate=min(top,round(base+(1-deck)*old_gap+deck*min(old_gap,100.+100.*(1-g.shelter))))
            gap=(1-primary_deck)*old_gap+primary_deck*min(old_gap,100.+100.*(1-g.shelter))
            upper=min(top,max(base,round(base+max(gap,r.ceiling_range_ft[1]-old_base))))
            r.estimated_ceiling_ft=min(upper,round(base+gap))
            r.ceiling_range_ft=[round(base),round(upper)]
            r.ceiling_note="Ước lượng có điều kiện · lớp mây thấp; không suy ra BKN/OVC thực đo"
        # Severe fog with model obscuration: no numeric VV manufactured.
        if r.weather_code in FOG and r.visibility_m<1000:
            r.estimated_ceiling_ft=None; r.ceiling_range_ft=None
            r.ceiling_note="Có thể che khuất bầu trời; chưa có tầm nhìn thẳng đứng"
            r.ceiling_risk="che khuất"
        elif r.ceiling_range_ft:
            lo=r.ceiling_range_ft[0]
            r.ceiling_risk="có khả năng dưới 500 ft" if lo<500 else "có khả năng dưới 1000 ft" if lo<1000 else "chưa có dấu hiệu"
        # Uncertainty ranges are scenarios, not statistical confidence intervals.
        d.update(version=VERSION,visibility_v31_m=round(old),visibility_low_scenario_m=low,
                 visibility_recovery_weight=round(recovery,4),visibility_consensus_weight=round(consensus,4),
                 sustained_fog_support=round(fog_support,4),shallow_mist_support=round(valley_mist,4),severe_member_count=agreement_low,
                 cloud_base_v31_ft=old_base,ceiling_v31_ft=old_ceil,cloud_top_v31_ft=old_top,
                 low_deck_coupling=round(deck,4),primary_deck_coupling=round(primary_deck,4),low_deck_ceiling_candidate_ft=low_deck_candidate,cloud_base_shower_gate=round(base_gate,4),
                 dry_850_top_gate=round(top_gate,4),approx_height_850_ft=round(z850) if z850 is not None else None,
                 ceiling_range_ft=r.ceiling_range_ft,ceiling_low_scenario_ft=r.ceiling_range_ft[0] if r.ceiling_range_ft else None,
                 ceiling_high_scenario_ft=r.ceiling_range_ft[1] if r.ceiling_range_ft else None,
                 evidence="Bounded research scenarios from raw DATA; not calibrated probabilities")
        r.vis_source="DUBAOSANBAY · "+("tổ hợp NWP có điều kiện" if consensus>0 else r.vis_source.split(" · ",1)[-1])
        prev=r;prev_time=now;prev_fog=fog_support;prev_deck=deck
    return rows
