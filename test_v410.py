import unittest
from copy import deepcopy
from physics_v410 import VERSION,detached,moisture,family
from test_v421 import raw,predict
from physics_v491 import VERSION as OLD
from comparison import screen
from cloud_display import compact_cloud_cell,cloud_layer_detail
from forecast_snapshot import encode_row,decode_row
from ui.charts_tables import render_rp5_horizontal_table


class Layers(unittest.TestCase):
    def test_sparse(self):
        inputs=raw(relative_humidity_2m=55,dew_point_2m=14,relative_humidity_850hPa=96,
                   relative_humidity_700hPa=40,cloud_cover_low=80)
        orig=deepcopy(inputs)
        before=predict(inputs,version=OLD)[0]
        rows=predict(inputs,version=VERSION)
        r=rows[0]
        self.assertEqual(orig,inputs)
        self.assertEqual(r.visibility_m,before.visibility_m)
        self.assertEqual(r.estimated_ceiling_ft,before.estimated_ceiling_ft)
        self.assertTrue(0<r.estimated_cloud_base_ft<r.estimated_cloud_top_ft)
        self.assertIn('dày khoảng',cloud_layer_detail(r.physics_diagnostics))
        self.assertIn('~',render_rp5_horizontal_table(rows,"m/s","m"))
        for unit in ("m","ft"):
            values,levels=screen(r,"m/s",unit)
            self.assertEqual(decode_row(encode_row(r),"m/s",unit),(values,levels))
            for key in ("Chân mây","Đỉnh mây"):
                col=f"{key} ({unit})"
                self.assertTrue(compact_cloud_cell(values[col]).startswith('~'))
                self.assertEqual(levels[col],-1)
        r.surface_pressure=820
        self.assertIsNone(detached(r,{"grid_elevation":1800}))

    def test_height_reference_and_missing(self):
        pr=dict(surface=970,elevation=400,levels=[950,900,850],
                samples={950:(500,0,20,75),900:(900,60,18,95),850:(1500,0,12,75)})
        self.assertEqual(moisture(pr,0,{}),(300,800,500,500))
        del pr["samples"][950]
        self.assertIsNone(moisture(pr,0,{})[0])

    def test_veto(self):
        for kw in (dict(weather_code=95),dict(cloud_cover_high=90),dict(cloud_cover_low=0)):
            d=raw(relative_humidity_850hPa=95,relative_humidity_700hPa=35,**kw)
            r=predict(d,version=VERSION)[0]
            self.assertIsNone(r.estimated_cloud_top_ft)

    def test_no_circular_type(self):
        r=predict(raw(),version=VERSION)[0]
        a=family(r,0,70,None)
        r.cloud_type_hint="Cb?"
        r.estimated_cloud_top_ft=53000
        self.assertEqual(a,family(r,0,70,None))
