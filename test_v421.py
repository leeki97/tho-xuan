"""V4.2.1 cloud consistency regression. Synthetic evidence, not observations."""
import unittest
from independent_forecast import calculate_independent,V42_VERSION,V421_VERSION
from test_v35 import fixture,S
from test_v32 import add_members
from test_v36 import supplement
from meteorology import parse_local_dt

def raw(cover=None,**kw):
    d=add_members(fixture(**kw),6000,22000)
    if cover is not None:
        d=supplement(d,cover)
        d["cloud_profile_v36"]["fetched_at"]="2026-12-24T20:00:00+07:00"
    return d

def predict(d,code="VVTX",version=V421_VERSION):
    cycle=parse_local_dt(d["best_match"]["hourly"]["time"][0])
    return calculate_independent(d,S[code],cycle=cycle,version=version)[0]

class V421(unittest.TestCase):
    def test_new_cloud_not_admitted_with_zero_high(self):
        d=raw([0,90,90,0,0,0,0,0,0,0,0,80,80,0,0,0],
            cloud_cover=90,cloud_cover_low=90,cloud_cover_mid=0,cloud_cover_high=0)
        a=predict(d,version=V42_VERSION)[-1];r=predict(d)[-1];g=r.physics_diagnostics
        self.assertTrue(any(2 in l["band"] for l in a.physics_diagnostics["cloud_v42_layers"]))
        self.assertFalse(any(2 in l["band"] for l in g["cloud_v42_layers"]))
        self.assertIn(2,g["v421_cloud_conflicts"])
        self.assertEqual(r.cloud_cover_high,0)
        self.assertNotIn("Ci",r.cloud_type_hint)
        self.assertLess(g["cloud_top_band_ft"][0]*.3048,3000)
    def test_middle_cloud_above_six_km_is_possible(self):
        d=raw([0]*9+[80,80,0,0,0,0,0],
            cloud_cover=80,cloud_cover_low=0,cloud_cover_mid=80,cloud_cover_high=0)
        r=predict(d)[-1];g=r.physics_diagnostics
        self.assertTrue(g["cloud_v42_layers"])
        self.assertTrue(all(l["band"]==[1] for l in g["cloud_v42_layers"]))
        t=r.estimated_cloud_top_ft or g["cloud_top_band_ft"][0]
        self.assertGreater(t*.3048,6000)
        self.assertLessEqual(t*.3048,8001)
        self.assertNotIn("Ci",r.cloud_type_hint)
    def test_conflict_does_not_make_fake_top(self):
        d=raw([0]*7+[80]*7+[0,0],cloud_cover=90,cloud_cover_low=0,cloud_cover_mid=90,cloud_cover_high=0)
        r=predict(d)[-1];g=r.physics_diagnostics
        self.assertIn(2,g["v421_cloud_conflicts"])
        self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertIsNone(g["cloud_top_band_ft"][1])
        self.assertLess(g["cloud_top_band_ft"][0]*.3048,8000)
    def test_ns_label_disabled_without_direct_evidence(self):
        for profile in (None,[0,80,80,80,80,80,80,80,80,80,80,0,0,0,0,0]):
            d=raw(profile,cloud_cover=100,cloud_cover_low=90,cloud_cover_mid=90,cloud_cover_high=0,
                  precipitation=.8,rain=.8,weather_code=61,relative_humidity_700hPa=95)
            r=predict(d)[-1];self.assertNotIn("Ns",r.cloud_type_hint)
            self.assertEqual(r.precipitation,.8)
            self.assertTrue(all("Ns" not in l["genus"] for l in r.physics_diagnostics["cloud_v42_layers"]))
            if not profile:self.assertNotIn("Mây tầng mưa",r.cloud_type_hint)
    def test_all45_only_cloud_changes(self):
        d=raw(cloud_cover=90,cloud_cover_low=90,cloud_cover_mid=90,cloud_cover_high=0,
              precipitation=.8,rain=.8,weather_code=61,relative_humidity_700hPa=95)
        for code in S:
            for a,b in zip(predict(d,code,V42_VERSION),predict(d,code)):
                for k in ("visibility_m","visibility_raw","wind_speed_10m","wind_gusts_10m","temperature_2m","weather_code","precipitation","rain","showers","thunder_probability","pop_calibrated","cloud_cover_high"):
                    self.assertEqual(getattr(a,k),getattr(b,k),(code,k))
                self.assertEqual(a.physics_diagnostics["visibility_low_scenario_m"],b.physics_diagnostics["visibility_low_scenario_m"])
                self.assertEqual(b.physics_diagnostics["version"],V421_VERSION)
