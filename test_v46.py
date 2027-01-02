import unittest
from copy import deepcopy
from comparison import screen
from forecast_snapshot import encode_row,decode_row
from physics_v46 import VERSION,probabilities
from test_v44 import sample,S,predict
from ui.charts_tables import render_rp5_horizontal_table
from ui.v3_charts import charts


class VisibilityProbability(unittest.TestCase):
    def test_network(self):
        data=sample()
        alt=deepcopy(data)
        for k in ("visibility_icon_global","visibility_gfs_global"):
            alt["extra"]["hourly"][k]=[50000]*3
        alt["best_match"]["hourly"]["visibility"]=[50]*3
        for code in S:
            for x,y in zip(predict(data,code,VERSION),predict(alt,code,VERSION),strict=True):
                keys=("vis_p3000_pct","vis_p1000_pct")
                p,q=[x.physics_diagnostics[k] for k in keys]
                self.assertTrue(0<=q<=p<=100)
                self.assertEqual([p,q],[y.physics_diagnostics[k] for k in keys])

    def test_response(self):
        high=probabilities("VVNB",6,2300,95,1)
        clear=probabilities("VVNB",6,35000,0,0)
        self.assertTrue(all(x>y for x,y in zip(high,clear)))
        self.assertGreater(high[1],probabilities("VVNB",17,2300,95,1)[1])

    def test_display(self):
        rows=predict(sample(),"VVNB",VERSION)
        r=rows[0]
        table=render_rp5_horizontal_table(rows,"m/s","m",selected_day="01/01")
        self.assertIn("Nguy cơ giảm tầm nhìn",table)
        self.assertNotIn("Xác suất &lt;",table)
        self.assertNotIn("Xác suất tầm nhìn",str(charts(rows,"m/s","m")))
        packed=encode_row(r)
        self.assertEqual(decode_row(packed,"m/s","m"),screen(r))
        old=[v[:10] for v in packed]
        old[1]=old[1][:2]
        self.assertEqual(list(decode_row(old,"m/s","m")[0].values())[-1],None)
