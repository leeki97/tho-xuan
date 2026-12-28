"""Cloud geometry reconciliation (V3.8), original DATA only.

Measured morphology is unavailable. WMO/document priors describe typical
ranges, not hard limits. Profile evidence takes precedence; fallback
intervals are conditional physical scenarios, NOT calibrated confidence
intervals. Heights and diagnostics remain in ft AGL relative to DATA grid.
"""
from math import isfinite
from copy import deepcopy
from physics_v33 import FT, approx_height_ft
from physics_v34 import DRIZZLE, THUNDER, CONVECTIVE
from physics_v35 import band, rounded
from physics_v37 import group

VERSION="dubaosanbay-physics-v3.8"
# Typical base and depth envelopes, metres AGL. Deliberately wider than the
# user's reference for the base; allow local terrain and environmental spread.
# WMO 2.5.2.7/8/9: St tens to several hundred m thick, Sc 500–1000 m,
# Cu hum tens–hundreds m, med a few hundred–2000 m, con can exceed 5000 m.
# These *scenario* envelopes are not absolute limits on real clouds.
PRIORS={
    "St": ((0,800),(30,650)), "Cu fra": ((0,550),(30,500)),
    "Sc": ((150,2200),(200,1400)), "Cu hum": ((100,1800),(30,500)),
    "Cu med": ((100,2000),(300,2000)), "Cu con": ((100,2500),(1200,None)),
    "Cu": ((100,2200),(100,None)), "Cb": ((100,3000),(2500,None)),
    "Ns": ((100,6000),(1000,None)), "Ac": ((1800,8000),(100,1600)),
    "As": ((1800,8000),(300,None)),
    "Ci": ((5500,18000),(100,None)), "Cc": ((5500,18000),(50,1500)),
    "Cs": ((5500,18000),(100,None)),
}
def finite(x):return isinstance(x,(int,float)) and isfinite(x)
def height(x):return finite(x) and x>=0
def components(name):
    """Parse ambiguous labels including Cu hum/med or St/Sc without guessing."""
    if not name:return []
    parts=name.rstrip("?").split("/")
    return [("Cu "+p if p in ("fra","hum","med","con") else p) for p in parts if ("Cu "+p if p in ("fra","hum","med","con") else p) in PRIORS]
def envelope(name,key):
    names=components(name)
    if not names:return None
    v=[PRIORS[n][key] for n in names]
    return (min(x[0] for x in v),None if any(x[1] is None for x in v) else max(x[1] for x in v))
def low_name(name):
    return bool(name) and (group(name)==0 or name.startswith("Mây thấp"))
def bracket(v):
    return v if isinstance(v,(list,tuple)) and len(v)==2 and height(v[0]) and (v[1] is None or height(v[1]) and v[1]>=v[0]) else None
def pair(a,b):
    if bracket((a,b)):return band(a,b)
    return None
def constrain(a,b):
    """Intersection; return None on contradiction, rather than clip evidence."""
    if not a:return b
    if not b:return a
    lo=max(a[0],b[0]);hi=min(x for x in (a[1],b[1]) if x is not None) if a[1] is not None or b[1] is not None else None
    return (lo,hi) if hi is None or lo<=hi else None
def convective(r):
    return r.weather_code not in DRIZZLE and (r.weather_code in CONVECTIVE or r.showers>=.2 or (r.cape>=450 and r.vertical_velocity_700hPa>=.06))
def refine_name(r,n):
    """Relabel contradictory *resolved* geometry; do not trim a sampled cloud."""
    name=n.get("genus")
    b,t=n.get("base_ft"),n.get("top_ft")
    if not name or not height(b):return name
    h=b/FT;depth=(t-b)/FT if height(t) and t>=b and n.get("source")=="Hồ sơ DATA" else None
    names=components(name)
    if not names:return name
    if names==["Cu fra","St"] or names==["St","Cu fra"]:
        if h>450 or depth is not None and depth>850:
            if depth is not None and depth>1700:return "Mây thấp dày?"
            return "St/Sc?" if h<900 and (depth is None or depth<=1400) else "Sc?"
    if names==["St"]:
        if depth is not None and depth>1700:return "Mây thấp dày?"
        if depth is not None and depth>850:return "Sc?" if h>=550 or depth>=1100 else "St/Sc?"
        # Higher St can occur, so preserve the possibility below 2 km.
        if h>1000:return "Sc/St?" if h<2000 else "Sc/Ac?"
        if h>600:return "St/Sc?"
    if all(k in ("St","Sc","Cu fra") for k in names) and depth is not None and depth>1800:
        return "Mây thấp dày?"
    if names==["Sc"] and depth is not None and depth>1700:
        return "Cu?" if convective(r) and r.weather_code not in DRIZZLE else "Mây thấp dày?"
    if names==["Cu hum"] and depth is not None and depth>600:
        return "Cu med?" if depth<=2000 else "Cu med/con?" if convective(r) else "Cu?"
    if names==["Cu med"] and depth is not None and depth>2400:
        return "Cu con?" if convective(r) else "Cu?"
    if names==["Cu hum","Cu med"] and depth is not None and depth>2400:
        return "Cu med/con?" if convective(r) else "Cu?"
    if names==["Ac"] and depth is not None and depth>1800:return "As/Ac?"
    if names==["Cc"] and depth is not None and depth>1500:return "Cs/Ci/Cc?"
    # Low cloud base above the middle-level transition: only an overlap
    # candidate, not a mislabeled low Cu. Do not change deep Cb/Ns for height alone.
    if h>=2500 and all(x in ("St","Sc","Cu fra","Cu hum","Cu med") for x in names):
        return "Ac/Sc?" if h<3000 else "As/Ac?"
    return name

def surface_base(r,name,lo,rawband,first=None):
    """Conditional lowest-base interval from real LCL, cover and humidity.
    Use cloud morphology only as a weak prior, never as a numerical base.
    Elevated or weakly coupled decks keep the wider source band.
    """
    d=r.physics_diagnostics
    if r.cloud_cover_low<10 or lo<=0:return rawband,None
    env=envelope(name,0)
    if not env:return rawband,None
    model=rawband or (0,lo)
    typical=(env[0]*FT,env[1]*FT)
    rh=d["rh_raw_pct"];lcl=d.get("cloud_lcl_bolton_ft")
    names=components(name)
    shallow=all(n in ("St","Cu fra","Sc") for n in names)
    cu=any(n.startswith("Cu") and n!="Cu fra" for n in names)
    coupled=height(lcl) and lcl<lo and ((rh>=82 and lcl<1000*FT and shallow) or
               (cu and (convective(r) or d.get("cloud_cu_candidate")) and lcl<2000*FT))
    candidate=None;why=None
    if coupled:
        # Parcel lift is an estimate; humidity, inversion, elevation and
        # subgrid variation can shift the real boundary. No artificial single point.
        err=(120 if rh>=90 else 250)*FT
        candidate=(max(0,lcl*.55-err),min(lo,lcl*1.6+err))
        # Priors are soft: an observed or parcel-supported bound wins when
        # outside the guide. A mismatch is explicitly retained as uncertainty.
        inter=constrain(candidate,typical)
        if inter and inter[1]-inter[0]>=50*FT:candidate=inter
        why="LCL + nhiệt ẩm + dạng mây (kịch bản)"
    elif shallow and rh>=72 and r.relative_humidity_850hPa>=75:
        # Moist elevated sheet, not necessarily surface-connected.
        candidate=typical;why="Dạng mây + ẩm tầng thấp (kịch bản)"
    elif cu and (convective(r) or d.get("cloud_cu_candidate")):
        candidate=typical;why="Dạng Cu + hỗ trợ đối lưu (kịch bản)"
    elif not height(first):
        # Without an altitude sample, use only a broad, conditional genus
        # envelope. Do not exclude a very low cloud from a weak prior.
        candidate=(model[0],typical[1]);why="Khoảng điển hình của dạng mây (kịch bản)"
    if height(first):
        # The first cloudy sample is only an upper bound of the base.
        sample_bound=(0,first)
        constrained=constrain(model,sample_bound)
        if constrained:model=constrained
        if candidate:
            narrower=constrain(model,candidate)
            if narrower and narrower[1]-narrower[0]>=30*FT:return narrower,why+" + mực đầu có mây"
        return model,"Mực đầu có mây; chưa thấy đáy"
    if candidate:
        narrowed=constrain(model,candidate)
        if narrowed and narrowed[1]-narrowed[0]>=30*FT:return narrowed,why
    return rawband,None

def dry_cap(r,ctx,base_floor):
    """Dry clear sample above cloud; fallback hypsometric RH cap (scenario).
    Never interpret a single dry level as a diagnosed inversion.
    """
    profile=ctx.get("vertical_profile")
    elev=ctx.get("grid_elevation")
    if profile and finite(elev):
        pts=sorted(((z-elev)*FT,c,T,rh) for p,(z,c,T,rh) in profile["samples"].items()
                   if p<profile["surface"] and z>=elev and z>profile["elevation"])
        cloudy=[z for z,c,T,rh in pts if c>=20 and z>=base_floor and z<=3500*FT]
        floor=max([base_floor,*cloudy])
        candidates=[z for z,c,T,rh in pts if floor<z<=4000*FT and c<20 and finite(rh) and rh<=70]
        if candidates:return min(candidates), "Mực khô trên lớp mây DATA"
    d=r.physics_diagnostics;temp=d["temperature_raw_c"]
    for p,rh,threshold in [(850,r.relative_humidity_850hPa,60),(700,r.relative_humidity_700hPa,55)]:
        if rh<=threshold:
            z=approx_height_ft(p,r.surface_pressure,temp)
            if height(z) and z>base_floor:return z,"Mực khô "+str(p)+" hPa (ước lượng)"
    return None,None

def shallow_top(r,ctx,name,bounds,limit,*,last=None,ceiling=None):
    """Conditional cloud top interval from base range + typical thickness.
    Cap only a shallow deck with corroborating dry air. A cloudy sample can
    negate the prior; no synthetic upper boundary for deep Cu or Cb/Ns.
    """
    depth=envelope(name,1)
    if name in ("Sc/Cu?","Cu/Sc?") and not convective(r):
        # No evidence of deep convection: conditional low Sc or Cu hum/med.
        depth=(30,2000)
    if not bounds or not depth:return None,None
    b0,b1=bounds
    if b1 is None:return None,None
    bottom=max(b0+depth[0]*FT,ceiling or 0,last or 0)
    if depth[1] is None:
        # With deep convection a typical thickness isn't a guaranteed lower
        # limit. Report only a sampled lower bound, not an invented 4–12 km top.
        return (max(b0,last),None) if height(last) and last>=b0 else None,"Đối lưu sâu; chưa xác định đỉnh"
    upper=b1+depth[1]*FT
    # Model low-band ceiling is MSL, converted by the DATA elevation. Use
    # it only for the shallow fallback, never for resolved vertical profiles.
    upper=min(upper,max(b1,limit))
    cap,src=dry_cap(r,ctx,max(b0,last or 0))
    if cap and not convective(r) and cap>=bottom:upper=min(upper,cap)
    # A direct cloudy sample or previous ceiling takes precedence over a
    # morphology thickness prior: do not invent a lower top to fit a name.
    if upper<bottom:return (max(b0,last),None) if height(last) else None,"Dữ liệu mâu thuẫn với bề dày điển hình"
    return (bottom,upper),"Chân mây + bề dày điển hình"+(" + "+src if cap and not convective(r) and cap>=bottom else "")

def apply(rows,records,site):
    for r,(_,_,ctx) in zip(rows,records,strict=True):
        d=r.physics_diagnostics;d["version"]=VERSION
        d["cloud_physics_v38"]=True
        base,top=r.estimated_cloud_base_ft,r.estimated_cloud_top_ft
        d["cloud_base_v37_ft"]=base;d["cloud_top_v37_ft"]=top
        d["cloud_v38_geometry_qc"]=[]
        d["cloud_v38_layers"]=[]
        if r.cloud_cover<5:continue
        flags=tuple(v>=10 for v in (r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high))
        L,M,H=flags;elev=ctx.get("grid_elevation")
        lo=max(0,(3000-elev)*FT) if finite(elev) else 3000*FT
        hi=max(lo,(8000-elev)*FT) if finite(elev) else 8000*FT
        notes=deepcopy(d.get("cloud_v37_layers") or [])
        oldlabels=list(d.get("cloud_genus_candidates") or [])
        renames={}
        for n in notes:
            former=n.get("genus")
            updated=refine_name(r,n)
            if updated!=former:
                n["genus"]=updated
                renames.setdefault(former,set()).add(updated)
                d["cloud_v38_geometry_qc"].append("morphology_reconciled")
            n["base_band_ft"]=None
            n["top_band_ft"]=None
            if n.get("source")=="Hồ sơ DATA":
                if not height(n.get("base_ft")) and height(n.get("first_cloudy_ft")):
                    lowest=min(n["band"]) if n.get("band") else 0
                    lower=(0,lo,hi)[lowest]
                    n["base_band_ft"]=pair(lower,n["first_cloudy_ft"]) if n["first_cloudy_ft"]>=lower else pair(0,n["first_cloudy_ft"])
                if not height(n.get("top_ft")) and height(n.get("last_cloudy_ft")):
                    n["top_band_ft"]=pair(n["last_cloudy_ft"],None)
        resolved_bases=[n for n in notes if n.get("source")=="Hồ sơ DATA" and n.get("band") and 0 in n["band"] and height(n.get("base_ft"))]
        fallback_exists=any(n.get("source")!="Hồ sơ DATA" and n.get("band") and 0 in n["band"] for n in notes)
        if L and height(base) and resolved_bases and not fallback_exists and min(n["base_ft"] for n in resolved_bases)>base+200*FT:
            notes.append(dict(genus="Mây thấp chưa rõ dạng?",base_ft=base,top_ft=None,
                 base_band_ft=None,top_band_ft=None,source="Ước lượng DATA nền",band=[0],
                 geometry_source="Kịch bản chân thấp hơn lớp mây mà hồ sơ phân giải được"))
            d["cloud_v38_geometry_qc"].append("independent_lower_base")
        # Keep all independent cloud layers and unclassified signals. A new
        # candidate may replace an old label only when no other layer still
        # supports the original. Mixed profile/fallback layers remain distinct.
        labels=[n["genus"] for n in notes if n.get("genus")]
        labels.extend(x for x in oldlabels if not any(n.get("genus")==x for n in notes) and x not in renames)
        labels=sorted(dict.fromkeys(labels or oldlabels),key=group)
        if labels:
            r.cloud_type_hint=" · ".join(labels)
            d["cloud_genus_candidates"]=d["cloud_layers_detected"]=tuple(labels)
        expected={i for i,v in enumerate(flags) if v}
        supported=[n for n in notes if n.get("source")=="Hồ sơ DATA" and n.get("band")]
        covered={ix for n in supported for ix in n["band"]}
        # A numerical top is accepted directly from a matching highest cloudy
        # layer if the complete vertical profile supports all reported bands.
        resolved_top=[n for n in supported if height(n.get("top_ft"))]
        full=bool(d.get("cloud_v36_profile_complete") and expected and expected<=covered and supported and len(resolved_top)==len(supported))
        highest=max((n["top_ft"] for n in resolved_top),default=None) if full else None
        # V3.7 already rejects high tops without corroborated high/deep cloud.
        if height(highest) and highest>=hi:
            matched_high=any(abs(n["top_ft"]-highest)<=100 and (2 in n["band"] or
                 (n.get("genus") or "").startswith(("Cb","Cu con","Cu med/con")) and convective(r))
                 for n in resolved_top)
            if not matched_high or d.get("cloud_v37_top_qc")=="high_unconfirmed":highest=None
        support_top=height(top) and height(highest) and abs(top-highest)<=100
        floor=max([v for v in (base,r.estimated_ceiling_ft) if height(v)],default=0)
        if height(highest) and highest>=floor and full:
            # Never keep a legacy high top attached to a different layer.
            if not support_top:
                r.estimated_cloud_top_ft=rounded(highest)
                d["cloud_top_band_ft"]=None;d["cloud_top_band_note"]=""
                d["cloud_v38_geometry_qc"].append("top_matching_profile")
            support_top=True
        # Lowest-layer range uses actual first cloudy sample when the
        # profile's lowest reported band is present; retain existing numeric base.
        low_notes=[n for n in notes if n.get("band") and 0 in n["band"]]
        low_fallback=[n for n in low_notes if n.get("source")!="Hồ sơ DATA"]
        low_profile=[n for n in low_notes if n.get("source")=="Hồ sơ DATA"]
        first=min((n["first_cloudy_ft"] for n in low_profile if height(n.get("first_cloudy_ft"))),default=None)
        low_labels=[n for n in labels if low_name(n) and not n.startswith("Cb")]
        # Conservative union of alternative low genera without implying a
        # unique cloud type; prefer the lowest fallback name if available.
        primary=next((n.get("genus") for n in low_fallback if n.get("genus") and low_name(n["genus"]) and components(n["genus"])),None)
        if primary is None:
            primary=next(iter(low_labels),None)
        oldband=bracket(d.get("cloud_base_band_ft"))
        if L and not height(base) and primary:
            model=oldband or (0,lo)
            new,why=surface_base(r,primary,lo,model,first)
            if new and why:
                d["cloud_base_band_ft"]=pair(*new)
                d["cloud_base_band_note"]=why
                d["cloud_v38_geometry_qc"].append("base_conditional_range")
        # For middle/high-only, a verified first cloudy sample is an upper
        # bound; never invent an upper bound to force altitude into a genus.
        if not height(base) and expected and not L:
            lowest=min(expected)
            starts=[n["first_cloudy_ft"] for n in supported if lowest in n["band"] and height(n.get("first_cloudy_ft"))]
            if starts:
                b=constrain(oldband or ((lo,hi) if lowest==1 else (hi,None)),(0,min(starts)))
                if b:
                    d["cloud_base_band_ft"]=pair(*b)
                    d["cloud_base_band_note"]="Mực đầu có mây DATA; chưa thấy đáy"
        # A low-layer height must not inherit the highest cloud of other
        # bands. Use resolved low geometry if known, otherwise a conditional
        # thickness interval; deep/ambiguous cases remain unbounded.
        base_bounds=(base,base) if height(base) else bracket(d.get("cloud_base_band_ft"))
        last=max((n["last_cloudy_ft"] for n in low_profile if height(n.get("last_cloudy_ft")) and set(n.get("band") or [])=={0}),default=None)
        # Require the profile to resolve a layer cap, and select the lowest
        # one by its base, not the highest cloud in the troposphere.
        first_profile=next((n for n in low_profile if n.get("band")==[0]),None)
        low_point=first_profile.get("top_ft") if first_profile and height(first_profile.get("top_ft")) else None
        if low_point is not None and height(base) and height(first_profile.get("base_ft")) and first_profile["base_ft"]>base+600*FT:
            low_point=None
        if height(low_point) and (height(base) and low_point<base or low_point>=hi):low_point=None
        if height(low_point):
            d["marine_low_top_ft"]=low_point
            d["low_deck_top_band_ft"]=None
        elif L and primary and base_bounds:
            same_last=last if len(low_profile)<=1 and (not low_profile or not height(base) or not height(low_profile[0].get("base_ft")) or abs(low_profile[0]["base_ft"]-base)<=600*FT) else None
            bounds,why=shallow_top(r,ctx,primary,base_bounds,lo,last=same_last,ceiling=r.estimated_ceiling_ft if not (M or H) else None)
            d["marine_low_top_ft"]=None
            d["low_deck_top_band_ft"]=pair(*bounds) if bounds else None
            # Only replace aggregate top if *all* reported clouds are low
            # and it is not backed by a complete matched vertical profile.
            if not (M or H) and not support_top and not any(n.startswith(("Cb","Ns")) for n in labels):
                r.estimated_cloud_top_ft=None
                # For separate low layers an observed higher cloud sample
                # remains a lower bound of the system top, not of the lowest layer.
                aggregate=bounds
                if height(last) and (not aggregate or aggregate[1] is not None and aggregate[1]<last):
                    aggregate=(last,None)
                elif height(last) and aggregate:aggregate=(max(last,aggregate[0]),aggregate[1])
                d["cloud_top_band_ft"]=pair(*aggregate) if aggregate else None
                d["cloud_top_band_note"]=why or "Chưa xác định đỉnh lớp thấp"
                d["cloud_v38_geometry_qc"].append("low_top_conditional_range" if bounds else "low_top_unresolved")
        # Recompute the per-layer fallback annotations as well: never leave
        # V3.7's uncorroborated numerical top in a low-layer tooltip.
        for n in low_fallback:
            name=n.get("genus")
            if not low_name(name):continue
            nb=n.get("base_ft")
            bb=(nb,nb) if height(nb) else base_bounds if name==primary else None
            if not height(nb) and bb:n["base_band_ft"]=pair(*bb)
            n["top_ft"]=None
            lb,reason=shallow_top(r,ctx,name,bb,lo) if bb else (None,None)
            n["top_band_ft"]=pair(*lb) if lb else None
            n["geometry_source"]=reason
        # The upper-layer candidate bands also retain their actual model
        # altitude constraints, not an assumed universal top.
        for n in notes:
            if n.get("source")!="Dải tầng DATA" or not n.get("band"):continue
            ix=min(n["band"])
            if ix==1:
                n["base_band_ft"]=pair(lo,hi)
                n["top_band_ft"]=pair(lo,None) if (n.get("genus") or "").startswith(("Ns","As")) else pair(lo,hi)
            elif ix==2:
                n["base_band_ft"]=pair(hi,None)
                n["top_band_ft"]=pair(hi,None)
        # If low profile was partial, a resolved top is still a useful
        # *layer* top, but not necessarily the aggregate highest top.
        if L and not (M or H) and not support_top and height(low_point):
            # Preserve existing supported estimate only when comparable to
            # the layer. If multiple partial layers, don't promote the first one.
            if not support_top:
                q=max((n["top_ft"] for n in resolved_top),default=low_point)
                if height(q) and q>=floor:
                    r.estimated_cloud_top_ft=None
                    d["cloud_top_band_ft"]=pair(q,None)
                    d["cloud_top_band_note"]="Đỉnh lớp đã thấy; chưa xác định đỉnh cao nhất"
                    d["cloud_v38_geometry_qc"].append("partial_profile_top")
        # Ns and As can extend above a middle-level body. An unobserved
        # upper boundary must not be truncated to the NWP middle-band edge.
        if M and not H and not height(r.estimated_cloud_top_ft) and any(
                "Ns" in components(n) or "As" in components(n) for n in labels):
            tb=bracket(d.get("cloud_top_band_ft"))
            if tb and tb[1] is not None:
                d["cloud_top_band_ft"]=pair(tb[0],None)
                d["cloud_top_band_note"]="Mây tầng có thể phát triển lên cao; chưa xác định đỉnh"
        if expected and not height(r.estimated_cloud_top_ft) and (M or H):
            highband=max(expected)
            upper_samples=[n["last_cloudy_ft"] for n in supported if highband in n["band"] and height(n.get("last_cloudy_ft"))]
            if upper_samples:
                lower=max(upper_samples)
                tb=bracket(d.get("cloud_top_band_ft"))
                if tb and tb[1] is not None and tb[1]<lower:
                    d["cloud_top_band_ft"]=pair(lower,None)
                    d["cloud_top_band_note"]="Mực cao nhất có mây DATA; chưa thấy đỉnh"
                elif not tb or lower>tb[0]:
                    d["cloud_top_band_ft"]=pair(lower,tb[1] if tb else None)
                    d["cloud_top_band_note"]="Mực cao nhất có mây DATA; chưa thấy đỉnh"
        # Do not use a top band below the known base or ceiling. An open
        # range is retained rather than fabricating an impossible boundary.
        if height(r.estimated_cloud_top_ft) and r.estimated_cloud_top_ft<floor:
            r.estimated_cloud_top_ft=None
            d["cloud_top_band_ft"]=None
            d["cloud_v38_geometry_qc"].append("inconsistent_top_removed")
        if not height(r.estimated_cloud_top_ft):
            if base_bounds:floor=max(floor,base_bounds[0])
            tb=bracket(d.get("cloud_top_band_ft"))
            if tb and tb[0]<floor:
                d["cloud_top_band_ft"]=pair(floor,tb[1]) if tb[1] is None or tb[1]>=floor else None
            if d.get("cloud_top_band_note"):d["marine_cloud_top_note"]=d["cloud_top_band_note"]
        else:d["cloud_top_band_ft"]=None
        if height(d.get("marine_low_top_ft")) and height(r.estimated_cloud_top_ft) and d["marine_low_top_ft"]>r.estimated_cloud_top_ft:
            d["marine_low_top_ft"]=None
        if height(base):d["cloud_base_band_ft"]=None
        d["cloud_v38_layers"]=notes
        d["cloud_v38_geometry_method"]="Hồ sơ DATA ưu tiên; LCL và bề dày theo dạng mây là kịch bản, không phải khoảng tin cậy."
    return rows
