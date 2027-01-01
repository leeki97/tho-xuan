"""Local IFS visibility at the original reference height, plus hourly probabilities."""
from meteorology import parse_local_dt
from physics_v44 import apply as local_visibility
from physics_v46 import probabilities

VERSION = "dubaosanbay-physics-v4.7.1"


def apply(rows, records, site, inputs, cycle):
    rows = local_visibility(rows, records, site, inputs, cycle)
    for row, (_, _, context) in zip(rows, records, strict=True):
        p3, p1 = probabilities(
            site["code"], parse_local_dt(row.forecast_time).hour,
            row.visibility_m, row.cloud_cover_low,
            max(row.rain, row.showers, row.precipitation))
        row.physics_diagnostics.update(
            version=VERSION, grid_elevation_msl_m=context.get("grid_elevation"),
            vis_p3000_pct=p3, vis_p1000_pct=p1)
        row.vis_source = "DUBAOSANBAY V4.7.1 · IFS 10 m + vi khí hậu"
    return rows
