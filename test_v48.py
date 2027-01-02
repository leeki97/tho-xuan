import unittest
from physics_v48 import VERSION,boundary
from test_v421 import raw,predict
from forecast_snapshot import encode_row,decode_row
from comparison import screen
from ui.charts_tables import render_rp5_horizontal_table
from ui.v3_charts import charts
from cloud_display import ceiling_label

class CloudHeights(unittest.TestCase):
    def test_two_layers_and_units(self):
        rows=predict(raw([0,40,0,85]+[0]*12,cloud_cover_low=90),version=VERSION)
        r=rows[0]
        self.assertIsNotNone(r.estimated_cloud_base_ft)
        self.assertGreater(r.estimated_ceiling_ft,r.estimated_cloud_base_ft)
        packed=encode_row(r)
        for w in ("m/s","km/h"):
            for unit in ("m","ft"):
                self.assertEqual(decode_row(packed,w,unit),screen(r,w,unit))
        html=render_rp5_horizontal_table(rows,"m/s","m")
        self.assertIn("Trần mây",html)
        self.assertIn("Chân mây",html)
        self.assertEqual(charts(rows,"m/s","m")[1].data[1].name,"Trần mây")
        old=[packed[0][:11],packed[1][:2],packed[2],packed[3][:11]]
        self.assertIsNone(decode_row(old,"m/s","m")[0]["Trần mây (m)"])

    def test_crossing_and_missing(self):
        pr=dict(levels=[1000,975,950,925],surface=980,elevation=450,
                samples={1000:(140,90,20,95),975:(500,0,20,80),950:(700,60,18,100)})
        l=dict(first_cloudy_ft=820,base_bracket_ft=[164,820])
        self.assertAlmostEqual(boundary(l,pr)[0]*.3048,150,delta=.5)
        del pr["samples"][975]
        self.assertIsNone(boundary(l,pr)[0])

    def test_no_fictitious_surface(self):
        r=predict(raw(relative_humidity_850hPa=45,cloud_cover_low=95),version=VERSION)[0]
        self.assertIsNone(r.estimated_cloud_base_ft)
        self.assertIsNone(r.physics_diagnostics['cloud_base_band_ft'])
        self.assertIsNone(r.estimated_ceiling_ft)
        self.assertEqual(ceiling_label(r),"Chưa rõ")
        r=predict(raw(cloud_cover_low=0,cloud_cover=0,weather_code=0),version=VERSION)[0]
        self.assertEqual(ceiling_label(r),"Quang mây")
        self.assertIsNone(r.estimated_cloud_base_ft)

    def test_cloud_below_ceiling_fraction(self):
        r=predict(raw([0,40,0]+[0]*13,cloud_cover_low=40,cloud_cover=40),version=VERSION)[0]
        self.assertTrue(r.estimated_cloud_base_ft)
        self.assertIsNone(r.estimated_ceiling_ft)
        self.assertEqual(ceiling_label(r),"Không thấy trần")
