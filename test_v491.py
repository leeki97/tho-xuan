from copy import deepcopy
from datetime import timedelta
from meteorology import parse_local_dt
import unittest
from test_v421 import raw,predict
from physics_v491 import FT,vertical,assign,bridge,VERSION,VERT
from forecast_snapshot import encode_row,decode_row
from comparison import screen


class Edges(unittest.TestCase):
    def setUp(self):
        self.rows=predict(raw([0,40,0]+[0]*13,cloud_cover_low=80,cloud_cover=80),version=VERSION)
        self.pr=dict(levels=[975,900,800],surface=980,elevation=400,
                     samples={975:(500,0,18,50),900:(1100,40,14,96),800:(2300,0,7,40)})
        for r in self.rows:
            r.estimated_cloud_base_ft=r.estimated_cloud_top_ft=r.estimated_ceiling_ft=None
            d=r.physics_diagnostics
            d.update(cloud_top_band_ft=None,cloud_base_band_ft=None,v421_cloud_conflicts=[],
                     cloud_v42_layers=[dict(band=[0],first_cloudy_ft=round(700*FT),
                        last_cloudy_ft=round(700*FT),base_bracket_ft=[300,2300],top_bracket_ft=[2296,6300])])

    def test_agl(self):
        r=self.rows[0]
        for k,height in [('base',400),('top',1300)]:
            z=vertical(r,self.pr,k)
            self.assertAlmostEqual(z/FT,height)
            assign(r,k,z,VERT)
        self.assertEqual(decode_row(encode_row(r),"m/s","m"),screen(r))
        for k in ["Chân mây (m)","Đỉnh mây (m)"]:
            self.assertTrue(screen(r)[0][k].startswith("≈"))

    def test_missing_or_conflicting(self):
        r=self.rows[0]
        del self.pr['samples'][800]
        self.assertIsNone(vertical(r,self.pr,'top'))
        self.assertIsNotNone(vertical(r,self.pr,'base'))
        r.physics_diagnostics['v421_cloud_conflicts']=[0]
        self.assertIsNone(vertical(r,self.pr,'base'))

    def test_time(self):
        rows=self.rows[:4]
        rows.append(deepcopy(rows[-1]))
        rows[-1].forecast_time=(parse_local_dt(rows[-2].forecast_time)+timedelta(hours=1)).isoformat()
        rows[0].estimated_cloud_top_ft=3000
        rows[-1].estimated_cloud_top_ft=3900
        bridge(rows,'top')
        self.assertEqual([r.estimated_cloud_top_ft for r in rows],[3000,3300,3600,3900])
        rows[1].estimated_cloud_top_ft=None
        rows[1].weather_code=95
        bridge(rows,'top')
        self.assertIsNone(rows[1].estimated_cloud_top_ft)
