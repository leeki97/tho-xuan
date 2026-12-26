"""Streamlit smoke; raw fixture computed by V3, no network or private data."""
import unittest
from datetime import datetime,timedelta
from dataclasses import replace
from unittest.mock import patch
from pathlib import Path
from streamlit.testing.v1 import AppTest
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent
from raw_source import unpack
from batch_forecast import StationForecast
from test_raw_independence import base_raw,record,TZ,SITE

class DashboardSmoke(unittest.TestCase):
    def test_pages(self):
        now=datetime.now(TZ).replace(minute=0,second=0,microsecond=0)
        raw=base_raw()
        raw["best_match"]["hourly"]["time"]=[(now+timedelta(hours=i)).strftime("%Y-%m-%dT%H:%M") for i in range(3)]
        run=replace(unpack(record(raw)),captured_at=now-timedelta(minutes=30),cycle=now-timedelta(hours=6))
        forecast,qc=calculate_independent(raw,SITE,cycle=run.cycle)
        batch={s["code"]:StationForecast(n,s,error="No fixture data") for n,s in AIRPORT_DATABASE.items()}
        name=next(n for n,s in AIRPORT_DATABASE.items() if s["code"]=="VVTX")
        batch["VVTX"]=StationForecast(name,SITE,run,tuple(forecast),qc)
        with patch("batch_forecast.compute_batch",return_value=batch),patch("history_store.init_history_db"),patch("history_store.save_forecast_snapshots_once_per_hour"):
            app=AppTest.from_file(str(Path(__file__).with_name("app.py")),default_timeout=30).run()
            self.assertFalse(app.exception, str(app.exception))
            for page in ("22 sân bay","Bảng giờ","Biểu đồ","Hình thế","Chuyên gia","Tổng quan"):
                app.radio(key="v3_nav").set_value(page).run()
                self.assertFalse(app.exception,f"{page}: {app.exception}")
if __name__=="__main__":unittest.main()
