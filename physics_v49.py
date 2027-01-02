"""Conservative low-deck screening and bounded one-hour reconstruction.
All heights in ft AGL. Conditions are experimental, not operating minima.
"""
from datetime import timedelta
from math import log
from meteorology import parse_local_dt
from physics_v36 import FT
from physics_v48 import BROKEN,apply as previous

VERSION="dubaosanbay-physics-v4.9"
RAIN="ẩm sâu và mưa · thử nghiệm"
BRIDGE="nội suy 1 giờ · thử nghiệm"
SPARSE="ẩm 2 m–850 hPa · thử nghiệm"


def set_ceiling(r,z,method):
    d=r.physics_diagnostics
    r.estimated_ceiling_ft=z
    r.ceiling_risk="Ước tính" if z is not None else "Chưa xác định"
    r.ceiling_note=method
    d.update(ceiling_state="estimated" if z is not None else "unknown",ceiling_method=method)


def regime(r):
    d=r.physics_diagnostics
    if d.get("ceiling_state") not in ("unknown","estimated") or d.get("v421_cloud_conflicts"):
        return False
    if r.cloud_cover_low<BROKEN or r.weather_code in (45,48,95,96,99):return False
    alt=d.get("v41_cloud_members",{}).get("ecmwf_ifs")
    return not alt or alt["cover"][0]>=BROKEN


def refine(r,sources):
    d=r.physics_diagnostics
    if d.get("v42_profile_model") or not regime(r):return
    b=r.estimated_cloud_base_ft
    if not b or r.surface_pressure<=850:return
    rh=d["rh_raw_pct"]
    tdgap=d.get("v44_visibility",{}).get("icon_gap_c")
    if d.get("ceiling_method")==SPARSE and r.estimated_ceiling_ft:
        # Sensitivity to +/- 1 RH point at the surface. If the transition
        # can move below the first base it is not resolved independently.
        h=287.05*(d["temperature_raw_c"]+273.15)/9.80665*log(r.surface_pressure/850)
        def height(x):
            return (2+(h-2)*max(0,90-x)/max(.01,r.relative_humidity_850hPa-x))*FT
        if height(rh+1)<b:
            upper=round(height(rh-1))
            if upper>b and upper-b<=500 and (not r.estimated_cloud_top_ft or upper<=r.estimated_cloud_top_ft):
                d["ceiling_bounds_ft"]=[b,upper]
            set_ceiling(r,None,"ẩm gần ngưỡng · chưa tách được trần")
    # A moist surface need not cross RH=90% again. A low LCL alone is
    # insufficient: require a deep wet column, active precipitation and
    # independent support from ICON temperature/dewpoint in this DATA hour.
    if rh<90 or tdgap is None or d.get("ceiling_state")!="unknown":return
    if any(sources.get(k)!="Best Match" for k in
           ("temperature_2m","dew_point_2m","relative_humidity_2m","surface_pressure",
            "relative_humidity_850hPa","relative_humidity_700hPa","cloud_cover_low")):return
    if r.relative_humidity_850hPa<95 or r.relative_humidity_700hPa<90:return
    if max(r.rain,r.showers,r.precipitation)<1 or d.get("v42_regimes",{}).get("drain",0)>.35:return
    # Approximate second parcel LCL ~125 m/K. No ICON visibility.
    icon_lcl=125*tdgap*FT
    if abs(icon_lcl-b)>150*FT:return
    z=round(max(b,icon_lcl))
    top=d.get("marine_low_top_ft") or r.estimated_cloud_top_ft
    if top is not None and top<z:return
    set_ceiling(r,z,RAIN)


def persistent_deck(rows):
    # Require both adjacent forecasts to support a low rain deck. Freeze
    # candidates before editing so a rejected endpoint cannot erase a run.
    low=[r.physics_diagnostics.get("ceiling_method")==RAIN and
         r.estimated_ceiling_ft is not None and r.estimated_ceiling_ft<1000 for r in rows]
    for i,r in enumerate(rows):
        if not low[i]:continue
        t=parse_local_dt(r.forecast_time)
        if not all(0<=i+j<len(rows) and low[i+j] and
                   parse_local_dt(rows[i+j].forecast_time)==t+timedelta(hours=j)
                   for j in (-1,1)):
            set_ceiling(r,None,"ẩm sâu · chưa ổn định qua ba giờ")


def bridge_base(rows):
    anchors=[r.estimated_cloud_base_ft for r in rows]
    for i in range(1,len(rows)-1):
        lo,mid,hi=anchors[i-1:i+2]
        if mid is not None or not lo or not hi or abs(lo-hi)>400:continue
        if any(min(lo,hi)<limit<=max(lo,hi) for limit in (500,1000,2000)):continue
        a,r,b=rows[i-1:i+2]
        d=r.physics_diagnostics
        layers=d.get("cloud_v42_layers",[])
        if not layers or 0 not in layers[0]["band"] or d.get("cloud_base_band_ft"):continue
        if d.get("v42_regimes",{}).get("drain",0)>.35:continue
        if any(x.cloud_cover_low<20 or x.weather_code in (45,48,95,96,99)
               or x.physics_diagnostics.get("v421_cloud_conflicts")
               or x.physics_diagnostics.get("v42_profile_model")
               or x.physics_diagnostics.get("ceiling_state") in ("clear","obscured")
               for x in (a,r,b)):continue
        if a.physics_diagnostics.get("cloud_base_band_note")!=b.physics_diagnostics.get("cloud_base_band_note"):continue
        t=parse_local_dt(r.forecast_time)
        if (t-parse_local_dt(a.forecast_time)!=timedelta(hours=1) or
                parse_local_dt(b.forecast_time)-t!=timedelta(hours=1)):continue
        if any(abs(x.physics_diagnostics["rh_raw_pct"]-d["rh_raw_pct"])>5 or
               abs(x.cloud_cover_low-r.cloud_cover_low)>20 or
               abs(x.relative_humidity_850hPa-r.relative_humidity_850hPa)>8 or
               (x.precipitation>=.2)!=(r.precipitation>=.2) for x in (a,b)):continue
        z=round((lo+hi)/2)
        if any(v is not None and v<z for v in (r.estimated_ceiling_ft,r.estimated_cloud_top_ft,layers[0].get("top_ft"))):continue
        r.estimated_cloud_base_ft=z
        layers[0].update(base_ft=z,base_method=BRIDGE)
        d["cloud_base_band_note"]=BRIDGE


def bridge(rows):
    # The neighbours are forecast hours of one run, never future observations.
    # Freeze anchors before filling any gaps, so estimates cannot propagate.
    anchors=[r.estimated_ceiling_ft for r in rows]
    for i in range(1,len(rows)-1):
        lo,mid,hi=anchors[i-1:i+2]
        if mid is not None or not lo or not hi:continue
        a,r,b=rows[i-1:i+2]
        d=r.physics_diagnostics
        if not all(regime(x) for x in (a,r,b)) or not r.estimated_cloud_base_ft:continue
        if d.get("ceiling_bounds_ft") or d.get("v42_profile_model"):continue
        if a.physics_diagnostics.get("ceiling_method")!=b.physics_diagnostics.get("ceiling_method"):continue
        if a.physics_diagnostics.get("ceiling_method")!=SPARSE:continue
        t=parse_local_dt(r.forecast_time)
        if (t-parse_local_dt(a.forecast_time)!=timedelta(hours=1) or
                parse_local_dt(b.forecast_time)-t!=timedelta(hours=1)):continue
        if abs(hi-lo)>500 or any(min(lo,hi)<limit<=max(lo,hi) for limit in (500,1000,2000)):continue
        if any(abs(x.physics_diagnostics["rh_raw_pct"]-d["rh_raw_pct"])>5 or
               abs(x.relative_humidity_850hPa-r.relative_humidity_850hPa)>8 or
               (x.precipitation>=.2)!=(r.precipitation>=.2) for x in (a,b)):continue
        z=round((lo+hi)/2)
        top=d.get("marine_low_top_ft") or r.estimated_cloud_top_ft
        if z<r.estimated_cloud_base_ft or (top is not None and z>top):continue
        set_ceiling(r,z,BRIDGE)


def apply(rows,records,site,inputs,cycle):
    rows=previous(rows,records,site,inputs,cycle)
    for r,(sources,_,_) in zip(rows,records,strict=True):
        refine(r,sources)
        r.physics_diagnostics["version"]=VERSION
        r.vis_source="DUBAOSANBAY V4.9 · IFS 10 m + vi khí hậu"
    persistent_deck(rows)
    bridge(rows)
    bridge_base(rows)
    return rows
