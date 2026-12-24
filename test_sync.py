import unittest
from dataclasses import dataclass, replace
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo
from canonical_forecast import canonical_rows, ceiling_ft, risk_label, visibility_km_text, forecast_window
from central import ForecastRun, resolve, run_revision

TZ=ZoneInfo("Asia/Ho_Chi_Minh")
NOW=datetime(2026,12,24,20,39,tzinfo=TZ)
CAPTURE=NOW-timedelta(minutes=9)
KEY="site-v1-VVTX-19.9017-105.4678"

@dataclass
class Row:
    forecast_time: str
    visibility_m: float|None
    mos_values: dict
    station_calibrated: bool = True
    wind_speed_10m: float = 18.
    wind_unit: str = "kmh"

def row(visibility=3531.3):
    return Row(NOW.replace(minute=0).isoformat(),visibility,
               {"fog-physics-v2":{"ceiling_ft":1200,"visibility_3km_signal":"watch"},
                "vvtx-historical-v1":{"ceiling_ft":900},"ceiling":500})
class Sync(unittest.TestCase):
    def test_passthrough(self):
        xs=[row(),row(1980),row(None)]
        out=canonical_rows(xs,"ms",lambda r,u:replace(r,wind_speed_10m=r.wind_speed_10m/3.6,wind_unit=u))
        for a,b in zip(xs,out,strict=True):
            self.assertEqual((b.visibility_m,b.mos_values,b.forecast_time),(a.visibility_m,a.mos_values,a.forecast_time))
            self.assertEqual(b.wind_speed_10m,5.)
            self.assertEqual(a.wind_speed_10m,18.)
    def test_cloud_thresholds(self):
        r=row()
        self.assertEqual(ceiling_ft(r,"VVTX"),1200)
        self.assertEqual(risk_label(r,"visibility_3km_signal"),"Theo dõi")
        r.mos_values["fog-physics-v2"]["ceiling_ft"]=None
        self.assertIsNone(ceiling_ft(r,"VVTX"))
        r.mos_values.pop("fog-physics-v2")
        self.assertEqual(ceiling_ft(r,"VVTX"),900)
        r.mos_values.pop("vvtx-historical-v1")
        self.assertIsNone(ceiling_ft(r,"VVTX"))
    def test_display_floor(self):
        self.assertEqual(visibility_km_text(row(3531.3)),"3.53")
        self.assertEqual(visibility_km_text(row(999.9)),"0.999")
        self.assertEqual(visibility_km_text(row(2999.9)),"2.99")
        self.assertEqual(visibility_km_text(row(10000)),"≥10")
        self.assertEqual(visibility_km_text(row(None)),"—")
    def test_same_capture_revision(self):
        old,new=[row()],[row(1980)]
        self.assertNotEqual(run_revision(KEY,ForecastRun(old,CAPTURE)),run_revision(KEY,ForecastRun(new,CAPTURE)))
        with patch("central.store.read",return_value=(old,CAPTURE)),patch("central.store.current",return_value=True),patch("central.store.write") as write:
            r=resolve(KEY,NOW,lambda _: (new,CAPTURE),db="unused")
            self.assertEqual(r.data,new)
            write.assert_called_once_with(KEY,new,CAPTURE,"unused")
    def test_window(self):
        hs=[replace(row(),forecast_time=(NOW.replace(minute=0)+timedelta(hours=h)).isoformat()) for h in range(-3,26)]
        out=forecast_window(hs,NOW,24,datetime.fromisoformat)
        self.assertEqual(len(out),24)
        self.assertEqual(out[0].forecast_time,NOW.replace(minute=0).isoformat())
        self.assertEqual(out[-1].forecast_time,(NOW.replace(minute=0)+timedelta(hours=23)).isoformat())
    def test_app_no_local_recompute(self):
        from pathlib import Path
        app=Path(__file__).with_name("app.py").read_text()
        self.assertNotIn("adjust_visibility",app)
        self.assertIn("canonical_rows(run.data",app)

if __name__=="__main__": unittest.main()
