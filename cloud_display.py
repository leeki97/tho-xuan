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


# Compact ICA/WMO genus abbreviations. Candidate markers remain in the
# forecast diagnostics; the web caption and layer detail explain uncertainty.
_NAMES = {"St","Sc","Cu","Cu fra","Cu hum","Cu med","Cu con","Cb","Ns","As","Ac","Ci","Cs","Cc"}

def readable_cloud_hint(hint, base_ft=None):
    """One prefix, slash for alternatives, plus for separate cloud groups."""
    if not hint:
        return "Mây chưa xác định"
    groups=[]
    for part in str(hint).split(" · "):
        part=part.strip()
        codes=[s.strip() for s in part.removesuffix("?").split("/")]
        codes=["Cu "+c if c in ("fra","hum","med","con") else c for c in codes]
        if all(c in _NAMES for c in codes):
            if len(codes)>1 and all(c.startswith("Cu ") for c in codes):
                name="Cu "+"/".join(c[3:] for c in codes)
            else:
                name="/".join(codes)
            groups.append((name,True))
        else:
            name=part.replace("trần khai thác, ","").removesuffix("?")
            name=name.replace("Mây thấp phát triển dày; chưa rõ dạng","Mây thấp dày")
            groups.append((name,False))
    groups=list(dict.fromkeys(groups))
    if all(known for _,known in groups):
        return "Mây "+"+".join(name for name,_ in groups)
    return " + ".join(("Mây "+name if known else name) for name,known in groups)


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
        if str(l["genus"]).endswith("?"):name+=" (ước lượng)"
        source=l.get("source","DATA")
        parts.append(f"{name}: đáy {height(l.get('base_ft'))}, đỉnh {height(l.get('top_ft'))} ({source})")
    return "; ".join(dict.fromkeys(parts))
