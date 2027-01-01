"""Regression and physical contracts for candidate; not METAR accuracy."""
from copy import deepcopy
from datetime import datetime,timedelta
from math import isfinite
from unittest import TestCase
from unittest.mock import patch
from zoneinfo import ZoneInfo
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,V381_VERSION
from physics_v40 import VERSION,supplementary_at
from local_geography import load,direction,profile
from test_v35 import fixture,S
from test_v32 import add_members
from test_v36 import bestprofile
from physics_v33 import FT
TZ=ZoneInfo("Asia/Bangkok")

class LocalV40(TestCase):
    def test_measured_geography_coverage(self):
        d=load();self.assertIsNotNone(d);self.assertEqual(len(d["sites"]),45)
        self.assertEqual(sum(p["cover_valid"]>0 and p["dem_valid"]>0 for p in d["sites"].values()),44)
        self.assertEqual(direction(profile(S["X-CHUTHAP"]),0),{})
        for code,p in d["sites"].items():
            self.assertEqual(len(p["sectors"]),16)
            self.assertEqual(p["sample_n"],737)
            for v in p["sectors"]:
                for k in ("near_water","far_water","near_trees","near_built","near_open","near_wet"):
                    self.assertTrue(v[k] is None or 0<=v[k]<=1)
        east=direction(profile(S["VVCA"]),90);phubai=direction(profile(S["VVPB"]),90)
        self.assertGreater(east["near_water"],phubai["near_water"])
        self.assertGreater(direction(profile(S["VVTS"]),90)["near_built"],east["near_built"])
        self.assertGreater(direction(profile(S["VVDB"]),270)["rise_p90_m"],100)
    def test_every_site_and_no_input_mutation(self):
        data=add_members(fixture(visibility=5000,weather_code=51,precipitation=.1,rain=.1,
                                 cloud_cover_low=95,cloud_cover_mid=15),5000,20000)
        original=deepcopy(data)
        for code,s in S.items():
            a,qa=calculate_independent(data,s,version=V381_VERSION)
            b,qb=calculate_independent(data,s,version=VERSION)
            self.assertEqual(qa,qb)
            for x,y in zip(a,b,strict=True):
                d=y.physics_diagnostics
                self.assertEqual(d["version"],VERSION)
                self.assertEqual(y.visibility_raw,x.visibility_raw)
                self.assertTrue(0<=y.visibility_m<=200000)
                self.assertLessEqual(d["visibility_low_scenario_m"],min(y.visibility_m,y.visibility_raw))
                self.assertEqual(y.precipitation,x.precipitation)
                self.assertEqual(y.rain,x.rain)
                self.assertEqual(y.showers,x.showers)
                self.assertEqual(y.pop_calibrated,y.precipitation_probability_model)
                if y.estimated_cloud_base_ft is not None and y.estimated_cloud_top_ft is not None:
                    self.assertLessEqual(y.estimated_cloud_base_ft,y.estimated_cloud_top_ft)
                for layer in d["cloud_v40_layers"]:
                    h,b=layer["base_ft"],layer["top_ft"]
                    if h is not None and b is not None:self.assertLessEqual(h,b)
                if code=="X-CHUTHAP":self.assertFalse(d["v40_geography_present"])
        self.assertEqual(data,original)
    def test_model_severe_signal_never_relaxed(self):
        for wmo in (3,45,48,95):
            data=add_members(fixture(visibility=520,weather_code=wmo),520,24000)
            for code in ("VVCA","VVTX","VVBH","X-CHUTHAP"):
                r=calculate_independent(data,S[code],version=VERSION)[0][-1]
                self.assertLessEqual(r.visibility_m,520)
    def test_threshold_rounding_never_manufactures_recovery(self):
        for raw in (999.9,2999.9):
            r=calculate_independent(fixture(visibility=raw,weather_code=3),S["VVCA"],version=VERSION)[0][-1]
            self.assertLess(r.visibility_m,1000 if raw<1000 else 3000)
    def test_missing_geography_and_optional_packets(self):
        data=add_members(fixture(visibility=4000),4000,18000)
        with patch("physics_v40.geo_profile",return_value=None):
            r=calculate_independent(data,S["VVCA"],version=VERSION)[0][-1]
        self.assertFalse(r.physics_diagnostics["v40_geography_present"])
        self.assertEqual(r.physics_diagnostics["v40_directional_geo"],{})
        self.assertNotIn("pm2_5_ugm3",r.physics_diagnostics["v40_dynamic"])
        self.assertIsNone(r.physics_diagnostics["v40_regimes"]["obstruction"])
    def test_optional_exact_time_cycle_units(self):
        s=S["VVTS"];t="2026-12-24T12:00"
        cycle=datetime(2026,12,24,7,tzinfo=TZ)
        p={"latitude":s["lat"],"longitude":s["lon"],"utc_offset_seconds":25200,
           "hourly_units":{"pm2_5":"μg/m³","pm10":"μg/m³"},"hourly":{"time":[t],"pm2_5":[45],"pm10":[65]}}
        d={"microclimate_v40":{"schema":1,"site":"VVTS","aerosol":{"source_model":"cams_global","fetched_at":cycle.isoformat(),"data":p}}}
        self.assertEqual(supplementary_at(d,s,t,cycle)["pm2_5_ugm3"],45)
        self.assertEqual(supplementary_at(d,s,"2026-12-30T12:00",cycle),{})
        self.assertEqual(supplementary_at(d,s,t,cycle+timedelta(days=2)),{})
        p["hourly_units"]["pm2_5"]="mg/m³"
        self.assertNotIn("pm2_5_ugm3",supplementary_at(d,s,t,cycle))
    def test_high_cloud_rain_does_not_create_low_layer(self):
        d=fixture(cloud_cover=90,cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,
                  weather_code=51,precipitation=.2,rain=.2)
        r=calculate_independent(d,S["VVCA"],version=VERSION)[0][-1]
        self.assertIsNone(r.estimated_cloud_base_ft)
        self.assertTrue(all(0 not in l["band"] for l in r.physics_diagnostics["cloud_v40_layers"]))
        self.assertIsNone(r.estimated_cloud_top_ft)
    def test_no_cloud_and_unresolved_profile(self):
        d=fixture(cloud_cover=0,cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=0)
        r=calculate_independent(d,S["VVTX"],version=VERSION)[0][-1]
        self.assertIsNone(r.estimated_cloud_base_ft);self.assertIsNone(r.estimated_cloud_top_ft)
        d=bestprofile(fixture(cloud_cover=95,cloud_cover_low=90),[0,90,80,0,0,0,0,0,0,0,0,0,0,0,0,0])
        d["best_match"]["hourly"]["geopotential_height_925hPa"]=[None]*3
        r=calculate_independent(d,S["VVTX"],version=VERSION)[0][-1]
        self.assertIsNone(r.estimated_cloud_top_ft)
