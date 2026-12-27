"""V3.6 physical constraints; synthetic tests are not verification observations."""
import unittest,copy
from datetime import datetime
from zoneinfo import ZoneInfo
from test_v35 import fixture,S
from independent_forecast import calculate_independent,V35_VERSION,V36_VERSION as VERSION
from physics_v36 import lcl_m,geometry,genres_layer,PRESSURES,FT,ANCHORS
Z=(110,320,500,800,1000,1500,1900,3000,4200,5600,7200,9200,10400,11800,13500,15800)
def bestprofile(d,cover):
    b=d["best_match"]
    for p,z,c in zip(PRESSURES,Z,cover):
        for k,v,u in [(f"cloud_cover_{p}hPa",c,"%"),(f"geopotential_height_{p}hPa",z,"m"),
                      (f"temperature_{p}hPa",24-z*.0065,"°C"),(f"relative_humidity_{p}hPa",min(100,65+c*.4),"%")]:
            b["hourly"][k]=[v]*3;b["hourly_units"][k]=u
    return d
def supplement(d,cover,model="gfs_global"):
    b=d["best_match"];parts=[]
    for n in range(0,len(PRESSURES),4):
        p=dict(latitude=S["VVTX"]["lat"],longitude=S["VVTX"]["lon"],elevation=0,timezone="Asia/Bangkok",utc_offset_seconds=25200)
        p["hourly"]={"time":b["hourly"]["time"]};p["hourly_units"]={}
        for k,u in ANCHORS.items():p["hourly"][k]=b["hourly"][k];p["hourly_units"][k]=u
        for l,z,c in zip(PRESSURES[n:n+4],Z[n:n+4],cover[n:n+4]):
            for k,v,u in [(f"cloud_cover_{l}hPa",c,"%"),(f"geopotential_height_{l}hPa",z,"m"),
                          (f"temperature_{l}hPa",24-z*.0065,"°C"),(f"relative_humidity_{l}hPa",min(100,65+c*.4),"%")]:
                p["hourly"][k]=[v]*3;p["hourly_units"][k]=u
        parts.append(p)
    d["cloud_profile_v36"]={"schema":1,"model":model,"fetched_at":"2026-12-27T09:00:00+07:00",
                        "levels":list(PRESSURES),"parts":parts,"requested_levels":list(PRESSURES)}
    return d
def pred(d,code="VVTX",version=VERSION):
    return calculate_independent(d,S[code],version=version)[0][-1]
class V36(unittest.TestCase):
    def test_bolton(self):
        self.assertAlmostEqual(lcl_m(25,25),0,places=5)
        self.assertGreater(lcl_m(25,20),500)
        self.assertLess(lcl_m(25,20),750)
        self.assertGreater(lcl_m(25,15),lcl_m(25,20))
    def test_low_base_and_second_high_cloud(self):
        d=bestprofile(fixture(cloud_cover=100,cloud_cover_low=90,cloud_cover_mid=0,cloud_cover_high=80,
            temperature_2m=24,dew_point_2m=23,relative_humidity_2m=95),[0,90,75,0,0,0,0,0,0,0,0,80,80,0,0,0])
        r=pred(d);g=r.physics_diagnostics
        self.assertTrue(g["cloud_v36_profile_used"])
        self.assertIn("St?",r.cloud_type_hint)
        self.assertIn("Cs/Ci?",r.cloud_type_hint)
        self.assertLess(r.estimated_cloud_base_ft,1000)
        self.assertGreater(r.estimated_cloud_top_ft,30000)
        self.assertLess(g["marine_low_top_ft"],2500)
        self.assertLessEqual(r.estimated_cloud_base_ft,r.estimated_ceiling_ft)
    def test_unresolved_low_boundary_does_not_drop_low_name(self):
        d=bestprofile(fixture(cloud_cover=80,cloud_cover_low=20,cloud_cover_mid=0,
            cloud_cover_high=50,temperature_2m=24,dew_point_2m=21,
            relative_humidity_2m=76,relative_humidity_850hPa=80),
            [50,55,0,0,0,0,0,0,0,0,0,50,60,0,0,0])
        r=pred(d);di=r.physics_diagnostics
        self.assertIsNone(di["cloud_v36_layers"][0]["base_ft"])
        self.assertIsNone(di["cloud_v36_layers"][0]["genus"])
        self.assertLess(r.estimated_cloud_base_ft,1000*FT)
        self.assertTrue(di["cloud_genus_candidates"][0].startswith(("St","Sc","Cu")))
        self.assertIn("Ci/Cs/Cc?",di["cloud_genus_candidates"])
        self.assertGreater(di["cloud_v36_layers"][1]["base_ft"],6000*FT)
        self.assertGreater(r.estimated_cloud_top_ft,6000*FT)
    def test_explicit_source_and_mismatch(self):
        d=supplement(fixture(cloud_cover=100,cloud_cover_low=80,cloud_cover_mid=0,cloud_cover_high=80),
                        [0,80,80,0,0,0,0,0,0,0,0,80,80,0,0,0])
        a=pred(d)
        self.assertEqual(a.physics_diagnostics["cloud_v36_profile_model"],"gfs_global")
        self.assertTrue(a.physics_diagnostics["cloud_v36_profile_used"])
        b=copy.deepcopy(d);b["cloud_profile_v36"]["parts"][1]["latitude"]+=.1
        self.assertFalse(pred(b).physics_diagnostics["cloud_v36_profile_available"])
        b=copy.deepcopy(d);b["cloud_profile_v36"]["parts"][1]["hourly"]["time"]=["bad"]*3
        self.assertFalse(pred(b).physics_diagnostics["cloud_v36_profile_available"])
    def test_missing_upper_and_clear_above(self):
        d=bestprofile(fixture(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=80,cloud_cover=80),
                      [0]*11+[80,80,80,80,80])
        r=pred(d);self.assertIsNone(r.estimated_cloud_top_ft)
        d["best_match"]["hourly"]["cloud_cover_100hPa"]=[0]*3
        r=pred(d);self.assertIsNotNone(r.estimated_cloud_top_ft)
        d["best_match"]["hourly"]["geopotential_height_150hPa"]=[None]*3
        r=pred(d);self.assertIsNone(r.estimated_cloud_top_ft)
    def test_no_bridge_and_elev(self):
        p=dict(samples={1000:(110,80,24,90),975:(320,80,22,90),925:(800,0,19,50)},
               surface=1015,elevation=0,levels=(1000,975,950,925))
        ls,complete=geometry(p,0,120*FT,90)
        self.assertFalse(complete);self.assertIsNone(ls[0]["top"])
        p=dict(samples={1000:(110,100,22,95),975:(320,100,20,95),950:(500,0,19,50)},surface=960,elevation=400,levels=(1000,975,950))
        ls,complete=geometry(p,400,100*FT,95);self.assertEqual(ls,[])
    def test_actual_layer_depth_changes_cu(self):
        r=pred(fixture(cloud_cover_low=65,cape=500,vertical_velocity_700hPa=.1))
        for depth,name in [(250,"Cu hum?"),(1000,"Cu med?"),(3000,"Cu con?")]:
            l=dict(top=(400+depth)*FT,maxcover=55,samples=[(400*FT,55,20,85)])
            self.assertEqual(genres_layer(r,l,400*FT,("Cu med?",),False,False),name)
        # An elevated layer is not low St just because NWP's low band goes to 3 km.
        l=dict(top=3200*FT,maxcover=85,samples=[(2600*FT,85,10,90)])
        self.assertEqual(genres_layer(r,l,2600*FT,("St?",),False,False),"As?")
    def test_all45_preserve_raw_and_low_scenarios(self):
        d=fixture(cloud_cover_low=95,cloud_cover_mid=80,cloud_cover_high=60,weather_code=61,
                  precipitation=.5,rain=.5,relative_humidity_700hPa=90,relative_humidity_2m=96,dew_point_2m=23)
        for code in S:
            a,b=pred(d,code,V35_VERSION),pred(d,code)
            self.assertEqual(b.physics_diagnostics["version"],VERSION)
            for k in ("visibility_m","visibility_raw","wind_speed_10m","wind_gusts_10m","temperature_2m","weather_code","precipitation","rain","showers","thunder_probability"):
                self.assertEqual(getattr(a,k),getattr(b,k))
            if a.physics_diagnostics.get("ceiling_low_scenario_ft") is not None:
                self.assertLessEqual(b.physics_diagnostics["ceiling_low_scenario_ft"],a.physics_diagnostics["ceiling_low_scenario_ft"])
            if b.estimated_cloud_base_ft is not None and b.estimated_ceiling_ft is not None:
                self.assertLessEqual(b.estimated_cloud_base_ft,b.estimated_ceiling_ft)
    def test_fog_and_rain_high_only(self):
        r=pred(fixture(cloud_cover_low=100,cloud_cover=100,weather_code=45,visibility=300,
                  relative_humidity_2m=100,temperature_2m=20,dew_point_2m=20))
        self.assertIsNone(r.estimated_ceiling_ft);self.assertIn("che khuất",r.ceiling_note)
        r=pred(fixture(cloud_cover_low=0,cloud_cover_mid=0,cloud_cover_high=90,cloud_cover=90,
                  weather_code=51,precipitation=.2,rain=.2))
        self.assertIsNone(r.estimated_ceiling_ft);self.assertIsNone(r.estimated_cloud_base_ft);self.assertIsNone(r.estimated_cloud_top_ft)
if __name__=="__main__":unittest.main()
