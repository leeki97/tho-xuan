"""Experimental layer reconstruction. Internal estimates in metres above DATA terrain."""
from math import log
from physics_v36 import FT,lcl_m
from physics_v40 import vertical_context
from physics_v421 import cloud_cover,band_index
from physics_v491 import apply as previous,edge,assign

VERSION="dubaosanbay-physics-v4.10"
METHOD="ước tính lớp"
# Soft depth priors in metres. Never manufacture a layer from its genus alone.
DEPTH={"St":(50,500),"Sc":(300,1500),"Cu hum":(200,800),"Cu med":(800,2000),
       "Ac":(300,2000),"As":(1000,4000),"Ci":(300,3000),"Cs":(500,3000)}


def family(r,band,cover,inv):
    # Independent of the V4.9.1 genus, which itself uses the missing heights.
    if band==2:return "Cs" if cover>=70 else "Ci"
    if band==1:return "As" if cover>=70 else "Ac"
    d=r.physics_diagnostics
    if r.cape>=150 and cover<75 and not inv:
        return "Cu med" if r.cape>=450 else "Cu hum"
    if cover>=75 and d["rh_raw_pct"]>=90 and (inv or d["v42_regimes"]["mixing"]<.35):
        return "St"
    return "Sc"


def moisture(pr,band,layer):
    """Find one humid run with a resolved peak in the target band.
    Never interpolate across a missing pressure level or a dry gap.
    """
    points=[]
    for p in pr["levels"]:
        if p>=pr["surface"]:continue
        x=pr["samples"].get(p)
        if not x or x[3] is None or x[2] is None:
            points.append(None)
            continue
        z,c,t,rh=x
        z-=pr["elevation"]
        if z<=0:continue
        # RH cutoffs are model diagnostics. Colder layers may contain ice.
        excess=rh-(85 if t>=0 else 80 if t>=-20 else 75)
        points.append((z,excess,c))
    def crossing(x,y):
        if not x or x[1]>=0 or abs(x[0]-y[0])>2500:return
        return x[0]+(y[0]-x[0])*(-x[1])/(y[1]-x[1])
    candidates=[]
    for i,y in enumerate(points):
        if not y or y[1]<0 or band_index(y[0]*FT,pr["elevation"])!=band:continue
        if y[2]<5 and y[1]<5:continue
        if layer.get("first_cloudy_ft") and not layer["first_cloudy_ft"]-1<=y[0]*FT<=layer["last_cloudy_ft"]+1:continue
        candidates.append(i)
    if not candidates:return
    a,b=candidates[0],candidates[-1]
    if any(not x or x[1]<0 for x in points[a:b+1]):return
    while a and points[a-1] and points[a-1][1]>=0:a-=1
    while b+1<len(points) and points[b+1] and points[b+1][1]>=0:b+=1
    if any(not 0<points[i+1][0]-points[i][0]<=2500 for i in range(a,b)):return
    lo=crossing(points[a-1],points[a]) if a else None
    hi=crossing(points[b+1],points[b]) if b+1<len(points) else None
    if lo and lo>=points[a][0]:return
    if hi and hi<=points[b][0]:return
    return lo,hi,points[a][0],points[b][0]


def parcel(r,ctx):
    d=r.physics_diagnostics
    q=d["v42_regimes"]
    fields=("temperature_2m","dew_point_2m","relative_humidity_2m","surface_pressure",
            "relative_humidity_850hPa","relative_humidity_700hPa","cloud_cover_low")
    if any(d["field_sources"].get(k)!="Best Match" for k in fields):return
    if q["drain"]>.35 or r.cloud_cover_low<30 or d["rh_raw_pct"]<65:return
    t=d["temperature_raw_c"]
    lcl=lcl_m(t,d["dewpoint_raw_c"])
    if not 0<lcl<min(2000,3000-ctx["grid_elevation"]):return
    ifs=d.get("v41_cloud_members",{}).get("ecmwf_ifs")
    if ifs and ifs["cover"][0]<10:return
    gap=d.get("v44_visibility",{}).get("icon_gap_c")
    if gap is None or abs(125*gap-lcl)>300:return
    if q["solar"]<0 and q["mixing"]<.15 and d["rh_raw_pct"]<85:return
    if r.surface_pressure<=850:return
    z=287.05*(t+273.15)/9.80665*log(r.surface_pressure/850)
    if lcl>z+150:return
    rh=r.relative_humidity_850hPa
    if rh<60 and not (r.cloud_cover_low>=65 and d["rh_raw_pct"]>=85):return
    return lcl


def detached(r,ctx):
    """Resolve an elevated 850 hPa moist core bounded by drier air.
    Log-pressure scale height is approximate. No below-terrain levels.
    """
    d=r.physics_diagnostics
    if ctx.get("vertical_profile") or r.surface_pressure<=850 or r.cloud_cover_low<20:return
    if any(d["field_sources"].get(k)!="Best Match" for k in
           ("temperature_2m","surface_pressure","relative_humidity_2m",
            "relative_humidity_850hPa","relative_humidity_700hPa","cloud_cover_low")):return
    x,y,z=d["rh_raw_pct"],r.relative_humidity_850hPa,r.relative_humidity_700hPa
    if not (x<=80 and y>=90 and z<=80):return
    scale=287.05*(d["temperature_raw_c"]+273.15)/9.80665
    mid=scale*log(r.surface_pressure/850)
    if mid<250 or mid+ctx["grid_elevation"]>=3000:return
    lo=2+(mid-2)*(85-x)/(y-x)
    hi=mid+scale*log(850/700)*(y-85)/(y-z)
    # A first-order humidity crossing can be far above a coupled deck.
    # Require consistency with a surface parcel before using the lower edge.
    if d["field_sources"].get("dew_point_2m")=="Best Match" and x>=70 and r.cloud_cover_low>=60:
        lift=lcl_m(d["temperature_raw_c"],d["dewpoint_raw_c"])
        if abs(lo-lift)>300:lo=None
        elif 0<lift<mid:lo=lift
    return lo,hi,mid,mid


def reconstruct(r,ctx):
    d=r.physics_diagnostics
    layers=d.get("cloud_v42_layers",[])
    e=ctx.get("grid_elevation")
    if (not layers or e is None or r.weather_code in (45,48,95,96,99)
        or (r.cape>=600 and r.showers>=.4) or d.get("ceiling_state") in ("clear","obscured")):return
    pr=ctx.get("vertical_profile")
    inv=vertical_context(ctx,d["temperature_raw_c"]).get("inversion_height_m")
    blh=ctx.get("local_extra",{}).get("blh_m")
    cv=cloud_cover(r)
    for i,l in enumerate(layers):
        if len(l["band"])!=1 or l.get("boundary_conflict") or "Cb" in l.get("genus",""):continue
        band=l["band"][0]
        if cv[band]<10 or band in d.get("v421_cloud_conflicts",[]):continue
        if pr and pr.get("cover") is not None and pr["cover"][band]<=0:continue
        kind=family(r,band,cv[band],inv)
        b,t=l.get("base_ft"),l.get("top_ft")
        b=b/FT if b else None
        t=t/FT if t else None
        wet=moisture(pr,band,l) if pr else (detached(r,ctx) if not band else None)
        if wet:
            lo,hi,first,last=wet
            if b is None and lo and lo<first:b=lo
            if t is None and hi and hi>last:t=hi
        if not band and not i and b is None and not l.get("first_cloudy_ft"):
            b=parcel(r,ctx)
        if not b and not t:continue
        # Do not infer high tops from surface weather. A known edge and a
        # moist core are both required aloft. Deep convection is excluded.
        small,large=DEPTH[kind]
        fraction=(cv[band]/100+min(1,max(0,(r.relative_humidity_850hPa-60)/40)))/2 if band==0 else cv[band]/100
        depth=small+(large-small)*fraction
        if wet:
            depth=max(depth,wet[3]-wet[2])
            if b and not t and wet[1] is None and wet[3]>b and not band and inv and inv>wet[3]:
                t=inv
            if not b and t and wet[0] is None and t-depth<=wet[2] and l.get("first_cloudy_ft"):
                b=t-depth
        if b and not t and not band and not pr and not wet:
            # A surface-connected deck has a moist parcel near its base.
            # Look upwards for a dry boundary before inferring its top.
            src=d["field_sources"]
            if (r.surface_pressure>850 and r.cloud_cover_low>=30 and r.cloud_cover_mid<10
                and r.relative_humidity_700hPa<80 and d["v42_regimes"]["drain"]<=.35
                and all(src.get(k)=="Best Match" for k in ("relative_humidity_850hPa",
                         "relative_humidity_700hPa","temperature_2m","surface_pressure","cloud_cover_low"))):
                scale=287.05*(d["temperature_raw_c"]+273.15)/9.80665
                mid=scale*log(r.surface_pressure/850)
                rh=r.relative_humidity_850hPa
                if b+100<mid:
                    if rh<85:
                        cap=b+(mid-b)*15/(100-rh)
                        t=(cap+min(mid,b+depth))/2
                    else:
                        cap=mid+scale*log(850/700)*(rh-85)/(rh-r.relative_humidity_700hPa)
                        t=(cap+max(mid,b+depth))/2
                    if blh and b<blh and abs(blh-t)<500 and (rh<85)==(blh<mid):
                        t=(t+blh)/2
        # A soft thickness constraint only where both humidity transitions
        # exist. Never move an already resolved edge or cut into the wet core.
        if wet and b and t and t>b and wet[0] and wet[1]:
            width=t-b
            prior=max(small,min(width,large))
            change=(width-prior)*.25
            if not l.get("top_ft"):t=max(wet[3],t-change/2)
            if not l.get("base_ft"):b=min(wet[2],b+change/2)
        if b and t and t<=b:continue
        for key,h in (("base",b),("top",t)):
            if not h or h<=0 or l.get(key+"_ft") is not None:continue
            if band_index(h*FT,pr["elevation"] if pr else e)!=band:continue
            if key=="base" and not i and not band and d["v42_regimes"]["drain"]>.35:continue
            z=round(h*FT)
            if any(a and (z<a[0] or (a[1]!=None and z>a[1])) for a in
                   (l.get(key+"_bracket_ft"),l.get(key+"_band_ft"))):continue
            if key=="base" and l.get("first_cloudy_ft") and z>l["first_cloudy_ft"]:continue
            if key=="top" and l.get("last_cloudy_ft") and z<l["last_cloudy_ft"]:continue
            if key=="base" and i and (layers[i-1].get("top_ft") or 0)>=z:continue
            if key=="top" and i+1<len(layers) and (layers[i+1].get("base_ft") or float("inf"))<=z:continue
            method=f"{METHOD} {kind} · thử nghiệm"
            outer=i==(0 if key=="base" else len(layers)-1)
            if outer:
                if not edge(r,key) or getattr(r,"estimated_cloud_"+key+"_ft") is not None:continue
                if key=="top" and any(x>0 for x in cv[band+1:]):continue
                assign(r,key,z,method)
            else:
                l[key+"_ft"]=z
                l[key+"_method"]=method
            if l.get(key+"_ft")==z:l["depth_family"]=kind
        if l.get("base_ft") and l.get("top_ft"):
            l["depth_ft"]=l["top_ft"]-l["base_ft"]


def apply(rows,records,site,inputs,cycle):
    rows=previous(rows,records,site,inputs,cycle)
    for r,(sources,_,ctx) in zip(rows,records,strict=True):
        r.physics_diagnostics["field_sources"]=sources
        reconstruct(r,ctx)
        r.physics_diagnostics["version"]=VERSION
        r.vis_source=r.vis_source.replace("V4.9.1 ","V4.10 ")
    return rows
