import sys,json,statistics as s,collections
from pathlib import Path
import local_stubs
D=Path(__file__).resolve().parent.parent/'metar_v40'
sys.path.insert(0,str(D))
from raw_source import unpack
from independent_forecast import calculate_independent,V38_VERSION,V381_VERSION as VERSION
from airports import AIRPORT_DATABASE
from physics_v381 import COEFFICIENTS,PAIRED
from analyze import obs,TZ
from dataclasses import asdict
S={v['code']:v for v in AIRPORT_DATABASE.values()}
def verify(a,b,code):
    aa,bb=asdict(a),asdict(b)
    for k in aa:
        if k not in ('visibility_m','vis_source','physics_diagnostics','mos_values','confidence_note'):
            assert aa[k]==bb[k],(code,k,a.forecast_time,aa[k],bb[k])
    old,new=a.physics_diagnostics,b.physics_diagnostics
    for k in old:
        if k not in ('version','visibility_after_m'):
            assert old[k]==new[k],(code,k,a.forecast_time)
    assert b.visibility_m>=a.visibility_m
    if code not in COEFFICIENTS or a.visibility_m<1000 or a.visibility_raw<1000:
        assert b.visibility_m==a.visibility_m
    if code not in PAIRED:
        for th in (1000,3000,5000):assert (a.visibility_m<th)==(b.visibility_m<th)
    assert new['visibility_low_scenario_m']<=b.visibility_m
    assert old['visibility_low_scenario_m']==new['visibility_low_scenario_m']
def replay(path,code):
    run=unpack(json.loads(path.read_text()))
    a,q1=calculate_independent(run.inputs,S[code],cycle=run.cycle,version=V38_VERSION)
    b,q2=calculate_independent(run.inputs,S[code],cycle=run.cycle,version=VERSION)
    assert q1==q2
    for x,y in zip(a,b,strict=True):verify(x,y,code)
    return run,a,b,q2
if __name__=='__main__':
    if sys.argv[-1]=='current':
        C=collections.Counter();src=collections.Counter()
        for path in sorted((D/'current_data').glob('*.json')):
            code=path.name.split('-')[2] if not path.name.startswith('site-v1-X-') else 'X-'+path.name.split('-')[3]
            run,a,b,q=replay(path,code)
            n=sum(x.visibility_m!=y.visibility_m for x,y in zip(a,b))
            C['sites']+=1;C['raw']+=q['raw_hours'];C['valid']+=q['valid_hours'];C['changes']+=n
            for x,y in zip(a,b):
                for t in (1000,3000,5000):C['up_'+str(t)]+=x.visibility_m<t<=y.visibility_m
            if code in COEFFICIENTS:
                m=sum(all(k in r.physics_diagnostics.get('member_m',{}) for k in ('gfs_global','ecmwf_ifs')) for r in b)
                print(code, len(b), n,'both named',m,flush=True)
                C['both_named']+=m;C['target_valid']+=len(b)
        print('NETWORK',dict(C));assert C['sites']==45
    else:
        P=collections.defaultdict(list)
        for path in sorted((D/'private_arch').glob('*.json')):
            code,day=path.stem.split('_');day=int(day)
            run,a,b,q=replay(path,code)
            tt={x.forecast_time:(x,y) for x,y in zip(a,b)}
            for o in obs[code]:
                t=o['time'].astimezone(TZ)
                if t.month!=12 or t.day!=day or t.minute!=0 or o['report']!='METAR' or o['vis'] is None or t<=run.captured_at:continue
                key=t.strftime('%Y-%m-%dT%H:%M')
                if key not in tt:continue
                x,y=tt[key];P[code].append((day,o['vis'],x.visibility_m,y.visibility_m,x.visibility_raw,x.physics_diagnostics['member_m'].get('gfs_global')))
        for code,arr in P.items():
            for desc,q in [('all',arr),('later',[x for x in arr if x[0]>=(26 if code=='VVCA' else 30)])]:
                print(code,desc,len(q))
                for k,name in [(2,'V38'),(3,'V381'),(4,'raw'),(5,'GFS')]:
                    seq=[(x[1],x[k]) for x in q if x[k] is not None]
                    print(name,'MAE',round(s.mean(abs(min(10000,v)-o) for o,v in seq),2),'bias',round(s.mean(min(10000,v)-o for o,v in seq),2), 'hit/false/miss', [(sum(o<t and v<t for o,v in seq),sum(o>=t and v<t for o,v in seq),sum(o<t and v>=t for o,v in seq)) for t in (3000,1000)])
                print('changed',sum(x[2]!=x[3] for x in q))
