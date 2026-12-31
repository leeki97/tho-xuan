import base64,json,zlib,tempfile,unittest
from datetime import datetime,timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent as _calculate,clean_inputs,FIELDS,V38_VERSION as VERSION
def calculate_independent(*args,version=VERSION,**kw):return _calculate(*args,version=version,**kw)
from raw_source import RawRepository,SourceError,resolve_raw,station_key,unpack

TZ=ZoneInfo("Asia/Ho_Chi_Minh")
NOW=datetime(2026,12,24,20,39,tzinfo=TZ)
CYCLE=datetime(2026,12,24,13,tzinfo=TZ)
CAPTURE=NOW-timedelta(minutes=9)
SITE=next(s for s in AIRPORT_DATABASE.values() if s["code"]=="VVTX")
KEY=station_key("VVTX",SITE)

def base_raw():
    values=dict(temperature_2m=16.,dew_point_2m=15.,relative_humidity_2m=95.,
        relative_humidity_850hPa=90.,relative_humidity_700hPa=75.,
        vertical_velocity_700hPa=.01,precipitation_probability=40.,
        precipitation=.02,rain=.02,showers=0.,weather_code=51,
        cloud_cover=99.,cloud_cover_low=95.,cloud_cover_mid=0.,cloud_cover_high=0.,
        visibility=4000.,surface_pressure=1018.,cape=0.,
        wind_speed_10m=4.,wind_direction_10m=60.,wind_gusts_10m=6.)
    assert set(values)==set(FIELDS)
    times=[(NOW.replace(minute=0)+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(3)]
    return {"best_match":{"hourly":{"time":times,**{k:[v]*3 for k,v in values.items()}},
                         "hourly_units":{"time":"iso8601",**{k:u[0] for k,u in FIELDS.items()}}},
            "_model_cycles":{"ecmwf_ifs":CYCLE.isoformat()}}

def with_ifs(d):
    h=d["best_match"]["hourly"]
    d["extra"]={"hourly":{"time":list(h["time"]),"visibility_ecmwf_ifs":list(h["visibility"])},
                "hourly_units":{"visibility_ecmwf_ifs":"m"}}
    return d

def record(raw=None):
    return {"name":KEY,"cycle":CYCLE.isoformat(),"captured":CAPTURE.isoformat(),
            "body":base64.b64encode(zlib.compress(json.dumps(raw or base_raw()).encode())).decode()}

class RawIndependent(unittest.TestCase):
    def test_all_fields(self):
        rows,qc=calculate_independent(base_raw(),SITE,cycle=CYCLE)
        self.assertEqual(qc["valid_hours"],3)
        for r in rows:
            self.assertEqual(r.visibility_raw,4000.)
            self.assertIn(VERSION,r.mos_values)
            self.assertNotIn("fog-physics-v2",r.mos_values)
            self.assertTrue(r.vis_source.startswith(("DUBAOSANBAY","DATA gốc")))
    def test_missing_not_manufactured(self):
        d=base_raw();d["best_match"]["hourly"]["visibility"][1]=None
        rows,qc=calculate_independent(d,SITE)
        self.assertEqual(qc["skipped_hours"],1)
        self.assertEqual(len(rows),2)
    def test_exact_hour_source_fallback(self):
        d=base_raw();h=d["best_match"]["hourly"]
        h["visibility"][1]=None
        d["extra"]={"hourly":{"time":h["time"],"visibility_gfs_global":[None,2800,None]},
                    "hourly_units":{"visibility_gfs_global":"m"}}
        rows,qc=calculate_independent(d,SITE)
        self.assertEqual(rows[1].visibility_raw,2800)
        self.assertEqual(qc["fallback_fields"],{"gfs_global":1})
        d["extra"]["hourly_units"]["visibility_gfs_global"]="km"
        self.assertEqual(calculate_independent(d,SITE)[1]["skipped_hours"],1)
    def test_extreme_and_no_false_cloud(self):
        d=base_raw();h=d["best_match"]["hourly"]
        h["visibility"][0]=10
        for key in ("cloud_cover","cloud_cover_low","cloud_cover_mid","cloud_cover_high"):h[key][0]=0
        rows,_=calculate_independent(d,SITE)
        self.assertLessEqual(rows[0].visibility_m,10)
        self.assertIsNone(rows[0].estimated_cloud_base_ft)
    def test_only_raw_fallback(self):
        with tempfile.TemporaryDirectory() as temp:
            db=Path(temp)/"raw.sqlite"
            r=resolve_raw(KEY,NOW,lambda _:record(),db)
            self.assertFalse(r.local)
            def fail(_):raise SourceError("test offline")
            old=resolve_raw(KEY,NOW,fail,db)
            self.assertTrue(old.local)
            self.assertEqual(old.body_hash,r.body_hash)
            with self.assertRaises(SourceError):
                resolve_raw(KEY,NOW,fail,Path(temp)/"empty.sqlite")
        fake=record();fake["body"]=base64.b64encode(zlib.compress(json.dumps([{"visibility_m":1}]).encode())).decode()
        with self.assertRaises(SourceError):unpack(fake)
    def test_raw_endpoints_are_get_only(self):
        for private,endpoint in ((False,"tho_xuan_nwp_latest"),(True,"sanbay_raw_runs")):
            repo=RawRepository("https://example.supabase.co","public-test",private=private)
            with patch("raw_source.requests.get") as get:
                get.return_value.status_code=200;get.return_value.json.return_value=[record()]
                self.assertEqual(repo.latest(KEY)["name"],KEY)
                self.assertTrue(get.call_args.args[0].endswith("/rest/v1/"+endpoint))
    def test_app_has_no_product_reader(self):
        s=Path(__file__).with_name("app.py").read_text()+Path(__file__).with_name("batch_forecast.py").read_text()
        self.assertIn("calculate_independent(run.inputs",s)
        self.assertNotIn("from central import",s)
        self.assertNotIn("adjust_visibility(run.data",s)
        self.assertNotIn("get_processed_airport_forecasts(",s)
        from history_store import DB_PATH
        self.assertEqual(DB_PATH,"tho_xuan_raw_history_v3.db")
if __name__=="__main__":unittest.main()




class ProfileRevisionTest(unittest.TestCase):
    def test_core_age_is_not_renewed_when_profile_is_published(self):
        from raw_source import RawRun,TZ,core_capture
        from datetime import datetime,timedelta
        now=datetime.now(TZ)
        prior=now-timedelta(hours=4)
        cycle=now-timedelta(hours=6)
        mark={"published_at":now.isoformat(),"core_captured_at":prior.isoformat()}
        raw={"best_match":{},"cloud_profile_revision_v36":mark}
        run=RawRun(raw,now,cycle,"hash")
        self.assertEqual(run.core_captured_at,prior)
        # Simulate an in-memory Streamlit cache from the previous class.
        from types import SimpleNamespace
        cached=SimpleNamespace(inputs=raw,captured_at=now,cycle=cycle)
        self.assertEqual(core_capture(cached),prior)
        # A subsequent core refresh can carry old metadata; ignore the stale marker.
        refreshed=RawRun(raw,now+timedelta(minutes=5),cycle,"new")
        self.assertEqual(refreshed.core_captured_at,refreshed.captured_at)
        bad=RawRun({"cloud_profile_revision_v36":{**mark,"core_captured_at":(now+timedelta(hours=1)).isoformat()}},now,cycle,"bad")
        self.assertEqual(bad.core_captured_at,now)
