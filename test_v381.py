"""V3.8.1 regression and physical guards; not accuracy verification."""
import unittest
from dataclasses import asdict
from copy import deepcopy
from independent_forecast import calculate_independent, V38_VERSION, V381_VERSION as VERSION
from physics_v381 import COEFFICIENTS, PAIRED, apply
from test_v35 import fixture,S
from test_v32 import add_members

def pair(d,code):
    return [calculate_independent(d,S[code],version=v) for v in (V38_VERSION,VERSION)]

def data(**kw):
    props=dict(visibility=6000, temperature_2m=25,dew_point_2m=21,
               relative_humidity_2m=79,wind_speed_10m=18,wind_gusts_10m=24,
               weather_code=3,cloud_cover_low=50,precipitation=0,rain=0,showers=0)
    props.update(kw)
    return add_members(fixture(**props),props["visibility"],20000)

class VisibilityOnly(unittest.TestCase):
    def test_every_site_and_other_fields(self):
        self.assertEqual(len(S),45)
        self.assertEqual(len(COEFFICIENTS),11)
        self.assertTrue(set(COEFFICIENTS)<=set(S))
        for d in (data(),data(visibility=2200),data(weather_code=51,precipitation=.2,rain=.2),
                  data(weather_code=45,visibility=600)):
            src=deepcopy(d)
            for code in S:
                (a,qa),(b,qb)=pair(d,code)
                self.assertEqual(qa,qb)
                for x,y in zip(a,b,strict=True):
                    xx,yy=asdict(x),asdict(y)
                    for key in xx:
                        if key not in ("visibility_m","vis_source","physics_diagnostics","mos_values","confidence_note"):
                            self.assertEqual(xx[key],yy[key],(code,key))
                    old,new=x.physics_diagnostics,y.physics_diagnostics
                    for key in old:
                        if key not in ("version","visibility_after_m"):
                            self.assertEqual(old[key],new[key],(code,key))
                    if code not in COEFFICIENTS:
                        self.assertEqual(y.visibility_m,x.visibility_m)
                    else:
                        self.assertGreaterEqual(y.visibility_m,x.visibility_m)
                        if x.visibility_m<1000 or x.visibility_raw<1000:
                            self.assertEqual(y.visibility_m,x.visibility_m)
                        if code not in PAIRED:
                            for th in (1000,3000,5000):
                                self.assertEqual(x.visibility_m<th,y.visibility_m<th)
                    self.assertEqual(new["version"],VERSION)
                    self.assertLessEqual(new["visibility_low_scenario_m"],y.visibility_m)
            self.assertEqual(d,src)
    def test_dry_coast_can_recover(self):
        for code in COEFFICIENTS:
            (a,_),(b,_)=pair(data(),code)
            self.assertGreater(b[-1].visibility_m,a[-1].visibility_m,code)
            self.assertIn("v381_gfs_weight",b[-1].physics_diagnostics)
    def test_strong_fog_and_rain_never_relaxed(self):
        for d in (data(weather_code=45,visibility=2200),data(weather_code=48,visibility=500),
                  data(weather_code=55,precipitation=.5,rain=.5),
                  data(weather_code=63,precipitation=2,rain=2),
                  data(weather_code=95,precipitation=3,showers=3),
                  data(relative_humidity_2m=99,temperature_2m=21,dew_point_2m=20.9)):
            (a,_),(b,_)=pair(d,"VVPB")
            self.assertEqual([r.visibility_m for r in a],[r.visibility_m for r in b])
    def test_missing_or_mismatched_model_is_not_substituted(self):
        for d in (add_members(fixture(visibility=6000),6000,None),
                  add_members(fixture(visibility=6000),None,20000),
                  add_members(fixture(visibility=6000),12000,20000),
                  add_members(fixture(visibility=6000),6000,2000)):
            (a,_),(b,_)=pair(d,"VVCA")
            self.assertEqual([r.visibility_m for r in a],[r.visibility_m for r in b])
    def test_any_named_low_member_blocks_crossing(self):
        # Force an old primary below 3 km despite a good raw IFS; the
        # independent ICON low member ensures no upward category crossing.
        d=data()
        old,_=calculate_independent(d,S["VVCA"],version=V38_VERSION)
        r=old[-1];r.visibility_m=2900;r.physics_diagnostics["visibility_low_scenario_m"]=2000
        apply([r],[({},{"ecmwf_ifs":6000,"gfs_global":20000,"icon_global":2000},{})],S["VVCA"])
        self.assertLess(r.visibility_m,3000)
        self.assertEqual(r.physics_diagnostics["visibility_low_scenario_m"],2000)
if __name__=="__main__":unittest.main()
