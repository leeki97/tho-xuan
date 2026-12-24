"""Presentation only: SANBAY is the sole source of numerical forecasts."""
from datetime import timedelta
from math import floor, isfinite

FOG_VERSION = "fog-physics-v2"
RISK_LABELS = {
    "forecast_below": "Dưới ngưỡng",
    "strong": "Tín hiệu rõ",
    "watch": "Theo dõi",
    "no_signal": "Chưa có tín hiệu",
    "unknown": "Thiếu dữ liệu",
}

def canonical_rows(rows, wind_unit, convert_wind):
    """Do not run a second MOS/visibility correction on a published run."""
    return [convert_wind(row, wind_unit) for row in rows]

def diagnostic(row, code):
    values = row.mos_values or {}
    history = ("vvth-historical-v1" if code == "VVTH" else
               "vvtx-historical-v1" if code == "VVTX" else "terrain-physics-v1")
    return values.get(FOG_VERSION) or values.get(history) or {}

def ceiling_ft(row, code):
    # Exactly the SANBAY panel precedence. An absent ceiling is unknown, not
    # zero or the parcel cloud base.
    x = diagnostic(row, code).get("ceiling_ft")
    return x if type(x) in (int, float) and isfinite(x) and x >= 0 else None

def risk_label(row, key):
    return RISK_LABELS.get((row.mos_values or {}).get(FOG_VERSION, {}).get(key), "—")

def visibility_km_text(row):
    value = row.visibility_m
    if value is None or not isfinite(value):
        return "—"
    if row.station_calibrated and value >= 10000:
        return "≥10"
    if value < 1000:
        return f"{floor(value) / 1000:.3f}".rstrip("0").rstrip(".")
    return f"{floor(value / 10) / 100:.2f}".rstrip("0").rstrip(".")


def forecast_window(rows, now, hours, parse_time):
    """A common current-hour window, not a slice counted from midnight."""
    current = now.replace(minute=0, second=0, microsecond=0)
    end = current + timedelta(hours=hours)
    return sorted((r for r in rows if current <= parse_time(r.forecast_time) < end),
                  key=lambda r: parse_time(r.forecast_time))
