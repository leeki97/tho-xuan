"""Experimental, pooled hourly visibility probabilities. No live observations."""
from math import exp, log, log1p
from meteorology import parse_local_dt
from physics_v45 import apply as previous

VERSION = "dubaosanbay-physics-v4.6"
# Frozen offline regression. No observation data at runtime.
COEF = (-4.53656594, 1.32405846, 1.44146896, .45304098)
TRAIN = frozenset(("VVTX","VVCA"))
# Frozen conditional severity coefficients by six-hour local time block.
SEVERITY = (0.0923913043, 0.1324786325, 0.0432692308, 0.0507246377)
TRANSFER = -1.6424874645


def features(v, cloud, rain):
    # Little evidence for a separate slope in the lowest visibility tail.
    return (1.,log(10000/max(2000,v)),cloud/100,log1p(min(10,rain)))


def probabilities(code,hour,v,cloud,rain):
    """Probability at the indicated local hour, in percent, not a daily union."""
    logit = sum(a*b for a,b in zip(COEF,features(v,cloud,rain)))
    logit += -.45813924 if code in TRAIN else TRANSFER + .71613278
    p3=1/(1+exp(-logit))
    # No severe events in the paired training window. Estimate conditional
    # severity separately with Jeffreys smoothing, not a second classifier.
    i=hour//6
    conditional=SEVERITY[i]
    return round(100*p3,4),round(100*p3*conditional,4)


def apply(rows,records,site,inputs,cycle):
    rows=previous(rows,records,site,inputs,cycle)
    for r in rows:
        d=r.physics_diagnostics
        p3,p1=probabilities(site["code"],parse_local_dt(r.forecast_time).hour,
                            r.visibility_m,r.cloud_cover_low,max(r.rain,r.showers,r.precipitation))
        d.update(version=VERSION,vis_p3000_pct=p3,vis_p1000_pct=p1)
        r.vis_source="DUBAOSANBAY V4.6 · IFS + vi khí hậu"
    return rows
