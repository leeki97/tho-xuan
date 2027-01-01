"""Replay a saved raw-only DATA cycle; no verification against observations."""
import json,sys
from pathlib import Path
from collections import Counter
from airports import AIRPORT_DATABASE
from independent_forecast import calculate_independent,V42_VERSION,V421_VERSION
from raw_source import unpack
S={s['code']:s for s in AIRPORT_DATABASE.values()}
def counts(rows):
    c=Counter(n=len(rows))
    for r in rows:
        d=r.physics_diagnostics;ls=d['cloud_v42_layers']
        c['Ns']+='Ns' in r.cloud_type_hint
        c['strat_rain']+='Mây tầng mưa' in r.cloud_type_hint
        c['conflict']+=bool(d.get('v421_cloud_conflicts'))
        c['profile']+=bool(d.get('v42_profile_model'))
        if r.cloud_cover_high==0:
            c['zero_high']+=1
            c['zero_high_with_high_layer']+=any(2 in l['band'] for l in ls)
            z=r.estimated_cloud_top_ft
            if z is None and d.get('cloud_top_band_ft'):z=d['cloud_top_band_ft'][0]
            if z is not None:
                c['zero_high_top_gt6km']+=z*.3048>6000
                c['zero_high_top_gt8km_agl']+=z*.3048>8000
        if r.cloud_cover_mid==0:c['zero_mid_with_mid_layer']+=any(1 in l['band'] for l in ls)
        if r.cloud_cover_low==0:c['zero_low_with_low_layer']+=any(0 in l['band'] for l in ls)
    return c
tot1=Counter();tot2=Counter();n=0;skipped=0
for p in sorted(Path(sys.argv[1]).glob('*.json')):
    parts=p.stem.split('-');c=parts[2] if parts[2]!='X' else '-'.join(parts[2:4]);site=S[c]
    run=unpack(json.loads(p.read_text()))
    a,q=calculate_independent(run.inputs,site,cycle=run.cycle,version=V42_VERSION)
    b,_=calculate_independent(run.inputs,site,cycle=run.cycle,version=V421_VERSION)
    assert len(a)==len(b)
    for x,y in zip(a,b):
        for k in ('visibility_m','visibility_raw','wind_speed_10m','wind_gusts_10m','temperature_2m','weather_code','precipitation','rain','showers','thunder_probability','pop_calibrated','cloud_cover_high','cloud_cover_mid','cloud_cover_low'):
            assert getattr(x,k)==getattr(y,k),(c,k)
        assert x.physics_diagnostics['visibility_low_scenario_m']==y.physics_diagnostics['visibility_low_scenario_m']
        d=y.physics_diagnostics
        for l in d['cloud_v42_layers']:
            assert all((y.cloud_cover_low,y.cloud_cover_mid,y.cloud_cover_high)[i]>0 for i in l['band']),(c,l)
            if l['source'].startswith('Hồ sơ'):
                assert l['first_cloudy_ft']<=l['last_cloudy_ft']
                assert l['base_ft'] is None or l['base_ft']<=l['first_cloudy_ft']
                assert l['top_ft'] is None or l['top_ft']>=l['last_cloudy_ft']
                bb,tb=l['base_band_ft'],l['top_band_ft']
                assert not bb or bb[1]<=l['first_cloudy_ft']
                assert not tb or tb[0]>=l['last_cloudy_ft']
        for key in ('cloud_base_band_ft','cloud_top_band_ft'):
            bnd=d.get(key)
            if bnd:assert bnd[0]>=0 and (bnd[1] is None or bnd[1]>=bnd[0])
    tot1.update(counts(a));tot2.update(counts(b));n+=1;skipped+=q['skipped_hours']
    print(c,len(a),flush=True)
print(json.dumps(dict(sites=n,skipped=skipped,old=dict(tot1),new=dict(tot2)),ensure_ascii=False,indent=2))
