import unittest
from copy import deepcopy
from physics_v44 import VERSION, dry_check, revise
from test_v35 import S,fixture
from test_v32 import add_members
from test_v421 import predict


def sample(vis=2500, cover=10):
    data = add_members(fixture(relative_humidity_2m=88,temperature_2m=22,
                               dew_point_2m=20,wind_speed_10m=10,
                               cloud_cover_low=cover),vis,900,500)
    extra = data["extra"]
    extra["utc_offset_seconds"] = 25200
    for k,v in (("temperature_2m_icon_global",22),("dew_point_2m_icon_global",19)):
        extra["hourly"][k]=[v]*3
        extra["hourly_units"][k]="°C"
    return data


class Corroboration(unittest.TestCase):
    def test_all45(self):
        data = sample()
        other = deepcopy(data)
        for k in ("visibility_icon_global","visibility_gfs_global"):
            other["extra"]["hourly"][k] = [20000]*3
        other["best_match"]["hourly"]["visibility"]=[50]*3
        self.assertEqual(len(S),45)
        for code in S:
            a = predict(data,code,VERSION)
            b = predict(other,code,VERSION)
            for x,y in zip(a,b,strict=True):
                self.assertEqual(x.visibility_m,y.visibility_m)
                self.assertEqual(x.visibility_raw,2500)
                self.assertLessEqual(x.physics_diagnostics["visibility_low_scenario_m"],2500)
                self.assertEqual(x.physics_diagnostics["version"],VERSION)

    def test_protected(self):
        for v in (0, 300, 999):
            self.assertEqual(predict(sample(v),"VVNB",VERSION)[0].visibility_m,v)
        self.assertGreater(predict(sample(),"VVNB",VERSION)[0].visibility_m,3000)
        self.assertEqual(predict(sample(2500,100),"VVNB",VERSION)[0].visibility_m,2500)

    def test_bad_units_and_missing(self):
        self.assertFalse(dry_check({}))
        data = sample()
        data["extra"]["hourly_units"]["temperature_2m_icon_global"]="K"
        self.assertFalse(dry_check(data))
        self.assertEqual(predict(data,"VVNB",VERSION)[0].visibility_m,2500)

    def test_clearance_needs_two_contiguous_low_hours(self):
        data = sample(1400,100)
        data["extra"]["hourly"]["visibility_ecmwf_ifs"][-1]=6000
        data["best_match"]["hourly"]["wind_speed_10m"]=[5]*3
        r=predict(data,"VVNB",VERSION)[-1]
        self.assertEqual(r.physics_diagnostics["v44_visibility"]["method"],"slow_clearance")
        self.assertLess(r.visibility_m,3000)
        data["extra"]["hourly"]["visibility_ecmwf_ifs"][0]=6000
        r=predict(data,"VVNB",VERSION)[-1]
        self.assertEqual(r.physics_diagnostics["v44_visibility"]["method"],"unchanged")
        self.assertEqual(r.visibility_m,r.physics_diagnostics["v44_visibility"]["before_m"])

    def test_heavy_rain_and_source_fog(self):
        for weather in (45,48,65,95):
            x=dict(d=dict(member_m={"ecmwf_ifs":2400},temperature_raw_c=25,
                          dewpoint_raw_c=22,wind_raw_kmh=20),weather=weather,lowcov=0)
            self.assertEqual(revise(x,dict(amount=0),2400,4,[]),(2400,"protected"))
