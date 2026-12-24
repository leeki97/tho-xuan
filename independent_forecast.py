"""Tho-xuan's own physics, run from raw SANBAY_DATA input only."""
from collections import Counter
from datetime import timedelta
from math import isfinite
from meteorology import parse_forecasts, process_forecast_models, parse_local_dt
from visibility_context import adjust_visibility

VERSION="tho-xuan-raw-v1"
# Old parser uses convenient defaults; prevent them from manufacturing a
# forecast: all core fields must be present, finite, in-range and in units.
FIELDS={
 "temperature_2m":("°C",-60,65), "dew_point_2m":("°C",-75,65),
 "relative_humidity_2m":("%",0,100),
 "relative_humidity_850hPa":("%",0,100), "relative_humidity_700hPa":("%",0,100),
 "vertical_velocity_700hPa":("m/s",-30,30),
 "precipitation_probability":("%",0,100), "precipitation":("mm",0,500),
 "rain":("mm",0,500), "showers":("mm",0,500),
 "weather_code":("wmo code",0,99), "cloud_cover":("%",0,100),
 "cloud_cover_low":("%",0,100), "cloud_cover_mid":("%",0,100), "cloud_cover_high":("%",0,100),
 "visibility":("m",0,200000), "surface_pressure":("hPa",650,1100),
 "cape":("J/kg",0,20000), "wind_speed_10m":("km/h",0,200),
 "wind_direction_10m":("°",0,360), "wind_gusts_10m":("km/h",0,300),
}
MODELS=("ecmwf_ifs","icon_global","gfs_global")
def ok(x,low,high):return type(x) in (int,float) and isfinite(x) and low<=x<=high

def read(source,key,i,unit,lo,hi):
    h,u=source.get("hourly",{}),source.get("hourly_units",{})
    xs=h.get(key)
    if not isinstance(xs,list) or i is None or i>=len(xs) or u.get(key)!=unit:return None
    return xs[i] if ok(xs[i],lo,hi) else None

def index(source):
    return {v:i for i,v in enumerate(source.get("hourly",{}).get("time",[])) if isinstance(v,str)}

def clean_inputs(inputs):
    """Keep Best Match; use another actual named input only to fill a missing
    variable at the exact same valid time. No synthetic RH, zero wind or 10km."""
    base=inputs.get("best_match",{})
    if not isinstance(base,dict):raise ValueError("Thiếu Best Match")
    times=base.get("hourly",{}).get("time",[])
    if not isinstance(times,list) or not times:raise ValueError("Thiếu giờ dự báo")
    ifs=inputs.get("ifs") or {};extra=inputs.get("extra") or {}
    ii,ei=index(ifs),index(extra)
    data={"hourly":{"time":[],**{k:[] for k in FIELDS}},
          "hourly_units":{"time":"iso8601",**{k:v[0] for k,v in FIELDS.items()}}}
    records=[];skipped=0;fills=Counter();previous=None
    for i,t in enumerate(times):
        try:dt=parse_local_dt(t)
        except (ValueError,TypeError,AttributeError):skipped+=1;continue
        if previous is not None and dt<=previous:raise ValueError("Giờ NWP bị trùng hoặc không tăng")
        previous=dt
        values={};sources={}
        for k,(unit,lo,hi) in FIELDS.items():
            v=read(base,k,i,unit,lo,hi);src="Best Match"
            if v is None:
                candidates=[("IFS",read(ifs,k,ii.get(t),unit,lo,hi))]
                candidates.extend((m,read(extra,k+"_"+m,ei.get(t),unit,lo,hi)) for m in MODELS)
                for tag,n in candidates:
                    if n is not None:v=n;src=tag;break
            if v is None:break
            values[k]=v;sources[k]=src
        if len(values)!=len(FIELDS) or values["dew_point_2m"]>values["temperature_2m"]+.2:
            skipped+=1;continue
        data["hourly"]["time"].append(t)
        for k,v in values.items():data["hourly"][k].append(v)
        fills.update(s for s in sources.values() if s!="Best Match")
        members={}
        for m in MODELS:
            v=read(extra,"visibility_"+m,ei.get(t),"m",0,200000)
            if v is None and m=="ecmwf_ifs":v=read(ifs,"visibility",ii.get(t),"m",0,200000)
            if v is not None:members[m]=v
        context={}
        skin=read(base,"soil_temperature_0cm",i,"°C",-80,80)
        if skin is not None:context["skin"]=skin
        for hrs in (6,24):
            if i>=hrs-1:
                inds=list(range(i-hrs+1,i+1))
                rain=[read(base,"precipitation",j,"mm",0,500) for j in inds]
                if all(x is not None for x in rain):
                    try:
                        if all(parse_local_dt(times[j+1])-parse_local_dt(times[j])==timedelta(hours=1) for j in inds[:-1]):
                            context[f"rain{hrs}"]=sum(rain)
                    except (ValueError,TypeError):pass
        if i>=6:
            a=read(base,"soil_moisture_0_to_1cm",i-6,"m³/m³",0,1)
            b=read(base,"soil_moisture_0_to_1cm",i,"m³/m³",0,1)
            if a is not None and b is not None:context["change"]=b-a
        records.append((sources,members,context))
    return data,records,skipped,dict(fills)

def calculate_independent(inputs,site,*,cycle=None):
    data,records,skipped,fills=clean_inputs(inputs)
    if not records:raise ValueError("Không có giờ NWP đủ dữ liệu. Không tự tạo giá trị thay thế.")
    rows=parse_forecasts(data)
    # Run old physics only in contiguous hours; do not use missing hours as
    # if they were adjacent in the trend-based part of the original model.
    groups=[]
    for row in rows:
        if not groups or parse_local_dt(row.forecast_time)-parse_local_dt(groups[-1][-1].forecast_time)!=timedelta(hours=1):
            groups.append([])
        groups[-1].append(row)
    rows=[]
    for group in groups:rows.extend(process_forecast_models(group,airport_cfg=site))
    for row,(sources,members,context) in zip(rows,records,strict=True):
        row.temp_source="DATA gốc · "+sources["temperature_2m"]
        row.wind_source="Tho-xuan · "+sources["wind_speed_10m"]
        row.vis_source="Tho-xuan · "+sources["visibility"]
        row.mos_values={"fog_context":context,"model_cycles":inputs.get("_model_cycles") or {},
            VERSION:{"version":VERSION,"raw_cycle":cycle.isoformat() if cycle else None,
            "raw_visibility_m":row.visibility_raw,"local_before_context_m":row.visibility_m,
            "visibility_members_m":members}}
    rows=adjust_visibility(rows,site)
    for row in rows:
        # Preserve any directly modelled extreme visibility, never raise it
        # to a convincing but invented minimum.
        if row.visibility_raw is not None and row.visibility_raw<200 and row.visibility_m>row.visibility_raw:
            row.visibility_m=row.visibility_raw;row.vis_source="DATA gốc · dưới 200 m"
        row.mos_values[VERSION]["visibility_after_m"]=row.visibility_m
        # A parcel base or gridded cloud cover alone is not observed BKN/OVC.
        if row.cloud_cover<5:
            row.estimated_cloud_base_ft=None;row.estimated_cloud_top_ft=None
    return rows,{"raw_hours":len(data["hourly"]["time"])+skipped,"valid_hours":len(rows),
                 "skipped_hours":skipped,"fallback_fields":fills}
