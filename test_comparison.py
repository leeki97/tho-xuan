import unittest
from datetime import timedelta
from dataclasses import replace
from comparison import *
from independent_forecast import calculate_independent
from test_v32 import add_members
from test_raw_independence import base_raw,NOW,SITE
from meteorology import convert_forecast_wind

class HourlyComparison(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows,_=calculate_independent(add_members(base_raw(),4000,12000),SITE)
    def test_slots_and_exact_match(self):
        slots=forecast_slots(NOW)
        self.assertEqual(len(slots),240)
        self.assertEqual(len(set(slots)),240)
        self.assertEqual(slots[-1]-slots[0],timedelta(hours=239))
        self.assertIs(exact_at(self.rows,slots[0]),self.rows[0])
        self.assertIsNone(exact_at([self.rows[0],self.rows[2]],slots[1]))
        self.assertIsNone(exact_at(self.rows,slots[-1]))
    def test_boundaries(self):
        for v,l in [(None,-1),(5000,0),(4999,1),(3000,1),(2999,2),(1000,2),(999,3)]:
            self.assertEqual(visibility_level(v),l)
        for v,l in [(None,-1),(2000,0),(1000,1),(500,2),(499,3)]:
            self.assertEqual(base_level(v),l)
        for v,l in [(4.9,0),(5,1),(10,2),(15,3)]:
            self.assertEqual(wind_level(v),l)
        for v,l in [(0,0),(1,1),(5,2),(15,3)]:
            self.assertEqual(rain_level(v),l)
        for v,l in [(20,0),(5,1),(0,2),(-5,3),(35,1),(38,2),(40,3)]:
            self.assertEqual(temp_level(v),l)
    def test_unit_invariant(self):
        r=replace(self.rows[0],wind_speed_10m=36,wind_gusts_10m=46.8,wind_unit="kmh")
        a,lev_a=screen(r,"km/h","ft")
        b,lev_b=screen(convert_forecast_wind(r,"ms"),"m/s","m")
        self.assertEqual(list(lev_a.values()),list(lev_b.values()))
        self.assertEqual(a["Gió (km/h)"],36)
        self.assertEqual(b["Gió (m/s)"],10)
        self.assertEqual(lev_b["Gió (m/s)"],2)
    def test_readable_names_and_height_display(self):
        from cloud_display import readable_cloud_hint
        self.assertEqual(readable_cloud_hint("Cu fra/St?",492),
                         "Mây Cu fra/St")
        self.assertEqual(readable_cloud_hint("Cu med/con? · As/Ac? · Ci/Cs/Cc?"),
                         "Mây Cu med/con+As/Ac+Ci/Cs/Cc")
        for code in ("Ci","Cc","Cs","Ac","As","Ns","Sc","St","Cu","Cb","Cu fra","Cu hum","Cu med","Cu con"):
            text=readable_cloud_hint(code+"?")
            self.assertEqual("Mây "+code,text)
            self.assertNotIn("?",text)
        self.assertEqual(readable_cloud_hint("Cu? · As/Ac? · Cs/Ci?"),"Mây Cu+As/Ac+Cs/Ci")
        self.assertEqual(readable_cloud_hint("Mây thấp dày?"),"Mây thấp dày")
        self.assertEqual(readable_cloud_hint("Quang mây"),"Quang mây")
        self.assertEqual(readable_cloud_hint("Mây chưa rõ tầng · Chưa rõ tầng mưa"),
                         "Mây chưa rõ tầng + Chưa rõ tầng mưa")
        r=replace(self.rows[0],estimated_cloud_base_ft=492,estimated_cloud_top_ft=8590,
                  estimated_ceiling_ft=600,cloud_type_hint="Cu fra/St?")
        values,levels=screen(r,cloud_unit="m")
        self.assertEqual(values["Chân mây (m)"],150)
        self.assertEqual(values["Đỉnh mây (m)"],2618)
        self.assertEqual(values["Dạng mây"],readable_cloud_hint(r.cloud_type_hint,492))
        self.assertEqual(list(values),list(levels))
        self.assertFalse(any("Trần" in k for k in values))
        self.assertEqual(r.cloud_type_hint,"Cu fra/St?")
        self.assertEqual(r.estimated_ceiling_ft,600)
    def test_compact_cloud_values(self):
        from cloud_display import cloud_height_label, cloud_height_detail, compact_cloud_cell
        d={"cloud_base_band_ft":[0,9900],"cloud_top_band_ft":[0,9900],
           "cloud_base_band_note":"Dải tầng thấp; chưa rõ chân",
           "cloud_top_band_note":"Dải tầng thấp; chưa rõ đỉnh"}
        r=replace(self.rows[0],estimated_cloud_base_ft=None,estimated_cloud_top_ft=None,physics_diagnostics=d)
        vals,levels=screen(r)
        self.assertEqual(vals["Chân mây (m)"],"0–3100 m")
        self.assertEqual(vals["Đỉnh mây (m)"],"0–3100 m")
        self.assertEqual(levels["Chân mây (m)"],-1)
        self.assertEqual(screen(r,cloud_unit="ft")[0]["Đỉnh mây (ft)"],"0–9900 ft")
        self.assertEqual(cloud_height_detail(d,"base"),d["cloud_base_band_note"])
        self.assertEqual(cloud_height_label(492,d,"base"),"150 m")
        self.assertEqual(cloud_height_label(None,{},"top"),"—")
        self.assertEqual(cloud_height_label(None,{"marine_low_top_ft":492},"top"),"—")
        self.assertIn("~150 m",cloud_height_detail({"marine_low_top_ft":492},"top"))
        self.assertEqual(compact_cloud_cell("0–3 000 m (dải)"),"0–3000 m")
        self.assertEqual(compact_cloud_cell("≥7 900 m · Tầng cao; chưa rõ đỉnh"),"≥7900 m")
        self.assertEqual(compact_cloud_cell("Lớp thấp ~4600 ft; 9 800–26 300 ft · Tầng trung; chưa rõ đỉnh"),"9800–26300 ft")
        self.assertEqual(compact_cloud_cell("~150 m (lớp thấp)"),"—")
        self.assertEqual(compact_cloud_cell(7900),"7900")
    def test_no_data_and_cloud_top(self):
        values,levels=screen(None)
        self.assertTrue(all(v is None for v in values.values()))
        self.assertTrue(all(v==-1 for v in levels.values()))
        r=replace(self.rows[0],estimated_cloud_top_ft=35000,thunder_probability=0,weather_code=0)
        self.assertEqual(cloud_top_level(r),-1)
        self.assertEqual(cloud_top_level(replace(r,weather_code=95)),3)
    def test_sky_and_cloud_agreement(self):
        row=replace(self.rows[0],weather_code=0,cloud_type_hint="St?",cloud_cover=25,
                    cloud_cover_low=25,cloud_cover_mid=0,cloud_cover_high=0,
                    rain=0,precipitation=0,showers=0,drizzle_risk=False,
                    thunder_probability=0,pop_calibrated=0)
        self.assertEqual(phenomenon(row),("Ít mây",0))
        self.assertEqual(screen(row)[0]["Dạng mây"],"Mây St")
        high=replace(row,cloud_cover=80,cloud_cover_low=0,cloud_cover_high=80,cloud_type_hint="Cs/Ci?")
        self.assertEqual(phenomenon(high),("Nhiều mây",0))
        clear=replace(row,cloud_cover=0,cloud_cover_low=0,cloud_type_hint="Quang mây",
                      estimated_cloud_base_ft=None,estimated_cloud_top_ft=None)
        self.assertEqual(phenomenon(clear),("Quang mây",0))
        self.assertEqual(phenomenon(replace(row,weather_code=51)),("Mưa phùn",max(1,visibility_level(row.visibility_m))))
    def test_drizzle_and_thunder(self):
        r=replace(self.rows[0],weather_code=51,visibility_m=10000,thunder_probability=0,precipitation=.1,rain=.1,showers=0)
        self.assertEqual(phenomenon(r),("Mưa phùn",1))
        self.assertEqual(visibility_level(r.visibility_m),0)
        self.assertEqual(phenomenon(replace(r,weather_code=95))[1],3)
        self.assertEqual(thunder_level(5,95),3)
    def test_windows_gaps_and_no_ceiling(self):
        rows=[replace(r,visibility_m=900,estimated_cloud_base_ft=300,estimated_ceiling_ft=50,
            physics_diagnostics={"visibility_low_scenario_m":900}) for r in self.rows]
        flags=basic_cloud_vis_windows(rows)
        self.assertEqual(len(flags),2)
        self.assertTrue(all("Trần" not in f[0] for f in flags))
        self.assertEqual(len(basic_cloud_vis_windows([rows[0],rows[2]])),4)
if __name__=="__main__":unittest.main()

