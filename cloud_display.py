"""Shared V3.5 presentation of original DATA band constraints."""
def format_band(bounds,unit):
    if not isinstance(bounds,(list,tuple)) or len(bounds)!=2 or bounds[0] is None:return None
    f=.3048 if unit=="m" else 1.
    # Round outward in selected units to avoid making a bound stricter.
    from math import floor,ceil
    # Finer metric rounding for the low layers; no 100 m loss of
    # resolution in the range most relevant to low-cloud screening.
    peak=(bounds[1] if bounds[1] is not None else bounds[0])*f
    step=10 if unit=="m" and peak<=1000 else 50 if unit=="m" and peak<=3000 else 100
    lo=int(floor(bounds[0]*f/step)*step)
    hi=None if bounds[1] is None else int(ceil(bounds[1]*f/step)*step)
    return f"≥{lo} {unit}" if hi is None else f"{lo}–{hi} {unit}"
def band_note(d,kind,unit):
    bounds=format_band(d.get(f"cloud_{kind}_band_ft"),unit)
    if not bounds:return None
    return bounds

def cloud_height_label(value_ft,d,kind,unit="m"):
    """One compact value or explicitly uncertain band; never a fabricated height."""
    from math import isfinite
    f=.3048 if unit=="m" else 1.
    def valid(v):return isinstance(v,(int,float)) and isfinite(v) and v>=0
    if valid(value_ft):
        method=(d or {}).get("ceiling_method" if kind=="ceiling" else f"cloud_{kind}_band_note")
        prefix="↺" if str(method).startswith("ước tính lớp từ kỳ trước") else "~" if str(method).startswith("ước tính lớp") else "≈" if str(method).startswith("nội suy") else ""
        return f"{prefix}{round(value_ft*f)} {unit}"
    band=band_note(d,kind,unit)
    if band:return band
    # The overall top is unknown if only a low-layer top was diagnosed.
    return "—"

def compact_cloud_cell(value):
    """Render both freshly calculated and older precomputed height strings."""
    import re
    if value is None:return "—"
    if isinstance(value,(int,float)):return str(round(value))
    text=str(value)
    if text.startswith(("≈","~","↺")):
        height=compact_cloud_cell(text[1:])
        return text[0]+height if height!="—" else height
    # Older snapshots can contain long textual notes; prefer the bound, not
    # a low-layer-only top or an invented upper endpoint.
    match=re.search(r"(≥\s*\d[\d ]*|\d[\d ]*–\s*\d[\d ]*)\s*(m|ft)\b",text)
    if match:return f"{match[1].replace(' ','')} {match[2]}"
    match=re.fullmatch(r"\s*(\d[\d ]*)\s*(m|ft)?\s*",text)
    if match:return match[1].replace(" ","")+(f" {match[2]}" if match[2] else "")
    return "—"

def cloud_height_detail(d,kind,unit="m"):
    """Retain full uncertainty and lower-layer geometry in a tooltip."""
    from math import isfinite
    notes=[d.get(f"cloud_{kind}_band_note")]
    if str(notes[0]).startswith(("nội suy","ước tính lớp")):
        notes.append(band_note(d,kind,unit))
    if kind=="base" and d.get("v41_low_cloud_alt"):
        alt=d["v41_low_cloud_alt"]
        b=format_band(alt.get("base_band_ft"),unit)
        if b:notes.append("Mô hình khác có lớp thấp: "+b+" ("+", ".join(alt["models"])+"); chưa xác nhận chân")
    if kind=="top":
        notes.append(d.get("marine_cloud_top_note"))
        low_band=format_band(d.get("low_deck_top_band_ft"),unit)
        if low_band:notes.append(f"Đỉnh lớp thấp: {low_band} (kịch bản)")
        low=d.get("marine_low_top_ft")
        if isinstance(low,(int,float)) and isfinite(low) and low>=0:
            notes.append(f"Đỉnh lớp thấp ~{round(low*(.3048 if unit=='m' else 1))} {unit}; chưa xác định đỉnh cao nhất")
    return " · ".join(dict.fromkeys(n for n in notes if n))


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


def sky_class(row):
    """Consistent dry-sky class from model cover and cloud evidence.
    WMO 0–3 stays a lower bound; never replace rain/fog/thunder here.
    """
    from math import isfinite
    def numeric(v):return isinstance(v,(int,float)) and isfinite(v) and v>=0
    cover=max((v for v in (row.cloud_cover,row.cloud_cover_low,row.cloud_cover_mid,row.cloud_cover_high) if numeric(v)),default=0)
    hint=str(row.cloud_type_hint or "")
    named=False
    for part in hint.split(" · "):
        codes=[c.strip() for c in part.strip().removesuffix("?").split("/")]
        codes=["Cu "+c if c in ("fra","hum","med","con") else c for c in codes]
        if all(c in _NAMES for c in codes) or part.startswith(("Mây thấp","Mây sâu","Mây cao")):
            named=True;break
    geometry=any(numeric(v) for v in (row.estimated_cloud_base_ft,row.estimated_cloud_top_ft))
    amount=3 if cover>=75 else 2 if cover>=35 else 1 if cover>=5 or named or geometry else 0
    return max(amount,row.weather_code if row.weather_code in (0,1,2,3) else 0)


def cloud_layer_detail(d, unit="m"):
    """Per-layer estimates or conditional intervals, not observed boundaries."""
    d=d or {}
    layers=d.get("cloud_v38_layers") if "cloud_v38_layers" in d else d.get("cloud_v37_layers")
    layers=layers or []
    f=.3048 if unit=="m" else 1.
    def height(v,b):
        return (format_band(b,unit) or "—") if not isinstance(v,(int,float)) else f"{round(v*f)} {unit}"
    parts=[]
    for l in layers:
        name=readable_cloud_hint(l.get("genus") or "Mây chưa rõ dạng")
        if str(l.get("genus")).endswith("?"):name+=" (ước lượng)"
        source=l.get("source","DATA")
        def label(k):
            prefix="↺" if str(l.get(k+"_method")).startswith("ước tính lớp từ kỳ trước") else "~" if str(l.get(k+"_method")).startswith("ước tính lớp") else ""
            return prefix+height(l.get(k+"_ft"),l.get(k+"_band_ft"))
        depth=f", dày khoảng {height(l['depth_ft'],None)}" if l.get("depth_ft") else ""
        if l.get("depth_family"):source="ước tính lớp "+l["depth_family"]+" từ DATA"
        parts.append(f"{name}: chân {label('base')}, đỉnh {label('top')}{depth} ({source})")
    return "; ".join(dict.fromkeys(parts))


def ceiling_label(r,unit="m"):
    d=r.physics_diagnostics or {}
    if r.estimated_ceiling_ft is not None:
        return cloud_height_label(r.estimated_ceiling_ft,d,"ceiling",unit)
    if d.get("ceiling_bounds_ft"):
        return format_band(d["ceiling_bounds_ft"],unit) or "Chưa rõ"
    return {"none":"Không thấy trần","clear":"Quang mây","obscured":"Che khuất",
            "unknown":"Chưa rõ"}.get(d.get("ceiling_state"),"—")
