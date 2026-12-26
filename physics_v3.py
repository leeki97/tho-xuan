"""V3 optics/ceiling stage; V2 is retained as a replay comparator."""
from math import hypot,isfinite
from airport_physics import calculate as v2_calculate, K,beta,ramp,FOG,solar_sine
from meteorology import parse_local_dt
from site_profiles import REGIMES
VERSION="tho-xuan-physics-v3.0"

def optics(rows,records,site,*,cycle=None):
    rows=v2_calculate(rows,records,site,cycle=cycle)
    p=REGIMES[site["code"]]
    for r in rows:
        d=r.physics_diagnostics; raw=d["raw_m"]; residual=d["residual_extinction_m_inv"]
        before=r.visibility_m
        factor=1.
        # VVTX only: bounded reduction of ambiguous residual; no relaxation of
        # explicit FG, direct low NWP, or the near-saturated component.
        if p.visibility_residual_floor<1 and residual>0 and raw>=3000 and r.weather_code not in FOG:
            factor=p.visibility_residual_floor+(1-p.visibility_residual_floor)*ramp(r.relative_humidity_2m,94,99)*(1-ramp(r.temperature_2m-r.dew_point_2m,.4,1.5))
            revised=min(35000,K/(beta(d["baseline_m"])+residual*factor))
            if raw<5000: revised=min(raw,revised)
            for threshold in (1000,3000,5000):
                if raw<threshold<=round(revised): revised=min(revised,threshold-1)
            r.visibility_m=round(max(0,revised))
        # Conservative low scenario retained; this is not a confidence bound.
        d.update(version=VERSION,visibility_v2_m=before,visibility_low_scenario_m=min(before,r.visibility_m),
                 residual_factor=round(factor,5),residual_extinction_v3_m_inv=round(residual*factor,8),
                 site_evidence=p.evidence,site_region=p.region,site_terrain=p.terrain)
        if r.estimated_ceiling_ft is not None and r.ceiling_range_ft:
            d["ceiling_low_scenario_ft"]=r.ceiling_range_ft[0]
            d["ceiling_high_scenario_ft"]=r.ceiling_range_ft[1]
    return rows

def winds(rows,site):
    """Site-specific stable-layer shelter, bounded <=12% of original speed.
    Use projected terrain prior only, no inference of runway wind or gust.
    """
    p=REGIMES[site["code"]]
    for r in rows:
        raw=float(r.wind_speed_10m); gust=float(r.wind_gusts_10m)
        sun=solar_sine(parse_local_dt(r.forecast_time),site["lat"],site["lon"])
        night=1-ramp(sun,-.15,.05)
        calm=1-ramp(raw/3.6,2,6)
        mixing=1-ramp(gust/3.6,5,12)
        factor=1-.12*p.shelter*night*calm*mixing
        r.wind_speed_10m=round(max(0,raw*factor),2)
        r.wind_gusts_10m=max(gust,r.wind_speed_10m)
        r.physics_diagnostics.update(wind_raw_kmh=raw,gust_raw_kmh=gust,wind_factor=round(factor,5))
    return rows
