"""Interpolate outer cloud edges in a single forecast, in feet AGL."""
from datetime import timedelta
from physics_v49 import apply as previous
from physics_v36 import FT
from physics_v421 import band_index,cloud_cover
from meteorology import parse_local_dt

VERSION="dubaosanbay-physics-v4.9.1"
VERT="nội suy theo mực DATA"
TIME="nội suy theo giờ DATA"


def edge(r,k):
    d=r.physics_diagnostics
    layers=d.get("cloud_v42_layers",[])
    if not layers or d.get("ceiling_state") in ("clear","obscured"):return
    base=k=="base"
    layer=layers[0 if base else -1]
    band=(min if base else max)(layer["band"])
    if layer.get("boundary_conflict") or cloud_cover(r)[band]<=0:return
    if any((i<=band if base else i>=band) for i in d.get("v421_cloud_conflicts",[])):return
    if any(v>=10 and (i<band if base else i>band) for i,v in enumerate(cloud_cover(r))):return
    return layer,band


def assign(r,k,z,method):
    d=r.physics_diagnostics
    layer,band=edge(r,k)
    base=k=="base"
    z=round(z)
    if z<=0:return
    bounds=[layer.get(k+"_bracket_ft"),layer.get(k+"_band_ft"),d.get("cloud_"+k+"_band_ft")]
    if any(b and (z<b[0] or (b[1] is not None and z>b[1])) for b in bounds):return
    if base:
        if any(v is not None and z>v for v in (layer.get("top_ft"),r.estimated_cloud_top_ft,
                r.estimated_ceiling_ft,layer.get("first_cloudy_ft"))):return
    else:
        if any(v is not None and z<v for v in (layer.get("base_ft"),r.estimated_cloud_base_ft,
                r.estimated_ceiling_ft,layer.get("last_cloudy_ft"),d.get("marine_low_top_ft"))):return
    setattr(r,"estimated_cloud_"+k+"_ft",z)
    layer[k+"_ft"]=z
    layer[k+"_method"]=method
    d["cloud_"+k+"_band_note"]=method


def vertical(r,pr,k):
    target=edge(r,k)
    if not target or not pr:return
    layer,band=target
    base=k=="base"
    end=layer.get("first_cloudy_ft" if base else "last_cloudy_ft")
    bracket=layer.get(k+"_bracket_ft")
    if not end or not bracket or bracket[1] is None:return
    # Scan inward from the outside. Missing samples there could hide
    # another lower base or higher top. Opposite-side gaps do not matter.
    prev=None
    for p in (pr["levels"] if base else reversed(pr["levels"])):
        if p>=pr["surface"]:continue
        s=pr["samples"].get(p)
        if s is None:return
        h=(s[0]-pr["elevation"])*FT
        if h<=0:continue
        cover=s[1]
        if cover>=20:
            if not prev or abs(h-end)>1:return
            a,c=prev
            if not 0<(h-a if base else a-h)<=2500*FT:return
            z=a+(h-a)*(20-c)/(cover-c)
            if band_index(z,pr["elevation"])!=band:return
            if not bracket[0]<=round(z)<=bracket[1]:return
            return z
        prev=h,cover


def bridge(rows,k):
    name="estimated_cloud_"+k+"_ft"
    anchors=[getattr(r,name) if not str(r.physics_diagnostics.get("cloud_"+k+"_band_note")).startswith("nội suy 1") else None for r in rows]
    last=None
    for i,hi in enumerate(anchors):
        if hi is None:continue
        j,last=last,i
        if j is None or not 2<=i-j<=3:continue
        block=rows[j:i+1]
        if any(getattr(r,name) is not None for r in block[1:-1]):continue
        ends=[edge(r,k) for r in block]
        if not all(ends) or len({b for _,b in ends})!=1:continue
        band=ends[0][1]
        lo=anchors[j]
        if abs(hi-lo)>(600 if k=="base" and band==0 else 1800):continue
        if k=="base" and any(min(lo,hi)<x<=max(lo,hi) for x in (500,1000,2000)):continue
        if any(r.weather_code in (45,48,95,96,99) or (r.showers>=.4 and r.cape>=600) for r in block):continue
        if len({r.physics_diagnostics.get("v42_profile_model") for r in block})!=1:continue
        if len({r.precipitation>=.2 for r in block})!=1:continue
        cover=[cloud_cover(r)[band] for r in block]
        if min(cover)<10 or max(cover)-min(cover)>25:continue
        t=parse_local_dt(block[0].forecast_time)
        if any(parse_local_dt(r.forecast_time)!=t+timedelta(hours=n) for n,r in enumerate(block)):continue
        for n,r in enumerate(block[1:-1],1):
            if k=="base" and not band and r.physics_diagnostics.get("v42_regimes",{}).get("drain",0)>.35:continue
            assign(r,k,lo+(hi-lo)*n/(i-j),TIME)


def apply(rows,records,site,inputs,cycle):
    rows=previous(rows,records,site,inputs,cycle)
    for r,(_,_,ctx) in zip(rows,records,strict=True):
        r.physics_diagnostics["version"]=VERSION
        r.vis_source=r.vis_source.replace("V4.9 ","V4.9.1 ")
        for k in ("base","top"):
            if getattr(r,"estimated_cloud_"+k+"_ft") is None:
                z=vertical(r,ctx.get("vertical_profile"),k)
                if z is not None:assign(r,k,z,VERT)
    for k in ("base","top"):bridge(rows,k)
    return rows
