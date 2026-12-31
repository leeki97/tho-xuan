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

class V39(unittest.TestCase):
    def test_29_coastal_and_45_named_visibility(self):
        from physics_v39 import COAST_CODES,VERSION as V39_VERSION,sectors
        from test_raw_independence import with_ifs
        self.assertEqual(len(COAST_CODES),29);self.assertEqual(len(sectors(S["VVCM"])),2)
        for code in S:
            d=with_ifs(fixture(visibility=700.))
            h=d["extra"]["hourly"];u=d["extra"]["hourly_units"]
            h["visibility_gfs_global"]=[35000.]*3;u["visibility_gfs_global"]="m"
            d["best_match"]["hourly"]["visibility"]=[20000.]*3
            rows,qc=calculate_independent(d,S[code])
            self.assertEqual(qc["valid_hours"],3)
            for r in rows:
                self.assertEqual(r.physics_diagnostics["version"],V39_VERSION)
                self.assertTrue(r.visibility_m<=700)
                self.assertEqual(r.visibility_raw,700.)
                self.assertEqual(r.physics_diagnostics["visibility_raw_source"],"ecmwf_ifs")
                self.assertNotIn("gfs_global",r.physics_diagnostics["member_m"])
                self.assertEqual(r.physics_diagnostics["coastal_v39"],code in COAST_CODES)
            before=[r.visibility_m for r in rows]
            h["visibility_gfs_global"]=[10.]*3
            self.assertEqual(before,[r.visibility_m for r in calculate_independent(d,S[code])[0]])
    def test_no_unnamed_or_gfs_fallback(self):
        from test_raw_independence import with_ifs
        d=with_ifs(fixture())
        h=d["extra"]["hourly"];u=d["extra"]["hourly_units"]
        h["visibility_ecmwf_ifs"][1]=None
        h["visibility_gfs_global"]=[35000.]*3;u["visibility_gfs_global"]="m"
        r,q=calculate_independent(d,S["VVDN"])
        self.assertEqual(q["skipped_hours"],1);self.assertEqual(len(r),2)
        h["visibility_icon_global"]=[None,2100.,None];u["visibility_icon_global"]="m"
        r,q=calculate_independent(d,S["VVDN"])
        self.assertEqual(q["valid_hours"],3);self.assertEqual(r[1].visibility_raw,2100.)
        self.assertEqual(r[1].physics_diagnostics["visibility_raw_source"],"icon_global")
    def test_sst_cold_water_advection_strong_wind(self):
        from test_raw_independence import with_ifs,CYCLE
        code="X-PHULAM";site=S[code]
        d=with_ifs(fixture(visibility=10000.,temperature_2m=24.,dew_point_2m=23.8,relative_humidity_2m=99.,
            wind_speed_10m=25.2,wind_direction_10m=90.,cloud_cover=92.,cloud_cover_low=85.,
            cloud_cover_mid=0.,cloud_cover_high=0.,weather_code=3,precipitation=0.,rain=0.))
        t=d["best_match"]["hourly"]["time"]
        raw={"latitude":site["lat"],"longitude":site["lon"],"utc_offset_seconds":25200,
            "hourly":{"time":t,"sea_surface_temperature":[20.]*3},"hourly_units":{"sea_surface_temperature":"°C"}}
        d["coastal_v39"]={"schema":1,"site":code,"fetched_at":CYCLE.isoformat(),"sst":[{"bearing":0.,"data":raw}]}
        cool=calculate_independent(d,site,cycle=CYCLE)[0][-1]
        self.assertGreater(cool.physics_diagnostics["marine_advection_support"],.2)
        raw["hourly"]["sea_surface_temperature"]=[26.]*3
        warm=calculate_independent(d,site,cycle=CYCLE)[0][-1]
        self.assertLess(cool.visibility_m,warm.visibility_m)
        raw["hourly_units"]["sea_surface_temperature"]="K"
        missing=calculate_independent(d,site,cycle=CYCLE)[0][-1]
        self.assertIsNone(missing.physics_diagnostics["marine_sst_c"])
    def test_inversion_only_with_coherent_samples(self):
        from physics_v39 import inversion_cap
        p={"samples":{1000:(100,70,20,90),975:(320,4,22,65)},"levels":[1000,975],"surface":1010}
        ctx={"vertical_profile":p,"grid_elevation":0}
        self.assertAlmostEqual(inversion_cap(ctx),320*FT)
        p["samples"][975]=(320,4,18,65)
        self.assertIsNone(inversion_cap(ctx))

    def test_gfs_pbl_not_used_for_visibility_and_sst_coverage_separate(self):
        from test_raw_independence import with_ifs,CYCLE
        site=S["VVDH"]
        d=with_ifs(fixture(visibility=12000.,relative_humidity_2m=98.,
            temperature_2m=24.,dew_point_2m=23.9,wind_speed_10m=12.,wind_direction_10m=270.))
        t=d["best_match"]["hourly"]["time"]
        raw={"latitude":site["lat"],"longitude":site["lon"],"utc_offset_seconds":25200,
             "hourly":{"time":t,"sea_surface_temperature":[24.]*3},"hourly_units":{"sea_surface_temperature":"°C"}}
        p={"latitude":site["lat"],"longitude":site["lon"],"utc_offset_seconds":25200,
           "_source_model":"gfs_global","hourly":{"time":t,"boundary_layer_height":[100.]*3},
           "hourly_units":{"boundary_layer_height":"m"}}
        d["coastal_v39"]={"schema":1,"site":"VVDH","fetched_at":CYCLE.isoformat(),"sst":[{"bearing":90.,"data":raw}],"boundary":p}
        r=calculate_independent(d,site,cycle=CYCLE)[0][-1]
        self.assertTrue(r.physics_diagnostics["marine_sst_available"])
        self.assertIsNone(r.physics_diagnostics["marine_sst_c"])
        self.assertEqual(r.physics_diagnostics["marine_blh_model"],"gfs_global")
        p["hourly"]["boundary_layer_height"]=[1800.]*3
        r2=calculate_independent(d,site,cycle=CYCLE)[0][-1]
        self.assertEqual(r.visibility_m,r2.visibility_m)
