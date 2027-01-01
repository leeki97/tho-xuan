"""Offline only. Input JSON is authorized matched records; never publish them.
Each record contains code, time (TZ-aware), obs.vis, vis/raw/weather/lowcov/midcov/rh850/rh700/pressure, and V4 diagnostics d.
Use previously captured forecasts; discard records not issued before verification. Requires scikit-learn.
"""
import sys,json,math,statistics,collections
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from sklearn.linear_model import Ridge
import argparse
parser=argparse.ArgumentParser(description='Fit V4.1 research coefficients on authorized prior-issue paired records')
parser.add_argument('--pairs',required=True,type=Path)
parser.add_argument('--output',required=True,type=Path)
parser.add_argument('--report',required=True,type=Path)
args=parser.parse_args()
from physics_v41 import features,eligible,adjust,watches,clamp
R=json.loads(args.pairs.read_text())
for x in R:x['day']=datetime.fromisoformat(x['time']).astimezone(ZoneInfo('Asia/Bangkok')).date().isoformat()
def score(p,predict):
    a=[];e={str(t):collections.Counter() for t in (3000,1000)}
    for x in p:
        y=min(10000,x['obs']['vis']);v=min(10000,predict(x));a.append(abs(y-v))
        for t in (3000,1000):e[str(t)]['hit' if y<t and v<t else 'false' if y>=t and v<t else 'miss' if y<t else 'correct']+=1
    return dict(n=len(a),mae=round(statistics.mean(a),2),events={k:dict(v) for k,v in e.items()})
model={};report={};all_test=[]
for code in sorted({x['code'] for x in R}):
    a=[x for x in R if x['code']==code and x['obs']['vis'] is not None]
    days=sorted({x['day'] for x in a});cut=days[int(len(days)*.67)]
    train=[x for x in a if x['day']<cut];test=[x for x in a if x['day']>=cut];all_test+=test
    use_gfs=code!="VVTX"
    tr=[x for x in train if eligible(x,use_gfs)]
    record={'split_local':cut,'train_n':len(train),'screen_n':len(test),'train_v4':score(train,lambda x:x['vis']),'screen_v4':score(test,lambda x:x['vis'])}
    if code in ('VVTX','VVCA','VVPB') and len(tr)>=45:
        fitted=Ridge(alpha=30).fit([features(x,use_gfs) for x in tr],[math.log(clamp(x['obs']['vis'],100,10000)/clamp(x['vis'],100,10000)) for x in tr],sample_weight=[3 if x['obs']['vis']<3000 else 1 for x in tr])
        m={'n':len(tr),'use_gfs':use_gfs,'coef':[round(float(v),10) for v in fitted.coef_],'intercept':round(float(fitted.intercept_),10),'trained_through':max(x['day'] for x in tr)}
        record['train_v41']=score(train,lambda x:adjust(x,m));record['screen_v41']=score(test,lambda x:adjust(x,m))
        if record['screen_v41']['mae']<record['screen_v4']['mae'] and record['train_v41']['mae']<record['train_v4']['mae']:
            model[code]=m
    record['watch_screen']={'alerted':sum(bool(watches(x)) for x in test),'hit':sum(bool(watches(x)) and x['obs']['vis']<3000 for x in test),'new_hit':sum(bool(watches(x)) and x['obs']['vis']<3000<=x['vis'] for x in test),'new_false':sum(bool(watches(x)) and x['obs']['vis']>=3000 and x['vis']>=3000 for x in test)}
    record['accepted_research']=code in model;report[code]=record
    print(code,record['train_n'],record['screen_n'],record['accepted_research'],record['screen_v4']['mae'],record.get('screen_v41',{}).get('mae'),record['watch_screen'])
report['all_screen']={'v4':score(all_test,lambda x:x['vis']),'v41':score(all_test,lambda x:adjust(x,model.get(x['code'])))}
args.output.write_text(json.dumps({'schema':1,'description':'Cool season station-only bounded ridge; archived samples; research only','sites':model},indent=2))
args.report.write_text(json.dumps(report,indent=2));print(report['all_screen'])
