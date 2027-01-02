import unittest
from copy import deepcopy
from datetime import timedelta
from test_v421 import raw,predict
from test_v35 import S
from meteorology import parse_local_dt
from physics_v411 import KEY,VERSION,prepare,adjust,station_key
from physics_v410 import VERSION as OLD
from forecast_snapshot import encode_row,decode_row
from comparison import screen
from cloud_display import compact_cloud_cell


def fixture(hours=6):
    data=raw([0,0,0,0,90,90,0]+[0]*9,cloud_cover_low=90,relative_humidity_850hPa=85)
    base=data["best_match"]
    site=S["VVTX"]
    base.update(latitude=site["lat"],longitude=site["lon"],utc_offset_seconds=25200)
    cycle=parse_local_dt(base["hourly"]["time"][0])
    origin=cycle-timedelta(hours=hours)
    profile=data.pop("cloud_profile_v36")
    profile["fetched_at"]=(origin+timedelta(hours=4)).isoformat()
    data[KEY]=dict(station=station_key("VVTX",site),schema=1,issued=cycle.isoformat(),
                   cycle=origin.isoformat(),attached=cycle.isoformat(),best_match=deepcopy(base),
                   cloud_profile_v36=deepcopy(profile))
    return data,cycle


class Continuity(unittest.TestCase):
    def test_prior_and_native(self):
        data,cycle=fixture()
        original=deepcopy(data)
        old=predict(data,version=OLD)[0]
        r=predict(data,version=VERSION)[0]
        self.assertEqual(data,original)
        self.assertEqual(r.estimated_ceiling_ft,old.estimated_ceiling_ft)
        self.assertEqual(r.visibility_m,old.visibility_m)
        self.assertEqual(r.physics_diagnostics.get("prior_profile_hours"),6)
        self.assertEqual(decode_row(encode_row(r),"m/s","m"),screen(r))
        v,l=screen(r)
        self.assertTrue(compact_cloud_cell(v["Đỉnh mây (m)"]).startswith("↺"))
        self.assertEqual(l["Đỉnh mây (m)"],-1)
        data["cloud_profile_v36"]=data[KEY]["cloud_profile_v36"]
        row=predict(data,version=VERSION)[0]
        self.assertNotIn("prior_profile_hours",row.physics_diagnostics)
        self.assertEqual(row.estimated_cloud_top_ft,predict(data,version=OLD)[0].estimated_cloud_top_ft)

    def test_exclusions(self):
        for h in (18,24):
            data,t=fixture(h)
            r=predict(data,version=VERSION)[0]
            self.assertNotIn("prior_profile_hours",r.physics_diagnostics)
            if h==24:self.assertIsNone(prepare(data,S["VVTX"],t))
        for key,value in [("weather_code",95),("cloud_cover_low",0),("relative_humidity_850hPa",30)]:
            data,t=fixture()
            data["best_match"]["hourly"][key][0]=value
            self.assertNotIn("prior_profile_hours",predict(data,version=VERSION)[0].physics_diagnostics)
        data,t=fixture()
        self.assertIsNone(prepare(data,S["VVNB"],t))
        data[KEY]["best_match"]["hourly"]["time"][0]="2026-12-23T10:00"
        self.assertIsNone(prepare(data,S["VVTX"],t))

    def test_12hour_and_invalid(self):
        data,t=fixture(12)
        self.assertEqual(prepare(data,S["VVTX"],t)[0],12)
        data[KEY]["cloud_profile_v36"]["parts"]=[]
        self.assertNotIn("prior_profile_hours",predict(data,version=VERSION)[0].physics_diagnostics)
