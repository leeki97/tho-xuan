"""V3.6: vertical cloud geometry first, morphology candidates second.
Pressure-level cloud cover is diagnosed NWP, not observed cloud imagery.
All published heights are feet above the original DATA grid reference.
"""
from math import log
from datetime import datetime,timedelta
from airport_physics import PROFILES,FOG,finite
from physics_v33 import FT,PRESSURES
from physics_v35 import classify,near,positive,band,rounded,lower_round,valid_height
from physics_v34 import DRIZZLE,THUNDER,CONVECTIVE,FROZEN
VERSION="dubaosanbay-physics-v3.6.1"
ECMWF=(1000,925,850,700,600,500,400,300,250,200,150,100)
SUPPORTED={"gfs_global":PRESSURES,"ecmwf_ifs025":ECMWF}
ANCHORS={"surface_pressure":"hPa","temperature_2m":"°C","dew_point_2m":"°C",
         "cloud_cover_low":"%","cloud_cover_mid":"%","cloud_cover_high":"%"}
def isnum(x,a,b):return type(x) in (float,int) and finite(x) and a<=x<=b
def read(p,k,i,u,a,b):
    xs=p.get("hourly",{}).get(k)
    if p.get("hourly_units",{}).get(k)!=u or not isinstance(xs,list) or i>=len(xs):return None
    return xs[i] if isnum(xs[i],a,b) else None
def lcl_m(t,td):
    """Bolton TLCL (K), approximate dry-adiabatic lift cp/g*(T-TLCL)."""
    t+=273.15;td=min(t,td+273.15)
    tlcl=1/(1/(td-56)+log(t/td)/800)+56
    return max(0,1004./9.80665*(t-tlcl))

def supplemental(inputs,site,cycle):
    """Validate entire raw profile provenance; never splice models or grids."""
    raw=inputs.get("cloud_profile_v36")
    if not isinstance(raw,dict) or raw.get("schema")!=1:return None
    model=raw.get("model")
    if model not in SUPPORTED:return None
    try:
        fetched=datetime.fromisoformat(raw["fetched_at"])
        if fetched.tzinfo is None:return None
        if cycle is not None and (fetched<cycle-timedelta(hours=9) or fetched>cycle+timedelta(hours=24)):return None
        parts=raw["parts"];levels=raw["levels"];expected=SUPPORTED[model]
        if not isinstance(parts,list) or not parts or set(levels)-set(expected) or len(levels)!=len(set(levels)):return None
        first=parts[0];h=first["hourly"];ts=h["time"]
        if ts!=inputs["best_match"]["hourly"]["time"] or first["utc_offset_seconds"]!=25200:return None
        if not isnum(first.get("elevation"),-100,7000):return None
        if abs(first["latitude"]-site["lat"])>.5 or abs(first["longitude"]-site["lon"])>.5:return None
        for p in parts:
            if any(p.get(k)!=first.get(k) for k in ("latitude","longitude","elevation","utc_offset_seconds","timezone")):return None
            if p["hourly"]["time"]!=ts:return None
            for k,u in ANCHORS.items():
                if p["hourly_units"].get(k)!=u or p["hourly"][k]!=h[k]:return None
        lookup={}
        for p in levels:
            found=[part for part in parts if f"geopotential_height_{p}hPa" in part["hourly"] and f"cloud_cover_{p}hPa" in part["hourly"]]
            if len(found)!=1:return None
            lookup[p]=found[0]
        return (model,first,lookup,expected)
    except (KeyError,TypeError,ValueError,AttributeError):return None

def data_at(packed,base,ctx,i):
    """Read coherent samples, no fabricated fill; choose one source per hour."""
    elev=ctx.get("grid_elevation")
    if not isnum(elev,-100,7000):return None
    if packed:
        model,first,lookup,expected=packed
        pe=first["elevation"];sp=read(first,"surface_pressure",i,"hPa",650,1100)
        cov=[read(first,k,i,"%",0,100) for k in ("cloud_cover_low","cloud_cover_mid","cloud_cover_high")]
        if sp is not None and all(v is not None for v in cov) and abs(pe-elev)<=250:
            values={}
            for p,part in lookup.items():
                z=read(part,f"geopotential_height_{p}hPa",i,"m",-500,40000);c=read(part,f"cloud_cover_{p}hPa",i,"%",0,100)
                t=read(part,f"temperature_{p}hPa",i,"°C",-100,60);rh=read(part,f"relative_humidity_{p}hPa",i,"%",0,100)
                if z is not None and c is not None:values[p]=(z,c,t,rh)
            if len(values)>=3:
                return dict(model=model,levels=expected,samples=values,surface=sp,elevation=pe,cover=cov)
    old=ctx.get("cloud_profile",{})
    if old:
        vals={}
        for p,(z,c) in old.items():
            vals[p]=(z,c,read(base,f"temperature_{p}hPa",i,"°C",-100,60),read(base,f"relative_humidity_{p}hPa",i,"%",0,100))
        sp=read(base,"surface_pressure",i,"hPa",650,1100)
        if sp is not None:return dict(model="Best Match",levels=PRESSURES,samples=vals,surface=sp,elevation=elev,cover=None)
    return None

def geometry(profile,elev,lcl,rh):
    """Cloud runs between adjacent sampled levels. Threshold is diagnostic only.
    Return boundaries and sample brackets; never interpolate across missing levels.
    """
    vals=profile["samples"];surface=profile["surface"];last=None;active=None;layers=[];complete=True
    last_z=None
    def finish(top=None,bracket=None):
        nonlocal active
        if active:
            active["top"]=top;active["top_range"]=bracket;layers.append(active);active=None
    for p in profile["levels"]:
        if p>=surface:continue
        v=vals.get(p)
        if v is None:
            complete=False;finish();last=None;continue
        z,c,t,h=v
        if z<=profile["elevation"]:continue
        # Geometry in reference DATA grid AGL, not a surveyed aerodrome.
        if last_z is not None and z<=last_z:return [],False
        last_z=z
        z=(z-elev)*FT
        if z<0:continue
        if c>=20:
            if active is None:
                b=None;br=None
                if last is not None and last[1]<20:
                    b=last[0]+(z-last[0])*(20-last[1])/(c-last[1])
                    br=(last[0],z)
                elif not layers and complete and z<=450*FT and rh>=80 and lcl<=z+100*FT:
                    b=min(z,lcl);br=(0,z)
                active=dict(base=b,base_range=br,first=z,maxcover=c,samples=[])
            active["maxcover"]=max(active["maxcover"],c);active["samples"].append((z,c,t,h))
        elif active:
            top=last[0]+(z-last[0])*(last[1]-20)/(last[1]-c)
            finish(top,(last[0],z))
        last=(z,c,t,h)
    finish()
    return layers,complete

def genres_layer(r,l,b,names,ns,cb):
    """Height is evidence, not a hard morphological classifier. Treat an
    elevated or deep connected deck as one layer, rather than three genera."""
    t=l.get("top");depth=None if b is None or t is None else (t-b)/FT
    h=None if b is None else b/FT
    peak=l["maxcover"];samples=l["samples"];temps=[x[2] for x in samples if x[2] is not None]
    freezing=bool(temps) and min(temps)<=-20
    thermal=[(z/FT,t) for z,c,t,rh in samples if t is not None]
    lapse=((thermal[0][1]-thermal[-1][1])*1000/(thermal[-1][0]-thermal[0][0])) if len(thermal)>=2 and thermal[-1][0]>thermal[0][0] else None
    stable=lapse is not None and lapse<=4.5
    rain=positive(r)
    shower=r.weather_code in CONVECTIVE or r.showers>=.2
    deep=(depth is not None and depth>=2200)
    # Height of base, depth and rain regime jointly constrain genera.
    if cb and (h is None or h<=2500) and (deep or shower):return "Cb?"
    if ns and (h is None or h<4500) and (depth is None or depth>=800):return "Ns?"
    if h is None:return None
    if h<1800:
        if shower or (not stable and r.cape>=150 and r.vertical_velocity_700hPa>=.015 and r.weather_code not in DRIZZLE):
            if depth is None:return next((n for n in names if n.startswith("Cu ")), "Cu?")
            if depth>=2000:return "Cu con?" if shower or r.cape>=450 else "Cu med/con?"
            if depth>=450:return "Cu med?"
            if not shower and depth<450:return "Cu hum?"
            return "Cu med/con?"
        if h<=350 and peak<45 and rain and r.relative_humidity_850hPa>=75:return "Cu fra/St?"
        if h<=450 and not shower and (depth is None or depth<=900) and (peak>=55 or r.weather_code in DRIZZLE):return "St?"
        if stable and h<=600 and (depth is None or depth<=700) and peak>=60:return "St/Sc?"
        if h<=700 and depth is not None and depth<500 and peak>=60:return "St/Sc?"
        return "Sc?" if peak>=40 else "Sc/Cu?"
    if h<2600:return "Sc/Ac?" if not shower else "Cu/Ac?"
    if h<6000:
        if ns and rain and (depth is None or depth>=800):return "Ns?"
        return "As?" if peak>=65 or (depth is not None and depth>=1200) else "Ac?"
    if h<8000 and (not freezing and depth is not None and depth>=1500):return "As/Cs?"
    # ice-phase support plus base altitude; no optical image -> ambiguous.
    if peak>=70:return "Cs/Ci?" if freezing or h>=8000 else "As/Cs?"
    if depth is not None and depth<=700 and peak>=20:return "Cc/Ci?"
    return "Ci?" if peak<30 else "Ci/Cs/Cc?"

def apply(rows,records,site):
    prior=PROFILES[site["code"]]
    for i,(r,(_,_,ctx)) in enumerate(zip(rows,records,strict=True)):
        d=r.physics_diagnostics
        old=(r.estimated_cloud_base_ft,r.estimated_ceiling_ft,r.estimated_cloud_top_ft)
        base,ceiling,top=old
        lowtop=d.get("marine_low_top_ft");candidate=d.get("ceiling_low_scenario_ft")
        lo,mi,hi=r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high
        L,M,H=lo>=10,mi>=10,hi>=10
        rh=d["rh_raw_pct"];elev=ctx.get("grid_elevation")
        lcl=max(20,lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])*prior.lcl)*FT
        obscured=r.weather_code in FOG and r.visibility_m is not None and r.visibility_m<1000
        ns=bool(d.get("cloud_ns_candidate"));cb=bool(d.get("cloud_cb_candidate"))
        oldnames=tuple(d.get("cloud_genus_candidates",()))
        # Without profile, use parcel LCL only for surface-connected low clouds;
        # preserve prior low scenarios and avoid raising stable low ceilings.
        if (L and base is None and not obscured and lo>=10 and rh>=90 and r.relative_humidity_850hPa>=80
            and lcl<=500*FT and r.cloud_cover>=10 and not cb and not ns
            and any(n.cloud_cover_low>=15 for n in near(rows,i))):
            base=lcl
        if L and lo>=15 and base is not None and not obscured and lcl<2200*FT and (rh>=78 or r.relative_humidity_850hPa>=78):
            if d.get("cloud_cu_candidate") and not ns and not cb:
                base=.5*base+.5*lcl
                if ceiling is not None:base=min(base,ceiling)
            elif rh>=90 and lo>=70 and not d.get("cloud_cu_candidate") and r.cape<200:
                base=min(base,lcl)
                if ceiling is not None and ceiling<1500*FT:ceiling=max(base,min(ceiling,lcl+250*FT))
        profile=ctx.get("vertical_profile")
        ls,complete=geometry(profile,elev,lcl,rh) if profile and finite(elev) else ([],False)
        used=False;labels=[];coverage=set();named_coverage=set();geometry_notes=[]
        if profile and finite(elev) and r.cloud_cover>=5:
            # Compare layer support with the independent Best Match cloud areas.
            # NWP bands are MSL, but WMO morphology uses cloud-base geometry.
            edges=(max(0,(3000-elev)*FT),max(0,(8000-elev)*FT))
            flags=(L,M,H);cover=(lo,mi,hi)
            valid=[]
            for l in ls:
                b=l["base"];t=l["top"];first=l["first"];low=b if b is not None else first
                high=t if t is not None else l["samples"][-1][0]
                spans={j for j,(a,z) in enumerate(((0,edges[0]),(edges[0],edges[1]),(edges[1],float("inf")))) if low<z and high>=a}
                matched={j for j in spans if flags[j]}
                if profile["cover"] is not None:matched={j for j in matched if profile["cover"][j]>=10}
                if not matched:continue
                valid.append((l,matched));coverage|=matched
                name=genres_layer(r,l,b,oldnames,ns,cb)
                if name:
                    named_coverage |= matched
                    if name not in labels:labels.append(name)
                geometry_notes.append(dict(base_ft=rounded(b),top_ft=rounded(t),maxcover=l["maxcover"],genus=name,
                                           base_bracket_ft=l["base_range"],top_bracket_ft=l["top_range"]))
            if valid:
                used=True
                first,fs=valid[0]
                # Numerical first base only if lowest reported band is covered
                # and no unresolved lower profile layer lies below it.
                lowest=next((j for j,x in enumerate(flags) if x),None)
                b=first["base"];t=first["top"]
                if b is not None and lowest in fs and ls[0] is first and not obscured:
                    if lowest==0 and base is not None and candidate is not None and b>base+600*FT:
                        # Independent coarse grid may miss surface fog/low deck.
                        pass
                    else:base=b
                    if lowest==0 and t is not None and t>=base and t<=edges[0]:lowtop=t
                dense=next((l["base"] for l,spans in valid if l["base"] is not None and
                           l["maxcover"]>=65 and any(cover[k]>=65 and (profile["cover"] is None or profile["cover"][k]>=65) for k in spans)),None)
                if dense is not None and base is not None and dense>=base and not obscured:
                    if candidate is None or dense<=candidate+600*FT:ceiling=dense
                    if dense<edges[0]:candidate=min(candidate,dense) if candidate is not None else dense
                # Highest top resolved only if every reported band is covered,
                # every cloudy segment has a clear sample above, no missing levels.
                if complete and all(j in coverage for j,v in enumerate(flags) if v) and all(l["top"] is not None for l in ls):
                    ptop=max(l["top"] for l in ls)
                    if ptop>=max(base or 0,ceiling or 0,lowtop or 0):top=ptop
        # Reclassify using the FINAL base (not V3.4's input base).
        ref=(max(0,(3000-elev)*FT),max(0,(8000-elev)*FT)) if finite(elev) else (3000*FT,8000*FT)
        old2,_,_,_,_,_,_=classify(r,near(rows,i),ctx,base,[],*ref)
        fallback=list(old2)
        if L and base is not None and not ns and not cb and not d.get("cloud_cu_candidate"):
            # A low base below 350 m with humid stable conditions supports St.
            if base<=350*FT and rh>=85 and r.relative_humidity_850hPa>=75 and r.cape<250:
                if fallback and fallback[0].startswith(("Sc","St")):fallback[0]="St?" if lo>=60 else "St/Sc?"
            elif base>=900*FT and fallback and fallback[0]=="St?":fallback[0]="Sc/St?"
        # Geometric coverage is not a classified layer. In particular the
        # first cloudy pressure sample can have an unresolved bottom. Only a
        # named cloud segment may replace the corresponding band candidate.
        # A deep named layer can span several NWP bands without requiring
        # separate high clouds simply because its top extends upwards.
        def group(n):
            if n.startswith(("St","Sc","Cu","Cb")):return 0
            if n.startswith(("As","Ac","Ns")):return 1
            if n.startswith(("Ci","Cs","Cc")):return 2
            return 3
        if labels:
            names=list(dict.fromkeys(labels+[n for n in fallback if group(n) not in named_coverage]))
            if cb and not any("Cb?" in n for n in names):names.insert(0,"Cb?")
        else:names=fallback
        if not names:names=list(oldnames)
        # A numeric low base is a separate estimate of the lowest cloud, not
        # the base of an As/Ac/Ci/Cs/Cc cloud higher up. Guard against a
        # missing low-layer name even if a higher named layer overlapped the
        # NWP low-band boundary. Ns can extend down to a low base.
        if base is not None and rounded(base) < 1000*FT and not any(
                group(n)==0 or n.startswith("Ns") for n in names):
            low_names=[n for n in fallback if group(n)==0] if L else []
            names=low_names+names if low_names else ["Mây thấp chưa rõ dạng"]+names
        # Present in physical low-to-high order, without ranking prevalence.
        names=sorted(dict.fromkeys(names),key=lambda n:0 if n=="Mây thấp chưa rõ dạng" else group(n))
        r.cloud_type_hint=" · ".join(names)
        # Keep fog obscuration and conservative low scenario; never force a
        # numerical top from an unresolved highest cloud layer.
        if obscured:ceiling=candidate=None
        if base is not None and ceiling is not None and ceiling<base:ceiling=base
        if lowtop is not None and (base is None or lowtop<base):lowtop=None
        if ceiling is not None and lowtop is not None and ceiling<ref[0] and lowtop<ceiling:lowtop=None
        if top is not None and top<max(base or 0,ceiling or 0,lowtop or 0):top=None
        if candidate is not None and base is not None and L:candidate=min(candidate,base)
        if base is not None:d["cloud_base_band_ft"]=None
        if ceiling is not None or obscured:d["cloud_ceiling_band_ft"]=None
        if top is not None:d["cloud_top_band_ft"]=None
        elif d.get("cloud_top_band_ft") is None and finite(elev) and (M or H):
            d["cloud_top_band_ft"]=band(ref[1],None) if H else band(ref[0],ref[1])
            d["cloud_top_band_note"]="Tầng cao; chưa rõ đỉnh" if H else "Tầng trung; chưa rõ đỉnh"
        r.estimated_cloud_base_ft=rounded(base);r.estimated_ceiling_ft=rounded(ceiling);r.estimated_cloud_top_ft=rounded(top)
        cand=max(100,lower_round(candidate)) if candidate is not None else None
        r.ceiling_range_ft=[cand,max(cand,rounded(ceiling))] if cand is not None and ceiling is not None else None
        r.ceiling_risk=("che khuất" if obscured else "có khả năng dưới 500 ft" if cand is not None and cand<500 else
          "có khả năng dưới 1000 ft" if cand is not None and cand<1000 else "chưa đủ dữ liệu" if ceiling is None else "chưa có dấu hiệu")
        if ceiling is not None:r.ceiling_note="Trần ước lượng từ DATA; không phải quan trắc"
        if top is not None and used:d["marine_cloud_top_note"]="Đỉnh từ hồ sơ DATA (ước lượng)"
        elif top is None and d.get("cloud_top_band_note"):d["marine_cloud_top_note"]=d["cloud_top_band_note"]
        d.update(version=VERSION,cloud_physics_v36=True,cloud_v36_profile_available=bool(profile),cloud_v36_profile_used=used,
            cloud_v36_profile_complete=bool(profile and complete),cloud_v36_profile_model=profile["model"] if profile else None,cloud_v36_profile_levels=len(profile["samples"]) if profile else 0,
            cloud_v36_layers=geometry_notes,cloud_lcl_bolton_ft=rounded(lcl),cloud_genus_candidates=tuple(names),
            cloud_layers_detected=tuple(names),marine_low_top_ft=rounded(lowtop),low_deck_ceiling_candidate_ft=cand,
            ceiling_low_scenario_ft=cand,ceiling_high_scenario_ft=r.ceiling_range_ft[1] if r.ceiling_range_ft else None,
            ceiling_range_ft=r.ceiling_range_ft,cloud_base_v35_ft=old[0],ceiling_v35_ft=old[1],cloud_top_v35_ft=old[2])
    return rows
