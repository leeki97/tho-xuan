"""Synthetic geometry and preservation tests, not observed accuracy."""
import unittest
from dataclasses import replace
from physics_v33 import FT
from physics_v38 import VERSION,PRIORS,components,refine_name,shallow_top,surface_base
from independent_forecast import calculate_independent,V37_VERSION
from test_v35 import fixture,S
from test_v36 import bestprofile

def pred(d,code="VVTX",version=VERSION):
    return calculate_independent(d,S[code],version=version)[0][-1]

class V38(unittest.TestCase):
    def test_low_range_display_and_layer_detail(self):
        from cloud_display import format_band,cloud_layer_detail
        self.assertEqual(format_band((500,2700),"m"),"150–830 m")
        self.assertEqual(format_band((0,9900),"m"),"0–3100 m")
        d={"cloud_v38_layers":[{"genus":"St?","base_ft":500,"top_ft":None,
            "top_band_ft":[500,2700],"source":"Ước lượng DATA nền"}]}
        detail=cloud_layer_detail(d)
        self.assertIn("150–830 m",detail);self.assertIn("St",detail)
    def test_10_genera_and_cu_species(self):
        self.assertEqual(set(PRIORS),{"St","Sc","Cu","Cb","Ns","Ac","As","Ci","Cc","Cs","Cu fra","Cu hum","Cu med","Cu con"})
        self.assertEqual(components("Cu hum/med?"),["Cu hum","Cu med"])
        self.assertEqual(components("Cu fra/St?"),["Cu fra","St"])
    def test_shallow_st_without_profile(self):
        d=fixture(cloud_cover=95,cloud_cover_low=95,weather_code=51,rain=.1,precipitation=.1,
                  temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95)
        a,b=pred(d,version=V37_VERSION),pred(d)
        self.assertEqual(a.estimated_cloud_base_ft,b.estimated_cloud_base_ft)
        self.assertLess(b.estimated_cloud_base_ft,500*FT)
        self.assertIsNone(b.estimated_cloud_top_ft)
        q=b.physics_diagnostics["cloud_top_band_ft"]
        self.assertIsNotNone(q)
        self.assertGreaterEqual(q[0],b.estimated_cloud_base_ft)
        self.assertLessEqual(q[1]-b.estimated_cloud_base_ft,700*FT)
    def test_cu_fractus_and_sc_depth_scenarios(self):
        r=pred(fixture())
        bounds=(150*FT,150*FT)
        fra,_=shallow_top(r,{},"Cu fra?",bounds,3000*FT)
        sc,_=shallow_top(r,{},"Sc?",bounds,3000*FT)
        cuhum,_=shallow_top(r,{},"Cu hum?",bounds,3000*FT)
        cumed,_=shallow_top(r,{},"Cu med?",bounds,3000*FT)
        self.assertLess(fra[1],sc[1])
        self.assertLess(cuhum[1],cumed[1])
        self.assertIsNone(shallow_top(r,{},"Cu con?",bounds,3000*FT)[0])
        self.assertIsNone(shallow_top(r,{},"Cb?",bounds,3000*FT)[0])
    def test_deep_geometry_overrides_morphology_not_height(self):
        r=pred(fixture(cloud_cover_low=80,cape=5))
        n=dict(genus="St?",base_ft=150*FT,top_ft=2850*FT,source="Hồ sơ DATA")
        self.assertEqual(refine_name(r,n),"Mây thấp dày?")
        self.assertEqual(n["top_ft"],2850*FT)
        n.update(genus="Cu hum?",top_ft=1050*FT)
        self.assertEqual(refine_name(r,n),"Cu med?")
    def test_preserve_resolved_multilayer(self):
        d=bestprofile(fixture(cloud_cover=100,cloud_cover_low=90,cloud_cover_mid=0,cloud_cover_high=80,
            temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95),[0,90,75,0,0,0,0,0,0,0,0,80,80,0,0,0])
        a,b=pred(d,version=V37_VERSION),pred(d)
        self.assertEqual(a.estimated_cloud_base_ft,b.estimated_cloud_base_ft)
        self.assertGreater(b.estimated_cloud_top_ft,6000*FT)
        self.assertLess(b.physics_diagnostics["marine_low_top_ft"],1000*FT)
        low,high=[n for n in b.physics_diagnostics["cloud_v38_layers"] if n["source"]=="Hồ sơ DATA"][:2]
        self.assertLess(low["top_ft"],high["base_ft"])
        self.assertEqual(b.estimated_cloud_top_ft,high["top_ft"])
    def test_unknown_high_no_invented_bound(self):
        r=pred(fixture(cloud_cover=90,cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,weather_code=51,rain=.2,precipitation=.2))
        self.assertIsNone(r.estimated_cloud_base_ft);self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertIsNone(r.physics_diagnostics["cloud_top_band_ft"][1])
        self.assertFalse(any(n.startswith(("St","Cu","Sc")) for n in r.physics_diagnostics["cloud_genus_candidates"]))
    def test_partial_profile_and_no_fake_numeric_top(self):
        d=bestprofile(fixture(cloud_cover=100,cloud_cover_low=80,temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95),
                          [0,90,80,0,0,0,0,0,0,0,0,0,0,0,0,0])
        d["best_match"]["hourly"]["geopotential_height_925hPa"]=[None]*3
        r=pred(d)
        self.assertFalse(r.physics_diagnostics["cloud_v36_profile_complete"])
        self.assertIsNone(r.estimated_cloud_top_ft)
        q=r.physics_diagnostics["cloud_top_band_ft"]
        if q:self.assertGreaterEqual(q[0],r.estimated_cloud_base_ft or 0)
    def test_all45_noncloud_and_low_base_preserved(self):
        d=fixture(cloud_cover=95,cloud_cover_low=85,cloud_cover_mid=45,cloud_cover_high=35,
          weather_code=61,rain=.4,precipitation=.4,relative_humidity_2m=94,temperature_2m=23,dew_point_2m=22)
        for code in S:
            a,b=pred(d,code,V37_VERSION),pred(d,code)
            for k in ("visibility_m","visibility_raw","wind_speed_10m","wind_gusts_10m","temperature_2m","weather_code","rain","precipitation","showers","pop_calibrated","thunder_probability","estimated_cloud_base_ft","estimated_ceiling_ft"):
                self.assertEqual(getattr(a,k),getattr(b,k),(code,k))
            self.assertEqual(a.physics_diagnostics["visibility_low_scenario_m"],b.physics_diagnostics["visibility_low_scenario_m"])
            self.assertEqual(a.physics_diagnostics["ceiling_low_scenario_ft"],b.physics_diagnostics["ceiling_low_scenario_ft"])
            self.assertEqual(b.physics_diagnostics["version"],VERSION)
if __name__=="__main__":unittest.main()
