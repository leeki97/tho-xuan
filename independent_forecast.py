"""Tho-xuan's own physics, run from raw SANBAY_DATA input only."""
from collections import Counter
from datetime import timedelta
from math import isfinite
from meteorology import parse_forecasts, process_forecast_models, parse_local_dt
from airport_physics import calculate, REVISION
from physics_v3 import optics, winds, VERSION as V3_VERSION
from physics_v31 import prepare as prepare_v31, VERSION as V31_VERSION
from physics_v32 import prepare, VERSION as V32_VERSION
from physics_v33 import apply as apply_v33, VERSION as V33_VERSION, PRESSURES
from physics_v34 import apply as apply_v34, VERSION as V34_VERSION
from physics_v35 import apply as apply_v35, VERSION as V35_VERSION
from physics_v36 import apply as apply_v36, supplemental, data_at, VERSION as V36_VERSION
from physics_v37 import apply as apply_v37, VERSION as V37_VERSION
from physics_v38 import apply as apply_v38, VERSION as V38_VERSION
from physics_v39 import apply as apply_v39, packet, coastal_context, VERSION as V39_VERSION, COAST_CODES
from physics_v40 import apply as apply_v40, VERSION
from site_profiles import REGIMES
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

def clean_inputs(inputs,*,site=None,cycle=None,named_visibility=False):
    """Keep Best Match; use another actual named input only to fill a missing
    variable at the exact same valid time. No synthetic RH, zero wind or 10km."""
    base=inputs.get("best_match",{})
    if not isinstance(base,dict):raise ValueError("Thiếu Best Match")
    times=base.get("hourly",{}).get("time",[])
    if not isinstance(times,list) or not times:raise ValueError("Thiếu giờ dự báo")
    ifs=inputs.get("ifs") or {};extra=inputs.get("extra") or {}
    ii,ei=index(ifs),index(extra)
    packed=supplemental(inputs,site,cycle) if site is not None else None
    marine_packet=packet(inputs,site,cycle) if named_visibility and site and site['code'] in COAST_CODES else None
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
            if named_visibility and k=="visibility":
                # Best Match may silently select GFS. Select explicit ECMWF
                # IFS or ICON from DATA; no GFS or unnamed visibility fallback.
                v=None
                for tag,n in (("IFS",read(ifs,k,ii.get(t),unit,lo,hi)),
                              ("ecmwf_ifs",read(extra,k+"_ecmwf_ifs",ei.get(t),unit,lo,hi)),
                              ("icon_global",read(extra,k+"_icon_global",ei.get(t),unit,lo,hi))):
                    if n is not None:v=n;src=tag;break
                if v is None:break
                values[k]=v;sources[k]=src;continue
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
        for m in (MODELS[:2] if named_visibility else MODELS):
            v=read(extra,"visibility_"+m,ei.get(t),"m",0,200000)
            if m=="ecmwf_ifs" and (v is None or named_visibility):
                direct=read(ifs,"visibility",ii.get(t),"m",0,200000)
                if direct is not None:v=direct
            if v is not None:members[m]=v
        context={}
        if named_visibility:
            context['best_match_visibility_m']=read(base,'visibility',i,'m',0,200000)
            if site and site['code'] in COAST_CODES:context.update(coastal_context(marine_packet,site,t,values['wind_direction_10m']))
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
        # Optional same-source raw pressure-level observations of the NWP grid.
        # Never fill a missing profile by mixing different models or hours.
        profile={}
        elevation=base.get("elevation")
        if ok(elevation,-100,7000):
            context["grid_elevation"]=elevation
        if ok(elevation,-100,7000) and sources["surface_pressure"]=="Best Match":
            for pressure in PRESSURES:
                z=read(base,f"geopotential_height_{pressure}hPa",i,"m",-500,40000)
                c=read(base,f"cloud_cover_{pressure}hPa",i,"%",0,100)
                if z is not None and c is not None: profile[pressure]=(z,c)
            if profile:
                context["cloud_profile"]=profile;context["grid_elevation"]=elevation
        if site is not None:
            vertical=data_at(packed,base,context,i)
            if vertical is not None:context["vertical_profile"]=vertical
        records.append((sources,members,context))
    return data,records,skipped,dict(fills)

def calculate_independent(inputs,site,*,cycle=None,version=VERSION):
    data,records,skipped,fills=clean_inputs(inputs,site=site if version in (V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION) else None,cycle=cycle,named_visibility=version in (V39_VERSION,VERSION))
    if not records:raise ValueError("Không có giờ NWP đủ dữ liệu. Không tự tạo giá trị thay thế.")
    rows=parse_forecasts(data)
    if version == REVISION:
        rows=calculate(rows,records,site,cycle=cycle)
    elif version == V3_VERSION:
        rows=winds(optics(rows,records,site,cycle=cycle),site)
    elif version == V31_VERSION:
        rows=prepare_v31(rows,records,site,cycle=cycle)
    elif version in (V32_VERSION,V33_VERSION,V34_VERSION,V35_VERSION,V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION):
        rows=prepare(rows,records,site,cycle=cycle)
    else:
        raise ValueError("Phiên bản vật lý không hỗ trợ")
    groups=[]
    for row in rows:
        if not groups or parse_local_dt(row.forecast_time)-parse_local_dt(groups[-1][-1].forecast_time)!=timedelta(hours=1):
            groups.append([])
        groups[-1].append(row)
    rows=[]
    for group in groups:
        rows.extend(process_forecast_models(group,airport_cfg=site,preserve_visibility=True,
             preserve_wind=version in (V3_VERSION,V31_VERSION,V32_VERSION,V33_VERSION,V34_VERSION,V35_VERSION,V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION),site_regime=REGIMES[site["code"]] if version in (V3_VERSION,V31_VERSION,V32_VERSION,V33_VERSION,V34_VERSION,V35_VERSION,V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION) else None,
             enhanced_local=version in (V31_VERSION,V32_VERSION,V33_VERSION,V34_VERSION,V35_VERSION,V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION)))
    if version in (V33_VERSION,V34_VERSION,V35_VERSION,V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION):rows=apply_v33(rows,records,site)
    if version in (V34_VERSION,V35_VERSION,V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION):rows=apply_v34(rows,records,site)
    if version in (V35_VERSION,V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION):rows=apply_v35(rows,records,site)
    if version in (V36_VERSION,V37_VERSION,V38_VERSION,V39_VERSION,VERSION):rows=apply_v36(rows,records,site)
    if version in (V37_VERSION,V38_VERSION,V39_VERSION,VERSION):rows=apply_v37(rows,records,site)
    if version in (V38_VERSION,V39_VERSION,VERSION):rows=apply_v38(rows,records,site)
    if version in (V39_VERSION,VERSION):rows=apply_v39(rows,records,site)
    if version==VERSION:rows=apply_v40(rows,records,site,cycle=cycle)
    for row,(sources,members,context) in zip(rows,records,strict=True):
        row.temp_source=("DUBAOSANBAY · hiệu chỉnh METAR lịch sử" if row.physics_diagnostics.get("v40_temperature_offset_c") else "DUBAOSANBAY · lớp biên" if row.physics_diagnostics.get("temperature_delta_c",0) else "DATA gốc · "+sources["temperature_2m"])
        row.wind_source="DUBAOSANBAY · "+sources["wind_speed_10m"]
        row.confidence_note=f"{version} · quy tắc bán thực nghiệm, không phải xác suất đã hiệu chuẩn"
        row.mos_values={version:row.physics_diagnostics,"model_cycles":inputs.get("_model_cycles") or {}}
        row.physics_diagnostics["visibility_after_m"]=row.visibility_m
        row.physics_diagnostics["field_sources"]=sources
        if version in (V39_VERSION,VERSION):
            row.physics_diagnostics["visibility_raw_best_match_m"]=context.get("best_match_visibility_m")
            row.physics_diagnostics["visibility_raw_source"]=sources["visibility"]
    return rows,{"raw_hours":len(data["hourly"]["time"])+skipped,"valid_hours":len(rows),
                 "skipped_hours":skipped,"fallback_fields":fills}


