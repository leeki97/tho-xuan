"""Conditional same-valid-hour reconstruction. No profile chaining or raw edits."""
from datetime import datetime,timedelta
from math import log
from meteorology import parse_local_dt
from raw_source import station_key
from physics_v36 import supplemental,data_at,read,FT,geometry,isnum
from physics_v421 import band_index,cloud_cover
from physics_v491 import edge,assign
from physics_v410 import apply as previous

VERSION="dubaosanbay-physics-v4.11"
KEY="previous_vertical_v411"
METHOD="ước tính lớp từ kỳ trước"
COVER=("cloud_cover_low","cloud_cover_mid","cloud_cover_high")
FIELDS={"temperature_2m":("°C",-80,60),"relative_humidity_2m":("%",0,100),
        "surface_pressure":("hPa",650,1100),"relative_humidity_850hPa":("%",0,100),
        "relative_humidity_700hPa":("%",0,100),"precipitation":("mm",0,500),
        "weather_code":("wmo code",0,99),"cape":("J/kg",0,15000),
        **{k:("%",0,100) for k in COVER}}


def stamp(v):
    t=datetime.fromisoformat(v.replace("Z","+00:00"))
    if not t.tzinfo:raise ValueError("timezone")
    return t


def prepare(inputs,site,cycle):
    a=inputs.get(KEY)
    if not a or a.get("schema")!=1 or a["station"]!=station_key(site["code"],site):return
    if not cycle or stamp(a["issued"])!=cycle:return
    origin=stamp(a["cycle"])
    age=(cycle-origin).total_seconds()/3600
    fetched=stamp(a["cloud_profile_v36"]["fetched_at"])
    attached=stamp(a["attached"])
    if age not in (6,12,18) or not cycle<=attached<cycle+timedelta(hours=24):return
    if not timedelta(0)<=attached-fetched<timedelta(hours=24):return
    old=a["best_match"]
    new=inputs["best_match"]
    packed=supplemental(a,site,origin)
    if not packed or set(packed[2])!=set(packed[3]):return
    axes=[]
    for raw in (old,new):
        if raw["utc_offset_seconds"]!=25200 or not isnum(raw["elevation"],-100,7000):return
        if abs(raw["latitude"]-site["lat"])>.5 or abs(raw["longitude"]-site["lon"])>.5:return
        ts=raw["hourly"]["time"]
        idx={parse_local_dt(t):i for i,t in enumerate(ts)}
        if len(idx)!=len(ts):return
        axes.append(idx)
    if abs(old["elevation"]-new["elevation"])>100:return
    return int(age),packed,old,new,*axes,attached,origin


def adjust(pr,old,new,age):
    """Pressure-height departure via hypsometry, humidity increments in log p.
    Thresholds are experimental gates for changes between two model runs.
    """
    if age not in (6,12):return
    strict=age==12
    delta={k:new[k]-old[k] for k in FIELDS}
    if any(x["weather_code"] in (45,48,80,81,82,95,96,99) or
           x["precipitation"]>=2 or (x["cape"]>=600 and x["precipitation"]>=.2)
           for x in (old,new)):return
    if (old["precipitation"]>=.2)!=(new["precipitation"]>=.2):return
    if abs(delta["cape"])>800 or abs(delta["surface_pressure"])>(3 if strict else 5):return
    if abs(delta["temperature_2m"])>(2 if strict else 4):return
    if max(abs(delta[k]) for k in FIELDS if k.startswith("relative_humidity"))>(9 if strict else 16):return
    if max(abs(delta[k]) for k in COVER)>(20 if strict else 40):return
    if any(min(old[k],new[k])<5 and max(old[k],new[k])>=30 for k in COVER):return
    sp=pr["surface"]
    target=sp+delta["surface_pressure"]
    if not 700<target<=1100 or sp<=700:return
    anchors=[(sp,delta["relative_humidity_2m"])]
    for p in (850,700):
        if p<min(sp,target,new["surface_pressure"],old["surface_pressure"]):
            anchors.append((p,delta[f"relative_humidity_{p}hPa"]))
    if len(anchors)<2:return
    anchors.append((500,0))
    samples={}
    prev=pr["elevation"]
    for p in pr["levels"]:
        if p>=target:continue
        if p>=sp or p not in pr["samples"]:return
        z,c,t,rh=pr["samples"][p]
        if t is None or rh is None:return
        dz=287.05/9.80665*((new["temperature_2m"]+273.15)*log(target/sp)
                          +delta["temperature_2m"]*min(log(sp/p),log(sp/700)))
        z+=dz
        if z<=prev:return
        prev=z
        dr=0
        for (p1,d1),(p2,d2) in zip(anchors,anchors[1:]):
            if p2<=p<=p1:
                dr=d1+(d2-d1)*log(p1/p)/log(p1/p2)
                break
        band=band_index((z-pr["elevation"])*FT,pr["elevation"])
        k=COVER[band]
        # Reweight existing clouds only. A clear sample cannot create a deck.
        ratio=(new[k]+20)/(old[k]+20)
        c=min(100,c*min(1.3,max(.7,ratio))**.5)
        samples[p]=(z,c,t+delta["temperature_2m"]*max(0,log(p/700)/log(sp/700)),min(100,max(0,rh+dr)))
    return {**pr,"surface":target,"samples":samples}


def fill(r,ctx,prepared):
    if ctx.get("vertical_profile") or not prepared:return
    age,packed,old,new,oi,ni,attached,origin=prepared
    t=parse_local_dt(r.forecast_time)
    if t<attached or t>attached+timedelta(days=7) or t not in oi or t not in ni:return
    d=r.physics_diagnostics
    if d.get("ceiling_state") in ("clear","obscured") or d.get("v421_cloud_conflicts"):return
    fields=[]
    for raw,i in ((old,oi[t]),(new,ni[t])):
        values={k:read(raw,k,i,*spec) for k,spec in FIELDS.items()}
        if None in values.values():return
        fields.append(values)
    pr=data_at(packed,old,{"grid_elevation":ctx["grid_elevation"]},oi[t])
    if not pr or not pr.get("cover"):return
    if age==18:
        # Structural context only. Never feed this signal into heights or alerts.
        bands={band_index((z-pr["elevation"])*FT,pr["elevation"])
               for p,(z,c,_,_) in pr["samples"].items()
               if p<pr["surface"] and z>pr["elevation"] and c>=20}
        names=["thấp","trung","cao"]
        d["prior_structure_only"]=[names[i] for i in sorted(bands) if fields[1][COVER[i]]>=10]
        return
    adjusted=adjust(pr,*fields,age)
    if not adjusted:return
    elev=adjusted["elevation"]
    layers,complete=geometry(adjusted,elev,0,0)
    if not complete or not layers:return
    cv=cloud_cover(r)
    for k,l,idx in (("base",layers[0],0),("top",layers[-1],-1)):
        if getattr(r,"estimated_cloud_"+k+"_ft") is not None:continue
        target=edge(r,k)
        if not target:continue
        local,band=target
        point=l["samples"][idx]
        if band_index(point[0],elev)!=band or cv[band]<10 or pr["cover"][band]<10:continue
        if abs(fields[1][COVER[band]]-fields[0][COVER[band]])>(12 if age==12 else 25):continue
        if k=="top" and any(x>0 for x in cv[band+1:]):continue
        # Even a small lower fraction can hide the actual lowest cloud.
        if k=="base" and any(x>0 for x in cv[:band]):continue
        if band==2 and (age==12 or (k=="top" and cv[band]<30)):continue
        if k=="base" and not band and d["v42_regimes"]["drain"]>.35:continue
        if point[3]<(65 if band==2 else 75):continue
        z=l[k]
        bracket=l[k+"_range"]
        if not z or not bracket or bracket[0]<=0 or not bracket[1]:continue
        if bracket[1]-bracket[0]>(1800 if age==12 else 2500)*FT:continue
        if band_index(z,elev)!=band:continue
        # Convert profile AGL to the current DATA grid AGL exactly once.
        z+=(elev-ctx["grid_elevation"])*FT
        # No new sub-1000 ft point estimates from an earlier cycle.
        if k=="base" and z<1000:continue
        if band_index(z,ctx["grid_elevation"])!=band:continue
        method=f"{METHOD} {age} giờ · {pr['model']} · thử nghiệm"
        assign(r,k,z,method)
        if d.get("cloud_"+k+"_band_note")==method:
            d["prior_profile_hours"]=age
            d["prior_profile_cycle"]=origin.isoformat()
            d["prior_profile_model"]=pr["model"]
            if local.get("base_ft") and local.get("top_ft"):local["depth_ft"]=local["top_ft"]-local["base_ft"]


def apply(rows,records,site,inputs,cycle):
    rows=previous(rows,records,site,inputs,cycle)
    invalid=(TypeError,KeyError,ValueError,AttributeError,IndexError,OverflowError,ZeroDivisionError)
    try:prepared=prepare(inputs,site,cycle)
    except invalid:prepared=None
    for r,(_,_,ctx) in zip(rows,records,strict=True):
        d=r.physics_diagnostics
        d["version"]=VERSION
        r.vis_source=r.vis_source.replace("V4.10 ","V4.11 ")
        try:
            if prepared and parse_local_dt(r.forecast_time)>=cycle:fill(r,ctx,prepared)
        except invalid:d["prior_profile_invalid"]=True
    return rows
