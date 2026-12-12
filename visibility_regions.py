"""Trọng số thử nghiệm theo nhóm sân bay SANBAY. Không dùng thời tiết ở trạm nguồn."""
LOCAL_CODES = frozenset(("VVTX", "VVCT", "VVDN", "VVPC"))
# Phần trọng số còn lại dành cho IFS tại sân bay đích.
REGIONS = {
    "VVMC": {"VVTX": .15, "VVDN": .05},
    "VVYB": {"VVTX": .25},
    "VVKP": {"VVTX": .25},
    "VVNB": {"VVTX": .25},
    "VNHL": {"VVTX": .25},
    "VVGL": {"VVTX": .25},
    "VVCI": {"VVTX": .15, "VVDN": .05},
    "VVVH": {"VVTX": .2, "VVDN": .15},
    "VVDH": {"VVTX": .1, "VVDN": .25},
    "VVCA": {"VVDN": .3, "VVPC": .1},
    "VVPL": {"VVPC": .05, "VVDN": .05},
    "VVBM": {"VVPC": .05, "VVCT": .05},
    "VVTH": {"VVPC": .35},
    "VVCR": {"VVPC": .25},
    "VVPR": {"VVPC": .2},
    "VVPT": {"VVPC": .15, "VVCT": .1},
    "VVBH": {"VVCT": .25},
    "VVTS": {"VVCT": .3},
}
SUPPORTED = LOCAL_CODES.union(REGIONS)


def describe(code):
    if code in LOCAL_CODES:
        return "METAR tại " + code
    return "Thử nghiệm vùng · " + " + ".join(
        f"{k} {v:.0%}" for k, v in REGIONS[code].items()
    ) + f" + IFS tại chỗ {1-sum(REGIONS[code].values()):.0%}"


def predict(code, adjacent_m, **inputs):
    if code == "VVTX":
        from visibility_vvtx import estimate_vvtx
        return estimate_vvtx(adjacent_m=adjacent_m, **inputs)
    from visibility_stations import estimate_station
    if code in LOCAL_CODES:
        return estimate_station(code, **inputs)
    raw = min(10000., inputs["visibility_m"])
    if raw <= 1000:
        return raw
    weights = REGIONS[code]
    result = raw * (1-sum(weights.values()))
    for station, weight in weights.items():
        if station == "VVTX":
            from visibility_vvtx import estimate_vvtx
            # Quy tắc 525 m chỉ có dữ liệu hỗ trợ tại Thọ Xuân.
            model = estimate_vvtx(apply_local_fog=False, **inputs)
        else:
            model = estimate_station(station, **inputs)
        result += model * weight
    # Hạn chế kéo tầm nhìn xuống khi IFS khô, trời ít mưa.
    if inputs["precipitation_mm"] < .1 and round(inputs["temperature_c"] - inputs["dewpoint_c"], 4) > 1.5:
        result = raw + .15 * (result - raw)
    # Giữ tín hiệu IFS dưới 5 km, không nâng qua ngưỡng này.
    if raw < 5000:
        result = min(result, raw + .8 * (5000 - raw))
    return round(min(10000., max(0., result)), 6)
