"""Synthetic morphology and regression checks; not observations."""
import unittest
from dataclasses import replace, asdict
from test_v35 import fixture,S
from test_v36 import bestprofile
from independent_forecast import calculate_independent,V37_VERSION as VERSION,V36_VERSION
from physics_v37 import label_layer,group,reconcile_high_top
from physics_v33 import FT

def pred(d,code="VVTX",version=VERSION):
    return calculate_independent(d,S[code],version=version)[0][-1]

def f(h,depth,c=60,lapse=5.,tbase=15.,rh=85.):
    return dict(h=h,t=None if depth is None else h+depth,depth=depth,
                cover=c,lapse=lapse,tmin=tbase-5,tbase=tbase,humidity=rh)

class V37(unittest.TestCase):
    def test_document_height_proxies(self):
        r=pred(fixture(cloud_cover_low=90,weather_code=51,precipitation=.2,rain=.2))
        self.assertEqual(label_layer(r,f(150,180,85,2),False,False),"St?")
        self.assertEqual(label_layer(r,f(1500,500,80,3),False,False),"Sc?")
        self.assertIn(label_layer(r,f(2300,700,40),False,False),("Ac/Sc?","Sc/Ac?"))
        self.assertEqual(label_layer(r,f(3200,2000,95,3),False,False),"As?")
        self.assertEqual(label_layer(r,f(3900,300,25,7),False,False),"Ac?")
        self.assertIn(group(label_layer(r,f(8200,500,40,4,-35),False,False)),(2,))
        self.assertNotIn("Ci",label_layer(r,f(350,8500,90,3),False,False))
    def test_cu_species_and_drizzle_conflict(self):
        r=pred(fixture(cloud_cover_low=45,cape=1000,vertical_velocity_700hPa=.15))
        cases=[(250,"Cu hum?"),(900,"Cu med?"),(2800,"Cu con?")]
        for depth,n in cases:
            self.assertEqual(label_layer(r,f(500,depth,40,8),False,False),n)
        wet=replace(r,weather_code=51,showers=.4,precipitation=.2,rain=.1)
        for depth in (200,1200,3000):
            n=label_layer(wet,f(150,depth,85,3),False,False)
            self.assertNotIn("Cu con",n);self.assertNotIn("Cb",n);self.assertNotIn("Ns",n)
        rag=replace(r,weather_code=61,showers=0,precipitation=.1,rain=.1,cape=10,vertical_velocity_700hPa=0)
        self.assertEqual(label_layer(rag,f(150,170,28,4,20,95),False,False),"Cu fra/St?")
    def test_deep_low_candidate_and_drizzle(self):
        r=pred(fixture(cloud_cover_low=85,weather_code=3,precipitation=0,rain=0,showers=0,cape=20,vertical_velocity_700hPa=0))
        self.assertEqual(label_layer(r,f(500,2800,85,4),False,False),"Cu?")
        wet=replace(r,weather_code=51,rain=.2,precipitation=.2)
        self.assertEqual(label_layer(wet,f(150,2800,85,3),False,False),"Mây thấp dày?")
    def test_deep_cb_ns_candidates(self):
        r=pred(fixture(cloud_cover_low=80,cloud_cover_mid=85,weather_code=95,cape=2200,
                       precipitation=2,showers=2,vertical_velocity_700hPa=.2))
        self.assertEqual(label_layer(r,f(750,9000,90,7),False,True),"Cb?")
        self.assertNotEqual(label_layer(r,f(8000,500,80,4,-40),False,True),"Cb?")
        s=replace(r,weather_code=61,showers=0,rain=.8,cape=20)
        self.assertEqual(label_layer(s,f(450,4500,95,3,15,96),True,False),"Ns?")
        self.assertNotEqual(label_layer(s,f(150,200,90,3,17,95),True,False),"Ns?")
    def test_unresolved_low_with_high(self):
        d=bestprofile(fixture(cloud_cover=80,cloud_cover_low=20,cloud_cover_mid=0,
            cloud_cover_high=50,temperature_2m=24,dew_point_2m=21,
            relative_humidity_2m=76,relative_humidity_850hPa=80),
            [50,55,0,0,0,0,0,0,0,0,0,50,60,0,0,0])
        r=pred(d);layers=r.physics_diagnostics["cloud_v37_layers"]
        self.assertIsNone(layers[0]["base_ft"]);self.assertIsNone(layers[0]["genus"])
        self.assertLess(r.estimated_cloud_base_ft,1000*FT)
        self.assertEqual(group(r.physics_diagnostics["cloud_genus_candidates"][0]),0)
        upper=[l for l in layers if l["genus"] and group(l["genus"])==2]
        self.assertTrue(upper and upper[0]["base_ft"]>6000*FT)
    def test_high_only_rain_no_invented_low(self):
        r=pred(fixture(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,
                cloud_cover=90,weather_code=51,precipitation=.1,rain=.1))
        self.assertIsNone(r.estimated_cloud_base_ft)
        self.assertIn("chưa rõ tầng",r.cloud_type_hint.lower())
        self.assertTrue(all(group(n)!=0 for n in r.physics_diagnostics["cloud_genus_candidates"]))
    def test_high_top_requires_matching_layer(self):
        r=pred(fixture(cloud_cover_low=80,cloud_cover_mid=0,cloud_cover_high=0))
        r.estimated_cloud_base_ft=1000;r.estimated_ceiling_ft=1200;r.estimated_cloud_top_ft=45000
        r.physics_diagnostics={}
        ref=(3000*FT,8000*FT)
        notes=[{"source":"Hồ sơ DATA","band":[0],"top_ft":5000,"genus":"Sc?"}]
        reconcile_high_top(r,notes,(True,False,False),ref,True,["Sc?"])
        self.assertEqual(r.estimated_cloud_top_ft,5000)
        self.assertEqual(r.physics_diagnostics["cloud_v37_rejected_top_ft"],45000)
        r.estimated_cloud_top_ft=45000;r.physics_diagnostics={}
        reconcile_high_top(r,notes,(True,False,True),ref,True,["Sc?","Ci?"])
        self.assertIsNone(r.estimated_cloud_top_ft)
        self.assertIsNone(r.physics_diagnostics["cloud_top_band_ft"][1])
        r.estimated_cloud_top_ft=45000;r.physics_diagnostics={}
        high=notes+[{"source":"Hồ sơ DATA","band":[2],"top_ft":45000,"genus":"Ci?"}]
        reconcile_high_top(r,high,(True,False,True),ref,True,["Sc?","Ci?"])
        self.assertEqual(r.estimated_cloud_top_ft,45000)
        self.assertEqual(r.physics_diagnostics["cloud_v37_top_qc"],"high_supported")
    def test_45_numeric_forecast_invariance(self):
        d=fixture(cloud_cover_low=80,cloud_cover_mid=60,cloud_cover_high=70,
                cape=550,vertical_velocity_700hPa=.07,weather_code=81,showers=.5,precipitation=.5)
        for code in S:
            a,b=[pred(d,code,v) for v in (V36_VERSION,VERSION)]
            aa,bb=asdict(a),asdict(b)
            for k in aa:
                if k=="estimated_cloud_top_ft" and b.physics_diagnostics.get("cloud_v37_top_qc")=="high_unconfirmed":continue
                if k not in ("cloud_type_hint","physics_diagnostics","confidence_note","mos_values"):
                    self.assertEqual(aa[k],bb[k],(code,k))
            self.assertEqual(b.physics_diagnostics["version"],VERSION)
            self.assertTrue(b.physics_diagnostics["cloud_physics_v37"])
if __name__=="__main__":unittest.main()
