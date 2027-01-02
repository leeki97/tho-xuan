"""Hourly multi-airport screening, using model output only.
Levels are research display thresholds; not aerodrome operating minima.
All level thresholds operate on canonical units (m, ft, m/s, mm/h, °C).
"""
from datetime import timedelta
from math import isfinite
from meteorology import parse_local_dt, _fog_or_mist_code
from cloud_display import ceiling_label, cloud_height_label, readable_cloud_hint, sky_class

COLORS={
    -1:("#edf0f4","#526376","Chưa xác định / không phân mức"),
    0:("#e8f4ef","#225d47","Chưa vượt ngưỡng"),
    1:("#fef3c7","#854d0e","Theo dõi"),
    2:("#fed7aa","#9a3412","Cảnh báo"),
    3:("#fecaca","#991b1b","Mức cao"),
}
def finite(v):return v is not None and isinstance(v,(int,float)) and isfinite(v)
def upper(v,thresholds):
    if not finite(v):return -1
    return sum(v>=t for t in thresholds)
def lower(v,thresholds):
    if not finite(v):return -1
    return sum(v<t for t in thresholds)
def visibility_level(v):return lower(v,(5000,3000,1000))
def base_level(v):return lower(v,(2000,1000,500))
def wind_level(v):return upper(v,(5,10,15))
def gust_level(v):return upper(v,(8,13,20))
def rain_level(v):return upper(v,(1,5,15))
def temp_level(v):
    if not finite(v):return -1
    return max(upper(v,(35,38,40)),sum(v<=t for t in (5,0,-5)))
def thunder_level(v,code):
    return 3 if code in (95,96,99) else upper(v,(30,50,75))
def rain_amount(r):return max(r.precipitation,r.rain,r.showers)
def phenomenon(r):
    w=r.weather_code; th=thunder_level(r.thunder_probability,w)
    # Source WMO-type phenomena and additional V3 indications are distinguished.
    if w in (95,96,99):return ("Dông" if w==95 else "Dông, mưa đá theo NWP",3)
    if w in (56,57,66,67):return ("Giáng thủy đóng băng theo NWP",3)
    if th>=2:return ("Nguy cơ dông",th)
    modern=(r.physics_diagnostics or {}).get("version") in ("dubaosanbay-physics-v3.1","dubaosanbay-physics-v3.2","dubaosanbay-physics-v3.3","dubaosanbay-physics-v3.4","dubaosanbay-physics-v3.5")
    fog=_fog_or_mist_code(r) if modern else None
    if w in (45,48):
        if modern and fog!="FG":
            return ("Tín hiệu sương NWP" if fog!="BR" else "Mù ẩm · tín hiệu sương NWP",max(1,visibility_level(r.visibility_m)))
        return ("Sương mù" if w==45 else "Sương mù đóng băng",max(1,visibility_level(r.visibility_m)))
    if w in (51,53,55) or r.drizzle_risk:return ("Mưa phùn" if w in (51,53,55) else "Khả năng mưa phùn",max(1,visibility_level(r.visibility_m),rain_level(rain_amount(r))))
    if w in (71,73,75,77,85,86):return ("Tuyết theo NWP",2)
    if w in (61,63,65,80,81,82) or rain_amount(r)>=.1:
        regime=(r.physics_diagnostics or {}).get("cloud_rain_regime")
        return ("Mưa tầng (ước lượng)" if regime=="mưa tầng" else "Mưa rào" if w in (80,81,82) or regime=="mưa rào" else "Mưa",max(1,rain_level(rain_amount(r))))
    if fog:return ("Nguy cơ sương mù" if fog=="FG" else "Mù ẩm",max(1,visibility_level(r.visibility_m)))
    if th==1:return ("Theo dõi dông",1)
    if (r.physics_diagnostics or {}).get("cloud_physics_v34") and r.pop_calibrated>=60:return ("Khả năng mưa",1)
    if w in (0,1,2,3):
        return ({0:"Quang mây",1:"Ít mây",2:"Mây rải rác",3:"Nhiều mây"}[sky_class(r)],0)
    return ("Hiện tượng chưa xác định",-1)
def cloud_top_level(r):
    """A high top alone is not a hazard; mark only corroborated convection."""
    if not finite(r.estimated_cloud_top_ft):return -1
    d=thunder_level(r.thunder_probability,r.weather_code)
    return d if d>=1 else -1
def forecast_slots(now,hours=240):
    anchor=now.replace(minute=0,second=0,microsecond=0)
    return [anchor+timedelta(hours=i) for i in range(hours)]
def exact_at(rows,target):
    return next((r for r in rows if parse_local_dt(r.forecast_time)==target),None)
def screen(r,wind_unit="m/s",cloud_unit="m"):
    """Return display values and matching per-field levels (no synthesized values)."""
    labels=["Hiện tượng","Tầm nhìn (m)","Dạng mây",f"Chân mây ({cloud_unit})",f"Đỉnh mây ({cloud_unit})",
            f"Gió ({wind_unit})",f"Giật ({wind_unit})","Dông (0–100)","Mưa (mm/h)","Nhiệt độ (°C)",RISK_COLUMN,f"Trần mây ({cloud_unit})"]
    if r is None:return dict.fromkeys(labels),dict.fromkeys(labels,-1)
    w=r.wind_speed_10m/(3.6 if r.wind_unit not in ("ms","m/s") else 1)
    g=r.wind_gusts_10m/(3.6 if r.wind_unit not in ("ms","m/s") else 1)
    wf=3.6 if wind_unit=="km/h" else 1; cf=.3048 if cloud_unit=="m" else 1
    base=r.estimated_cloud_base_ft;top=r.estimated_cloud_top_ft
    p,p_level=phenomenon(r)
    diag=r.physics_diagnostics or {}
    top_value=round(top*cf) if finite(top) else cloud_height_label(None,diag,"top",cloud_unit)
    if str(diag.get("cloud_top_band_note")).startswith(("nội suy","ước tính lớp")):
        top_value=cloud_height_label(top,diag,"top",cloud_unit)
    if top_value=="—":top_value=None
    base_value=round(base*cf) if finite(base) else cloud_height_label(None,diag,"base",cloud_unit)
    if base_value=="—":base_value=None
    if str(diag.get("cloud_base_band_note")).startswith(("nội suy","ước tính lớp")):
        base_value=cloud_height_label(base,diag,"base",cloud_unit)
    low=(r.physics_diagnostics or {}).get("visibility_low_scenario_m")
    llevel=visibility_level(low)
    if llevel>=2 and llevel>visibility_level(r.visibility_m):
        p+=" · Nguy cơ giảm tầm nhìn <1 km" if llevel==3 else " · Nguy cơ giảm tầm nhìn <3 km"
        p_level=max(p_level,llevel)
    if diag.get("v41_watch"):
        p+=" · Theo dõi tầm nhìn?"
        p_level=max(p_level,1)
    rain=rain_amount(r)
    cloud_name=readable_cloud_hint(r.cloud_type_hint, base)
    if cloud_name=="Quang mây" and sky_class(r)>0:cloud_name="Mây chưa rõ dạng"
    if diag.get("v41_low_cloud_alt"):cloud_name+=" · Mây thấp?"
    values=[p,round(r.visibility_m) if finite(r.visibility_m) else None,
            cloud_name, base_value,top_value,
            round(w*wf,1),round(g*wf,1),round(r.thunder_probability,1),round(rain,1),round(r.temperature_2m,1)]
    levels=[p_level,visibility_level(r.visibility_m),-1,base_level(base),cloud_top_level(r),wind_level(w),
            gust_level(g),thunder_level(r.thunder_probability,r.weather_code),rain_level(rain),temp_level(r.temperature_2m)]
    for idx,key in ((3,"base"),(4,"top")):
        if str(diag.get("cloud_"+key+"_band_note")).startswith("ước tính lớp"):levels[idx]=-1
    values.append(round(low) if finite(low) else None)
    levels.append(llevel)
    values.append(round(r.estimated_ceiling_ft*cf) if finite(r.estimated_ceiling_ft) and not str(diag.get("ceiling_method")).startswith(("nội suy","ước tính lớp")) else ceiling_label(r,cloud_unit))
    # Sparse experimental ceilings must not imply a favourable screening level.
    levels.append(-1 if str(diag.get("ceiling_method")).startswith(("ẩm ","nội suy")) else base_level(r.estimated_ceiling_ft))
    return dict(zip(labels,values)),dict(zip(labels,levels))

def basic_cloud_vis_windows(rows):
    """Screen visibility and estimated cloud *base*, not ceiling."""
    active={};out=[]
    for r in sorted(rows,key=lambda x:parse_local_dt(x.forecast_time)):
        dt=parse_local_dt(r.forecast_time)
        v=visibility_level(r.visibility_m); b=base_level(r.estimated_cloud_base_ft)
        flags=[]
        if v>=2:flags.append("Tầm nhìn <1.000 m" if v==3 else "Tầm nhìn <3.000 m")
        if b>=2 and not str((r.physics_diagnostics or {}).get("cloud_base_band_note")).startswith("ước tính lớp"):flags.append("Đáy mây <500 ft" if b==3 else "Đáy mây <1.000 ft")
        low=(r.physics_diagnostics or {}).get("visibility_low_scenario_m")
        if visibility_level(low)>=2 and visibility_level(low)>v:
            flags.append("Nguy cơ giảm tầm nhìn <1.000 m" if low<1000 else "Nguy cơ giảm tầm nhìn <3.000 m")
        for flag in flags:
            if flag in active and dt-active[flag][1]==timedelta(hours=1):active[flag][1]=dt
            else:
                if flag in active:out.append((flag,*active[flag]))
                active[flag]=[dt,dt]
    out.extend((flag,*ts) for flag,ts in active.items())
    return sorted(out,key=lambda x:(x[1],x[0]))


RISK_COLUMN = "Nguy cơ giảm tầm nhìn (m)"
RISK_SORT = "Nguy cơ giảm tầm nhìn (thấp nhất trước)"
RISK_FILTERS = {"Nguy cơ dưới 3.000 m":3000, "Nguy cơ dưới 1.000 m":1000}


def risk_matches(values, selection):
    limit = RISK_FILTERS.get(selection)
    low = values.get(RISK_COLUMN)
    return limit is None or (finite(low) and low < limit)


def sort_airports(table, selection):
    if selection == "Mức theo dõi":
        table.sort(key=lambda t:max(t[3].values()), reverse=True)
    elif selection == RISK_SORT:
        def metres(record):
            low = record[2].get(RISK_COLUMN)
            return low if finite(low) else float("inf")
        table.sort(key=metres)
