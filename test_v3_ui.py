"""Streamlit smoke; raw fixture computed by V3, no network or private data."""
import unittest
import time
from datetime import datetime,timedelta
from dataclasses import replace
from unittest.mock import patch
from pathlib import Path
from streamlit.testing.v1 import AppTest
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,VERSION,V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION
from test_v32 import add_members
from raw_source import unpack
from batch_forecast import StationForecast
from test_raw_independence import base_raw,record,TZ,SITE
from meteorology import convert_forecast_wind,generate_synoptic_outlook
from ui.charts_tables import format_visibility_m,render_rp5_horizontal_table
from ui.v3_charts import charts

class DashboardSmoke(unittest.TestCase):
    def setUp(self):
        # AppTest sessions share global Streamlit caches; each patched batch
        # fixture must start independently rather than inherit the prior site.
        import streamlit as st
        st.cache_resource.clear()
        st.cache_data.clear()

    def wait_network(self,app):
        # Comparison intentionally returns before its background jobs finish.
        deadline=time.monotonic()+5
        while not any(x.value.startswith("DATA · ") for x in app.caption) and time.monotonic()<deadline:
            time.sleep(.05)
            app.run()
        self.assertFalse(app.exception,str(app.exception))
        self.assertTrue(any(x.value.startswith("DATA · ") for x in app.caption))

    def test_pages(self):
        now=datetime.now(TZ).replace(minute=0,second=0,microsecond=0)
        raw=base_raw()
        raw["best_match"]["hourly"]["time"]=[(now+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(3)]
        if VERSION in (V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION):add_members(raw,4000,12000)
        run=replace(unpack(record(raw)),captured_at=now-timedelta(minutes=30),cycle=now-timedelta(hours=6))
        forecast,qc=calculate_independent(raw,SITE,cycle=run.cycle)
        batch={s["code"]:StationForecast(n,s,error="No fixture data") for n,s in AIRPORT_DATABASE.items()}
        name=next(n for n,s in AIRPORT_DATABASE.items() if s["code"]=="VVTX")
        batch["VVTX"]=StationForecast(name,SITE,run,tuple(forecast),qc)
        with patch("history_archive.read_remote",return_value=None),patch("forecast_snapshot.read_remote",return_value=None),patch("batch_forecast.compute_batch",return_value=batch),patch("history_store.init_history_db"),patch("history_store.save_forecast_snapshots_once_per_hour"):
            app=AppTest.from_file(str(Path(__file__).with_name("app.py")),default_timeout=30)
            app.query_params["h"]="48"
            app.query_params["fav"]="VVTX,VVNB"
            # Legacy links and sessions that formerly selected ft must migrate.
            app.query_params["cloud"]="ft"
            app.session_state["v3_c"]="ft"
            app.run()
            self.assertFalse(app.exception, str(app.exception))
            self.assertNotIn("fav",app.query_params)
            self.assertTrue(any("DUBAOSANBAY" in x.value for x in app.markdown))
            self.assertFalse(any("ưu tiên" in x.label.lower() for x in app.expander))
            self.assertIn(app.query_params["h"],("240",["240"]))
            self.assertEqual(app.radio(key="v3_nav").options,["Hình thế","Dự báo giờ","Biểu đồ","So sánh sân bay"])
            self.assertEqual(app.radio(key="v3_nav").value,"Hình thế")
            self.assertIn(app.query_params["cloud"],("m",["m"]))
            self.assertTrue(any("Độ cao mây: m" in x.value for x in app.caption))
            self.assertFalse(any(sb.key=="v3_c" for sb in app.selectbox))
            self.assertEqual(app.selectbox(key="v3_w").value,"m/s")
            self.assertFalse(any("Móng Cái" in x for x in app.selectbox(key="v3_site").options))
            for page in ("So sánh sân bay","Dự báo giờ","Biểu đồ","Hình thế"):
                app.radio(key="v3_nav").set_value(page).run()
                self.assertFalse(app.exception,f"{page}: {app.exception}")
                if page=="So sánh sân bay":
                    self.wait_network(app)
                    self.assertFalse(any("Sân bay ưu tiên" in sb.options for sb in app.selectbox))
                    self.assertEqual(app.selectbox(key="network_hour").value,now.hour)
                    self.assertTrue(any("1/45 điểm hiển thị có dữ liệu đúng giờ" in x.value for x in app.caption))
                    table=" ".join(x.value for x in app.markdown if "network-scroll" in x.value)
                    self.assertIn('<th scope="row">Thổ Chu</th>',table)
                    self.assertIn('<th scope="row">Thọ Xuân</th>',table)
                    self.assertNotIn("Quy hoạch · điểm khí tượng đảo",table)
                    self.assertIn("Chân mây (m)",table)
                    self.assertIn("Đỉnh mây (m)",table)
                    self.assertNotIn("Chân mây (ft)",table)
                    self.assertNotIn("Đỉnh mây (ft)",table)
                    app.selectbox(key="network_day").set_value(now.date()+timedelta(days=7)).run()
                    self.assertFalse(app.exception,str(app.exception))
                    self.assertTrue(any("0/45 điểm hiển thị có dữ liệu đúng giờ" in x.value for x in app.caption))
                    app.radio(key="network_choice_mode").set_value("Chọn riêng").run()
                    self.assertFalse(app.exception,str(app.exception))
                    app.multiselect(key="network_chosen").set_value(["VVTX","VVDB","X-TRUONGSA"]).run()
                    self.assertFalse(app.exception,str(app.exception))
                    self.assertTrue(any("0/3 điểm hiển thị" in x.value for x in app.caption))
                    self.assertIn(app.query_params["compare"],("VVTX,VVDB,X-TRUONGSA",["VVTX,VVDB,X-TRUONGSA"]))
                if page=="Dự báo giờ":
                    self.assertTrue(any("24 giờ có dữ liệu" in x.value for x in app.caption))
                    self.assertTrue(any(len(t.value)==24 for t in app.dataframe))
                    self.assertEqual(app.selectbox(key="v3_table_day").value,"Tất cả ngày")
                    table=" ".join(x.value for x in app.markdown if "rp5-container" in x.value)
                    self.assertIn('Chân mây <span class="rp5-unit">(m)</span>',table)
                    self.assertIn('Đỉnh mây <span class="rp5-unit">(m)</span>',table)
                    self.assertNotIn('class="rp5-unit">(ft)</span>',table)
                    app.selectbox(key="v3_table_group").set_value("Mây, Tầm nhìn & Gió").run()
                    self.assertFalse(app.exception,str(app.exception))
    def test_metric_display(self):
        raw=base_raw()
        if VERSION in (V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION):add_members(raw,4000,12000)
        rows,_=calculate_independent(raw,SITE)
        self.assertTrue(rows)
        r=replace(convert_forecast_wind(rows[0],"ms"),visibility_m=875.0,
                  visibility_raw=4600.0,wind_speed_10m=4.5,estimated_cloud_base_ft=500)
        self.assertEqual(format_visibility_m(875.0),"875")
        self.assertEqual(format_visibility_m(12500.0),"12 500")
        self.assertEqual(format_visibility_m(None),"—")
        table=render_rp5_horizontal_table([r],"m/s","m",selected_day="01/01")
        self.assertIn('Tầm nhìn <span class="rp5-unit">(m)</span>',table)
        self.assertIn('Tầm nhìn<small>m</small>',table)
        self.assertIn('>875</',table)
        self.assertIn('>4 600</td>',table)
        chart=charts([r],"m/s","m")
        self.assertEqual(chart[0].layout.yaxis.title.text,"m")
        self.assertEqual(chart[0].data[0].y[0],4600)
        self.assertEqual(chart[0].data[1].y[0],875)
        self.assertEqual([shape.y0 for shape in chart[0].layout.shapes],[1000,3000])
        self.assertEqual(chart[1].layout.yaxis.title.text,"m")
        self.assertIn("152 m",[a.text for a in chart[1].layout.annotations])
        self.assertEqual(chart[3].layout.yaxis.title.text,"m/s")
        self.assertEqual(chart[3].data[1].y[0],4.5)
        syn=generate_synoptic_outlook([r],lat=SITE["lat"],airport_name="Fixture")
        self.assertIn("875 m",syn)
        self.assertNotIn("0.9 km",syn)

    def test_marine_pages(self):
        now=datetime.now(TZ).replace(minute=0,second=0,microsecond=0)
        site=next(s for s in AIRPORT_DATABASE.values() if s["code"]=="X-PHULAM")
        name=next(n for n,s in AIRPORT_DATABASE.items() if s["code"]=="X-PHULAM")
        raw=base_raw()
        h=raw["best_match"]["hourly"]
        h["time"]=[(now+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(3)]
        h["cloud_cover_high"]=[95]*3;h["cloud_cover_low"]=[25]*3
        if VERSION in (V42_VERSION,V421_VERSION,V43_VERSION,V44_VERSION,V45_VERSION,V46_VERSION,V47_VERSION,V471_VERSION,V472_VERSION,V48_VERSION,V49_VERSION,V491_VERSION,V410_VERSION,V411_VERSION,V412_VERSION):add_members(raw,4000,12000)
        run=replace(unpack(record(raw)),captured_at=now-timedelta(minutes=30),cycle=now-timedelta(hours=6))
        rows,qc=calculate_independent(raw,site,cycle=run.cycle)
        batch={s["code"]:StationForecast(n,s,error="No fixture data") for n,s in AIRPORT_DATABASE.items()}
        batch["X-PHULAM"]=StationForecast(name,site,run,tuple(rows),qc)
        with patch("history_archive.read_remote",return_value=None),patch("forecast_snapshot.read_remote",return_value=None),patch("batch_forecast.compute_batch",return_value=batch),patch("history_store.init_history_db"),patch("history_store.save_forecast_snapshots_once_per_hour"):
            app=AppTest.from_file(str(Path(__file__).with_name("app.py")),default_timeout=30)
            app.query_params["site"]="X-PHULAM"
            app.run()
            self.assertFalse(app.exception,str(app.exception))
            for page in ("Dự báo giờ","Biểu đồ","So sánh sân bay"):
                app.radio(key="v3_nav").set_value(page).run()
                self.assertFalse(app.exception,str(app.exception))
                if page=="So sánh sân bay":self.wait_network(app)
                if page=="Dự báo giờ":
                    self.assertTrue(any("Ci/Cs/Cc" in x.value or "Cs/Ci" in x.value or "tầng cao" in x.value.lower() or "Mây Ci" in x.value for x in app.markdown))
                    self.assertFalse(any("Trần mây (ước lượng)" in x.value for x in app.markdown))
                    self.assertTrue(any("Chân mây" in x.value and "Đỉnh mây" in x.value and "Dạng mây" in x.value for x in app.markdown))

if __name__=="__main__":unittest.main()

