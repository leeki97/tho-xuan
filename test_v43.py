import unittest
from physics_v43 import haze, VERSION
from test_v35 import S, fixture
from test_v32 import add_members
from test_v421 import predict


class Visibility(unittest.TestCase):
    def test_all_sites_no_ceiling_or_gfs(self):
        self.assertEqual(len(S), 45)
        for value in (700, 35000, 53000, 220000):
            data = add_members(fixture(relative_humidity_2m=50, dew_point_2m=12,
                                       wind_speed_10m=24,cloud_cover_low=0), value, 50)
            for code in S:
                r = predict(data, code, VERSION)[0]
                self.assertEqual(r.visibility_m, value, code)
                self.assertEqual(r.physics_diagnostics["version"], VERSION)
                self.assertEqual(r.physics_diagnostics["member_m"], {"ecmwf_ifs":value})

    def model(self, pm=60, rh=90, mixing=0, blh=150, inv=0, rain=0, v=35000, source="cams_global"):
        q = dict(extra=dict(pm2_5_ugm3=pm,pm10_ugm3=pm,blh_m=blh,aerosol_source=source),
                 vertical=dict(inversion_c=inv,inversion_height_m=200),
                 mixing=mixing,amount=rain)
        return haze(v, 3, rh, q)[0]

    def test_transport(self):
        self.assertLess(self.model(), self.model(rh=50))
        self.assertLess(self.model(), self.model(mixing=1))
        self.assertLess(self.model(), self.model(blh=1400))
        self.assertLess(self.model(blh=1400,inv=2), self.model(blh=1400))
        self.assertLess(self.model(), self.model(pm=30))

    def test_missing_data_and_no_double_count(self):
        for kw in (dict(pm=None),dict(source="gfs_global"),dict(rain=2),dict(pm=1)):
            self.assertEqual(self.model(**kw),35000)
        for v in (0,700,2800):
            self.assertEqual(self.model(v=v),v)
