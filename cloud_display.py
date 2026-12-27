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
