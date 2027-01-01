import unittest
from physics_v45 import VERSION,layer,marine_lapse
from physics_v44 import VERSION as PRIOR
from test_v421 import predict
from test_v44 import sample
from ui.charts_tables import render_rp5_horizontal_table


def source(elev=18,pressure=1010,skin=19,vis=8500):
    data=sample(vis)
    b=data["best_match"]
    b["elevation"]=elev
    b["hourly"]["surface_pressure"]=[pressure]*3
    b["hourly"]["wind_speed_10m"]=[3.6]*3
    if skin is not None:
        b["hourly"]["soil_temperature_0cm"]=[skin]*3
        b["hourly_units"]["soil_temperature_0cm"]="°C"
    return data


class Height(unittest.TestCase):
    def test_reference_pressure_and_identity(self):
        r,z,p=layer(20,18,900,18,.01,.4,z=10.)
        self.assertAlmostEqual(r,z)
        self.assertLess(p,900)
        self.assertGreater(layer(20,18,900,18,.01,.4)[2],p)

    def test_height_reference(self):
        for code,elev,ps in (("VVTX",18,1010),("VVDL",954,905),("VVNB",13,1013)):
            r=predict(source(elev,ps),code,VERSION)[0]
            h=r.physics_diagnostics["v45_height"]
            self.assertEqual(h["target_msl_m"],elev+2.5)
            self.assertEqual(h["target_agl_m"],2.5)
            self.assertAlmostEqual(h["pressure25_hpa"],ps,delta=.4)
            self.assertLess(r.visibility_m,h["before_m"])
            self.assertEqual(r.visibility_raw,8500)
            self.assertNotIn("Ước tính 2,5 m",render_rp5_horizontal_table([r],"m/s","m"))

    def test_warm_ground_and_no_cap(self):
        r=predict(source(skin=24,vis=51000),"VVNB",VERSION)[0]
        h=r.physics_diagnostics["v45_height"]
        self.assertGreater(h["rh10_pct"],h["rh25_pct"])
        self.assertGreater(r.visibility_m,51000)

    def test_fallback(self):
        for data in (source(skin=None),source(954,1012),source(vis=400),source(vis=0)):
            a=predict(data,"VVNB",PRIOR)[0]
            b=predict(data,"VVNB",VERSION)[0]
            self.assertEqual(a.visibility_m,b.visibility_m)
            self.assertNotIn("estimate_m",b.physics_diagnostics["v45_height"])

    def test_threshold(self):
        r=predict(source(vis=3000),"VVNB",VERSION)[0]
        h=r.physics_diagnostics["v45_height"]
        self.assertEqual(h["method"],"scenario")
        self.assertLess(h["estimate_m"],3000)
        self.assertEqual(r.visibility_m,3000)
        self.assertLessEqual(r.physics_diagnostics["visibility_low_scenario_m"],h["estimate_m"])

    def test_marine_no_gfs_or_subsurface(self):
        p=dict(model="ecmwf_ifs025",elevation=0,surface=1010,samples={1000:(102,0,24,90)})
        q=dict(extra=dict(blh_m=500))
        ctx=dict(vertical_profile=p)
        self.assertAlmostEqual(marine_lapse(ctx,q,25,6),-.01)
        self.assertIsNone(marine_lapse(ctx,q,25,1))
        p["surface"]=999
        self.assertIsNone(marine_lapse(ctx,q,25,6))
        p.update(surface=1010,model="gfs_global")
        self.assertIsNone(marine_lapse(ctx,q,25,6))
