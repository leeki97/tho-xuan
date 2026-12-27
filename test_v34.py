"""Cloud–rain consistency; synthetic inputs are not validation observations."""
import unittest
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,V33_VERSION,V34_VERSION as VERSION
from test_v32 import raw
from physics_v33 import PRESSURES
from comparison import screen
from dataclasses import asdict
S={x["code"]:x for x in AIRPORT_DATABASE.values()}
def predict(data,code="VVTX",version=VERSION):
    return calculate_independent(data,S[code],version=version)[0][-1]
class CloudRain(unittest.TestCase):
    def test_all45_scope_and_no_visibility_or_amount_change(self):
        inp=raw(cloud_cover_low=10,cloud_cover_mid=13,cloud_cover_high=80,cloud_cover=84,precipitation=.1,rain=.1,showers=0,weather_code=51)
        self.assertEqual(len(S),45)
        for code in S:
            x,y=[predict(inp,code,v) for v in (V33_VERSION,VERSION)]
            self.assertEqual(y.physics_diagnostics["version"],VERSION)
            self.assertTrue(y.physics_diagnostics["cloud_physics_v34"])
            for k in ("visibility_m","visibility_raw","wind_speed_10m","wind_gusts_10m","temperature_2m","weather_code","thunder_probability","precipitation","rain","showers"):
                self.assertEqual(getattr(x,k),getattr(y,k))
            self.assertIn("Mây thấp",y.cloud_type_hint);self.assertIn("As/Ac",y.cloud_type_hint)
            self.assertIn("Mây cao",y.cloud_type_hint);self.assertNotIn("Ci/Cs/Cc",y.cloud_type_hint)
            self.assertIsNone(y.estimated_cloud_top_ft)
    def test_high_only_precip_does_not_create_low_cloud(self):
        r=predict(raw(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,cloud_cover=90,weather_code=51,rain=.3,precipitation=.3,showers=0))
        self.assertEqual(r.cloud_type_hint,"Mây cao · Chưa rõ tầng mưa")
        self.assertIsNone(r.estimated_cloud_base_ft);self.assertIsNone(r.estimated_ceiling_ft);self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertGreaterEqual(r.pop_calibrated,r.precipitation_probability_model)
    def test_high_cloud_never_raises_dry_rain_index(self):
        kw=dict(cloud_cover_low=0,cloud_cover_mid=0,weather_code=3,rain=0,precipitation=0,showers=0,cape=0)
        a=predict(raw(**kw,cloud_cover_high=0,cloud_cover=0))
        b=predict(raw(**kw,cloud_cover_high=100,cloud_cover=100))
        self.assertEqual(a.pop_calibrated,b.pop_calibrated)
        self.assertLessEqual(b.pop_calibrated,b.precipitation_probability_model)
        self.assertEqual(b.cloud_type_hint,"Ci/Cs/Cc")
    def test_previous_accumulation_is_not_current_layer(self):
        d=raw(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,cloud_cover=90,weather_code=51,rain=.3,precipitation=.3,showers=0)
        d["best_match"]["hourly"]["cloud_cover_low"]=[0,75,0]
        r=predict(d)
        self.assertIn("Mưa giờ trước; chưa rõ tầng",r.cloud_type_hint)
        self.assertIsNone(r.estimated_cloud_base_ft)
    def test_low_deck_height_order(self):
        d=raw(cloud_cover_low=95,cloud_cover_mid=0,cloud_cover_high=0,cloud_cover=95,
              temperature_2m=22,dew_point_2m=21,relative_humidity_2m=94,relative_humidity_850hPa=85,relative_humidity_700hPa=30,
              cape=0,weather_code=51,precipitation=.1,rain=.1,showers=0)
        for code in ("VVTX","VVNB","X-TRUONGSA"):
            r=predict(d,code)
            self.assertIn("St/Sc",r.cloud_type_hint)
            self.assertLessEqual(r.estimated_cloud_base_ft,r.estimated_ceiling_ft)
            self.assertLessEqual(r.estimated_ceiling_ft,r.estimated_cloud_top_ft)
            self.assertIn("Trần mây (ft)",screen(r)[0])
    def test_complete_and_gapped_raw_profile(self):
        d=raw(cloud_cover=100,cloud_cover_low=80,cloud_cover_mid=0,cloud_cover_high=80)
        b=d["best_match"];b["elevation"]=0
        zs=(110,320,500,800,1000,1500,1900,3000,4200,5600,7200,9200,10400,11800,13500,15800)
        cs=(0,80,80,0,0,0,0,0,0,0,0,70,80,0,0,0)
        for p,z,c in zip(PRESSURES,zs,cs):
            for k,v,u in [(f"cloud_cover_{p}hPa",c,"%"),(f"geopotential_height_{p}hPa",z,"m")]:
                b["hourly"][k]=[v]*3;b["hourly_units"][k]=u
        for code in ("VVTX","X-TRUONGSA"):
            r=predict(d,code)
            self.assertTrue(r.physics_diagnostics["cloud_profile_used"])
            self.assertGreater(r.estimated_cloud_top_ft,30000)
            self.assertLess(r.physics_diagnostics["marine_low_top_ft"],3000)
        b["hourly_units"]["geopotential_height_200hPa"]="ft"
        self.assertIsNone(predict(d).estimated_cloud_top_ft)
    def test_fog_obscuration_and_thunder(self):
        r=predict(raw(cloud_cover_low=100,cloud_cover=100,weather_code=45,visibility=500,cape=0))
        self.assertIsNone(r.estimated_ceiling_ft)
        self.assertIn("che khuất",r.ceiling_note)
        r=predict(raw(cloud_cover_low=100,cloud_cover=100,weather_code=95,cape=1800))
        self.assertIn("Cb?",r.cloud_type_hint)
        self.assertIsNone(r.estimated_cloud_top_ft)
def load_tests(loader,standard_tests,pattern):
    # The deployed CI invokes test_v34 explicitly. Include V3.5 there while
    # avoiding duplicate collection under unittest discovery.
    if pattern is None:
        standard_tests.addTests(loader.loadTestsFromName("test_v35"))
    return standard_tests

if __name__=="__main__":unittest.main()
