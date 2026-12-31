"""V3.8.1: coastal visibility-only residual and named-model blend.

Runtime uses the same exact-hour DATA inputs as V3.8. Only the primary
visibility and its provenance change; the existing lower scenario and all
other physical fields remain intact. Weights are bounded experimental priors,
not fitted probabilities or station calibrations.
"""
from airport_physics import K, beta, ramp, finite, PROFILES, direction_in
from site_profiles import REGIMES
from meteorology import parse_local_dt

VERSION = "dubaosanbay-physics-v3.8.1"
# (maximum GFS extinction weight, maximum relief of existing extra extinction)
# Direct paired evidence at Chu Lai and Phu Bai only; smaller qualitative
# transfer weights at adjacent mainland coastal sites.
COEFFICIENTS = {
    "VVCA": (.55, .85),
    "VVPB": (.45, .85),
    "VVDN": (.32, .55),
    "VVTH": (.34, .55),
    "VVPC": (.27, .48),
    "VVVH": (.20, .35),
    "VVDH": (.23, .40),
    "X-NUOCMAN": (.28, .47),
    "VVCR": (.28, .45),
    "VVPR": (.25, .40),
    "VVPT": (.22, .38),
}
PAIRED = frozenset(("VVCA", "VVPB"))

def apply(rows, records, site):
    code = site["code"]
    for r, (_, members, _) in zip(rows, records, strict=True):
        d = r.physics_diagnostics
        old, raw = r.visibility_m, r.visibility_raw
        d["version"] = VERSION
        if code not in COEFFICIENTS:
            continue
        d["v381_visibility_before_m"] = old
        # Require two identifiable, same-hour visibility fields and verify
        # that the original reference actually agrees with IFS. Do not count
        # Best Match as a third independent model or silently substitute GFS.
        ifs, gfs = members.get("ecmwf_ifs"), members.get("gfs_global")
        if not all(finite(v) for v in (old, raw, ifs, gfs)):
            continue
        if min(raw, old, ifs) < 1000 or abs(raw-ifs)>max(20., .02*ifs):
            continue
        if gfs < max(6000., raw) or gfs <= old:
            continue
        # No recovery for explicit FG, heavy drizzle, showers, rain or
        # thunder. Do not erase independent evidence of strong extinction.
        amount = max(d["precipitation_raw_mm"], d["rain_raw_mm"], d["showers_raw_mm"])
        dry = r.weather_code in (0, 1, 2, 3) and amount < .1
        trace = r.weather_code in (51, 53) and amount < .35
        if not (dry or trace):
            continue
        rh = d["rh_raw_pct"]
        gap = d["temperature_raw_c"] - d["dewpoint_raw_c"]
        if d.get("radiation",0) >= .45 or d.get("advection",0) >= .45:
            continue
        gate = ramp(gap, .4, 1.5) * (1-ramp(rh,92,98))
        if trace:
            gate *= .65
        # Existing local regime and seasonal exposure only; not measured DEM.
        # During onshore wet-season flow, reduce recovery especially at
        # sheltered locations with broad low cloud and weak mixing.
        season = parse_local_dt(r.forecast_time).month in PROFILES[code].wet
        onshore = direction_in(r.wind_direction_10m, PROFILES[code].marine)
        mix = ramp(d["wind_raw_kmh"]/3.6, 1., 5.)
        moist_deck = ramp(r.cloud_cover_low,60,95)*ramp(rh,90,98)
        if season and onshore:
            gate *= 1-.25*moist_deck*(.5+.5*REGIMES[code].shelter)*(1-.5*mix)
        if gate <= 0:
            continue
        gfs_weight, relief = COEFFICIENTS[code]
        w = gfs_weight*gate
        # MOR (Koschmieder). Do not add extinction already present in
        # the original NWP. Only retain a gated proportion of the existing
        # incremental V3.8 extinction, not an additional drizzle penalty.
        residual = max(0., beta(old)-beta(raw))
        extinction = (1-w)*beta(raw)+w*beta(gfs)+residual*(1-relief*gate)
        candidate = min(35000., max(old,K/extinction))
        # No recovery across a direct low-model signal. At unpaired sites
        # never lift an existing low-risk class; paired sites may recover
        # past 3 km only if no named member predicts below 3 km.
        if old < 3000 and (code not in PAIRED or raw < 3000 or
                            any(finite(v) and v < 3000 for v in members.values())):
            candidate = min(candidate, 2999.)
        if raw < 3000:
            candidate = min(candidate, max(old,2999.))
        # Preserve 5-km class also for unpaired transfers.
        if code not in PAIRED and old < 5000:
            candidate = min(candidate, 4999.)
        result = max(old, round(candidate))
        if result > old:
            r.visibility_m = result
            r.vis_source = "DUBAOSANBAY · IFS/GFS + hiệu chỉnh quang học"
            d.update(v381_gfs_weight=round(w,5), v381_residual_relief=round(relief*gate,5),
                     v381_regime="khô" if dry else "mưa phùn nhẹ",
                     v381_visibility_after_m=result)
        # Intentionally leave visibility_low_scenario_m unchanged.
    return rows
