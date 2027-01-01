import sys,json,math,statistics,collections
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path
from sklearn.linear_model import Ridge
import argparse
parser=argparse.ArgumentParser(description="Fit V4.2 on authorized paired records")
parser.add_argument("--pairs",type=Path,required=True)
parser.add_argument("--output",type=Path,required=True)
parser.add_argument("--report",type=Path,required=True)
args=parser.parse_args()
from physics_v42 import features,eligible,adjust,clamp
R=json.loads(args.pairs.read_text())
for x in R:
 x['day']=datetime.fromisoformat(x['time']).astimezone(ZoneInfo('Asia/Bangkok')).date().isoformat()
 x['solar']=x['d']['v40_regimes']['solar']
def score(p,predict):
 a=[];e={str(t):collections.Counter() for t in (3000,1000)}
 for x in p:
  y=min(10000,x['obs']['vis']);v=min(10000,predict(x));a.append(abs(y-v))
  for t in (3000,1000):e[str(t)]['hit' if y<t and v<t else 'false' if y>=t and v<t else 'miss' if y<t else 'correct']+=1
 return dict(n=len(a),mae=round(statistics.mean(a),2),events={k:dict(v) for k,v in e.items()})
model={};report={}
for code in sorted({x['code'] for x in R}):
 a=[x for x in R if x['code']==code and x['obs']['vis'] is not None]
 days=sorted({x['day'] for x in a});cut=days[int(len(days)*.67)]
 train=[x for x in a if x['day']<cut];test=[x for x in a if x['day']>=cut]
 tr=[x for x in train if eligible(x)]
 raw=lambda x:x['d']['member_m']['ecmwf_ifs']
 record={'split_local':cut,'train_n':len(train),'screen_n':len(test),'train_ifs':score(train,raw),'screen_ifs':score(test,raw),'screen_v40':score(test,lambda x:x['vis'])}
 if (code in ('VVTX','VVCA','VVPB') and len(tr)>=45) or (code=='VVDN' and len(tr)>=30):
  fitted=Ridge(alpha=30).fit([features(x) for x in tr],[math.log(clamp(x['obs']['vis'],100,10000)/clamp(raw(x),100,10000)) for x in tr],sample_weight=[3 if x['obs']['vis']<3000 else 1 for x in tr])
  m={'n':len(tr),'coef':[round(float(v),10) for v in fitted.coef_],'intercept':round(float(fitted.intercept_),10),'trained_through':max(x['day'] for x in tr)}
  record['train_v42']=score(train,lambda x:adjust(x,m));record['screen_v42']=score(test,lambda x:adjust(x,m))
  old=record['screen_ifs'];new=record['screen_v42']
  if new['mae']<old['mae'] and record['train_v42']['mae']<record['train_ifs']['mae'] and all(new['events'][t].get('miss',0)<=old['events'][t].get('miss',0) for t in ('3000','1000')):
   model[code]=m
 record['accepted_research']=code in model;report[code]=record
 print(code,json.dumps(record,ensure_ascii=False),flush=True)
args.output.write_text(json.dumps({'schema':1,'description':'Named IFS-only cool-season station-specific ridge; archived METAR, no online observations','sites':model},indent=2))
args.report.write_text(json.dumps(report,indent=2))
