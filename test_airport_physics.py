"""Safety invariants and synthetic scenario tests, no network or observations."""
import copy
import unittest
from datetime import timedelta
from pathlib import Path
import sqlite3
import tempfile
from unittest.mock import patch
from airport_physics import PROFILES, REVISION, solar_sine
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent as _calculate,V381_VERSION
def calculate_independent(*a,**kw):
    kw.setdefault("version",V381_VERSION);return _calculate(*a,**kw)
from test_raw_independence import base_raw, SITE, NOW
from meteorology import parse_local_dt

def scenario(hour=5,**fields):
    d=base_raw()
    h=d["best_match"]["hourly"]
    dt=NOW.replace(hour=hour,minute=0)
    h["time"]=[(dt+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(3)]
    for k,v in fields.items():
        h[k]=list(v) if isinstance(v,(tuple,list)) else [v]*3
    return d

def members(d,**models):
    d["extra"]={"hourly":{"time":d["best_match"]["hourly"]["time"]},
                "hourly_units":{}}
    for m,v in models.items():
        k="visibility_"+m
        d["extra"]["hourly"][k]=v
        d["extra"]["hourly_units"][k]="m"
    return d

class AirportPhysics(unittest.TestCase):
    def test_45_unique_profiles_and_bounded_outputs(self):
        self.assertEqual(set(PROFILES),{s["code"] for s in AIRPORT_DATABASE.values()})
        self.assertEqual(len(set(PROFILES.values())),45)
        d=scenario(3,relative_humidity_2m=98,temperature_2m=[16,15.7,15.4],
                   dew_point_2m=[15.7,15.4,15.1],precipitation=0,rain=0,
                   weather_code=45,cloud_cover=99,cloud_cover_low=97,visibility=4500.)
        outputs=set()
        for site in AIRPORT_DATABASE.values():
            r,q=calculate_independent(copy.deepcopy(d),site)
            self.assertEqual(q["valid_hours"],3)
            self.assertEqual(r[-1].physics_diagnostics["site"],site["code"])
            self.assertTrue(0<=r[-1].visibility_m<=4500)
            outputs.add(r[-1].visibility_m)
        # FG may saturate the visibility response; compare distinct site
        # cloud profiles instead in a moderately humid low cloud case.
        d=scenario(6,cloud_cover=100,cloud_cover_low=95,visibility=8000,
                    relative_humidity_2m=92,temperature_2m=16,dew_point_2m=14.7)
        outputs={calculate_independent(d,s)[0][-1].visibility_m for s in AIRPORT_DATABASE.values()}
        self.assertGreater(len(outputs),8)

    def test_low_raw_threshold_is_never_erased(self):
        d=scenario(10,relative_humidity_2m=55,temperature_2m=22,dew_point_2m=12,
                   visibility=[0,999.9,2999.9],weather_code=0,precipitation=0,rain=0,
                   cloud_cover=0,cloud_cover_low=0)
        members(d,ecmwf_ifs=[24000]*3,gfs_global=[24000]*3)
        rows,_=calculate_independent(d,SITE)
        self.assertEqual(rows[0].visibility_m,0)
        self.assertLess(rows[1].visibility_m,1000)
        self.assertLess(rows[2].visibility_m,3000)

    def test_fog_and_obscuration(self):
        d=scenario(3,visibility=4800.,relative_humidity_2m=99.,
                   temperature_2m=16.,dew_point_2m=15.9,weather_code=45,
                   precipitation=0,rain=0,wind_speed_10m=3.,wind_gusts_10m=4.)
        rows,_=calculate_independent(d,SITE)
        self.assertLess(rows[-1].visibility_m,1000)
        # When NWP fog obscures surface, don't invent vertical visibility.
        d["best_match"]["hourly"]["visibility"]=[500]*3
        rows,_=calculate_independent(d,SITE)
        self.assertIsNone(rows[-1].estimated_ceiling_ft)
        self.assertEqual(rows[-1].ceiling_risk,"che khuất")

    def test_drizzle_drying_not_forced_to_fog(self):
        d=scenario(6,visibility=[4800,6500,8680],relative_humidity_2m=[89,86,84],
                   temperature_2m=[15,15.4,15.7],dew_point_2m=[13.2,13.1,12.9],
                   precipitation=[.3,.2,.1],rain=[.3,.2,.1],
                   wind_speed_10m=16.,wind_gusts_10m=27.)
        members(d,ecmwf_ifs=[4800,6500,8680],gfs_global=[24000]*3)
        r,_=calculate_independent(d,SITE)
        self.assertGreaterEqual(r[1].visibility_m,6000)
        self.assertGreaterEqual(r[2].visibility_m,8500)
        self.assertTrue(r[2].physics_diagnostics["drying"])
        self.assertLessEqual(r[2].visibility_m,8680*1.3)

    def test_no_single_member_boost_or_wrong_unit(self):
        d=scenario(8,visibility=[7000,7500,8000],relative_humidity_2m=[85,80,75],
                   temperature_2m=[17,18,19],dew_point_2m=14,precipitation=0,rain=0,weather_code=3)
        members(d,gfs_global=[24000]*3)
        r,_=calculate_independent(d,SITE)
        self.assertLessEqual(r[-1].visibility_m,8000)
        members(d,ecmwf_ifs=[24000]*3,gfs_global=[24000]*3)
        d["extra"]["hourly_units"]["visibility_gfs_global"]="km"
        r,_=calculate_independent(d,SITE)
        self.assertLessEqual(r[-1].visibility_m,8000)

    def test_gap_terminates_trend(self):
        d=scenario(8,visibility=8000,relative_humidity_2m=[85,80,75],
                   temperature_2m=[17,18,19],dew_point_2m=14,precipitation=0,rain=0,weather_code=3)
        members(d,ecmwf_ifs=[24000]*3,gfs_global=[24000]*3)
        d["best_match"]["hourly"]["cape"][1]=None
        r,q=calculate_independent(d,SITE)
        self.assertEqual(q["skipped_hours"],1)
        self.assertFalse(r[-1].physics_diagnostics["drying"])
        self.assertLessEqual(r[-1].visibility_m,8000)

    def test_ceiling_not_equal_base_and_bounds_valid(self):
        d=scenario(4,cloud_cover=100,cloud_cover_low=95,relative_humidity_2m=94,
                   temperature_2m=16,dew_point_2m=15.1,weather_code=3)
        r,_=calculate_independent(d,SITE);f=r[-1]
        self.assertGreater(f.estimated_ceiling_ft,f.estimated_cloud_base_ft)
        lo,hi=f.ceiling_range_ft
        self.assertLessEqual(lo,f.estimated_ceiling_ft)
        self.assertLessEqual(f.estimated_ceiling_ft,hi)
        if f.estimated_cloud_top_ft is not None:
            self.assertLessEqual(hi,f.estimated_cloud_top_ft)
        else:
            top_band=f.physics_diagnostics["cloud_top_band_ft"]
            self.assertIsNotNone(top_band)
            self.assertGreaterEqual(top_band[0],f.estimated_ceiling_ft)
            if top_band[1] is not None:self.assertLessEqual(hi,top_band[1])
        self.assertIn("dưới",f.ceiling_risk)
        d["best_match"]["hourly"]["cloud_cover"]=[0]*3
        d["best_match"]["hourly"]["cloud_cover_low"]=[0]*3
        r,_=calculate_independent(d,SITE)
        self.assertIsNone(r[-1].estimated_cloud_base_ft)
        self.assertIsNone(r[-1].ceiling_range_ft)

    def test_solar_local_lat_lon(self):
        self.assertLess(solar_sine(NOW.replace(hour=2),SITE["lat"],SITE["lon"]),0)
        self.assertGreater(solar_sine(NOW.replace(hour=12),SITE["lat"],SITE["lon"]),0)

    def test_history_no_post_target_snapshot(self):
        from history_store import init_history_db, save_forecast_snapshots_once_per_hour
        d=scenario(5)
        rows,_=calculate_independent(d,SITE)
        capture=parse_local_dt(rows[0].forecast_time)+timedelta(minutes=30)
        with tempfile.TemporaryDirectory() as temp, patch("history_store.st.session_state", {}):
            db=str(Path(temp)/"history.db")
            init_history_db(db)
            save_forecast_snapshots_once_per_hour(rows,"VVTX","kmh",capture,db_path=db)
            with sqlite3.connect(db) as conn:
                self.assertEqual(conn.execute("select count(*) from forecast_snapshots").fetchone()[0],2)
                self.assertEqual(conn.execute("select count(*) from forecast_snapshots where target_epoch<captured_epoch").fetchone()[0],0)

    def test_heavy_rain_does_not_double_count_fog(self):
        d=scenario(4,visibility=4200,relative_humidity_2m=99,temperature_2m=17,
                   dew_point_2m=16.9,precipitation=3,rain=3,weather_code=63)
        r,_=calculate_independent(d,SITE)
        self.assertEqual(r[-1].physics_diagnostics["residual_extinction_m_inv"],0)
        self.assertEqual(r[-1].visibility_m,4200)

if __name__=="__main__":unittest.main()

