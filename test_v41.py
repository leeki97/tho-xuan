"""V4.1 contracts; observed accuracy is in validation, not synthetic tests."""
from unittest import TestCase
from datetime import datetime,timedelta
from zoneinfo import ZoneInfo
from copy import deepcopy
from math import isfinite
from independent_forecast import calculate_independent,V40_VERSION,V41_VERSION,V381_VERSION
from test_v35 import fixture,S
from test_v32 import add_members
from physics_v41 import adjust,features,models,watches
from meteorology import parse_local_dt
TZ=ZoneInfo("Asia/Bangkok")
class LocalV41(TestCase):
    def test_all_sites_threshold_invariance_and_raw_immutability(self):
        data=add_members(fixture(visibility=9000,weather_code=3,cloud_cover_low=95,relative_humidity_850hPa=97,
            relative_humidity_700hPa=20,wind_speed_10m=3.6),9000,24000)
        frozen=deepcopy(data);cycle=parse_local_dt(data["best_match"]["hourly"]["time"][0])
        for code,s in S.items():
            a,_=calculate_independent(data,s,cycle=cycle,version=V40_VERSION)
            b,_=calculate_independent(data,s,cycle=cycle,version=V41_VERSION)
            for x,y in zip(a,b,strict=True):
                d=y.physics_diagnostics
                self.assertEqual(d["version"],V41_VERSION)
                self.assertEqual(x.visibility_raw,y.visibility_raw)
                for t in (1000,3000):self.assertEqual(x.visibility_m<t,y.visibility_m<t)
                self.assertLessEqual(d["visibility_low_scenario_m"],y.visibility_m)
                self.assertEqual(x.precipitation,y.precipitation)
                self.assertEqual(x.estimated_cloud_top_ft,y.estimated_cloud_top_ft)
                self.assertTrue(d["v41_watch"])
                from comparison import screen
                self.assertIn("Theo dõi tầm nhìn?",screen(y)[0]["Hiện tượng"])
                if code not in models():self.assertEqual(x.visibility_m,y.visibility_m)
        self.assertEqual(data,frozen)
    def test_severe_fog_not_relaxed_no_false_ceiling(self):
        data=add_members(fixture(visibility=320,weather_code=45,cloud_cover=90,cloud_cover_low=90,
                    temperature_2m=22,dew_point_2m=21.9,relative_humidity_2m=99),320,24000)
        a=calculate_independent(data,S["VVPB"],version=V40_VERSION)[0][-1]
        b=calculate_independent(data,S["VVPB"],version=V41_VERSION)[0][-1]
        d=b.physics_diagnostics
        self.assertEqual(a.visibility_m,b.visibility_m);self.assertLess(b.visibility_m,1000)
        self.assertTrue(d["v41_fog_obscuration"])
        self.assertIsNone(b.estimated_cloud_base_ft)
        band=d["cloud_base_band_ft"];self.assertGreater(band[1]*.3048,500)
        self.assertFalse(d["v41_local_mos_applied"])
    def test_no_mos_at_long_lead_or_without_cycle(self):
        data=add_members(fixture(visibility=12000),12000,24000)
        cycle=parse_local_dt(data["best_match"]["hourly"]["time"][0])-timedelta(days=5)
        for c in (None,cycle):
            a=calculate_independent(data,S["VVCA"],cycle=c,version=V40_VERSION)[0][-1]
            b=calculate_independent(data,S["VVCA"],cycle=c,version=V41_VERSION)[0][-1]
            self.assertEqual(a.visibility_m,b.visibility_m)
            self.assertFalse(b.physics_diagnostics["v41_local_mos_applied"])
    def test_cloud_member_disagreement_is_uncertainty_only(self):
        s=S["VVPB"];data=fixture(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=95)
        t=data["best_match"]["hourly"]["time"];cycle=parse_local_dt(t[0])
        raw={"latitude":s["lat"],"longitude":s["lon"],"elevation":20,"utc_offset_seconds":25200,"hourly":{"time":t,"cloud_cover_low":[85]*len(t),"cloud_cover_mid":[0]*len(t),"cloud_cover_high":[90]*len(t)},"hourly_units":{f"cloud_cover_{k}":"%" for k in ("low","mid","high")}}
        data["microclimate_v40"]={"schema":1,"site":"VVPB","cloud_ifs":{"source_model":"ecmwf_ifs","fetched_at":cycle.isoformat(),"data":raw}}
        r=calculate_independent(data,s,cycle=cycle,version=V41_VERSION)[0][-1]
        d=r.physics_diagnostics
        from comparison import screen
        self.assertIn("Mây thấp?",screen(r)[0]["Dạng mây"])
        self.assertIn("v41_low_cloud_alt",d);self.assertEqual(d["v41_low_cloud_alt"]["models"],["ecmwf_ifs"])
        self.assertIsNone(r.estimated_cloud_base_ft)
        self.assertTrue(all(0 not in l["band"] for l in d["cloud_v40_layers"]))
        raw["hourly_units"]["cloud_cover_low"]="fraction"
        r=calculate_independent(data,s,cycle=cycle,version=V41_VERSION)[0][-1]
        self.assertNotIn("v41_low_cloud_alt",r.physics_diagnostics)
    def test_station_model_scope(self):
        self.assertEqual(set(models()),{"VVCA","VVPB","VVTX"})
        self.assertFalse(models()["VVTX"]["use_gfs"])
        self.assertTrue(models()["VVCA"]["use_gfs"])

    def test_known_high_cover_missing_elevation(self):
        d=fixture(cloud_cover_high=95,cloud_cover_low=0,cloud_cover_mid=0)
        d["best_match"].pop("elevation")
        r=calculate_independent(d,S["X-PHULAM"],version=V41_VERSION)[0][-1]
        self.assertIn("Ci/Cs/Cc?",r.cloud_type_hint)
        self.assertIsNone(r.estimated_cloud_base_ft)
        self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertIsNone(r.physics_diagnostics["cloud_top_band_ft"])
