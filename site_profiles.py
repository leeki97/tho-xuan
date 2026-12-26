"""V3 airport configuration. Qualitative priors, not surveyed terrain or MOS."""
from dataclasses import dataclass
from airport_physics import PROFILES as VIS_PROFILES
from airports import AIRPORT_DATABASE
NORTH_RAIN=frozenset(range(5,11)); NORTH_CONV=frozenset(range(4,11))
COAST_RAIN=frozenset((9,10,11,12,1)); CENTRAL_CONV=frozenset(range(5,11))
SOUTH_RAIN=frozenset(range(5,12)); SOUTH_CONV=frozenset(range(4,12))
HIGHLAND_RAIN=frozenset(range(5,12)); HIGHLAND_CONV=frozenset(range(4,11))
COLD=frozenset((11,12,1,2)); NO_COLD=frozenset()
@dataclass(frozen=True)
class Regime:
    region: str
    terrain: str
    shelter: float # 0 exposed, 1 sheltered; bounded nocturnal mixing correction
    wet: frozenset
    convective: frozenset
    cold: frozenset
    moist_sector: tuple|None
    dry_sector: tuple|None
    pop_wet: float
    pop_dry: float
    conv_wet: float
    conv_dry: float
    visibility_residual_floor: float=1.
    evidence: str="Tiên nghiệm địa phương; chưa kiểm định độc lập"
# Local sectors are wind FROM. These are explicitly hypotheses, not DEM/runway.
REGIMES={
"VVTX":Regime("Bắc Trung Bộ","Chân núi – thung lũng",.78,NORTH_RAIN,NORTH_CONV,COLD,(35,125),(200,275),1.08,.93,1.10,.80,.80,"Hồi cứu VVTX tháng 12/2026; chưa kiểm định độc lập"),
"VVYB":Regime("Tây Bắc","Thung lũng miền núi",.90,NORTH_RAIN,NORTH_CONV,COLD,None,None,1.09,.92,1.13,.78),
"VVKP":Regime("Đông Bắc","Chân núi Đông Bắc",.71,NORTH_RAIN,NORTH_CONV,COLD,(50,145),(225,300),1.07,.93,1.10,.80),
"VVNB":Regime("Đồng bằng Bắc Bộ","Đồng bằng sông Hồng",.60,NORTH_RAIN,NORTH_CONV,COLD,(55,145),(225,300),1.06,.94,1.08,.80),
"VNHL":Regime("Đồng bằng Bắc Bộ","Chân núi phía tây",.80,NORTH_RAIN,NORTH_CONV,COLD,(65,155),(225,300),1.07,.94,1.11,.79),
"VVGL":Regime("Đồng bằng Bắc Bộ","Đồng bằng đô thị ven sông",.48,NORTH_RAIN,NORTH_CONV,COLD,(65,155),(225,300),1.05,.95,1.06,.82),
"VVCI":Regime("Đồng bằng Bắc Bộ","Cửa sông ven biển",.35,NORTH_RAIN,NORTH_CONV,COLD,(65,170),(255,315),1.08,.95,1.05,.84),
"VVVH":Regime("Bắc Trung Bộ","Đồng bằng ven biển",.46,COAST_RAIN,NORTH_CONV,COLD,(35,145),(205,280),1.10,.92,1.09,.81),
"VVDH":Regime("Bắc Trung Bộ","Đồng bằng ven biển hẹp",.39,COAST_RAIN,CENTRAL_CONV,COLD,(30,140),(205,280),1.10,.92,1.07,.82),
"VVDN":Regime("Trung Trung Bộ","Ven biển, khuất núi",.35,COAST_RAIN,CENTRAL_CONV,NO_COLD,(20,135),(205,285),1.10,.93,1.07,.83),
"VVCA":Regime("Trung Trung Bộ","Đồng bằng ven biển",.33,COAST_RAIN,CENTRAL_CONV,NO_COLD,(35,140),(205,285),1.09,.93,1.08,.83),
"VVPL":Regime("Tây Nguyên","Cao nguyên thoáng",.51,HIGHLAND_RAIN,HIGHLAND_CONV,NO_COLD,None,None,1.10,.90,1.14,.78),
"VVPC":Regime("Nam Trung Bộ","Ven biển chân núi",.44,COAST_RAIN,CENTRAL_CONV,NO_COLD,(35,145),(205,285),1.08,.92,1.08,.82),
"VVTH":Regime("Nam Trung Bộ","Đồng bằng ven biển – sông",.37,COAST_RAIN,CENTRAL_CONV,NO_COLD,(35,145),(205,285),1.10,.93,1.08,.82),
"VVBM":Regime("Tây Nguyên","Cao nguyên phía nam",.56,HIGHLAND_RAIN,HIGHLAND_CONV,NO_COLD,None,None,1.09,.90,1.13,.79),
"VVCR":Regime("Nam Trung Bộ","Bán đảo ven biển",.19,COAST_RAIN,CENTRAL_CONV,NO_COLD,(45,160),(205,285),1.07,.92,1.05,.84),
"VVPR":Regime("Nam Trung Bộ","Đồng bằng ven biển khô",.21,COAST_RAIN,CENTRAL_CONV,NO_COLD,(55,165),(205,285),1.05,.90,1.04,.80),
"VVPT":Regime("Nam Trung Bộ","Đồng bằng ven biển khô",.24,SOUTH_RAIN,SOUTH_CONV,NO_COLD,(85,210),(290,340),1.05,.92,1.06,.82),
"VVBH":Regime("Nam Bộ","Đồng bằng đô thị nội địa",.54,SOUTH_RAIN,SOUTH_CONV,NO_COLD,None,None,1.08,.94,1.12,.85),
"VVTS":Regime("Nam Bộ","Đồng bằng đô thị mật độ cao",.37,SOUTH_RAIN,SOUTH_CONV,NO_COLD,None,None,1.07,.95,1.11,.86),
"VVCT":Regime("Nam Bộ","Đồng bằng sông Mekong",.63,SOUTH_RAIN,SOUTH_CONV,NO_COLD,None,None,1.08,.94,1.10,.85),
}
from expanded_sites import expanded_sites
from expansion_profiles import REG,VIS
_seasons={
    "north":(NORTH_RAIN,NORTH_CONV,COLD),
    "central":(COAST_RAIN,CENTRAL_CONV,NO_COLD),
    "south":(SOUTH_RAIN,SOUTH_CONV,NO_COLD),
    "highland":(HIGHLAND_RAIN,HIGHLAND_CONV,NO_COLD),
}
for _site in expanded_sites().values():
    _code=_site["code"]
    _terrain,_shelter,_season=REG[_code]
    _wet,_conv,_cold=_seasons[_season]
    REGIMES[_code]=Regime(_site["group"],_terrain,_shelter,_wet,_conv,_cold,VIS[_code][-2],None,
                         1.05,.95,1.07,.85,
                         evidence="Tiên nghiệm địa hình; chưa kiểm chứng METAR; "+_site["coordinate_kind"])
assert set(REGIMES)==set(VIS_PROFILES)=={a["code"] for a in AIRPORT_DATABASE.values()}
# Data key VVPL is retained; display alias is not used for fetching.
def display_code(code):
    return "VVPK" if code=="VVPL" else code
def display_name(name, cfg):
    code=display_code(cfg["code"])
    base=name.split(" (")[0].removeprefix("Sân bay ")
    return base if code.startswith("X-") else f"{base} · {code}"
