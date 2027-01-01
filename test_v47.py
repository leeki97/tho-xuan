import unittest
from copy import deepcopy
from airport_physics import K
from physics_v47 import VERSION,estimate
from physics_v46 import VERSION as PRIOR
from test_v45 import source,predict
from test_v44 import S
from ui.charts_tables import render_rp5_horizontal_table
from ui.v3_charts import charts


class Budget(unittest.TestCase):
    def test_network(self):
        x=source()
        y=deepcopy(x)
        y['best_match']['hourly']['visibility']=[100]*3
        for k in ('visibility_icon_global','visibility_gfs_global'):
            y['extra']['hourly'][k]=[45000]*3
        for c in S:
            a=predict(x,c,VERSION)[0]
            b=predict(y,c,VERSION)[0]
            self.assertEqual(a.physics_diagnostics['v45_height'],b.physics_diagnostics['v45_height'])
            self.assertEqual(a.visibility_m,predict(x,c,PRIOR)[0].visibility_m)

    def test_heights(self):
        for code,elev,p in [('VVNB',13,1010),('VVDL',954,906)]:
            rows=predict(source(elev,p),code,VERSION)
            h=rows[0].physics_diagnostics['v45_height']
            self.assertEqual(h['target_msl_m'],elev+2.5)
            self.assertAlmostEqual(K/sum(h['extinction10']),h['before_m'])
            self.assertEqual(round(K/sum(h['extinction25'])),h['estimate_m'])
            self.assertLess(h['transfer_delta_m'],0)
            html=render_rp5_horizontal_table(rows,'m/s','m')
            self.assertIn("Chênh do độ cao",html)
            self.assertIn("Mốc 10 m địa phương",html)
            self.assertEqual(charts(rows,"m/s","m")[-2].data[0].y[0],h["transfer_delta_m"])
        for fixture in (source(skin=None),source(954,1012),source(vis=0)):
            self.assertNotIn('estimate_m',predict(fixture,'VVNB',VERSION)[0].physics_diagnostics['v45_height'])

    def test_fog_rain_mixing(self):
        h=dict(before_m=700,pressure25_hpa=1000,rh10_pct=95,rh25_pct=100)
        q=dict(amount=0,mixing=0,rad=.8,drain=.7,sea=0,deck=0,extra={},obstruction=.5)
        self.assertLess(estimate(h,q,45,.8,20,700),700)
        q['mixing']=1
        self.assertEqual(estimate(h,q,45,0,20,700),700)
        q.update(amount=1,mixing=0)
        estimate(h,q,45,.8,20,700)
        self.assertGreater(h['extinction10'][1],0)
        self.assertEqual(h['extinction10'][1],h['extinction25'][1])
        q.update(amount=0,rad=0,drain=0,extra=dict(aerosol_source='cams_global',pm2_5_ugm3=5,blh_m=80))
        h.update(before_m=42000,rh10_pct=70,rh25_pct=70)
        self.assertEqual(estimate(h,q,0,0,20,42000),42000)
        self.assertLess(estimate(h,q,0,1,20,42000),42000)
