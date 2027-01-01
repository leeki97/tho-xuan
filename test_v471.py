import unittest
from unittest.mock import patch
from test_v45 import source, predict
from physics_v471 import VERSION
from physics_v44 import VERSION as LOCAL
from ui.charts_tables import render_rp5_horizontal_table
from ui.v3_charts import charts

class OriginalHeight(unittest.TestCase):
    def test_no_transfer(self):
        with patch("physics_v45.transfer",side_effect=AssertionError), patch("physics_v47.estimate",side_effect=AssertionError):
            rows=predict(source(),"VVTX",VERSION)
        self.assertEqual(rows[0].visibility_m,predict(source(),"VVTX",LOCAL)[0].visibility_m)
        d=rows[0].physics_diagnostics
        self.assertNotIn("v45_height",d)
        self.assertEqual(d["grid_elevation_msl_m"],18)
        self.assertLessEqual(d["vis_p1000_pct"],d["vis_p3000_pct"])
        table=render_rp5_horizontal_table(rows,"m/s","m")
        self.assertIn("IFS gốc 10 m",table)
        for s in ("2,5 m","Chênh do độ cao"):
            self.assertNotIn(s,table)
            self.assertNotIn(s,str(charts(rows,"m/s","m")))
