"""Local 10 m IFS visibility with a separate downside estimate in metres."""
from physics_v44 import apply as local_visibility

VERSION = "dubaosanbay-physics-v4.7.2"


def apply(rows, records, site, inputs, cycle):
    rows = local_visibility(rows, records, site, inputs, cycle)
    for row, (_, _, context) in zip(rows, records, strict=True):
        row.physics_diagnostics.update(
            version=VERSION, grid_elevation_msl_m=context.get("grid_elevation"))
        row.vis_source = "DUBAOSANBAY V4.7.2 · IFS 10 m + vi khí hậu"
    return rows
