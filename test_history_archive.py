"""Rolling network history: no private data, no future leakage, versioned rows."""
import gzip, json, unittest
from datetime import timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from unittest.mock import patch
import history_archive as ha
from raw_source import unpack
from independent_forecast import calculate_independent
from test_v32 import add_members
from forecast_snapshot import encode_row,parse_snapshot
from test_raw_independence import NOW,CYCLE,CAPTURE,SITE,base_raw,record

class NetworkHistory(unittest.TestCase):
    def setUp(self):
        self.rows,_=calculate_independent(add_members(base_raw(),4000,12000),SITE,cycle=CYCLE)
        self.run=unpack(record())
        self.cut=ha.anchor(NOW)
    def snapshot(self,version="dubaosanbay-physics-v3.8",published=None):
        published=published or self.cut-timedelta(hours=25)
        by={ha.stamp(self.cut-timedelta(hours=i)):encode_row(self.rows[-1]) for i in range(1,25)}
        return {"schema":1,"version":version,"fingerprint":"old",
                "generated_at":ha.stamp(published-timedelta(minutes=1)),
                "sites":{c:{"captured":ha.stamp(published-timedelta(minutes=10)),
                    "cycle":ha.stamp(published-timedelta(hours=6)),
                    "core_captured":ha.stamp(published-timedelta(minutes=10)),"hours":by} for c in ha.CODES}}
    def test_public_seed_every_site_immediately(self):
        a=ha.empty_archive(NOW); snap=self.snapshot()
        packed=gzip.compress(json.dumps(snap).encode())
        snap=parse_snapshot(packed,historical=True)
        with self.assertRaises(ValueError):parse_snapshot(packed)
        n=ha.compact_seed(a,snap,self.cut-timedelta(hours=25),NOW)
        self.assertEqual(n,45*24)
        for code in ha.CODES:
            rows=ha.view_table(a,code,NOW,"m/s","m")
            self.assertEqual(len(rows),24)
            self.assertTrue(all(r["Nguồn lịch sử"]=="Bảng đã công bố" for r in rows))
            self.assertEqual(rows[0]["Tầm nhìn (m)"],round(self.rows[-1].visibility_m))
            self.assertIn("Chân mây (m)",rows[0])
        self.assertNotEqual(ha.view_table(a,"VVCA",NOW,"m/s","m")[0]["Giờ địa phương"][:5],
                            ha.view_table(a,"VVCA",NOW,"m/s","m")[-1]["Giờ địa phương"][:5])
        with TemporaryDirectory() as d:
            f=Path(d)/ha.FILENAME;ha.save_archive(f,a,NOW)
            self.assertEqual(len(ha.view_entries(ha.read_file(f),"VVCA",NOW)),24)
    def test_no_future_or_posthour_publication(self):
        a=ha.empty_archive(NOW)
        self.assertEqual(ha.compact_seed(a,self.snapshot(published=NOW+timedelta(hours=1)),NOW+timedelta(hours=1),NOW),0)
        n=ha.compact_seed(a,self.snapshot(published=self.cut-timedelta(hours=5)),self.cut-timedelta(hours=5),NOW)
        self.assertEqual(n,45*5)
        self.assertEqual(len(ha.view_entries(a,"VVCA",NOW)),5)
        missing=ha.view_table(a,"VVCA",NOW,"m/s","m")[0]
        self.assertIsNone(missing["Tầm nhìn (m)"])
    def test_record_all_sites_without_web_session(self):
        a=ha.empty_archive(NOW)
        for code in ha.CODES:
            self.assertEqual(ha.merge_run(a,code,self.run,self.rows,NOW),2)
        later=NOW+timedelta(hours=3)
        for code in ha.CODES:
            self.assertEqual(len(ha.view_entries(a,code,later)),2)
            restored=ha.past_rows(a,code,later,"ms")
            self.assertEqual(len(restored),2)
            self.assertEqual(restored[-1].visibility_m,self.rows[-1].visibility_m)
            self.assertEqual(restored[0].physics_diagnostics["history_kind"],"recorded")
        self.assertEqual(ha.merge_run(a,"VVCA",replace(self.run,local=True),self.rows,NOW),0)
        self.assertEqual(ha.merge_run(a,"VVCA",self.run,self.rows,later),0)
    def test_prior_public_snapshot_not_overwrite_recorded(self):
        a=ha.empty_archive(NOW)
        ha.merge_run(a,"VVCA",self.run,self.rows,NOW)
        later=NOW+timedelta(hours=3)
        t=ha.anchor(NOW)+timedelta(hours=1)
        before=a["sites"]["VVCA"][ha.stamp(t)]
        snap=self.snapshot()
        snap["sites"]["VVCA"]["hours"]={ha.stamp(t):encode_row(self.rows[-1])}
        ha.compact_seed(a,snap,self.cut-timedelta(hours=25),later)
        self.assertEqual(a["sites"]["VVCA"][ha.stamp(t)],before)
    def test_current_time_match_and_provenance(self):
        later=NOW+timedelta(hours=3)
        a=ha.empty_archive(later)
        ha.compact_seed(a,self.snapshot(),self.cut-timedelta(hours=25),later)
        run=replace(self.run,captured_at=later-timedelta(minutes=15))
        rows=ha.view_table(a,"VVCA",later,"m/s","m",current_rows=self.rows,current_run=run)
        self.assertEqual(sum(r["Nguồn lịch sử"]=="Tính lại từ DATA hiện tại" for r in rows),3)
        self.assertEqual(rows[-1]["Tầm nhìn gốc (m)"],self.rows[-1].visibility_raw)
        self.assertEqual(rows[-1]["Giờ địa phương"],"24/12 22:00")
        self.assertTrue(any(r["Nguồn lịch sử"]=="Bảng đã công bố" for r in rows))
        self.assertTrue(all(r["Nguồn lịch sử"]!="Tính lại từ DATA hiện tại" for r in
                            ha.view_table(a,"VVCA",later,"m/s","m",current_rows=self.rows,current_run=replace(run,captured_at=later+timedelta(hours=1)))))
    def test_public_api_fallback_after_cdn_miss(self):
        import base64
        from unittest.mock import Mock
        a=ha.empty_archive(NOW)
        ha.compact_seed(a,self.snapshot(),self.cut-timedelta(hours=25),NOW)
        with TemporaryDirectory() as d:
            path=Path(d)/ha.FILENAME;ha.save_archive(path,a,NOW)
            raw=Mock(status_code=404)
            api=Mock(status_code=200);api.json.return_value={"encoding":"base64","content":base64.b64encode(path.read_bytes()).decode()}
            with patch("history_archive.requests.get",side_effect=[raw,api]) as fetch:
                got=ha.read_remote()
                self.assertEqual(len(ha.view_entries(got,"VVCA",NOW)),24)
                self.assertEqual(fetch.call_count,2)
    def test_initial_public_seed(self):
        a=ha.read_seed()
        self.assertIsNotNone(a)
        when=ha.utc(a["generated_at"])
        self.assertTrue(all(len(ha.view_entries(a,c,when))==24 for c in ha.CODES))
        self.assertFalse(ha.view_entries(a,"VVCA",when+timedelta(days=5)))
    def test_raw_coverage_counts_exact_hours_only(self):
        from types import SimpleNamespace
        from datetime import timezone
        cut=ha.anchor(NOW)
        t=[(cut-timedelta(hours=i)).astimezone(timezone(timedelta(hours=7))).isoformat() for i in range(1,25)]
        t.extend([t[0],cut.isoformat(),"bad"])
        self.assertEqual(ha.raw_axis_coverage(SimpleNamespace(inputs={"best_match":{"hourly":{"time":t}}}),NOW),24)
        self.assertEqual(ha.raw_axis_coverage(None,NOW),0)
    def test_bad_archive_rejected(self):
        a=ha.empty_archive(NOW);ha.merge_run(a,"VVCA",self.run,self.rows,NOW)
        e=next(iter(a["sites"]["VVCA"].values()))
        e["calculated"]=ha.stamp(NOW+timedelta(days=1))
        import base64
        blob=base64.b64encode(gzip.compress(json.dumps(a).encode()))
        with self.assertRaises(ValueError):ha.parse_archive(blob)

if __name__=="__main__":unittest.main()
