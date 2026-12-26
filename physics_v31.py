"""DUBAOSANBAY Physics V3.1. Bounded, site-conditioned NWP postprocessing.
All 45 locations use their existing distinct qualitative PROFILES and REGIMES.
No measured station bias, DEM lapse-rate reapplication or operational TAF.
"""
from datetime import timedelta
from math import exp
from airport_physics import PROFILES,K,beta,ramp,clip,solar_sine,direction_in,FOG,DZ,RAIN
from site_profiles import REGIMES
from physics_v3 import optics as v3_optics
from meteorology import parse_local_dt

VERSION="dubaosanbay-physics-v3.1"

def saturation_pressure(t):
    # Magnus approximation over water (hPa); only used for air near saturation.
    return 6.112*exp(17.62*t/(243.12+t))

def prepare(rows,records,site,cycle=None):
    """Use V3 extinction baseline from raw NWP once; add surface and cloud
    corrections with bounded physics priors and gated local rain/thunder context."""
    rows=v3_optics(rows,records,site,cycle=cycle)
    p=PROFILES[site["code"]]; g=REGIMES[site["code"]]
    raw={parse_local_dt(r.forecast_time):(r.temperature_2m,r.dew_point_2m,r.relative_humidity_2m) for r in rows}
    for r,(_,members,context) in zip(rows,records,strict=True):
        dt=parse_local_dt(r.forecast_time); t,td,rh=raw[dt]
        d=r.physics_diagnostics
        v=float(r.visibility_raw); raw_w=float(r.wind_speed_10m); gust=float(r.wind_gusts_10m)
        raw_precip=(r.precipitation,r.rain,r.showers); amount=max(raw_precip)
        sun=solar_sine(dt,site["lat"],site["lon"])
        night=1-ramp(sun,-.12,.04); clear=1-ramp(r.cloud_cover,25,80)
        quiet=(1-ramp(raw_w/3.6,1.5,5.5))*(1-ramp(gust/3.6,5,12))
        prev=raw.get(dt-timedelta(hours=1))
        prev2=raw.get(dt-timedelta(hours=2))
        cool=ramp(prev[0]-t,.05,.8) if prev else 0.
        if prev and prev2: cool=max(cool,ramp(prev2[0]-t,.2,1.4))
        skin=context.get("skin")
        skin_cue=ramp(t-skin,.5,3.) if type(skin) in (int,float) else 0.
        stability=night*quiet*clear*max(cool,skin_cue)
        # Small residual for unresolved radiative pooling; no elevation correction:
        # Open-Meteo surface inputs already account for terrain downscaling.
        # Do not apply a second radiative visibility term using the adjusted T.
        delta=-.60*g.shelter*min(1.,p.radiation)*stability*(1-ramp(amount,.05,.5))
        # No artificial moisture source. Condensation limits dew point to T.
        if abs(delta)>=.01 or td>t:
            r.temperature_2m=round(t+delta,2) if abs(delta)>=.01 else t
            r.dew_point_2m=min(td,r.temperature_2m)
            r.relative_humidity_2m=round(clip(100*saturation_pressure(r.dew_point_2m)/saturation_pressure(r.temperature_2m),0,100),2)
        else: delta=0.
        # Stable-layer wind reduction, no invented heading or gust adjustment.
        factor=1-.12*g.shelter*night*quiet*(.55+.45*max(clear,cool))
        r.wind_speed_10m=round(raw_w*factor,2)
        r.wind_gusts_10m=max(gust,r.wind_speed_10m)
        # Weak drizzle with good source visibility is not automatically fog.
        # Reweight the existing residual, never add it twice. VVTX V3 optics
        # retained for continuity with the limited historical METAR check.
        original=r.visibility_m
        residual=d["residual_extinction_v3_m_inv"]
        spread=max(0,t-td)
        ambiguous=(r.weather_code in DZ or 0<amount<.35) and r.weather_code not in FOG
        weakening=0.
        if site["code"]!="VVTX" and ambiguous and v>=5000 and amount<.35:
            weakening=.35*(1-ramp(rh,91,97))*ramp(spread,.9,2.5)*ramp(v,5000,9000)
            weakening*=.6+.4*(1-g.shelter)
            if weakening>0 and residual>0:
                r.visibility_m=max(original,round(min(35000,K/(beta(d["baseline_m"])+residual*(1-weakening)))))
        if v<5000: r.visibility_m=min(r.visibility_m,round(v))
        d["visibility_low_scenario_m"]=min(d["visibility_low_scenario_m"],original,r.visibility_m)
        # A shallow low deck follows parcel LCL / humid-layer coupling.
        # Top and ceiling remain conditional estimates, not measured vertical
        # profiles. Avoid interpreting middle/high cloud as a surface parcel.
        spread_local=max(0,r.temperature_2m-r.dew_point_2m)
        lcl=122.*spread_local
        base=r.estimated_cloud_base_ft; top=r.estimated_cloud_top_ft
        old_ceiling=r.estimated_ceiling_ft
        low=ramp(r.cloud_cover_low,35,95)
        column=ramp(r.relative_humidity_850hPa,70,96)
        if base is not None and r.cloud_cover_low>=35:
            parcel=max(20.,lcl*p.lcl*(1-.18*column*low))/.3048
            blend=.45*low*column
            r.estimated_cloud_base_ft=round((1-blend)*base+blend*parcel)
            # Shallow stable cloud only; higher-layer/convective signal keeps
            # the legacy top envelope. No fixed rain-to-low-cloud cap.
            shallow=low*column*(1-ramp(r.cape,100,500))*(1-ramp(max(r.cloud_cover_mid,r.cloud_cover_high),15,40))
            if top is not None:
                depth=(250+1300*low+350*ramp(raw_w/3.6,1,7))*(1-.30*g.shelter*night)
                target=r.estimated_cloud_base_ft+max(200.,depth)
                top=round((1-.65*shallow)*top+.65*shallow*target)
                r.estimated_cloud_top_ft=max(r.estimated_cloud_base_ft,top)
            if old_ceiling is not None and r.ceiling_range_ft:
                newbase=r.estimated_cloud_base_ft
                gap=max(0.,old_ceiling-base)
                uppergap=max(gap,r.ceiling_range_ft[1]-base)
                upper=newbase+uppergap
                if r.estimated_cloud_top_ft is not None: upper=min(upper,r.estimated_cloud_top_ft)
                upper=max(newbase,round(upper))
                r.estimated_ceiling_ft=min(upper,round(newbase+gap))
                r.ceiling_range_ft=[newbase,upper]
                r.ceiling_risk=("có khả năng dưới 500 ft" if newbase<500 else "có khả năng dưới 1000 ft" if newbase<1000 else "chưa có dấu hiệu")
        # Trace rain evaporation only with dry subcloud column and no explicit
        # precipitation signal. Do not rescale moderate/heavy rain or create rain.
        explicit=r.weather_code not in (0,1,2,3,45,48)
        evap=(1-ramp(rh,65,90))*(1-ramp(r.relative_humidity_850hPa,55,80))
        rain_factor=1.
        if not explicit and 0<amount<.35:
            rain_factor=1-.45*evap*(.65+.35*g.shelter)*(1-ramp(amount,.10,.35))
            r.precipitation,r.rain,r.showers=(round(x*rain_factor,4) for x in raw_precip)
        # Site-specific, weather-gated log odds; not a calibrated probability.
        # Fixed month-only boosts are replaced (not stacked) in meteorology.
        marine=direction_in(r.wind_direction_10m,g.moist_sector) and raw_w>=3.6
        inland=not g.moist_sector
        wet_column=ramp(r.relative_humidity_850hPa,65,90)*ramp(r.relative_humidity_700hPa,55,85)
        lift=ramp(max(0,r.vertical_velocity_700hPa),.025,.18)
        convective=ramp(r.cape,250,1500)*wet_column*lift
        seasonal=1. if dt.month in g.wet else -.5
        advection=wet_column*ramp(raw_w/3.6,1,6) if marine else 0.
        dry_advection=(ramp(raw_w/3.6,1,6)*evap if direction_in(r.wind_direction_10m,g.dry_sector) else 0.)
        rain_logit=clip(.32*(p.inflow*advection)+.22*seasonal*wet_column*max(lift,low)+.18*g.shelter*lift*wet_column-.22*evap-.12*dry_advection,-.40,.55)
        thunder_season=1. if dt.month in g.convective else -.5
        land_heating=ramp(sun,0,.6)*g.shelter if inland else 0.
        thunder_logit=clip(convective*(.35*thunder_season+.25*land_heating+.15*p.inflow*advection),-.30,.55)
        d.update(version=VERSION,visibility_v3_m=original,visibility_residual_weakening=round(weakening,5),
                 residual_extinction_v31_m_inv=round(residual*(1-weakening),8),
                 temperature_raw_c=t,dewpoint_raw_c=td,rh_raw_pct=rh,temperature_delta_c=round(r.temperature_2m-t,4),
                 stable_pooling=round(stability,5),wind_raw_kmh=raw_w,gust_raw_kmh=gust,wind_factor=round(factor,5),
                 precipitation_raw_mm=raw_precip[0],rain_raw_mm=raw_precip[1],showers_raw_mm=raw_precip[2],
                 rain_factor=round(rain_factor,5),lcl_local_m=round(lcl,1),
                 cloud_base_v3_ft=base,ceiling_v3_ft=old_ceiling,
                 ceiling_range_ft=r.ceiling_range_ft,
                 rain_logit_offset=round(rain_logit,5),thunder_logit_offset=round(thunder_logit,5),
                 local_moist_sector=g.moist_sector,local_profile=p.regime,
                 evidence="Bounded physical priors; no independent observation calibration")
        if r.ceiling_range_ft:
            d.update(ceiling_low_scenario_ft=r.ceiling_range_ft[0],ceiling_high_scenario_ft=r.ceiling_range_ft[1])
        r.vis_source="DUBAOSANBAY · "+r.vis_source.split(" · ",1)[-1]
    return rows
