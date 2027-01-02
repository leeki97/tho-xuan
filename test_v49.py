import unittest
from copy import deepcopy
from test_v421 import raw,predict
from physics_v49 import VERSION,persistent_deck,refine,bridge,bridge_base,RAIN,BRIDGE,SPARSE
from forecast_snapshot import encode_row,decode_row
from cloud_display import ceiling_label
from comparison import screen

def wet():
    rows=predict(raw(cloud_cover=100,cloud_cover_low=90,relative_humidity_2m=92,
        temperature_2m=24,dew_point_2m=22.5,relative_humidity_850hPa=98,
        relative_humidity_700hPa=96,precipitation=2,rain=2),version=VERSION)
    for r in rows:
        r.physics_diagnostics['v44_visibility']['icon_gap_c']=1.7
    return rows


class LowDeck(unittest.TestCase):
    def test_deep_wet(self):
        r=wet()[0]
        refine(r,r.physics_diagnostics['field_sources'])
        self.assertEqual(r.ceiling_note,RAIN)
        self.assertTrue(r.estimated_cloud_base_ft<=r.estimated_ceiling_ft<1000)
        self.assertEqual(screen(r)[1]["Trần mây (m)"],-1)

    def test_persistence(self):
        rows=wet()[:3]
        for r in rows:refine(r,r.physics_diagnostics['field_sources'])
        short=deepcopy(rows[:2])
        persistent_deck(short)
        self.assertFalse(any(r.estimated_ceiling_ft for r in short))
        persistent_deck(rows)
        self.assertEqual([bool(r.estimated_ceiling_ft) for r in rows],[False,True,False])

    def test_unsupported(self):
        for key,val in [('cloud_cover_low',40),('relative_humidity_700hPa',56),('weather_code',45)]:
            r=wet()[0];setattr(r,key,val)
            refine(r,r.physics_diagnostics['field_sources'])
            self.assertIsNone(r.estimated_ceiling_ft)
        r=wet()[0];r.physics_diagnostics['v44_visibility']['icon_gap_c']=None
        refine(r,r.physics_diagnostics['field_sources'])
        self.assertIsNone(r.estimated_ceiling_ft)

    def test_bridge_and_cache(self):
        rows=wet()
        for i,z in ((0,1500),(2,1700)):
            rows[i].estimated_ceiling_ft=z
            rows[i].physics_diagnostics.update(ceiling_method=SPARSE,ceiling_state="estimated")
        bad=deepcopy(rows)
        bad[2].estimated_ceiling_ft=950
        bridge(bad)
        self.assertIsNone(bad[1].estimated_ceiling_ft)
        bridge(rows)
        r=rows[1]
        self.assertEqual(r.estimated_ceiling_ft,1600)
        self.assertIn("≈",ceiling_label(r))
        self.assertEqual(decode_row(encode_row(r),"m/s","m"),screen(r))
        cur=wet()
        cur[1].estimated_cloud_base_ft=None
        bridge_base(cur)
        self.assertEqual(cur[1].physics_diagnostics["cloud_base_band_note"],BRIDGE)
        self.assertTrue(screen(cur[1])[0]["Chân mây (m)"].startswith("≈"))

    def test_no_propagation(self):
        rows=wet()
        rows[1].physics_diagnostics["ceiling_bounds_ft"]=[800,1200]
        self.assertIn("–",ceiling_label(rows[1]))
        rows[1].estimated_cloud_base_ft=None
        rows[2].estimated_cloud_base_ft=None
        bridge_base(rows)
        self.assertIsNone(rows[1].estimated_cloud_base_ft)
