"""Qualitative physical priors for new sites. Not trained/calibrated MOS.

Profile values: regime, radiation trapping, humid stratus residual, moist inflow,
LCL factor, wind mixing (m/s), marine sector, season family.
Regime values derive from local setting and season, not historical verification.
Offshore and disputed features are geographic grid forecasts; never runway-level.
"""
# profile per site; offshore low radiation shelter, no invented terrain barrier.
VIS = {
 "VVDB":("mountain basin",1.29,1.10,.91,.78,2.25,None,"north"),
 "VVNS":("northern plateau",1.11,1.06,.87,.81,2.75,None,"north"),
 "X-KIENAN":("coastal hills",.79,1.09,1.13,.85,3.25,(65,170),"north"),
 "X-ANHSON":("Lam river valley",1.17,1.08,.94,.81,2.45,None,"north"),
 "VVPB":("Hue foothill coastal plain",.89,1.10,1.20,.83,3.15,(20,140),"central"),
 "X-NUOCMAN":("exposed central urban shore",.59,1.02,1.17,.90,3.55,(20,145),"central"),
 "VVDL":("elevated flower valley",1.19,1.12,.92,.79,2.55,None,"highland"),
 "VVLT":("southern inland low hills",.90,.95,.83,.88,2.9,None,"south"),
 "VVRG":("Mekong gulf coast",.73,1.07,1.15,.87,3.25,(185,320),"south"),
 "VVCM":("Mekong wet lowland",1.02,1.10,.99,.83,2.7,None,"south"),
 "VVVD":("northeast island sheltered inlet",.61,1.12,1.21,.85,3.45,(45,200),"north"),
 "VVVT":("exposed southern peninsula",.48,.99,1.14,.91,3.7,(65,220),"south"),
 "VVPQ":("gulf island lowland",.56,1.05,1.18,.87,3.45,(175,325),"south"),
 "X-THOCHU":("gulf exposed island",.35,1.02,1.20,.90,3.9,(0,360),"south"),
 "VVCS":("mountain island coastal shelf",.51,1.10,1.24,.86,3.6,(0,360),"south"),
 "X-PHULAM":("northern exposed ocean island",.18,1.12,1.24,.90,4.2,(0,360),"central"),
 "X-THITU":("northern coral island",.20,1.07,1.21,.92,4.15,(0,360),"south"),
 "X-XUBI":("northern open reef grid",.12,1.04,1.20,.94,4.3,(0,360),"south"),
 "X-BABINH":("central coral island",.22,1.05,1.18,.91,4.05,(0,360),"south"),
 "X-VANHKHAN":("eastern open reef grid",.10,1.03,1.19,.95,4.4,(0,360),"south"),
 "X-CHUTHAP":("western open reef grid",.11,1.04,1.18,.94,4.35,(0,360),"south"),
 "X-TRUONGSA":("southwest coral island",.21,1.06,1.22,.92,4.1,(0,360),"south"),
 "X-THUYENCHAI":("southern open reef grid",.11,1.03,1.17,.95,4.35,(0,360),"south"),
 "X-HOALAU":("southern coral reef",.15,1.05,1.18,.93,4.25,(0,360),"south"),
}
# terrain description, shelter, seasonal family; fixed uncalibrated coefficients.
REG = {
 "VVDB":("Lòng chảo núi",.94,"north"),
 "VVNS":("Cao nguyên Bắc Bộ",.57,"north"),
 "X-KIENAN":("Đồi thấp ven biển",.37,"north"),
 "X-ANHSON":("Thung lũng sông Lam",.86,"north"),
 "VVPB":("Đồng bằng chân núi",.56,"central"),
 "X-NUOCMAN":("Dải bờ đô thị",.24,"central"),
 "VVDL":("Thung lũng cao nguyên",.80,"highland"),
 "VVLT":("Đồi thấp nội địa",.49,"south"),
 "VVRG":("Bờ vịnh Thái Lan",.32,"south"),
 "VVCM":("Đồng bằng thấp ẩm",.65,"south"),
 "VVVD":("Đảo ven bờ Bắc Bộ",.34,"north"),
 "VVVT":("Bán đảo phía Nam",.19,"south"),
 "VVPQ":("Đảo vịnh Thái Lan",.32,"south"),
 "X-THOCHU":("Đảo xa bờ Tây Nam",.15,"south"),
 "VVCS":("Đảo có núi",.36,"south"),
 "X-PHULAM":("Đảo san hô Hoàng Sa",.08,"central"),
 "X-THITU":("Đảo san hô phía bắc",.08,"south"),
 "X-XUBI":("Rạn san hô phía bắc",.05,"south"),
 "X-BABINH":("Đảo san hô trung tâm",.09,"south"),
 "X-VANHKHAN":("Rạn san hô phía đông",.04,"south"),
 "X-CHUTHAP":("Rạn san hô phía tây",.04,"south"),
 "X-TRUONGSA":("Đảo san hô tây nam",.08,"south"),
 "X-THUYENCHAI":("Rạn san hô phía nam",.04,"south"),
 "X-HOALAU":("Đảo san hô cực nam",.05,"south"),
}
