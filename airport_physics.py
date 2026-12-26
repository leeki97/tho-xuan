"""THO-XUAN independent site physics, from NWP snapshots only.

MOR = -ln(0.05)/extinction (m); incremental extinction is a semi-empirical
SUBGRID residual, not a retrieval of liquid-water content. Site coefficients
are explicit climatological priors, not measured DEM or station calibrations.
No SANBAY product or runtime METAR is read.
"""
from dataclasses import dataclass
from datetime import timedelta
from math import cos, isfinite, log, pi, radians, sin
from meteorology import parse_local_dt

REVISION = "tho-xuan-physics-v2"
K = -log(.05)
FOG = {45,48}
DZ = {51,53,55,56,57}
RAIN = {61,63,65,66,67,80,81,82,95,96,99}
NORTH = frozenset((11,12,1,2,3,4))
CENTRAL = frozenset((9,10,11,12,1))
SOUTH = frozenset((5,6,7,8,9,10))
HIGHLAND = frozenset((5,6,7,8,9,10,11))
@dataclass(frozen=True)
class Profile:
    regime: str
    radiation: float   # relative drainage/trapping propensity
    stratus: float     # relative unresolved humid low-level extinction
    inflow: float      # moist transport/upslope propensity
    lcl: float         # relative low-cloud parcel lift factor
    wind_mix: float    # m/s scale at which local radiation fog is suppressed
    marine: tuple | None
    wet: frozenset

# Each station has its own explicit prior; local topography grouping is qualitative.
# Sectors are meteorological wind FROM; no DEM or runway exposure is inferred.
PROFILES = {
 "VVTX": Profile("foothill basin",1.12,1.12,.88,.82,2.6,(35,125),NORTH),
 "VVYB": Profile("mountain valley",1.25,1.08,.93,.78,2.3,None,NORTH),
 "VVKP": Profile("northeast foothills",1.03,1.06,.92,.84,2.7,(50,145),NORTH),
 "VVNB": Profile("Red River plain",.95,1.06,.86,.87,2.8,(55,145),NORTH),
 "VNHL": Profile("western piedmont",1.10,1.01,.90,.83,2.5,(65,155),NORTH),
 "VVGL": Profile("urban river plain",.78,.96,.80,.92,2.8,(65,155),NORTH),
 "VVCI": Profile("northern coastal estuary",.78,1.09,1.18,.84,3.3,(65,170),NORTH),
 "VVVH": Profile("north-central coastal plain",.85,1.12,1.10,.85,3.1,(35,145),NORTH),
 "VVDH": Profile("narrow coastal plain",.76,1.03,1.15,.87,3.3,(30,140),CENTRAL),
 "VVDN": Profile("coastal mountain lee",.65,1.06,1.21,.86,3.5,(20,135),CENTRAL),
 "VVCA": Profile("coastal lowland",.72,.99,1.10,.89,3.3,(35,140),CENTRAL),
 "VVPL": Profile("exposed plateau",1.02,1.09,.94,.80,2.9,None,HIGHLAND),
 "VVPC": Profile("coastal foothill plain",.83,1.00,1.07,.87,3.1,(35,145),CENTRAL),
 "VVTH": Profile("coastal river plain",.74,1.03,1.16,.88,3.3,(35,145),CENTRAL),
 "VVBM": Profile("southern plateau",1.05,1.02,.90,.83,2.8,None,HIGHLAND),
 "VVCR": Profile("coastal peninsula",.55,.86,1.04,.94,3.6,(45,160),CENTRAL),
 "VVPR": Profile("dry coastal plain",.56,.74,.92,.96,3.5,(55,165),CENTRAL),
 "VVPT": Profile("dry coastal lowland",.59,.80,.98,.94,3.6,(85,210),SOUTH),
 "VVBH": Profile("inland urban plain",.84,.93,.78,.89,2.8,None,SOUTH),
 "VVTS": Profile("dense urban lowland",.63,.82,.73,.94,3.0,None,SOUTH),
 "VVCT": Profile("Mekong river plain",1.02,1.00,.84,.85,2.6,None,SOUTH),
}
from expansion_profiles import VIS
_SEASONS={"north":NORTH,"central":CENTRAL,"south":SOUTH,"highland":HIGHLAND}
PROFILES.update({code:Profile(*values[:-1],_SEASONS[values[-1]]) for code,values in VIS.items()})

def clip(x, lo=0., hi=1.): return min(hi,max(lo,x))
def ramp(x,a,b):
    z=clip((x-a)/(b-a)); return z*z*(3-2*z)
def finite(x): return type(x) in (int,float) and isfinite(x)
def solar_sine(stamp,lat,lon):
    # approximate local solar geometry; local timezone is UTC+7.
    day=stamp.timetuple().tm_yday
    dec=radians(23.44)*sin(2*pi*(284+day)/365.25)
    b=2*pi*(day-81)/364
    eq=9.87*sin(2*b)-7.53*cos(b)-1.5*sin(b)
    solar_hour=stamp.hour+stamp.minute/60+(4*(lon-105)+eq)/60
    angle=radians(15*(solar_hour-12))
    return sin(radians(lat))*sin(dec)+cos(radians(lat))*cos(dec)*cos(angle)

def direction_in(deg,sector):
    if sector is None: return False
    a,b=sector
    return a<=deg%360<=b if a<=b else (deg%360>=a or deg%360<=b)

def beta(v): return K/max(1.,v)

def calculate(rows,records,site,*,cycle=None):
    """Mutate only visibility/base/top/ceiling and diagnostics before legacy
    phenomena processing. Use raw winds/rain (not previously corrected).
    All temporal windows require exact consecutive valid times."""
    p=PROFILES[site["code"]]
    by_time={}
    for r,(_,members,context) in zip(rows,records,strict=True):
        by_time[parse_local_dt(r.forecast_time)]=(r,members,context)
    for r,(_,members,context) in zip(rows,records,strict=True):
        stamp=parse_local_dt(r.forecast_time)
        prev=by_time.get(stamp-timedelta(hours=1))
        prev2=by_time.get(stamp-timedelta(hours=2))
        sun=solar_sine(stamp,site["lat"],site["lon"])
        dark=1-ramp(sun,-.06,.20)
        spread=max(0,r.temperature_2m-r.dew_point_2m)
        rh=r.relative_humidity_2m
        w=r.wind_speed_10m/3.6
        gust=r.wind_gusts_10m/3.6
        precip=max(r.precipitation,r.rain,r.showers)
        raw=float(r.visibility_raw)
        sat=ramp(rh,85,98)*(1-ramp(spread,.35,2.7))
        moist=ramp(rh,78,95)*(1-ramp(spread,1.0,3.8))
        low=ramp(r.cloud_cover_low,45,95)
        column=ramp(r.relative_humidity_850hPa,75,96)
        cloud=low*column
        skin=context.get("skin")
        skin_cold=ramp(r.dew_point_2m-skin,-.5,1.2) if finite(skin) else 0.
        wet=max(ramp(context.get("rain6",0),.3,2.5),ramp(context.get("rain24",0),1,8),
                ramp(context.get("change",0),.005,.04))
        cooling=0.; persistence=0.; drying=False
        if prev:
            a=prev[0]; prev_gap=max(0,a.temperature_2m-a.dew_point_2m)
            cooling=ramp(a.temperature_2m-r.temperature_2m,.05,.8)
            persistence=ramp(min(a.relative_humidity_2m,rh),80,95)
            drying=(sun>-.06 and rh<=88 and spread>=2.0 and
                    spread>=prev_gap+.05 and rh<=a.relative_humidity_2m)
        if prev2 and prev:
            cooling=max(cooling,ramp(prev2[0].temperature_2m-r.temperature_2m,.2,1.3))
        season=1. if stamp.month in p.wet else .65
        mix=(1-ramp(w,p.wind_mix*.65,p.wind_mix*1.8))*(1-ramp(gust,7,13))
        clear=1-ramp(r.cloud_cover,30,80)
        radiation=p.radiation*season*sat*dark*mix*(.35+.65*clear)*max(cooling,skin_cold,.30*wet)
        # Moist low stratus / mist residual has broad humidity response, rather
        # than requiring exact saturation at a coarse grid point.
        stratus=p.stratus*season*cloud*moist*(.60+.40*persistence)
        stratus*=1-.75*ramp(w,5,11)
        drift=(1-ramp(w,6,12))*ramp(w,.6,2.1)
        maritime=direction_in(r.wind_direction_10m,p.marine)
        cool_northeast=(stamp.month in NORTH and site["lat"]>=18 and
                        (r.wind_direction_10m<=80 or r.wind_direction_10m>=330))
        inflow=p.inflow*season*sat*cloud*drift*(.25+.75*max(skin_cold,wet)) if (maritime or cool_northeast) else 0.
        drizzle=0.
        if r.weather_code in DZ or (0<precip<.35 and cloud>.6):
            drizzle=p.stratus*season*cloud*moist*(.45+.55*ramp(precip,.02,.30))
        if drying and precip<=.3 and r.weather_code in {0,1,2,3,51}:
            radiation*=.15; stratus*=.12; inflow*=.25; drizzle*=.12
        if r.weather_code in RAIN and precip>=1:
            # no guessed fog correction in heavy precipitation; raw handles rain.
            radiation=stratus=inflow=drizzle=0.
        # The same wet layer drives overlapping processes: max, not sum.
        # A small extinction residual is strongest with near-saturation and
        # widespread low stratus, weaker for light drizzle in drying air.
        residual=max(.0019*radiation,.00073*stratus + .00055*sat*cloud*season,
                     .00155*inflow,.00085*drizzle)
        if drying and precip<=.3 and r.weather_code in {0,1,2,3,51}:
            residual*=.25
        if r.weather_code in RAIN and precip>=1:
            residual=0.
        if r.weather_code in FOG:
            residual=max(residual,.0025*sat*(.45+.55*persistence))
            if (prev and prev[0].weather_code in FOG and raw<6000 and
                rh>=97 and spread<=.6):
                residual=max(residual,.0040*sat*persistence)
        # Preserve directly forecast low values; don't double count an
        # already strong extinction signal in the NWP field.
        residual*=ramp(raw,700,5000)
        valid_members={k:float(x) for k,x in members.items() if finite(x) and x>=0}
        votes=sorted(valid_members.values())
        base=raw
        if len(votes)>=2:
            med=(votes[(len(votes)-1)//2]+votes[len(votes)//2])/2
            if med<raw:
                base=K/(.7*beta(raw)+.3*beta(med))
            elif (raw>=5000 and min(votes)>=5000 and drying and prev and
                  len(set(valid_members)&set(prev[1]))>=2 and
                  all(prev[1][k]>=4000 for k in valid_members if k in prev[1]) and
                  precip<=.3 and r.weather_code in {0,1,2,3,51}):
                # only corroborated daytime drying; limit change to 30%.
                base=min(raw*1.30,K/(.65*beta(raw)+.35*beta(med)))
        vis=min(35000.,K/(beta(base)+residual))
        if raw<5000: vis=min(raw,vis)
        if raw<200: vis=min(raw,vis)
        r.visibility_m=round(max(0,vis))
        for threshold in (1000,3000,5000):
            if raw<threshold<=r.visibility_m: r.visibility_m=min(r.visibility_m, int(threshold)-1)
        label=max((radiation,"bức xạ"),(stratus,"mây thấp / mù ẩm"),(inflow,"bình lưu ẩm"),(drizzle,"mưa phùn"))[1]
        r.vis_source="Tho-xuan · "+(label if residual>.00005 else ("tổ hợp NWP" if base!=raw else "NWP gốc"))
        # Estimate parcel LCL (m AGL) from original T/Td, only when model
        # indicates low clouds.  Grid fraction is not station sky amount.
        lcl=122.*spread
        old_base=r.estimated_cloud_base_ft
        if r.cloud_cover<5:
            r.estimated_cloud_base_ft=None;r.estimated_cloud_top_ft=None
        elif r.cloud_cover_low>=35:
            layer_weight=ramp(r.cloud_cover_low,35,95)
            condensation=p.lcl*(1-.20*cloud)*(1-.10*max(inflow,radiation))
            # small terrain/moist-layer correction; no fixed 50–150 m rain cap.
            z=max(20.,lcl*condensation)
            zft=round(z/.3048)
            # blend only for marginal model low cloud; do not treat high cloud
            # as a lowered boundary-layer cloud.
            r.estimated_cloud_base_ft=round((1-layer_weight)*old_base+layer_weight*zft)
            if r.estimated_cloud_top_ft is not None:
                r.estimated_cloud_top_ft=max(r.estimated_cloud_base_ft,r.estimated_cloud_top_ft)
        ceiling=None; ceiling_range=None; status="không đủ căn cứ BKN/OVC"
        if r.cloud_cover_low>=65 and r.estimated_cloud_base_ft is not None:
            # A fragmented local surface cloud can coexist with a higher
            # BKN/OVC deck. NWP cloud percentage cannot resolve layer amount
            # at the aerodrome. The range covers the local base to a higher
            # mixed layer; midpoint is an experimental conditional estimate.
            # Greater wind and weaker saturation favor elevated cloud.
            coupling=clip(.45*sat+.25*skin_cold+.30*(1-ramp(raw,1000,4500)))
            gap_ft=(1100+900*p.stratus)*(1-.65*coupling)
            gap_ft*=.85+.15*ramp(w,1,7)
            base_ft=r.estimated_cloud_base_ft
            top=r.estimated_cloud_top_ft
            upper=max(base_ft,round(base_ft+gap_ft*1.5))
            if finite(top): upper=min(upper,top)
            ceiling=min(upper,round(base_ft+gap_ft))
            ceiling_range=[base_ft,upper]
            status="ước lượng có điều kiện; lớp thấp rời rạc hoặc BKN/OVC chưa phân giải"
        elif r.cloud_cover_low<35 and max(r.cloud_cover_mid,r.cloud_cover_high)>=65 and r.estimated_cloud_base_ft is not None:
            # Not a low ceiling. Only estimate when one mid/high layer is
            # dominant and the estimated base is consistent with that layer.
            if r.estimated_cloud_base_ft>=5000:
                ceiling=r.estimated_cloud_base_ft
                ceiling_range=[max(5000,round(ceiling*.8)),min(r.estimated_cloud_top_ft,round(ceiling*1.2))]
                status="ước lượng BKN/OVC trung/cao từ NWP"
        if r.weather_code in FOG and raw<1000:
            status="nguy cơ che khuất mặt đất; không suy diễn VV";ceiling=None;ceiling_range=None
        r.estimated_ceiling_ft=ceiling;r.ceiling_note=status
        r.ceiling_range_ft=ceiling_range
        # Low-ceiling warning is a conditional risk flag, not a probability.
        r.ceiling_risk=("che khuất" if r.weather_code in FOG and raw<1000 else
           "có khả năng dưới 500 ft" if ceiling_range and ceiling_range[0]<500 else
           "có khả năng dưới 1000 ft" if ceiling_range and ceiling_range[0]<1000 else
           "chưa có dấu hiệu" if ceiling_range else "không đủ dữ liệu tầng mây")
        r.physics_diagnostics={
          "version":REVISION,"site":site["code"],"regime":p.regime,"raw_m":raw,
          "member_m":valid_members,"member_range_m":[min(votes),max(votes)] if votes else None,
          "baseline_m":round(base),"residual_extinction_m_inv":round(residual,8),
          "solar_sine":round(sun,4),"drying":drying,"radiation":round(radiation,3),
          "stratus":round(stratus,3),"advection":round(inflow,3),"drizzle":round(drizzle,3),
          "lcl_m":round(lcl),"ceiling_note":status,"ceiling_range_ft":ceiling_range,"raw_precip_mm":precip,
          "evidence":"site priors; not calibrated probability", "raw_cycle":cycle.isoformat() if cycle else None,
        }
    return rows

