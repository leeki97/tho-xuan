import tempfile,unittest
from unittest.mock import patch
from pathlib import Path
from datetime import timedelta
from dataclasses import replace
from airports import AIRPORT_DATABASE
from site_profiles import REGIMES,display_code
from airport_physics import PROFILES,REVISION
from independent_forecast import calculate_independent as _calculate, V3_VERSION as VERSION
def calculate_independent(*a,**kw):
    kw.setdefault("version",VERSION)
    return _calculate(*a,**kw)
from batch_forecast import compute_batch
from raw_source import RawRepository,fetch_latest_many,SourceError,station_key
from risk_summary import risks,windows,summarize,select_hours
from test_raw_independence import with_ifs,base_raw,record,NOW,CYCLE,SITE,KEY
class V3(unittest.TestCase):
    def test_all_sites(self):
        self.assertEqual(len(REGIMES),45)
        self.assertEqual(set(REGIMES),set(PROFILES))
        self.assertEqual(len(set(REGIMES.values())),45)
        self.assertEqual(display_code("VVPL"),"VVPK")
        for site in AIRPORT_DATABASE.values():
            with self.subTest(code=site["code"]):
                rows,qc=calculate_independent(base_raw(),site,cycle=CYCLE)
                self.assertEqual(qc["valid_hours"],3)
                for r in rows:
                    d=r.physics_diagnostics
                    self.assertEqual(d["version"],VERSION)
                    self.assertEqual(d["site"],site["code"])
                    self.assertLessEqual(d["visibility_low_scenario_m"],r.visibility_m)
                    self.assertGreaterEqual(r.wind_gusts_10m,r.wind_speed_10m)
                    self.assertTrue(.88<=d["wind_factor"]<=1)
                    if r.ceiling_range_ft:
                        self.assertTrue(r.ceiling_range_ft[0]<=r.estimated_ceiling_ft<=r.ceiling_range_ft[1])
    def test_vvtx_residual_and_raw_low(self):
        v2,_=calculate_independent(base_raw(),SITE,version=REVISION)
        v3,_=calculate_independent(base_raw(),SITE)
        for b,r in zip(v2,v3):
            self.assertGreaterEqual(r.visibility_m,b.visibility_m)
            self.assertEqual(r.physics_diagnostics["visibility_low_scenario_m"],b.visibility_m)
            self.assertEqual(r.estimated_ceiling_ft,b.estimated_ceiling_ft)
        raw=base_raw()
        raw["best_match"]["hourly"]["visibility"]=[700,100,2900]
        raw["best_match"]["hourly"]["weather_code"]=[45,48,51]
        v3,_=calculate_independent(raw,SITE)
        for v,r in zip((700,100,2900),v3):self.assertLessEqual(r.visibility_m,v)
    def test_other_sites_optics_unchanged(self):
        for s in AIRPORT_DATABASE.values():
            if s["code"]=="VVTX":continue
            v2,_=calculate_independent(base_raw(),s,version=REVISION)
            v3,_=calculate_independent(base_raw(),s)
            self.assertEqual([r.visibility_m for r in v2],[r.visibility_m for r in v3])
    def test_gap_and_unknown(self):
        rows,_=calculate_independent(base_raw(),SITE)
        bad=[replace(r,visibility_m=700,estimated_ceiling_ft=None,ceiling_range_ft=None,
            ceiling_note="không đủ căn cứ",physics_diagnostics={"visibility_low_scenario_m":700}) for r in rows]
        self.assertEqual(len(windows([bad[0],bad[2]])),2)
        self.assertEqual(len(windows(bad)),1)
        self.assertEqual(summarize(bad)["known_ceiling"],0)
        self.assertIn("Có thể che khuất bầu trời",risks(replace(bad[0],ceiling_note="nguy cơ che khuất mặt đất; không suy diễn VV")))
        self.assertEqual(len(select_hours(bad,NOW,2)),2)
    def test_batch_isolation(self):
        with tempfile.TemporaryDirectory() as tmp:
            with patch("batch_forecast.fetch_latest_many",return_value={KEY:record(with_ifs(base_raw()))}):
                batch=compute_batch(object(),NOW,db=Path(tmp)/"data.sqlite")
                self.assertEqual(len(batch),45)
                self.assertEqual(sum(bool(x.rows) for x in batch.values()),1)
                self.assertTrue(batch["VVTX"].rows)
                self.assertFalse(batch["VVNB"].rows)
            with patch("batch_forecast.fetch_latest_many",side_effect=SourceError("offline")):
                batch=compute_batch(object(),NOW,db=Path(tmp)/"data.sqlite")
                self.assertTrue(batch["VVTX"].run.local)
                self.assertFalse(batch["VVNB"].rows)
    def test_expanded_keys_and_chunks(self):
        self.assertNotIn("VVMC",REGIMES)
        sites=list(AIRPORT_DATABASE.values())
        names=[station_key(s["code"],s) for s in sites]
        self.assertEqual(len(set(names)),45)
        repo=RawRepository("https://example.supabase.co","public")
        with patch("raw_source.requests.get") as get:
            get.return_value.status_code=200
            get.return_value.json.return_value=[]
            self.assertEqual(fetch_latest_many(repo,names),{})
            self.assertEqual(get.call_count,3)
            self.assertEqual([c.kwargs["params"]["limit"] for c in get.call_args_list],[16,16,13])
    def test_public_batch_get(self):
        repo=RawRepository("https://example.supabase.co","public")
        with patch("raw_source.requests.get") as get:
            get.return_value.status_code=200;get.return_value.json.return_value=[record()]
            self.assertEqual(list(fetch_latest_many(repo,[KEY])),[KEY])
            self.assertEqual(get.call_count,1)
            self.assertTrue(get.call_args.args[0].endswith("/tho_xuan_nwp_latest"))
if __name__=="__main__":unittest.main()
