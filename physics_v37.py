"""V3.7 cloud morphology candidates, exclusively from original DATA.

The user's 10-cloud guide supplies *typical* heights, not hard bounds.
WMO tropical levels overlap; Ns/Cb/Cu can extend through several levels.
NWP pressure samples are not optical imagery: labels remain candidates.
Non-cloud outputs of V3.6.1 are preserved. High cloud tops require matching profile evidence.
"""
from math import isfinite
from airport_physics import PROFILES
from physics_v33 import FT
from physics_v34 import CONVECTIVE, DRIZZLE, THUNDER
from physics_v35 import classify, near, positive, rounded, band
from physics_v36 import geometry, lcl_m

VERSION="dubaosanbay-physics-v3.7.2"
LOW=("St","Sc","Cu","Cb")
MID=("As","Ac","Ns")
HIGH=("Ci","Cs","Cc")

def valid(x):
    return isinstance(x,(int,float)) and isfinite(x)

def ramp(x,a,b):
    return .5 if not valid(x) else max(0.,min(1.,(x-a)/(b-a)))

def membership(x,left,lo,hi,right):
    if not valid(x):return .5
    return min(ramp(x,left,lo),1-ramp(x,hi,right))

def group(n):
    if n.startswith(LOW) or n.startswith("Mây thấp"):return 0
    if n.startswith(MID):return 1
    if n.startswith(HIGH):return 2
    return 3

def features(l,base):
    """Every height is converted once from grid AGL ft to m."""
    b=base/FT if valid(base) else None
    t=l["top"]/FT if valid(l.get("top")) else None
    depth=t-b if b is not None and t is not None and t>=b else None
    samples=l.get("samples") or []
    thermal=[(z/FT,T) for z,c,T,rh in samples if valid(T)]
    lapse=None
    if len(thermal)>=2 and thermal[-1][0]-thermal[0][0]>=100:
        lapse=(thermal[0][1]-thermal[-1][1])*1000/(thermal[-1][0]-thermal[0][0])
    humid=[rh for z,c,T,rh in samples if valid(rh)]
    return dict(h=b,t=t,depth=depth,cover=l["maxcover"],lapse=lapse,
                tmin=min((T for z,T in thermal),default=None),
                tbase=thermal[0][1] if thermal else None,
                humidity=sum(humid)/len(humid) if humid else None)

def choose_cu(f,conv,shower):
    """Vertical development proxies; horizontal width is unavailable."""
    dep=f["depth"]
    if dep is None:
        return "Cu med/con?" if shower and conv>=.65 else "Cu hum/med?"
    if dep>=2200 and (conv>=.48 or shower):return "Cu con?"
    if dep>=1500:return "Cu med/con?"
    if dep>=650:return "Cu med?"
    if dep>=350:return "Cu hum/med?"
    return "Cu hum?" if not shower else "Cu hum/med?"

def label_layer(r,f,ns,cb,*,raw_only=False):
    """Select compatible morphology candidates by soft height membership,
    depth and thermodynamic evidence. Scores are heuristic, never probabilities.
    """
    h,t,dep,c=f["h"],f["t"],f["depth"],f["cover"]
    if h is None:return None
    # A drizzle code takes precedence over inconsistent model showers.
    drizzle=r.weather_code in DRIZZLE
    shower=not drizzle and (r.weather_code in CONVECTIVE or r.showers>=.2)
    wet=positive(r)
    humidity=f["humidity"] if valid(f["humidity"]) else (.6*r.physics_diagnostics["rh_raw_pct"]+.4*r.relative_humidity_850hPa if raw_only else r.relative_humidity_850hPa)
    moisture=ramp(humidity,55,94)
    stability=(1-ramp(f["lapse"],3.5,7.0)) if valid(f["lapse"]) else .5
    conv=.50*ramp(r.cape,80,850)+.28*ramp(r.vertical_velocity_700hPa,.01,.15)+.22*shower
    if drizzle:conv=0.
    elif shower:conv=max(.52,conv)
    # Cb needs corroboration by thunder or depth, not merely high cloud cover.
    if h<2500 and cb and not drizzle and (
        (dep is not None and dep>=2800 and (shower or r.weather_code in THUNDER))
        or (raw_only and r.weather_code in THUNDER)):
        return "Cb?"
    # Ns has a middle-level body, commonly with much lower cloud base.
    # The existing rain-regime flag requires sustained stratiform rain.
    if h<4500 and ns and wet and not (drizzle or shower) and (
        (dep is not None and dep>=1400 and t>=2000) or
        (raw_only and dep is None and r.cloud_cover_mid>=65)):
        return "Ns?"
    # Layer with a low base; top height never makes it Ci/As.
    if h<1800:
        # 50–300 m: Cu fractus/St are ambiguous without imagery. Require
        # fragmented low cover, wet/moist air, and little deep convection.
        if h<=500 and c<48 and wet and humidity>=75 and conv<.4 and (
            dep is None or dep<900):
            return "Cu fra/St?"
        if dep is not None and dep>=2400 and conv<.40 and not shower:
            # A vertically developed low cloud is a Cu candidate, not a
            # confirmed Cu genus. Keep widespread stratiform/drizzle layers
            # uncertain rather than assigning a convective genus from depth.
            if drizzle or (wet and stability>=.7):return "Mây thấp dày?"
            return "Cu?"
        # Document priors: St 50–300; Sc 1200–2500 with a broad lower
        # shoulder; ordinary Cu 300–700 with wider environmental range.
        st_h=membership(h,-150,50,300,1400)
        sc_h=membership(h,-250,1200,2500,3100)
        cu_h=membership(h,0,300,700,2200)
        st_d=1-ramp(dep,350,1400)
        sc_d=membership(dep,-300,150,1100,2400)
        st=.38*st_h+.22*st_d+.15*stability+.15*moisture+.10*ramp(c,35,85)
        sc=.38*sc_h+.22*sc_d+.16*stability+.12*moisture+.12*ramp(c,25,75)
        cu=.38*cu_h+.32*conv+.16*(1-stability)+.14*(1-ramp(c,45,95))
        if drizzle:st+=.14;cu-=.4
        if shower:cu+=.5;st-=.2
        if conv>=.48:cu+=.3
        if dep is not None and dep>1400:st-=.25
        if raw_only and not drizzle and r.physics_diagnostics.get("cloud_cu_candidate") and conv>=.12 and c<85:
            return choose_cu(f,conv,shower)
        if cu>=max(st,sc)+.07 and (conv>=.28 or shower):
            return choose_cu(f,conv,shower)
        # In weak forcing, distinguish low sheet from cellular candidate,
        # never assert Cu species from cloud fraction alone.
        if abs(st-sc)<.15 and st_h>=.25:return "St/Sc?"
        if st>sc and st_h>=.25:return "St?"
        return "Sc?" if c>=45 or drizzle or stability>=.7 else "Sc/Cu?"
    # Transition: 1.8–2.5 km. Low Sc/Cu and Ac bands overlap; at 2.5 km
    # the user's middle-cloud prior dominates. Never force a St here.
    if h<2500:
        if h<2200 and shower and conv>=.5:return choose_cu(f,conv,shower)
        if dep is not None and dep>=1500 and c>=65 and stability>=.5:return "As/Sc?"
        return "Sc/Ac?" if h<2300 else "Ac/Sc?"
    if h<6000:
        sheet=.52*ramp(c,40,90)+.30*ramp(dep,450,1800)+.18*stability
        if sheet>=.67:return "As?"
        if sheet<=.37:return "Ac?"
        return "As/Ac?"
    # A high base plus temperature can support ice cloud families. The
    # atlas's 6–18 km high band overlaps the 2–8 km middle band.
    cold=f["tbase"] if valid(f["tbase"]) else f["tmin"]
    if h<8000 and valid(cold) and cold>-10:
        return "As/Cs?"
    ci=.43*membership(h,5000,7800,12000,20000)+.28*(1-ramp(c,20,75))+.29*(1-ramp(dep,500,2600))
    cs=.43*membership(h,5000,6000,14000,22000)+.37*ramp(c,45,90)+.20*ramp(dep,400,1800)
    cc=.43*membership(h,6000,7000,14000,22000)+.32*(1-ramp(dep,450,1400))+.25*membership(c,0,20,60,95)
    if cs>=max(ci,cc)+.09:return "Cs/Ci?"
    if ci>=max(cs,cc)+.10 and c<30:return "Ci?"
    if cc>=max(ci,cs)+.06 and dep is not None and dep<1000:return "Cc/Ci?"
    return "Ci/Cs/Cc?"

def note(f,n,b,t,source,l=None,band=None):
    return dict(genus=n,base_ft=rounded(b),top_ft=rounded(t),
        base_bracket_ft=l.get("base_range") if l else None,
        top_bracket_ft=l.get("top_range") if l else None,
        first_cloudy_ft=l.get("first") if l else None,
        last_cloudy_ft=l["samples"][-1][0] if l and l.get("samples") else None,
        thickness_m=round(f["depth"]) if f and f["depth"] is not None else None,
        cover_pct=round(f["cover"],1) if f else None,
        temp_min_c=round(f["tmin"],1) if f and f["tmin"] is not None else None,
        humidity_pct=round(f["humidity"],1) if f and f["humidity"] is not None else None,
        lapse_c_km=round(f["lapse"],2) if f and f["lapse"] is not None else None,
        source=source,band=band)

def reconcile_high_top(r,notes,flags,ref,complete,labels):
    """Reject a high numerical boundary when it came from an unmatched layer.
    A low cloud genus alone cannot justify a high top. Keep a genuinely high
    layer or vertically deep convection backed by the same sampled layer.
    """
    top=r.estimated_cloud_top_ft
    if not valid(top) or top<ref[1]:return
    d=r.physics_diagnostics
    L,M,H=flags
    resolved=[n for n in notes if n.get("source")=="Hồ sơ DATA" and n.get("band")]
    def deep_confirmed(n):
        genus=n.get("genus") or ""
        return ((genus.startswith("Cb") and r.weather_code in THUNDER) or
                (genus.startswith(("Cu con","Cu med/con")) and r.weather_code not in DRIZZLE
                 and (r.showers>=.2 or r.weather_code in CONVECTIVE) and r.cape>=450))
    support=[n for n in resolved if valid(n.get("top_ft")) and abs(n["top_ft"]-top)<=100
             and (2 in n["band"] or deep_confirmed(n))]
    if support:
        d["cloud_v37_top_qc"]="high_supported"
        # A continuous deep layer can be real but its genus unresolved.
        # Do not imply the top belongs to St/Sc or invent a separate Ci layer.
        if not any(n.startswith(("Ci","Cs","Cc","Cu","Cb","Ns","As")) for n in labels):
            for n in support:
                original=n.get("genus")
                if original and group(original)==0:
                    revised="Mây sâu chưa rõ dạng?"
                    n["genus"]=revised
                    labels[:]=[revised if x==original else x for x in labels]
                elif "Mây cao chưa rõ dạng?" not in labels:
                    labels.append("Mây cao chưa rõ dạng?")
        return

    # V3.6 could take max(top) over every geometry segment, including those
    # not matched to the supported model cloud bands. Keep the original for QC.
    d["cloud_v37_rejected_top_ft"]=top
    d["cloud_v37_top_qc"]="high_unconfirmed"
    replacement=None
    expected={i for i,flag in enumerate(flags) if flag}
    covered={i for n in resolved for i in n["band"]}
    limit=ref[1] if M else ref[0]
    if not H and complete and expected and expected<=covered and resolved and all(
            valid(n.get("top_ft")) and n["top_ft"]<=limit for n in resolved):
        replacement=max(n["top_ft"] for n in resolved)
    lowtop=d.get("marine_low_top_ft")
    if valid(lowtop) and lowtop>=ref[1]:
        lowtop=None;d["marine_low_top_ft"]=None
    if replacement is None and L and not (M or H) and valid(lowtop) and lowtop<=ref[0] and not any(
            n.startswith(("Cb","Ns","Cu con","Cu med/con")) for n in labels):
        replacement=lowtop
    floor=max((v for v in (r.estimated_cloud_base_ft,r.estimated_ceiling_ft,lowtop) if valid(v)),default=0)
    if replacement is not None and replacement<floor:replacement=None
    r.estimated_cloud_top_ft=rounded(replacement)
    if replacement is not None:
        d["cloud_top_band_ft"]=None
        d["cloud_top_band_note"]=""
        d["marine_cloud_top_note"]="Đỉnh lớp đã xác nhận (ước lượng)"
    else:
        deep=any(n.startswith(("Cb","Ns","Cu con","Cu med/con")) for n in labels)
        bounds=band(ref[1],None) if H else None if deep else band(ref[0],ref[1]) if M else band(0,ref[0]) if L else None
        message="Tầng cao; chưa rõ đỉnh" if H else "Đối lưu sâu; chưa rõ đỉnh" if deep else "Tầng trung; chưa rõ đỉnh" if M else "Tầng thấp; chưa rõ đỉnh" if L else "Chưa rõ đỉnh"
        d["cloud_top_band_ft"]=bounds
        d["cloud_top_band_note"]=message
        d["marine_cloud_top_note"]=message

def apply(rows,records,site):
    """Refine morphology and verify high tops; retain base, visibility,
    wind, rain and thunder. No fresh observations.
    """
    prior=PROFILES[site["code"]]
    for i,(r,(_,_,ctx)) in enumerate(zip(rows,records,strict=True)):
        d=r.physics_diagnostics
        old=tuple(d["cloud_genus_candidates"])
        base,top=r.estimated_cloud_base_ft,r.estimated_cloud_top_ft
        lo,mi,hi=r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high
        flags=tuple(v>=10 for v in (lo,mi,hi))
        L,M,H=flags;ns=d.get("cloud_ns_candidate",False);cb=d.get("cloud_cb_candidate",False)
        elev=ctx.get("grid_elevation")
        ref=(max(0,(3000-elev)*FT),max(0,(8000-elev)*FT)) if valid(elev) else (3000*FT,8000*FT)
        labels=[];notes=[];covered=set();profile=ctx.get("vertical_profile");complete=False
        if profile and valid(elev) and r.cloud_cover>=5:
            lcl=max(20,lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])*prior.lcl)*FT
            ls,complete=geometry(profile,elev,lcl,d["rh_raw_pct"])
            for l in ls:
                b,t=l["base"],l["top"]
                low=b if b is not None else l["first"]
                high=t if t is not None else l["samples"][-1][0]
                spans={j for j,(a,z) in enumerate(((0,ref[0]),(ref[0],ref[1]),(ref[1],float("inf")))) if low<z and high>=a}
                matched={j for j in spans if flags[j] and (profile["cover"] is None or profile["cover"][j]>=10)}
                if not matched:continue
                f=features(l,b);n=label_layer(r,f,ns,cb)
                notes.append(note(f,n,b,t,"Hồ sơ DATA",l,band=sorted(matched)))
                if n:
                    labels.append(n)
                    covered|=matched
        # Band-only fallback uses estimated base only for the *lowest*
        # plausible low layer, never for the middle/high cloud candidates.
        fallback=list(classify(r,near(rows,i),ctx,base,[],*ref)[0])
        prev_low=next((n for n in old if group(n)==0),None)
        fallback_low=next((n for n in fallback if group(n)==0),None)
        base_low=valid(base) and base<2500*FT and L
        lowtop=d.get("marine_low_top_ft")
        if base_low:
            if not valid(lowtop) and not (M or H) and valid(top) and top<=ref[0]:lowtop=top
            if not valid(lowtop) or lowtop<base:lowtop=None
            # An earlier estimated top is not independent evidence of Cu
            # species/thickness. Keep it in the display, not in morphology.
            f=features(dict(top=None,maxcover=lo,samples=[]),base)
            n=label_layer(r,f,ns,cb,raw_only=True)
            if n:fallback_low=n
        else:
            f=None
        # The near-surface scenario can be lower than a resolved coarse
        # grid's base. Do not let a higher named profile erase that scenario.
        resolved_low_b=[a["base_ft"] for a in notes if a["genus"] and group(a["genus"])==0 and valid(a["base_ft"])]
        preserve_lower=base_low and (not resolved_low_b or min(resolved_low_b)>base+600*FT)
        if L and (0 not in covered or preserve_lower) and (fallback_low or prev_low):
            n=fallback_low or prev_low
            labels.append(n)
            notes.append(note(f,n,base if base_low else None,lowtop if base_low else None,"Ước lượng DATA nền",band=[0]))
        for n in fallback:
            g=group(n)
            if g==0:
                if n=="Cb?" and not any(x=="Cb?" for x in labels):
                    labels.append(n)
                    notes.append(note(None,n,None,None,"Tín hiệu dông DATA",band=None))
                continue
            if g not in covered and not (n=="Ns?" and n in labels):
                labels.append(n)
                if g in (1,2):notes.append(note(None,n,None,None,"Dải tầng DATA",band=[g]))
        # Preserve observed-model thunder evidence and low-base consistency
        # without asserting actual Cb from other high-layer labels.
        if r.weather_code in THUNDER and "Cb?" not in labels:
            labels.append("Cb?")
            notes.append(note(None,"Cb?",None,None,"Tín hiệu dông DATA"))
        if valid(base) and base<1000*FT and not any(group(n)==0 or n.startswith("Ns") for n in labels):
            n=fallback_low if L and fallback_low else "Mây thấp chưa rõ dạng"
            labels.append(n)
            notes.append(note(None,n,base,None,"Ước lượng DATA nền",band=[0]))
        if not labels:labels=list(old) or ["Mây chưa rõ tầng"]
        reconcile_high_top(r,notes,flags,ref,complete,labels)
        labels=sorted(dict.fromkeys(labels),key=group)
        r.cloud_type_hint=" · ".join(labels)
        d.update(version=VERSION,cloud_physics_v37=True,cloud_genus_candidates=tuple(labels),
                 cloud_layers_detected=tuple(labels),cloud_v37_layers=notes,
                 cloud_v37_previous_genus=old,
                 cloud_genus_evidence="Ứng viên từ độ cao, bề dày, nhiệt ẩm và đối lưu; không phải nhận dạng ảnh")
    return rows
