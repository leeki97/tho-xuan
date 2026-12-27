"""Physical invariants and independent configuration of V3.1."""
import unittest,math,copy
from dataclasses import replace
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent as _calculate,V3_VERSION,V31_VERSION as VERSION
def calculate_independent(*a,**kw):
    kw.setdefault("version",VERSION)
    return _calculate(*a,**kw)
from physics_v31 import saturation_pressure
from comparison import phenomenon
from meteorology import _fog_or_mist_code
from test_raw_independence import base_raw,SITE,CYCLE
SITES={s["code"]:s for s in AIRPORT_DATABASE.values()}
def modified(**values):
    d=base_raw()
    for k,v in values.items():d["best_match"]["hourly"][k]=v if isinstance(v,list) else [v]*3
    return d

class V31(unittest.TestCase):
    def test_all_45_sites_bounded_and_priors(self):
        d=modified(temperature_2m=[17,16.5,16],dew_point_2m=15,relative_humidity_2m=93,
                   cloud_cover=15,cloud_cover_low=10,precipitation=0,rain=0,weather_code=1)
        priors=set()
        for site in SITES.values():
            rows,qc=calculate_independent(d,site,cycle=CYCLE)
            self.assertEqual(qc["valid_hours"],3)
            for r in rows:
                x=r.physics_diagnostics
                self.assertEqual(x["version"],VERSION)
                self.assertEqual(x["site"],site["code"])
                priors.add(x["site"])
                self.assertTrue(-.61<=x["temperature_delta_c"]<=0)
                self.assertTrue(0<=r.relative_humidity_2m<=100)
                self.assertLessEqual(r.dew_point_2m,r.temperature_2m)
                self.assertTrue(.88<=x["wind_factor"]<=1)
                self.assertGreaterEqual(r.wind_gusts_10m,r.wind_speed_10m)
                self.assertEqual(r.wind_direction_10m,60)
                self.assertEqual(r.surface_pressure,1018)
                self.assertEqual(r.precipitation,0)
                self.assertTrue(0<=r.pop_calibrated<=100 and 0<=r.thunder_probability<=100)
        self.assertEqual(len(priors),45)
    def test_thermal_cooling_stops_in_day_or_wind(self):
        d=modified(temperature_2m=[17,16.5,16],dew_point_2m=15,relative_humidity_2m=90,
            cloud_cover=0,cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=0,
            precipitation=0,rain=0,weather_code=0,wind_speed_10m=2,wind_gusts_10m=3)
        a,_=calculate_independent(d,SITES["VVDB"])
        b,_=calculate_independent(d,SITES["X-XUBI"])
        self.assertLess(a[-1].temperature_2m,b[-1].temperature_2m)
        self.assertAlmostEqual(a[-1].relative_humidity_2m,100*saturation_pressure(a[-1].dew_point_2m)/saturation_pressure(a[-1].temperature_2m),places=1)
        windy=copy.deepcopy(d);windy["best_match"]["hourly"]["wind_speed_10m"]=[50]*3
        self.assertEqual(calculate_independent(windy,SITES["VVDB"])[0][-1].temperature_2m,16)
        gap=copy.deepcopy(d);gap["best_match"]["hourly"]["visibility"][1]=None
        self.assertEqual(calculate_independent(gap,SITES["VVDB"])[0][-1].temperature_2m,16)
    def test_no_invented_fog_and_trace_rain(self):
        d=modified(visibility=10000,relative_humidity_2m=88,temperature_2m=18,dew_point_2m=16,
                   weather_code=51,precipitation=.05,rain=.05)
        for s in (SITE,SITES["X-NUOCMAN"],SITES["VVDB"]):
            rows,_=calculate_independent(d,s)
            for r in rows:
                self.assertGreaterEqual(r.visibility_m,3000)
                self.assertIsNone(_fog_or_mist_code(replace(r,visibility_m=10000)))
                self.assertAlmostEqual(r.precipitation,.05)
                self.assertIn("Mưa phùn",phenomenon(r)[0])
        d=modified(visibility=[700,100,2900],weather_code=[45,48,51])
        rows,_=calculate_independent(d,SITES["VVDB"])
        for raw,r in zip([700,100,2900],rows):self.assertLessEqual(r.visibility_m,raw)
    def test_cloud_layer_and_rain_invariants(self):
        for site in SITES.values():
            rows,_=calculate_independent(base_raw(),site)
            for r in rows:
                self.assertTrue(r.estimated_cloud_base_ft<=r.estimated_cloud_top_ft)
                if r.ceiling_range_ft:
                    self.assertTrue(r.estimated_cloud_base_ft<=r.estimated_ceiling_ft<=r.estimated_cloud_top_ft)
                    self.assertTrue(r.ceiling_range_ft[0]<=r.estimated_ceiling_ft<=r.ceiling_range_ft[1])
        d=modified(weather_code=95,precipitation=8,rain=6,showers=2,cape=4000)
        rows,_=calculate_independent(d,SITES["VVDB"])
        for r in rows:
            self.assertEqual(r.precipitation,8);self.assertGreaterEqual(r.thunder_probability,68)
        d=modified(cloud_cover=0,cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=0)
        r=calculate_independent(d,SITE)[0][0]
        self.assertIsNone(r.estimated_cloud_base_ft);self.assertIsNone(r.estimated_cloud_top_ft)
    def test_vvtx_retains_measured_replay_optics(self):
        for d in (base_raw(),modified(visibility=10000,weather_code=51),modified(visibility=700,weather_code=45)):
            prior,_=calculate_independent(d,SITE,version=V3_VERSION)
            rows,_=calculate_independent(d,SITE)
            self.assertEqual([r.visibility_m for r in rows],[r.visibility_m for r in prior])

if __name__=="__main__":unittest.main()

