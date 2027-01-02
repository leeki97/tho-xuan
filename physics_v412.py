"""Same-hour cloud continuity on DATA grid terrain. All weights experimental."""
from datetime import timedelta
from statistics import median
from meteorology import parse_local_dt
from physics_v36 import data_at,geometry,FT,lcl_m
from physics_v421 import band_index
from physics_v48 import boundary
from physics_v491 import edge,assign
from physics_v411 import METHOD,prepare,apply as previous

VERSION="dubaosanbay-physics-v4.12"


def anchor(prepared,t,grid,k,band):
    _,packed,old,_,oi,_,_,_=prepared
    if t not in oi:return
    pr=data_at(packed,old,{"grid_elevation":grid},oi[t])
    if not pr or not pr["cover"] or pr["cover"][band]<10:return
    elev=pr["elevation"]
    layers,complete=geometry(pr,elev,0,0)
    if not complete or not layers:return
    base=k=="base"
    layer=layers[0 if base else -1]
    br=layer[k+"_range"]
    z=layer[k]
    if not z or not br or br[0]<=0:return
    sample=layer["samples"][0 if base else -1]
    if band_index(sample[0],elev)!=band:return
    humid=False
    if base and br[1]-br[0]>400*FT:
        h,_=boundary(dict(first_cloudy_ft=sample[0],base_bracket_ft=br),pr)
        if h:
            z=h
            humid=True
    offset=(elev-grid)*FT
    if band_index(z+offset,grid)!=band:return
    return z+offset,br[0]+offset,br[1]+offset,humid


def refine(r,prepared):
    d=r.physics_diagnostics
    t=parse_local_dt(r.forecast_time)
    grid=d["grid_elevation_msl_m"]
    for k in ("base","top"):
        method=d.get("cloud_"+k+"_band_note")
        if not str(method).startswith(METHOD):continue
        layer,band=edge(r,k)
        init=getattr(r,"estimated_cloud_"+k+"_ft")
        ref=anchor(prepared,t,grid,k,band)
        if not ref:continue
        z,lo,hi,humid=ref
        # Only move within the same resolved transition.
        if not lo-1<=init<=hi+1:continue
        cu=band==0 and "Cu" in layer.get("genus","")
        if k=="base" and humid:
            # Retain the new cover response for resolved Cu transitions.
            reg=d["v42_regimes"]
            if cu and reg["mixing"]>0 and reg["solar"]>0:
                lcl=lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])*FT
                if lo<=lcl<=hi:
                    z+=.25*min(1,reg["mixing"])*(lcl-z)
        else:
            if cu and k=="base":continue
            # Neighbours are forecasts from the same older issue, never observations.
            near=[anchor(prepared,t+timedelta(hours=i),grid,k,band) for i in (-3,-2,-1,1,2,3)]
            near=[a[0] for a in near if a]
            if len(near)<4:continue
            mid=median([init,*near])
            weight=.5
            z=init+weight*(max(lo,min(hi,mid))-init)
        if k=="base" and z<1000:continue
        if band_index(z,grid)!=band or round(z)==init:continue
        # Limit the revision to the current layer uncertainty interval.
        for bounds in (layer.get(k+"_band_ft"),layer.get(k+"_bracket_ft"),d.get("cloud_"+k+"_band_ft")):
            if bounds:
                z=max(z,bounds[0])
                if bounds[1] is not None:z=min(z,bounds[1])
        if band_index(z,grid)!=band or (k=="base" and z<1000):continue
        assign(r,k,z,method)
        if layer.get(k+"_ft")!=init:
            d["v412_"+k+"_delta_ft"]=layer[k+"_ft"]-init
            if layer.get("base_ft") and layer.get("top_ft"):
                layer["depth_ft"]=layer["top_ft"]-layer["base_ft"]


def apply(rows,records,site,inputs,cycle):
    rows=previous(rows,records,site,inputs,cycle)
    prepared=None
    for r in rows:
        d=r.physics_diagnostics
        d["version"]=VERSION
        r.vis_source=r.vis_source.replace("V4.11 ","V4.12 ")
        if d.get("prior_profile_hours"):
            if prepared is None:prepared=prepare(inputs,site,cycle)
            refine(r,prepared)
    return rows
