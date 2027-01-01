"""Visibility from raw IFS and local DATA. Parameters are research hypotheses."""
from airport_physics import K, ramp, FOG
from physics_v42 import physics_visibility, HEAVY
from physics_v421 import apply as base

VERSION = "dubaosanbay-physics-v4.3"


def haze(v, weather, rh, q):
    """Blend only unresolved optical extinction. Inputs m, %, ug/m3, deg C."""
    ex, vert = q["extra"], q["vertical"]
    depth = ex.get("blh_m")
    shallow = 1 - ramp(depth, 150, 1100) if depth is not None else 0.
    height = vert.get("inversion_height_m")
    inversion = 0.
    if height is not None:
        inversion = ramp(vert["inversion_c"], .15, 2.) * (1 - ramp(height, 300, 1500))
    # q.mixing already includes directional relief, roughness and wind.
    stable = 1 - (1 - shallow) * (1 - inversion)
    trapped = stable * (1 - q["mixing"])
    pm = ex.get("pm2_5_ugm3")
    total = ex.get("pm10_ugm3")
    diag = dict(inversion_c=vert.get("inversion_c"), inversion_height_m=height,
                blh_m=depth, trapped=trapped, added_per_m=0.)
    if v <= 0 or weather in FOG | HEAVY or q["amount"] >= .35:
        return v, diag
    if ex.get("aerosol_source") != "cams_global" or (pm is None and total is None):
        return v, diag
    # PM10 includes PM2.5. With only PM10 use the lower, coarse efficiency.
    fine = pm or 0.
    coarse = max(0., (total or 0.) - fine)
    growth = 1 + 2 * ramp(rh, 55, 98)
    # Effective m2/g times ug/m3 gives Mm^-1. No speciation in DATA.
    target = (3 * fine * growth + .6 * coarse) * 1e-6
    weight = (.25 + .5 * trapped) * (1 - ramp(q["amount"], 0, .35))
    added = weight * max(0., target - K / v)
    diag.update(target_per_m=target, added_per_m=added)
    return (int(K / (K / v + added)) if added else v), diag


def visibility(x, q, m):
    v, low, b = physics_visibility(x, q, m, uncapped=True)
    result, diag = haze(v, x["weather"], x["d"]["rh_raw_pct"], q)
    x["d"]["v43_haze"] = diag
    return result, min(low, result), b


def apply(rows, records, site, inputs, cycle):
    rows = base(rows, records, site, inputs, cycle, visibility_method=visibility)
    for row in rows:
        row.physics_diagnostics["version"] = VERSION
        row.vis_source = "DUBAOSANBAY V4.3 · IFS + vi khí hậu"
    return rows
