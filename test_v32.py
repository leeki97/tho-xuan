"""V3.2 regression / physical invariants; no external data or observations."""
import unittest,copy
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent as _calculate,V31_VERSION,V32_VERSION as VERSION
def calculate_independent(*args,version=VERSION,**kwargs):return _calculate(*args,version=version,**kwargs)
from test_raw_independence import base_raw,SITE
from comparison import screen
from risk_summary import risks
SITES={s["code"]:s for s in AIRPORT_DATABASE.values()}

def raw(**kwargs):
    d=base_raw();h=d["best_match"]["hourly"]
    for k,v in kwargs.items():h[k]=v if isinstance(v,list) else [v]*3
    return d

def add_members(d,a,b,c=None):
    h=d["best_match"]["hourly"];units={}
    extra={"time":h["time"]}
    for m,v in zip(("ecmwf_ifs","gfs_global","icon_global"),(a,b,c)):
        if v is not None:
            k="visibility_"+m;extra[k]=[v]*3;units[k]="m"
    d["extra"]={"hourly":extra,"hourly_units":units}
    return d

class V32(unittest.TestCase):
    def test_45_sites_and_bounds(self):
        for code,s in SITES.items():
            for d in (base_raw(),raw(visibility=2200,precipitation=2,rain=2,weather_code=81,wind_speed_10m=22)):
                a,qa=calculate_independent(d,s,version=V31_VERSION)
                b,qb=calculate_independent(d,s)
                self.assertEqual(qa,qb)
                for x,y in zip(a,b):
                    self.assertEqual(y.physics_diagnostics["version"],VERSION)
                    self.assertEqual(y.visibility_raw,x.visibility_raw)
                    self.assertLessEqual(y.physics_diagnostics["visibility_low_scenario_m"],y.visibility_m)
                    if y.estimated_cloud_base_ft is not None:
                        self.assertGreaterEqual(y.estimated_cloud_top_ft,y.estimated_cloud_base_ft)
                    if y.estimated_ceiling_ft is not None:
                        self.assertLessEqual(y.estimated_cloud_base_ft,y.estimated_ceiling_ft)
                        self.assertLessEqual(y.estimated_ceiling_ft,y.estimated_cloud_top_ft)
                    self.assertEqual(y.wind_direction_10m,x.wind_direction_10m)
                    self.assertEqual(y.precipitation,x.precipitation)
        self.assertEqual(len(SITES),45)
    def test_mixed_coastal_rain_keeps_raw_low_scenario(self):
        d=add_members(raw(visibility=2100,temperature_2m=24,dew_point_2m=22.8,
            relative_humidity_2m=93,weather_code=81,precipitation=2,rain=1,showers=1,
            wind_speed_10m=24,wind_gusts_10m=29),2100,15000)
        b=calculate_independent(d,SITES["VVDN"])[0][-1]
        self.assertGreater(b.visibility_m,3000)
        self.assertLessEqual(b.physics_diagnostics["visibility_low_scenario_m"],2100)
        self.assertTrue(any("Nguy cơ giảm tầm nhìn" in x for x in risks(b)))
        self.assertIn("Nguy cơ giảm tầm nhìn",screen(b)[0]["Hiện tượng"])
        a=calculate_independent(d,SITE,version=V31_VERSION)[0]
        c=calculate_independent(d,SITE)[0]
        self.assertEqual([r.visibility_m for r in a],[r.visibility_m for r in c])
    def test_severe_fog_hard_rain_and_missing_members(self):
        for v,code,amount in ((700,0,0),(2100,45,0),(2100,82,9),(2100,95,6)):
            d=add_members(raw(visibility=v,weather_code=code,precipitation=amount,rain=amount,wind_speed_10m=30),v,20000)
            a=calculate_independent(d,SITES["VVDN"],version=V31_VERSION)[0][-1]
            b=calculate_independent(d,SITES["VVDN"])[0][-1]
            self.assertLessEqual(b.visibility_m,a.visibility_m)
        d=raw(visibility=2100,weather_code=81,precipitation=2,rain=2,wind_speed_10m=30)
        self.assertEqual(calculate_independent(d,SITES["VVDN"])[0][-1].visibility_m,calculate_independent(d,SITES["VVDN"],version=V31_VERSION)[0][-1].visibility_m)
    def test_single_low_deck_vs_multilayer(self):
        d=raw(temperature_2m=18,dew_point_2m=17,relative_humidity_2m=95,
              cloud_cover_low=100,cloud_cover_mid=4,cloud_cover_high=5,relative_humidity_850hPa=98,
              cape=0,wind_speed_10m=13,wind_gusts_10m=16,weather_code=51)
        a=calculate_independent(d,SITE,version=V31_VERSION)[0][-1]
        b=calculate_independent(d,SITE)[0][-1]
        self.assertLess(b.estimated_ceiling_ft,a.estimated_ceiling_ft)
        self.assertLess(b.estimated_ceiling_ft,1000)
        m=copy.deepcopy(d);m["best_match"]["hourly"]["cloud_cover_mid"]=[100]*3
        a=calculate_independent(m,SITE,version=V31_VERSION)[0][-1]
        b=calculate_independent(m,SITE)[0][-1]
        self.assertEqual(b.estimated_ceiling_ft,a.estimated_ceiling_ft)
        self.assertLess(b.physics_diagnostics["low_deck_ceiling_candidate_ft"],b.estimated_ceiling_ft)
    def test_dry_shallow_top_and_above_ground_guard(self):
        d=raw(temperature_2m=18,dew_point_2m=16,relative_humidity_2m=88,
            cloud_cover=92,cloud_cover_low=90,cloud_cover_mid=0,cloud_cover_high=0,
            relative_humidity_850hPa=55,relative_humidity_700hPa=45,cape=0,surface_pressure=1010)
        a=calculate_independent(d,SITE,version=V31_VERSION)[0][-1]
        b=calculate_independent(d,SITE)[0][-1]
        self.assertGreater(b.physics_diagnostics["dry_850_top_gate"],0)
        self.assertLessEqual(b.estimated_cloud_top_ft,a.estimated_cloud_top_ft)
        d["best_match"]["hourly"]["surface_pressure"]=[850]*3
        b=calculate_independent(d,SITE)[0][-1]
        self.assertIsNone(b.physics_diagnostics["approx_height_850_ft"])
    def test_scenario_priority(self):
        from dataclasses import replace
        r=calculate_independent(base_raw(),SITE)[0][0]
        r=replace(r,visibility_m=8000,physics_diagnostics={"visibility_low_scenario_m":500})
        self.assertIn("Nguy cơ giảm tầm nhìn <1.000 m",risks(r))
        self.assertNotIn("Nguy cơ giảm tầm nhìn <3.000 m",risks(r))

if __name__=="__main__":unittest.main()
