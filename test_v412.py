import unittest
from copy import deepcopy
from unittest.mock import patch
from test_v411 import fixture,predict
from physics_v411 import VERSION as OLD,KEY,METHOD
from physics_v412 import VERSION,anchor,refine,FT
from physics_v491 import edge


class CloudContinuity(unittest.TestCase):
    def test_native_and_missing(self):
        data,_=fixture()
        for native in (False,True):
            if native:data["cloud_profile_v36"]=data[KEY]["cloud_profile_v36"]
            raw=deepcopy(data)
            for old,new in zip(predict(data,version=OLD),predict(data,version=VERSION),strict=True):
                self.assertEqual(new.physics_diagnostics["version"],VERSION)
                self.assertEqual(new.estimated_ceiling_ft,old.estimated_ceiling_ft)
                self.assertEqual(new.visibility_m,old.visibility_m)
                for key in ("estimated_cloud_base_ft","estimated_cloud_top_ft"):
                    self.assertEqual(getattr(old,key),getattr(new,key))
            self.assertEqual(data,raw)

    def test_moist_bracket_grid_conversion(self):
        pr=dict(levels=[950,875],samples={950:(300,0,21,80),875:(900,80,17,95)},
                surface=1000,elevation=100,cover=[80,0,0])
        with patch("physics_v412.data_at",return_value=pr):
            prep=(6,None,None,None,{1:0},None,None,None)
            z,lo,hi,humid=anchor(prep,1,50,"base",0)
            self.assertTrue(humid)
            self.assertAlmostEqual(z/FT,650,delta=.2)
            self.assertIsNone(anchor(prep,2,50,"base",0))
            self.assertIsNone(anchor(prep,1,50,"base",1))

    def test_cu_limits(self):
        data,_=fixture()
        r=predict(data,version=VERSION)[0]
        d=r.physics_diagnostics
        layer,_=edge(r,"base")
        layer.update(genus="Cu?",base_ft=1600,base_band_ft=[1200,2400],base_bracket_ft=None)
        r.estimated_cloud_base_ft=1600
        d.update(cloud_base_band_note=METHOD,cloud_base_band_ft=None,cloud_top_band_note="native")
        d["v42_regimes"].update(mixing=1,solar=1)
        with patch("physics_v412.anchor",return_value=(2000,1200,2400,True)),patch("physics_v412.lcl_m",return_value=3000/FT):
            refine(r,None)
            self.assertEqual(r.estimated_cloud_base_ft,2000)
        with patch("physics_v412.anchor",return_value=(2000,1200,2400,True)),patch("physics_v412.lcl_m",return_value=1600/FT):
            refine(r,None)
            self.assertEqual(r.estimated_cloud_base_ft,1900)
