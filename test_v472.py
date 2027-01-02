import unittest
from comparison import RISK_COLUMN, RISK_SORT, risk_matches, sort_airports, screen
from forecast_snapshot import encode_row,decode_row
from test_v45 import source,predict
from physics_v472 import VERSION
from ui.charts_tables import render_rp5_horizontal_table

class Risk(unittest.TestCase):
    def test_display_and_cache(self):
        rows=predict(source(),"VVTX",VERSION)
        r=rows[0]
        self.assertFalse(any(k.startswith("vis_p") for k in r.physics_diagnostics))
        r.physics_diagnostics["visibility_low_scenario_m"]=900
        a=encode_row(r)
        values,levels=decode_row(a,"km/h","m")
        self.assertEqual(values[RISK_COLUMN],900)
        self.assertEqual(levels[RISK_COLUMN],3)
        self.assertEqual((values,levels),screen(r,"km/h","m"))
        self.assertNotIn("Xác suất &lt;",render_rp5_horizontal_table(rows,"m/s","m"))
        a[1]=a[1][:2]
        a[0]=a[0][:10]+[15,3]
        a[3]=a[3][:10]+[-1,-1]
        self.assertIsNone(decode_row(a,"m/s","ft")[0][RISK_COLUMN])

    def test_sort_and_filter(self):
        table=[(v,None,{RISK_COLUMN:v},{}) for v in (None,3000,0,1000,999,2999)]
        sort_airports(table,RISK_SORT)
        self.assertEqual([x[0] for x in table],[0,999,1000,2999,3000,None])
        for label,target in (("Nguy cơ dưới 3.000 m",[0,999,1000,2999]),("Nguy cơ dưới 1.000 m",[0,999])):
            self.assertEqual([x[0] for x in table if risk_matches(x[2],label)],target)
