"""Shared V3.5 presentation of original DATA band constraints."""
def format_band(bounds,unit):
    if not isinstance(bounds,(list,tuple)) or len(bounds)!=2 or bounds[0] is None:return None
    f=.3048 if unit=="m" else 1.
    # Round outward in selected units to avoid making a bound stricter.
    from math import floor,ceil
    lo=int(floor(bounds[0]*f/100)*100)
    hi=None if bounds[1] is None else int(ceil(bounds[1]*f/100)*100)
    return f"≥{lo:,} {unit}".replace(","," ") if hi is None else f"{lo:,}–{hi:,} {unit}".replace(","," ")
def band_note(d,kind,unit):
    bounds=format_band(d.get(f"cloud_{kind}_band_ft"),unit)
    if not bounds:return None
    note=d.get(f"cloud_{kind}_band_note") or "Dải tầng"
    return f"{bounds} · {note}"


# Pure presentation vocabulary; the original candidate strings and all
# meteorological values remain unchanged in the forecast and history.
_NAMES = {
    "St": "St (mây tầng thấp)", "Sc": "Sc (mây tầng tích)",
    "Cu": "Cu (mây tích)", "Cu fra": "Cu fra (mây tích vỡ)",
    "Cu hum": "Cu hum (mây tích dẹt)",
    "Cu med": "Cu med (mây tích phát triển vừa)",
    "Cu con": "Cu con (mây tích phát triển mạnh)",
    "Cb": "Cb (mây dông)", "Ns": "Ns (mây vũ tầng)",
    "As": "As (mây cao tầng)", "Ac": "Ac (mây cao tích)",
    "Ci": "Ci (mây ti)", "Cs": "Cs (mây ti tầng)", "Cc": "Cc (mây ti tích)",
}
_LOW = {"St", "Sc", "Cu", "Cu fra", "Cu hum", "Cu med", "Cu con"}
_MID = {"As", "Ac"}
_HIGH = {"Ci", "Cs", "Cc"}


def readable_cloud_hint(hint, base_ft=None):
    """Render alternatives with '/', distinct groups with '+', and retain
    uncertainty. Never infer a cloud type or height during presentation."""
    if not hint:
        return "Mây chưa xác định"
    groups = []
    for part in str(hint).split(" · "):
        part = part.strip()
        candidate = part.endswith("?")
        codes = [s.strip() for s in part.removesuffix("?").split("/")]
        codes = ["Cu " + c if c in ("fra", "hum", "med", "con") else c for c in codes]
        if not all(c in _NAMES for c in codes):
            # Unknowns, prior-hour rain notices and older descriptive text.
            groups.append(part.replace("trần khai thác, ", ""))
            continue
        if len(codes) == 1:
            name = _NAMES[codes[0]]
        else:
            name = " / ".join(codes)
            if set(codes) <= _LOW and not all(c.startswith("Cu ") for c in codes):
                name += " thấp"
            elif set(codes) <= _MID:
                name += " (tầng trung)"
            elif set(codes) <= _HIGH:
                name += " (tầng cao)"
        low = (not groups and set(codes) <= _LOW and
               isinstance(base_ft, (int, float)) and 0 <= base_ft <= 500)
        if low:
            name += " (đáy rất thấp)"
        groups.append(("Nghi mây " if candidate else "Mây ") + name)
    return " + ".join(dict.fromkeys(groups))



def cloud_layer_detail(d, unit="m"):
    """Readable per-layer geometry from V3.7 diagnostics; not a new height
    estimate. Omit unknown genus, report unavailable boundaries explicitly."""
    layers=(d or {}).get("cloud_v37_layers") or []
    f=.3048 if unit=="m" else 1.
    def height(v):
        return "chưa rõ" if not isinstance(v,(int,float)) else f"{round(v*f):,} {unit}".replace(","," ")
    parts=[]
    for l in layers:
        if not l.get("genus"):
            continue
        name=readable_cloud_hint(l["genus"])
        source=l.get("source","DATA")
        parts.append(f"{name}: đáy {height(l.get('base_ft'))}, đỉnh {height(l.get('top_ft'))} ({source})")
    return "; ".join(dict.fromkeys(parts))
