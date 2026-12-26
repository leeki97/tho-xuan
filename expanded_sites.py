"""THO-XUAN expansion: explicit forecast points (not an operational aerodrome register).

Civil ARP: VATM AIP AD 2/ VVLT SUP 30/25. Other points are geographic
representatives, not surveyed ARPs or certified aerodrome identifiers.
Use identical station keys in DATA and THO-XUAN. X-* are internal IDs.
"""
# name, id, latitude, longitude, geographical group, type/status, terrain,
# qualitative prior family; open ocean uses nearest NWP grid.
ROWS = [
 ("Điện Biên Phủ","VVDB",21.3994,103.0047,"Miền Bắc","Dân dụng","valley_basin","basin"),
 ("Nà Sản","VVNS",21.2147,104.0353,"Miền Bắc","Dự phòng · chưa khai thác dân dụng","highland","north_plateau"),
 ("Kiến An","X-KIENAN",20.80,106.60,"Miền Bắc","Quân sự · điểm đại diện","coastal","north_coast"),
 ("Anh Sơn (Dừa)","X-ANHSON",18.98,105.02,"Miền Trung và Tây Nguyên","Dã chiến cũ · điểm khí tượng","valley_basin","foothill"),
 ("Phú Bài","VVPB",16.4007,107.7025,"Miền Trung và Tây Nguyên","Dân dụng","coastal","central_foothill"),
 ("Nước Mặn","X-NUOCMAN",16.03,108.25,"Miền Trung và Tây Nguyên","Chuyên dụng trực thăng · điểm đại diện","coastal","central_coast"),
 ("Liên Khương","VVDL",11.7533,108.3681,"Miền Trung và Tây Nguyên","Dân dụng","highland","highland"),
 ("Long Thành","VVLT",10.7844,107.0411,"Miền Nam","Chưa khai thác thương mại","delta","southern_inland"),
 ("Rạch Giá","VVRG",9.9586,105.1342,"Miền Nam","Dân dụng","coastal","mekong_coast"),
 ("Cà Mau","VVCM",9.1775,105.1761,"Miền Nam","Dân dụng","delta","mekong"),
 ("Vân Đồn","VVVD",21.1181,107.4142,"Đảo và bán đảo","Dân dụng","coastal","north_island"),
 ("Vũng Tàu","VVVT",10.37,107.09,"Đảo và bán đảo","Chuyên dụng trực thăng","coastal","south_peninsula"),
 ("Phú Quốc","VVPQ",10.1697,103.9931,"Đảo và bán đảo","Dân dụng","coastal","gulf_island"),
 ("Thổ Chu","X-THOCHU",9.30,103.48,"Đảo và bán đảo","Quy hoạch · điểm khí tượng đảo","coastal","gulf_offshore"),
 ("Côn Đảo","VVCS",8.7331,106.6297,"Đảo và bán đảo","Dân dụng","coastal","mountain_island"),
 ("Phú Lâm","X-PHULAM",16.84,112.34,"Hoàng Sa","Điểm khí tượng đảo xa bờ","coastal","paracel"),
 ("Thị Tứ","X-THITU",11.05,114.28,"Trường Sa","Điểm khí tượng đảo xa bờ","coastal","spratly_north"),
 ("Xu Bi","X-XUBI",10.92,114.17,"Trường Sa","Điểm khí tượng rạn san hô","coastal","spratly_reef_north"),
 ("Ba Bình","X-BABINH",10.38,114.37,"Trường Sa","Điểm khí tượng đảo xa bờ","coastal","spratly_central"),
 ("Vành Khăn","X-VANHKHAN",9.92,115.53,"Trường Sa","Điểm khí tượng rạn san hô","coastal","spratly_east"),
 ("Chữ Thập","X-CHUTHAP",9.55,112.89,"Trường Sa","Điểm khí tượng rạn san hô","coastal","spratly_west"),
 ("Trường Sa Lớn","X-TRUONGSA",8.64,111.92,"Trường Sa","Điểm khí tượng đảo xa bờ","coastal","spratly_southwest"),
 ("Thuyền Chài","X-THUYENCHAI",8.20,113.32,"Trường Sa","Đường băng chưa xác nhận khai thác · điểm khí tượng","coastal","spratly_reef_south"),
 ("Hoa Lau","X-HOALAU",7.37,113.82,"Trường Sa","Điểm khí tượng rạn san hô","coastal","spratly_south"),
]
GROUPS=["Miền Bắc","Miền Trung và Tây Nguyên","Miền Nam","Đảo và bán đảo","Hoàng Sa","Trường Sa"]
OLD_GROUPS={
 "VVYB":"Miền Bắc","VVKP":"Miền Bắc","VVNB":"Miền Bắc","VVGL":"Miền Bắc","VNHL":"Miền Bắc","VVCI":"Miền Bắc",
 "VVTX":"Miền Trung và Tây Nguyên","VVVH":"Miền Trung và Tây Nguyên","VVDH":"Miền Trung và Tây Nguyên",
 "VVDN":"Miền Trung và Tây Nguyên","VVCA":"Miền Trung và Tây Nguyên","VVPL":"Miền Trung và Tây Nguyên",
 "VVPC":"Miền Trung và Tây Nguyên","VVTH":"Miền Trung và Tây Nguyên","VVBM":"Miền Trung và Tây Nguyên",
 "VVPR":"Miền Trung và Tây Nguyên","VVPT":"Miền Trung và Tây Nguyên",
 "VVBH":"Miền Nam","VVTS":"Miền Nam","VVCT":"Miền Nam","VVCR":"Đảo và bán đảo",
}
def expanded_sites():
    sites={}
    for name,code,lat,lon,group,kind,terrain,family in ROWS:
        marine=group in ("Hoàng Sa","Trường Sa") or code=="X-THOCHU"
        sites[name]=dict(code=code,lat=lat,lon=lon,terrain=terrain,group=group,kind=kind,
                         family=family,coordinate_kind="Điểm đại diện địa lý" if code.startswith("X-") or code in ("VVNS","VVVT") else "ARP công bố",
                         fog_bias_km=0.,wind_cap_kmh=5. if terrain=="valley_basin" else 7.5)
        if marine:sites[name]["cell_selection"]="nearest"
    return sites

def app_sites(legacy):
    sites={n:dict(s,group=OLD_GROUPS[s["code"]]) for n,s in legacy.items() if s["code"]!="VVMC"}
    sites.update(expanded_sites())
    # Existing IDs/coordinates stay stable. Rename only display name.
    sites={("Sân bay Thành Sơn (Phan Rang)" if s["code"]=="VVPR" else n):s for n,s in sites.items()}
    return dict(sorted(sites.items(),key=lambda ns:(GROUPS.index(ns[1]["group"]),-ns[1]["lat"])))
