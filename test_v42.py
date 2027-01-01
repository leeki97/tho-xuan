"""End-to-end contracts; synthetic tests are not observations."""
import unittest
from copy import deepcopy
from independent_forecast import calculate_independent,V42_VERSION
from test_v35 import fixture,S
from test_v32 import add_members
from test_v36 import supplement
from meteorology import parse_local_dt

def predict(d,code="VVTX"):
    t=parse_local_dt(d["best_match"]["hourly"]["time"][0])
    return calculate_independent(d,S[code],cycle=t,version=V42_VERSION)
class V42(unittest.TestCase):
    def test_all45_no_gfs_visibility_even_if_bestmatch_changes(self):
        d=add_members(fixture(visibility=600,cloud_cover_low=85,temperature_2m=24,dew_point_2m=23.8,
                             relative_humidity_2m=99,wind_speed_10m=4),4200,600,11000)
        b=deepcopy(d);b["best_match"]["hourly"]["visibility"]=[22200]*3
        b["extra"]["hourly"]["visibility_gfs_global"]=[24000]*3
        b["extra"]["hourly"]["visibility_icon_global"]=[90]*3
        frozen=deepcopy(d)
        for c in S:
            a,_=predict(d,c);z,_=predict(b,c)
            for x,y in zip(a,z):
                self.assertEqual(x.visibility_raw,4200)
                self.assertEqual(x.visibility_m,y.visibility_m)
                self.assertEqual(x.physics_diagnostics["visibility_low_scenario_m"],y.physics_diagnostics["visibility_low_scenario_m"])
                self.assertEqual(x.physics_diagnostics["member_m"],{"ecmwf_ifs":4200})
                self.assertEqual(x.physics_diagnostics["field_sources"]["visibility"],"ecmwf_ifs")
        self.assertEqual(d,frozen)
    def test_missing_ifs_never_falls_back_to_gfs(self):
        d=add_members(fixture(visibility=9999),None,2200)
        with self.assertRaises(ValueError):predict(d)
        d=add_members(fixture(visibility=9999),[None],2200)
        d["extra"]["hourly"]["visibility_ecmwf_ifs"]=[4000,None,4000]
        a,qc=predict(d);self.assertEqual(len(a),2);self.assertEqual(qc["skipped_hours"],1)
    def test_severe_ifs_preserved_and_raw_low_scenario(self):
        for v in (0,300,999,1800,2999):
            d=add_members(fixture(visibility=24000,weather_code=45,relative_humidity_2m=98,
                                  dew_point_2m=23.8),v,24000)
            a,_=predict(d,"VVPB")
            for x in a:
                if v<1000:self.assertEqual(x.visibility_m,v)
                self.assertLessEqual(x.physics_diagnostics["visibility_low_scenario_m"],v)
                self.assertLessEqual(x.physics_diagnostics["visibility_low_scenario_m"],x.visibility_m)
    def test_gfs_pbl_and_profile_isolated_from_visibility(self):
        d=add_members(fixture(visibility=1000,cloud_cover_low=90,cloud_cover_high=80,
                             temperature_2m=24,dew_point_2m=23.8,relative_humidity_2m=99),10000,1000)
        d=supplement(d,[0,90,90,0,0,0,0,0,0,0,0,80,80,0,0,0])
        d["cloud_profile_v36"]["fetched_at"]="2026-12-24T20:00:00+07:00"
        b=deepcopy(d)
        for part in b["cloud_profile_v36"]["parts"]:
            for k in part["hourly"]:
                if k.startswith("temperature_") and k.endswith("hPa"):part["hourly"][k]=[36]*3
                if k.startswith("cloud_cover_") and k.endswith("hPa"):part["hourly"][k]=[0]*3
        raw={"latitude":S["VVTX"]["lat"],"longitude":S["VVTX"]["lon"],"elevation":0,"utc_offset_seconds":25200,
             "hourly":{"time":b["best_match"]["hourly"]["time"],"boundary_layer_height":[25]*3},
             "hourly_units":{"boundary_layer_height":"m"}}
        b["microclimate_v40"]={"schema":1,"site":"VVTX","pbl":{"source_model":"gfs_global","fetched_at":"2026-12-24T20:00:00+07:00","data":raw}}
        for x,y in zip(predict(d)[0],predict(b)[0]):
            self.assertEqual(x.visibility_m,y.visibility_m)
            self.assertEqual(x.physics_diagnostics["visibility_low_scenario_m"],y.physics_diagnostics["visibility_low_scenario_m"])
            self.assertNotIn("blh_m",y.physics_diagnostics["v42_dynamic"])
            self.assertIsNone(y.physics_diagnostics["v42_visibility_profile_model"])
    def test_geometry_two_layers_missing_upper_no_fake_top(self):
        d=add_members(fixture(cloud_cover=100,cloud_cover_low=90,cloud_cover_mid=0,cloud_cover_high=80,
                              temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95),6000,22000)
        d=supplement(d,[0,90,75,0,0,0,0,0,0,0,0,80,80,80,80,80])
        # supplement helper date differs from fixture cycle; align source.
        d["cloud_profile_v36"]["fetched_at"]="2026-12-24T20:00:00+07:00"
        r=predict(d)[0][-1];p=r.physics_diagnostics
        self.assertEqual(p["v42_profile_model"],"gfs_global")
        self.assertIsNotNone(r.estimated_cloud_base_ft)
        self.assertLess(r.estimated_cloud_base_ft*.3048,320)
        self.assertIsNotNone(p["marine_low_top_ft"])
        self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertIsNone(p["cloud_top_band_ft"][1])
        for l in p["cloud_v42_layers"]:
            if l["source"].startswith("Hồ sơ"):
                self.assertLessEqual(l["base_bracket_ft"][1],l["top_bracket_ft"][0])
    def test_no_profile_no_invented_top_and_high_cloud_height(self):
        d=add_members(fixture(cloud_cover=95,cloud_cover_low=95,weather_code=51),6000,22000)
        r=predict(d)[0][-1];self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertIsNone(r.physics_diagnostics["cloud_top_band_ft"])
        d=add_members(fixture(cloud_cover=95,cloud_cover_low=0,cloud_cover_high=95),6000,22000)
        r=predict(d)[0][-1];self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertGreaterEqual(r.physics_diagnostics["cloud_base_band_ft"][0]*.3048,7999)
        self.assertIsNone(r.physics_diagnostics["cloud_top_band_ft"][1])
