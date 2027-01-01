"""V4.2.1 cloud-only consistency: distinguish DATA bands from WMO genera.

Raw area cover remains unchanged. Pressure samples in a band explicitly
reported clear by either source are disagreement evidence, not a new
confirmed layer. Never turn a conflicting cloudy sample into a clear
sample or invent a cloud boundary. Ns is not auto-labelled because there
is no validated tropical-cyclone field or direct morphology in DATA.
"""
from physics_v42 import apply as apply_v42,fallback as old_fallback
from physics_v40 import FT,number,range_ft
from physics_v36 import geometry,genres_layer,lcl_m
from physics_v34 import CONVECTIVE,DRIZZLE,THUNDER
VERSION="dubaosanbay-physics-v4.2.1"

def band_index(z,e):
    m=z/FT+e
    return 0 if m<3000 else 1 if m<8000 else 2

def edges(e):
    return [0,max(0,3000-e)*FT,max(0,8000-e)*FT,float("inf")]

def cloud_cover(r):
    return (r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)

def actual(r,ctx):
    pr=ctx.get("vertical_profile");d=r.physics_diagnostics
    cv=cloud_cover(r)
    out=[];covered=set();conflicts=set()
    if not pr:return out,False,covered,conflicts
    e=pr["elevation"];ed=edges(e)
    pc=pr.get("cover")
    # Zero coverage is a veto in the primary display, not evidence of a
    # physically clear pressure level in another source. Nonzero fractional
    # cover is allowed; the table must not round it down to a displayed 0.
    allowed=tuple(cv[i]>0 and (pc is None or pc[i]>0) for i in range(3))
    lcl=lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])
    ls,complete=geometry(pr,e,lcl*FT,d["rh_raw_pct"])
    cb=r.weather_code in THUNDER or (r.showers>=.4 and r.cape>=600)
    for l in ls:
        samples=l["samples"]
        groups=[];active=[]
        for j,s in enumerate(samples):
            band=band_index(s[0],e)
            if allowed[band]:
                if active and j!=active[-1][0]+1:groups.append(active);active=[]
                active.append((j,s))
            else:
                conflicts.add(band)
                if active:groups.append(active);active=[]
        if active:groups.append(active)
        for group in groups:
            j0,j1=group[0][0],group[-1][0]
            ss=[s for _,s in group];first,last=ss[0][0],ss[-1][0]
            bands={band_index(s[0],e) for s in ss}
            # A clear band of the primary or profile source bounds which
            # connected interval can be reported. Do not interpolate through
            # a disputed cloud area, even if the other model resolves it.
            lower=min(bands);upper=max(bands)
            while lower>0 and allowed[lower-1]:lower-=1
            while upper<2 and allowed[upper+1]:upper+=1
            br0,br1=l["base_range"] or (0,first)
            tr0,tr1=l["top_range"] or (last,None)
            br0=max(ed[lower],br0) if j0==0 else ed[lower]
            br1=first
            b=l["base"] if j0==0 else None
            if not number(b) or not br0<=b<=br1 or br0==0 or (br1-br0)/FT>400:b=None
            # If a higher cloudy sample conflicts, its top is not a
            # measured boundary; report only the observed lower bound.
            if j1!=len(samples)-1:tr0,tr1=last,None;t=None
            else:
                t=l["top"]
                if tr1 is not None and upper<2:tr1=min(tr1,ed[upper+1])
                if not number(t) or tr1 is None or not tr0<=t<=tr1 or (tr1-tr0)/FT>1000:t=None
            layer={**l,"samples":ss,"maxcover":max(s[1] for s in ss),"top":t}
            bname=b if b is not None else (br0+br1)/2 if br1-br0<=800*FT else None
            name=genres_layer(r,layer,bname,(),False,cb) or ("Mây thấp?" if min(bands)==0 else "As/Ac?" if min(bands)==1 else "Ci/Cs/Cc?")
            # WMO high genera and the DATA 8 km band differ. In a zero
            # high-cover hour avoid a definite high-genus label from a
            # mid-band sample; keep its physical 6–8km geometry.
            if min(bands)==1 and not allowed[2] and any(x in name.split("?")[0].split("/") for x in ("Ci","Cs","Cc")):name="Mây trung?"
            # Deep, moist, sustained stratiform rain can be Ns without a
            # cyclone. User wants conservative labels: mark the mechanism
            # without asserting a genus or inventing a tropical cyclone.
            if (r.precipitation>=.3 and r.weather_code not in CONVECTIVE|DRIZZLE|THUNDER and
                r.showers<.1 and first<4500*FT and last-first>=2000*FT and
                min(bands)<=1 and max(bands)>=1 and r.relative_humidity_700hPa>=85 and r.cloud_cover_mid>=60):
                name="Mây tầng mưa?"
            covered|=bands
            out.append(dict(genus=name,base_ft=round(b) if number(b) else None,
              top_ft=round(t) if number(t) else None,base_band_ft=range_ft(br0,br1) if b is None else None,
              top_band_ft=range_ft(tr0,tr1) if t is None else None,
              source="Hồ sơ DATA · "+pr["model"],band=sorted(bands),base_bracket_ft=range_ft(br0,br1),
              top_bracket_ft=range_ft(tr0,tr1),first_cloudy_ft=round(first),last_cloudy_ft=round(last),
              boundary_conflict=bool(j0!=0 or j1!=len(samples)-1)))
    # Source conflict prevents claiming full-column upper completeness.
    return out,complete and not conflicts,covered,conflicts

def clouds(r,ctx,q,site):
    d=r.physics_diagnostics
    r.estimated_cloud_base_ft=r.estimated_cloud_top_ft=r.estimated_ceiling_ft=r.ceiling_range_ft=None
    r.ceiling_risk="Chưa đánh giá";r.ceiling_note=""
    for k in ("cloud_base_band_ft","cloud_top_band_ft","low_deck_top_band_ft","marine_low_top_ft","marine_cloud_top_note","cloud_base_band_note","cloud_top_band_note"):d[k]=None
    layers,complete,covered,conflicts=actual(r,ctx)
    expected={i for i,x in enumerate(cloud_cover(r)) if x>=10}
    pr=ctx.get("vertical_profile")
    # Do not OR an independent model's cover into the original DATA cover.
    # Positive primary cover may still justify a broad band, not a height.
    for i in sorted(expected-covered):
        l=old_fallback(r,ctx,q,i,site)
        if l["genus"]=="Ns?":l["genus"]="As/Ac?"
        layers.append(l)
    names=["thấp","trung","cao"]
    if pr and pr.get("cover") is not None:
        conflicts|={i for i in range(3) if (cloud_cover(r)[i]>0)!=(pr["cover"][i]>0) and max(cloud_cover(r)[i],pr["cover"][i])>=10}
    d["v421_cloud_conflicts"]=sorted(conflicts)
    d["v421_cloud_conflict_note"]=("Bất đồng nguồn mây "+"/".join(names[i] for i in sorted(conflicts))+"; không gán thêm lớp mây trái DATA cơ bản.") if conflicts else None
    def bottom(l):
        b=l["base_ft"];bb=l["base_band_ft"]
        return (b if number(b) else bb[0] if bb else 0,min(l["band"]))
    layers.sort(key=bottom)
    if layers:
        low=layers[0];b=low["base_ft"];bb=low["base_band_ft"]
        if r.weather_code in (45,48) and r.visibility_m<1000:
            if number(b):bb=low.get("base_bracket_ft");b=None
            low["base_ft"]=b;low["base_band_ft"]=bb
            r.ceiling_risk="che khuất";r.ceiling_note="Sương che khuất, chưa xác định chân mây"
        r.estimated_cloud_base_ft=b;d["cloud_base_band_ft"]=bb if b is None else None
        if bb:d["cloud_base_band_note"]="Khoảng giới hạn từ DATA, không phải độ cao quan trắc."
        elif low.get("source","").startswith("LCL"):d["cloud_base_band_note"]="Ước lượng LCL, chưa phân giải hồ sơ mây."
        if 0 in low["band"] and low["source"].startswith("Hồ sơ"):
            d["low_deck_top_band_ft"]=low["top_band_ft"];d["marine_low_top_ft"]=low["top_ft"]
        tops=[]
        for l in layers:
            t=l["top_ft"];tb=l["top_band_ft"]
            if number(t):tops.append((t,t))
            elif tb:tops.append(tuple(tb))
        if complete and expected<=covered and all(number(l["top_ft"]) for l in layers):
            r.estimated_cloud_top_ft=max(l["top_ft"] for l in layers)
        elif tops:
            floor=max([a for a,b in tops]+([r.estimated_cloud_base_ft] if number(r.estimated_cloud_base_ft) else []))
            upper=max(b for a,b in tops) if complete and expected<=covered and len(tops)==len(layers) and all(b is not None for a,b in tops) else None
            d["cloud_top_band_ft"]=range_ft(floor,upper)
        d["cloud_top_band_note"]="Đỉnh cao nhất trong lớp có hỗ trợ; chỉ khép khoảng khi có mẫu quang phía trên."
        labels=list(dict.fromkeys(l["genus"] for l in layers));r.cloud_type_hint=" · ".join(labels)
    else:
        labels=[];r.cloud_type_hint="Quang mây" if max(r.cloud_cover,*cloud_cover(r))<5 and not conflicts else "Mây chưa rõ tầng"
    if max(r.precipitation,r.rain,r.showers)>=.1 and not any(set(l["band"]) & {0,1} for l in layers):
        labels.append("Chưa rõ tầng mưa");r.cloud_type_hint=" · ".join(labels)
    if d.get("v421_cloud_conflict_note"):
        for k in ("cloud_base_band_note","cloud_top_band_note"):
            d[k]=" · ".join(x for x in (d[k],d["v421_cloud_conflict_note"]) if x)
    d["cloud_v42_layers"]=d["cloud_v40_layers"]=d["cloud_v38_layers"]=layers
    d["cloud_genus_candidates"]=labels
    d["v42_profile_model"]=pr.get("model") if pr else None
    d["v42_profile_complete"]=bool(complete and expected<=covered)
    d["cloud_v36_profile_available"]=bool(pr)
    d["cloud_v36_profile_model"]=pr.get("model") if pr else None
    # Preserve data completeness meaning independently of source agreement.
    d["cloud_v36_profile_complete"]=bool(pr and all(p>=pr["surface"] or p in pr["samples"] for p in pr["levels"]))

def apply(rows,records,site,inputs,cycle,**options):
    rows=apply_v42(rows,records,site,inputs,cycle,cloud_method=clouds,**options)
    for r in rows:
        d=r.physics_diagnostics
        # Alternate cloud model is diagnostic only. Do not append a second
        # unconfirmed layer to the main cloud-name field.
        if d.get("v41_low_cloud_alt"):d["v421_alt_cloud"]=d.pop("v41_low_cloud_alt")
        d["version"]=VERSION
    return rows
