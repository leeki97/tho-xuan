"""Cloud base and ceiling estimates in feet above DATA terrain.
RH and coverage cutoffs are experimental model proxies, not observed oktas.
"""
from math import log
from physics_v472 import apply as previous
from physics_v36 import FT,lcl_m
from local_geography import number

VERSION="dubaosanbay-physics-v4.8"
BROKEN=62.5


def boundary(layer,pr):
    """Interpolate a humidity transition only inside adjacent cloud brackets."""
    end=layer.get("first_cloudy_ft")
    if not pr or end is None or layer.get("boundary_conflict"):
        return None,None
    last=None
    for p in pr["levels"]:
        if p>=pr["surface"]:continue
        sample=pr["samples"].get(p)
        if not sample:
            last=None
            continue
        z,c,t,rh=sample
        z-=pr["elevation"]
        if z<=0 or not number(rh):
            last=None
            continue
        if abs(z*FT-end)<=1:
            if last and 0<z-last[0]<=800 and last[1]<20<=c and last[2]<90<=rh:
                # 90% RH is a proxy for a moist grid cell, not saturation.
                f=(90-last[2])/(rh-last[2])
                lift=last[0]+f*(z-last[0])
                br=layer.get("base_bracket_ft")
                if br and br[0]<=lift*FT<=br[1]:
                    return round(lift*FT),c
            return None,c
        last=z,c,rh
    return None,None


def surface_base(r,ctx,sources,layer):
    d=r.physics_diagnostics
    e=ctx.get("grid_elevation")
    if not number(e) or any(sources.get(k)!="Best Match" for k in
            ("temperature_2m","dew_point_2m","surface_pressure","relative_humidity_2m")):
        return None
    t,td=d["temperature_raw_c"],d["dewpoint_raw_c"]
    z=lcl_m(t,td)
    if not 0<z<min(2000,3000-e) or r.cloud_cover_low<20:return None
    reg=d.get("v42_regimes",{})
    # A valley cold pool or shallow inversion can decouple the surface.
    if reg.get("drain",0)>.35:return None
    pr=ctx.get("vertical_profile")
    if pr:
        first=layer.get("first_cloudy_ft")
        br=layer.get("base_bracket_ft")
        if not first or not br or br[0]>0 or first>800*FT or z*FT>first:return None
        for p in pr["levels"]:
            if p>=pr["surface"]:continue
            sample=pr["samples"].get(p)
            if not sample:return None
            h,c,temp,rh=sample
            if h<=pr["elevation"]:continue
            if abs((h-pr["elevation"])*FT-first)>1 or not number(rh) or rh<85:return None
            if number(temp) and temp>t+1:return None
            return round(z*FT) if d["rh_raw_pct"]>=75 else None
        return None
    # Sparse DATA: use the nearest valid above-ground pressure level only
    # to corroborate surface coupling. No interpolation across missing levels.
    for p in (850,700):
        key=f"relative_humidity_{p}hPa"
        if p>=r.surface_pressure or sources.get(key)!="Best Match":continue
        h=287.05*(t+273.15)/9.80665*log(r.surface_pressure/p)
        if not 0<h<=2000 or z>h+200:return None
        moist=getattr(r,key)>=75
        if not moist or d["rh_raw_pct"]<65:return None
        if reg.get("mixing",0)<.15 and reg.get("solar",0)<0 and d["rh_raw_pct"]<85:return None
        return round(z*FT)
    return None


def diagnose(r,sources,ctx):
    d=r.physics_diagnostics
    layers=d.get("cloud_v42_layers",[])
    pr=ctx.get("vertical_profile")
    obscured=r.weather_code in (45,48) and r.visibility_m<1000
    conflicts=d.get("v421_cloud_conflicts",[])
    r.estimated_ceiling_ft=r.ceiling_range_ft=None
    r.estimated_cloud_base_ft=None
    d["cloud_base_band_ft"]=None
    d.pop("low_deck_ceiling_candidate_ft",None)
    state="unknown"
    if obscured:state="obscured"
    elif not layers and max(r.cloud_cover,r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)<5 and not conflicts:
        state="clear"
    blocked=False
    cover=(r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)
    for i,l in enumerate(layers):
        band=min(l["band"])
        b=l.get("base_ft")
        bounds=l.get("base_band_ft")
        via="LCL DATA" if l.get("source","").startswith("LCL") else "biên mây DATA"
        h,c=boundary(l,pr)
        if h and not b:
            b=h
            via="hồ sơ ẩm DATA"
        elif not l.get("first_cloudy_ft") and not (b and l.get("source","").startswith("LCL")):
            b=None
        if not b and band==0 and not i and 0 not in conflicts and not l.get("boundary_conflict"):
            b=surface_base(r,ctx,sources,l)
            via="LCL và ẩm trên cao"
        if not b or b<=0 or (l.get("top_ft") is not None and b>l["top_ft"]):b=None
        if b or not bounds or not bounds[0] or bounds[1] is None or bounds[1]-bounds[0]>500*FT:
            bounds=None
        if obscured or band in conflicts:
            b=bounds=None
        l.update(base_ft=b,base_band_ft=bounds,base_method=via if b else "khoảng" if bounds else "chưa rõ")
        if not i:
            r.estimated_cloud_base_ft=b
            d["cloud_base_band_ft"]=bounds
            d["cloud_base_band_note"]=l["base_method"]
        if blocked or obscured:continue
        candidate=None
        if band in conflicts or l.get("boundary_conflict"):
            blocked=True
            continue
        if pr:
            if c is None:
                blocked=True
                continue
            if c>=BROKEN:
                blocked=True
                candidate=b
            else:
                # A persistent cloud may first reach BKN inside the layer.
                prev=None
                for p in pr["levels"]:
                    sample=pr["samples"].get(p)
                    if not sample or p>=pr["surface"]:prev=None;continue
                    z=(sample[0]-pr["elevation"])*FT
                    if not l["first_cloudy_ft"]-1<=z<=l["last_cloudy_ft"]+1:continue
                    if sample[1]>=BROKEN:
                        blocked=True
                        if prev and 0<z-prev[0]<=800*FT:
                            candidate=round(prev[0]+(z-prev[0])*(BROKEN-prev[1])/(sample[1]-prev[1]))
                        break
                    prev=z,sample[1]
        elif not i and not band and b and cover[0]>=BROKEN:
            # With sparse profiles, require an elevated moist deck, not just
            # low-band cover. The surface parcel LCL is not the ceiling.
            other=d.get("v41_cloud_members",{}).get("ecmwf_ifs")
            rh=r.relative_humidity_850hPa
            rh2=d["rh_raw_pct"]
            allowed=(not other or other["cover"][0]>=BROKEN)
            if (allowed and sources.get("relative_humidity_850hPa")=="Best Match"
                    and r.surface_pressure>850 and rh2<90<=rh):
                h850=287.05*(d["temperature_raw_c"]+273.15)/9.80665*log(r.surface_pressure/850)
                candidate=round((2+(h850-2)*(90-rh2)/(rh-rh2))*FT)
                d["ceiling_method"]="ẩm 2 m–850 hPa · thử nghiệm"
        if candidate and r.estimated_cloud_base_ft and candidate>=r.estimated_cloud_base_ft:
            r.estimated_ceiling_ft=candidate
            d.setdefault("ceiling_method","hồ sơ che phủ DATA")
            state="estimated"
            blocked=True
    if state=="unknown" and not conflicts and r.cloud_cover<BROKEN and max(cover)<BROKEN:
        state="none"
    d["ceiling_state"]=state
    r.ceiling_risk={"estimated":"Ước tính","obscured":"che khuất","clear":"Quang mây",
                    "none":"Không thấy trần","unknown":"Chưa xác định"}[state]
    r.ceiling_note="Trời bị che khuất, chưa có tầm nhìn thẳng đứng" if obscured else d.get("ceiling_method",r.ceiling_risk)
    if not layers or obscured:d["cloud_base_band_note"]=r.ceiling_risk


def apply(rows,records,site,inputs,cycle):
    rows=previous(rows,records,site,inputs,cycle)
    for r,(sources,_,ctx) in zip(rows,records,strict=True):
        diagnose(r,sources,ctx)
        r.physics_diagnostics["version"]=VERSION
        r.vis_source="DUBAOSANBAY V4.8 · IFS 10 m + vi khí hậu"
    return rows
