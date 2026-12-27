"""V3.5 synthetic consistency tests, not observations."""
import unittest,copy
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,V34_VERSION,V35_VERSION as VERSION
from test_v32 import raw
from physics_v33 import PRESSURES
from physics_v35 import GENERA,CU_SPECIES
from comparison import screen,phenomenon
from meteorology import _summarize_weather_slice
S={s["code"]:s for s in AIRPORT_DATABASE.values()}
def fixture(**kw):
    d=raw(**{"cloud_cover":90,"cloud_cover_low":50,"cloud_cover_mid":0,"cloud_cover_high":0,
        "temperature_2m":24,"dew_point_2m":21,"relative_humidity_2m":84,
        "relative_humidity_850hPa":82,"relative_humidity_700hPa":60,
        "precipitation":0,"rain":0,"showers":0,"weather_code":3,"cape":0,
        "vertical_velocity_700hPa":0,"surface_pressure":1017,**kw})
    d["best_match"]["elevation"]=0
    return d
def pred(d,code="VVTX",version=VERSION):
    return calculate_independent(d,S[code],version=version)[0][-1]

class Classification(unittest.TestCase):
    def test_45_points_and_immutable_raw(self):
        self.assertEqual(len(S),45)
        d=fixture(cloud_cover_low=80,cloud_cover_mid=75,cloud_cover_high=70,
            precipitation=.5,rain=.5,weather_code=61,relative_humidity_700hPa=90)
        for code in S:
            a,b=[pred(d,code,v) for v in (V34_VERSION,VERSION)]
            self.assertEqual(b.physics_diagnostics["version"],VERSION)
            for key in ("visibility_m","visibility_raw","wind_speed_10m","wind_gusts_10m","temperature_2m","dew_point_2m","weather_code","thunder_probability","precipitation","rain","showers"):
                self.assertEqual(getattr(a,key),getattr(b,key))
            self.assertEqual(a.physics_diagnostics["visibility_low_scenario_m"],b.physics_diagnostics["visibility_low_scenario_m"])
            self.assertIn("Ns?",b.cloud_type_hint)
            self.assertGreaterEqual(b.pop_calibrated,b.precipitation_probability_model)
    def test_ns_requires_stratiform_rain_and_contiguous_support(self):
        base=dict(cloud_cover=95,cloud_cover_mid=80,cloud_cover_low=65,
                  relative_humidity_700hPa=90,relative_humidity_850hPa=95,cape=10)
        a=pred(fixture(**base,weather_code=61,precipitation=.6,rain=.6))
        self.assertIn("Ns?",a.cloud_type_hint);self.assertEqual(a.physics_diagnostics["cloud_rain_regime"],"mưa tầng")
        self.assertIn("Mưa tầng",phenomenon(a)[0])
        for d in (fixture(**base,weather_code=51,precipitation=.1,rain=.1),
                  fixture(**base,weather_code=81,precipitation=1,showers=1),
                  fixture(**base,weather_code=3)):
            self.assertNotIn("Ns?",pred(d).cloud_type_hint)
        d=fixture(**base,weather_code=61,precipitation=.6,rain=.6)
        d["best_match"]["hourly"]["time"]=["2026-12-27T00:00","2026-12-27T04:00","2026-12-27T09:00"]
        self.assertNotIn("Ns?",pred(d).cloud_type_hint)
    def test_four_cu_forms(self):
        for kw,name in [
            (dict(cloud_cover_low=25,temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95,wind_speed_10m=20,weather_code=61,precipitation=.2,rain=.2),"Cu fra"),
            (dict(cloud_cover_low=40,cape=180,vertical_velocity_700hPa=.03,relative_humidity_700hPa=50),"Cu hum"),
            (dict(cloud_cover_low=45,cape=480,vertical_velocity_700hPa=.07,relative_humidity_700hPa=75),"Cu med"),
            (dict(cloud_cover_low=45,cape=1000,vertical_velocity_700hPa=.15,weather_code=81,precipitation=.7,showers=.7),"Cu con")]:
            with self.subTest(name=name):self.assertIn(name,pred(fixture(**kw)).cloud_type_hint)
        self.assertEqual(len(CU_SPECIES),4)
    def test_genera_candidates(self):
        cases=[
          (dict(cloud_cover_low=0,cloud_cover_high=15,cloud_cover=15),"Ci?"),
          (dict(cloud_cover_low=0,cloud_cover_high=98,cloud_cover=98),"Cs/Ci?"),
          (dict(cloud_cover_low=0,cloud_cover_high=50,cloud_cover=50),"Ci/Cs/Cc?"),
          (dict(cloud_cover_low=0,cloud_cover_mid=35,cloud_cover=35),"Ac?"),
          (dict(cloud_cover_low=0,cloud_cover_mid=90,cloud_cover=90,relative_humidity_700hPa=80),"As?"),
          (dict(cloud_cover_low=90,temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95),"St?"),
          (dict(cloud_cover_low=75,temperature_2m=25,dew_point_2m=19,relative_humidity_2m=70),"Sc?"),
          (dict(cloud_cover_low=55,weather_code=95,cape=1800,precipitation=1,showers=1),"Cb?")]
        for kw,name in cases:
            with self.subTest(name=name):self.assertIn(name,pred(fixture(**kw)).cloud_type_hint)
        self.assertEqual(len(GENERA),10)
    def test_unknown_upper_geometry_and_clear_sky(self):
        r=pred(fixture(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,cloud_cover=90,weather_code=51,precipitation=.2,rain=.2))
        self.assertIsNone(r.estimated_cloud_base_ft);self.assertIsNone(r.estimated_ceiling_ft);self.assertIsNone(r.estimated_cloud_top_ft)
        d=r.physics_diagnostics
        self.assertIn("Chưa rõ tầng mưa",r.cloud_type_hint)
        self.assertIsNone(d["cloud_top_band_ft"][1])
        self.assertGreater(d["cloud_top_band_ft"][0],25000)
        self.assertIn("chưa rõ đỉnh",screen(r)[0]["Đỉnh mây cao nhất (ft)"])
        self.assertFalse(d["cloud_ns_candidate"])
        a=pred(fixture(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=0,cloud_cover=0))
        b=pred(fixture(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,cloud_cover=90))
        self.assertEqual(a.pop_calibrated,b.pop_calibrated)
        self.assertIsNone(a.physics_diagnostics["cloud_top_band_ft"])
        self.assertIsNone(a.estimated_cloud_base_ft)
    def test_ceiling_and_layer_order_across_low_deck(self):
        r=pred(fixture(cloud_cover_low=95,cloud_cover_mid=50,cloud_cover_high=0,
                       relative_humidity_850hPa=96,relative_humidity_700hPa=35,
                       temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95,
                       weather_code=51,precipitation=.1,rain=.1),"X-TRUONGSA")
        d=r.physics_diagnostics
        self.assertLessEqual(r.estimated_cloud_base_ft,r.estimated_ceiling_ft)
        self.assertGreaterEqual(d["marine_low_top_ft"],r.estimated_cloud_base_ft)
        self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertIsNotNone(d["cloud_top_band_ft"])
        self.assertEqual(r.cloud_type_hint.split(" · ")[0],"St?")
        # Base is not automatically ceiling for scattered cloud.
        r=pred(fixture(cloud_cover_low=30,cloud_cover_mid=85,cloud_cover=85,relative_humidity_700hPa=85))
        self.assertIsNone(r.estimated_ceiling_ft)
        self.assertIn("Tầng trung",r.physics_diagnostics["cloud_ceiling_band_note"])
    def test_profile_complete_gapped_and_high_cloud_candidate(self):
        d=fixture(cloud_cover_low=80,cloud_cover_mid=0,cloud_cover_high=80,cloud_cover=100)
        b=d["best_match"]
        zs=(110,320,500,800,1000,1500,1900,3000,4200,5600,7200,9200,10400,11800,13500,15800)
        cs=(0,80,80,0,0,0,0,0,0,0,0,70,80,0,0,0)
        for p,z,c in zip(PRESSURES,zs,cs):
            for k,v,u in [(f"cloud_cover_{p}hPa",c,"%"),(f"geopotential_height_{p}hPa",z,"m")]:
                b["hourly"][k]=[v]*3;b["hourly_units"][k]=u
        a=pred(d)
        self.assertTrue(a.physics_diagnostics["cloud_v35_profile_used"])
        self.assertGreater(a.estimated_cloud_top_ft,30000)
        self.assertLess(a.estimated_cloud_base_ft,a.estimated_cloud_top_ft)
        b["hourly_units"]["geopotential_height_200hPa"]="ft"
        a=pred(d)
        self.assertIsNone(a.estimated_cloud_top_ft)
        self.assertIsNotNone(a.physics_diagnostics["cloud_top_band_ft"])
    def test_no_false_vertical_visibility(self):
        r=pred(fixture(cloud_cover_low=100,cloud_cover=100,weather_code=45,visibility=500,
                      temperature_2m=20,dew_point_2m=20,relative_humidity_2m=100))
        self.assertIsNone(r.estimated_ceiling_ft)
        self.assertIsNone(r.physics_diagnostics["cloud_ceiling_band_ft"])
        self.assertIn("che khuất",r.ceiling_note)
    def test_synoptic_contains_groups_not_legacy_fallback(self):
        p=fixture(cloud_cover_low=80,cloud_cover_mid=70,cloud_cover_high=70,weather_code=61,
            precipitation=.5,rain=.5,relative_humidity_700hPa=85)
        rows,_=calculate_independent(p,S["VVTX"],version=VERSION)
        s=_summarize_weather_slice(rows,19.9)
        self.assertIn("Ns?",s["cloud_hints"])

if __name__=="__main__":unittest.main()
