"""Marine-specific scenarios; profile fixtures are synthetic, not observations."""
import unittest
from dataclasses import asdict
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,V32_VERSION,V33_VERSION as VERSION
from physics_v33 import marine,PRESSURES,profile_layers
from test_v32 import raw
from comparison import screen

S={s["code"]:s for s in AIRPORT_DATABASE.values()}

def forecast(data,code='X-PHULAM',version=VERSION):
    return calculate_independent(data,S[code],version=version)[0][-1]

class MarinePhysics(unittest.TestCase):
    def test_scope_and_noncloud_invariance(self):
        self.assertEqual(sum(marine(s) for s in S.values()),15)
        for s in S.values():
            inp=raw()
            a,b=[calculate_independent(inp,s,version=v)[0] for v in (V32_VERSION,VERSION)]
            for x,y in zip(a,b):
                xx,yy=asdict(x),asdict(y)
                ignored={"physics_diagnostics","mos_values","confidence_note"}
                if marine(s):ignored|={"estimated_cloud_base_ft","estimated_cloud_top_ft","estimated_ceiling_ft","ceiling_note","ceiling_range_ft","ceiling_risk"}
                self.assertEqual({k:v for k,v in xx.items() if k not in ignored},{k:v for k,v in yy.items() if k not in ignored})
                self.assertEqual(y.physics_diagnostics["version"],VERSION)
    def test_dry_subcloud_marine_deck(self):
        d=raw(temperature_2m=25,dew_point_2m=20,relative_humidity_2m=74,
              relative_humidity_850hPa=81,relative_humidity_700hPa=29,
              cloud_cover=100,cloud_cover_low=100,cloud_cover_mid=0,cloud_cover_high=0,
              cape=10,weather_code=3,precipitation=0,rain=0,showers=0)
        a,b=[forecast(d,version=v) for v in (V32_VERSION,VERSION)]
        self.assertEqual(b.estimated_ceiling_ft,b.estimated_cloud_base_ft)
        self.assertLess(b.estimated_ceiling_ft,a.estimated_ceiling_ft)
        self.assertGreaterEqual(b.estimated_cloud_top_ft,b.estimated_cloud_base_ft)
        self.assertEqual(b.physics_diagnostics["marine_cap_pressure_hpa"],700)
    def test_multilayer_and_high_only_not_fake_altitudes(self):
        d=raw(cloud_cover=100,cloud_cover_low=26,cloud_cover_mid=34,cloud_cover_high=97)
        a,b=[forecast(d,version=v) for v in (V32_VERSION,VERSION)]
        self.assertGreater(a.estimated_cloud_base_ft,18000)
        self.assertLess(b.estimated_cloud_base_ft,9843)
        self.assertIsNone(b.estimated_ceiling_ft);self.assertIsNone(b.estimated_cloud_top_ft)
        self.assertIn("mây cao",b.physics_diagnostics["marine_cloud_top_note"])
        self.assertTrue(screen(b)[0]["Đỉnh mây (m)"] is None or "lớp thấp" in screen(b)[0]["Đỉnh mây (m)"])
        d["best_match"]["hourly"]["cloud_cover_low"]=[0]*3
        b=forecast(d)
        self.assertIsNone(b.estimated_cloud_base_ft)
        self.assertIsNone(b.estimated_cloud_top_ft)
    def test_fog_or_convection_not_hidden(self):
        d=raw(cloud_cover=100,cloud_cover_low=100,weather_code=45,visibility=500,cape=0)
        b=forecast(d)
        self.assertIsNone(b.estimated_ceiling_ft)
        self.assertIn("che khuất",b.ceiling_note)
        d=raw(cloud_cover=100,cloud_cover_low=100,weather_code=95,cape=1800)
        b=forecast(d)
        self.assertIsNone(b.estimated_cloud_top_ft)
        self.assertTrue(b.physics_diagnostics["marine_convective"])
        self.assertEqual(b.weather_code,95)
    def test_clear_and_below_ground(self):
        b=forecast(raw(cloud_cover=0,cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=0))
        self.assertIsNone(b.estimated_cloud_base_ft);self.assertIsNone(b.estimated_cloud_top_ft)
        b=forecast(raw(surface_pressure=850,cloud_cover_low=100,relative_humidity_850hPa=30,relative_humidity_700hPa=80))
        self.assertIsNone(b.physics_diagnostics["marine_cap_pressure_hpa"])
    def test_profile_layers_and_missing_samples(self):
        p={1000:(110,0),975:(320,80),950:(500,0),925:(800,0)}
        layers=profile_layers(p,0,1018)
        self.assertEqual(len(layers),1)
        b,t,c=layers[0]
        self.assertLess(b,t);self.assertEqual(c,80)
        del p[950]
        self.assertIsNone(profile_layers(p,0,1018)[0][1])
    def test_complete_raw_profile_multilayer(self):
        d=raw(cloud_cover=100,cloud_cover_low=80,cloud_cover_mid=0,cloud_cover_high=80)
        base=d["best_match"];base["elevation"]=0
        zs=(110,320,500,800,1000,1500,1900,3000,4200,5600,7200,9200,10400,11800,13500,15800)
        cs=(0,80,80,0,0,0,0,0,0,0,0,70,80,0,0,0)
        for p,z,c in zip(PRESSURES,zs,cs):
            for k,v,u in [(f"cloud_cover_{p}hPa",c,"%"),(f"geopotential_height_{p}hPa",z,"m")]:
                base["hourly"][k]=[v]*3;base["hourly_units"][k]=u
        b=forecast(d)
        self.assertTrue(b.physics_diagnostics["marine_profile_used"])
        self.assertLess(b.estimated_ceiling_ft,2000)
        self.assertGreater(b.estimated_cloud_top_ft,30000)
        self.assertLess(b.physics_diagnostics["marine_low_top_ft"],3000)
        # Upper open/gapped profile must not fabricate a highest top.
        base["hourly_units"]["geopotential_height_200hPa"]="ft"
        b=forecast(d)
        self.assertIsNone(b.estimated_cloud_top_ft)

if __name__=="__main__":unittest.main()
