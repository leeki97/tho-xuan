"""Regression fixtures only; private METAR/raw archives are not committed."""
import unittest,copy
from datetime import timedelta
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,V39_VERSION,VERSION
from physics_v40 import LOCAL,PAIRED,TRANSFER,TARGETS,correct_visibility,seasonal_weight
from test_v35 import fixture
from test_raw_independence import with_ifs,CYCLE
from physics_v38 import height,bracket
from comparison import screen

S={s['code']:s for s in AIRPORT_DATABASE.values()}
def forecast(d,code,version=VERSION,cycle=CYCLE):
    return calculate_independent(d,S[code],version=version,cycle=cycle)[0]

class V40Tests(unittest.TestCase):
    def test_45_sites_and_invariants(self):
        for code in S:
            for v in (350.,2200.,12000.):
                raw=with_ifs(fixture(visibility=v))
                old,new=forecast(raw,code,V39_VERSION),forecast(raw,code)
                self.assertEqual(len(old),len(new))
                for a,b in zip(old,new):
                    d=b.physics_diagnostics
                    self.assertEqual(d['version'],VERSION)
                    self.assertEqual(a.visibility_raw,b.visibility_raw)
                    self.assertEqual(a.weather_code,b.weather_code)
                    self.assertEqual(a.thunder_probability,b.thunder_probability)
                    self.assertEqual(a.pop_calibrated,b.pop_calibrated)
                    self.assertEqual((a.precipitation,a.rain,a.showers),(b.precipitation,b.rain,b.showers))
                    self.assertEqual(a.wind_gusts_10m,b.wind_gusts_10m)
                    self.assertEqual(a.wind_direction_10m,b.wind_direction_10m)
                    self.assertLessEqual(b.wind_speed_10m,b.wind_gusts_10m)
                    self.assertLessEqual(b.dew_point_2m,b.temperature_2m)
                    self.assertLessEqual(d['visibility_low_scenario_m'],min(b.visibility_m,a.visibility_m))
                    self.assertNotIn('gfs_global',d['visibility_named_models'])
                    if v<3000:self.assertEqual(a.visibility_m,b.visibility_m)
                    if code not in TARGETS:
                        self.assertEqual((a.visibility_m,a.temperature_2m,a.wind_speed_10m,a.estimated_cloud_base_ft),(b.visibility_m,b.temperature_2m,b.wind_speed_10m,b.estimated_cloud_base_ft))
                    if code not in PAIRED:
                        for th in (1000,3000,5000):
                            self.assertFalse(a.visibility_m<th<=b.visibility_m)
                    for th in (150/.3048,300/.3048,500/.3048,500,1000,2000):
                        if height(a.estimated_cloud_base_ft) and height(b.estimated_cloud_base_ft):
                            self.assertFalse(a.estimated_cloud_base_ft<th<=b.estimated_cloud_base_ft)
                    if height(b.estimated_cloud_base_ft) and height(b.estimated_cloud_top_ft):self.assertLessEqual(b.estimated_cloud_base_ft,b.estimated_cloud_top_ft)
                    for n in d['cloud_v38_layers']:
                        if height(n.get('base_ft')) and height(n.get('top_ft')):self.assertLessEqual(n['base_ft'],n['top_ft'])
                        if height(n.get('base_ft')) and bracket(n.get('top_band_ft')):
                            self.assertLessEqual(n['base_ft'],n['top_band_ft'][0])

    def test_no_gfs_or_unnamed_vis(self):
        inp=with_ifs(fixture(visibility=14000.))
        b=inp['best_match']['hourly'];h=inp['extra']['hourly'];u=inp['extra']['hourly_units']
        h['visibility_gfs_global']=[50.]*3;u['visibility_gfs_global']='m';b['visibility']=[100.]*3
        a=forecast(inp,'VVCA')
        h['visibility_gfs_global']=[30000.]*3;b['visibility']=[30000.]*3
        z=forecast(inp,'VVCA')
        self.assertEqual([r.visibility_m for r in a],[r.visibility_m for r in z])
        h['visibility_ecmwf_ifs'][0]=None
        r,q=calculate_independent(inp,S['VVCA'])
        self.assertEqual(q['skipped_hours'],1)
        h['visibility_icon_global']=[2000.,None,None];u['visibility_icon_global']='m'
        r,q=calculate_independent(inp,S['VVCA'])
        self.assertEqual(q['valid_hours'],3)
        self.assertEqual(r[0].visibility_raw,2000)
        self.assertEqual(r[0].physics_diagnostics['visibility_raw_source'],'icon_global')

    def test_dry_trace_gates_and_explicit_hazards(self):
        raw=with_ifs(fixture(visibility=10000.,weather_code=3,precipitation=0.,rain=0.,showers=0.,
            temperature_2m=24.,dew_point_2m=23.,relative_humidity_2m=94.,wind_speed_10m=12.,
            cloud_cover=90.,cloud_cover_low=90.,relative_humidity_850hPa=92.))
        x=forecast(raw,'VVCA',V39_VERSION)[0]
        # Direct stage fixture isolates each branch from earlier algorithms.
        x.visibility_m=2600.;x.visibility_raw=10000.
        x.physics_diagnostics.update(radiation=0.,advection=0.,marine_residual_m_inv=0.,stable_pooling=0.,member_m={'ecmwf_ifs':10000.})
        z=copy.deepcopy(x);correct_visibility(z,S['VVCA']);self.assertEqual(z.visibility_m,10000.)
        z=copy.deepcopy(x);z.visibility_m=900.;correct_visibility(z,S['VVCA']);self.assertEqual(z.visibility_m,900.)
        z=copy.deepcopy(x);correct_visibility(z,S['VVDH']);self.assertLess(z.visibility_m,3000.);self.assertGreaterEqual(z.visibility_m,x.visibility_m)
        for w in (45,48,53,55,61,65,80,95):
            z=copy.deepcopy(x);z.weather_code=w;correct_visibility(z,S['VVCA']);self.assertEqual(z.visibility_m,x.visibility_m)
        z=copy.deepcopy(x);z.physics_diagnostics['member_m']['icon_global']=800.;correct_visibility(z,S['VVCA']);self.assertEqual(z.visibility_m,x.visibility_m)
        z=copy.deepcopy(x);z.physics_diagnostics['marine_residual_m_inv']=.0003;correct_visibility(z,S['VVCA']);self.assertEqual(z.visibility_m,x.visibility_m)
        z=copy.deepcopy(x);z.weather_code=51;z.physics_diagnostics['rain_raw_mm']=.2;correct_visibility(z,S['VVCA']);self.assertGreater(z.visibility_m,x.visibility_m);self.assertLess(z.visibility_m,10000.)
        z=copy.deepcopy(x);z.weather_code=51;z.physics_diagnostics['rain_raw_mm']=.6;correct_visibility(z,S['VVCA']);self.assertEqual(z.visibility_m,x.visibility_m)

    def test_bias_taper(self):
        self.assertEqual(seasonal_weight(12),1.)
        self.assertEqual(seasonal_weight(1),.5)
        self.assertEqual(seasonal_weight(7),0.)
        inp=with_ifs(fixture())
        # Forecast fixture occurs on a December date; use an earlier cycle to
        # verify +120h withdrawal of the fitted near-term T/Td bias.
        a=forecast(inp,'VVPB',V39_VERSION)
        b=forecast(inp,'VVPB',cycle=CYCLE-timedelta(days=10))
        self.assertEqual([r.temperature_2m for r in a],[r.temperature_2m for r in b])
        self.assertEqual([r.wind_speed_10m for r in a],[r.wind_speed_10m for r in b])
        c=forecast(inp,'VVPB')
        self.assertGreaterEqual(c[0].temperature_2m,a[0].temperature_2m)

    def test_config_transfer_only(self):
        self.assertEqual(set(LOCAL),{'VVCA','VVPB','VVDN','VVTH'})
        self.assertFalse(PAIRED&TRANSFER)
        self.assertTrue(TARGETS<=set(S))
        self.assertEqual(len(TARGETS),11)
        for code in TRANSFER:self.assertNotIn(code,LOCAL)
