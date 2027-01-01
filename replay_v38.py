import local_stubs
from eval_v32 import read_files,S,unpack,calculate_independent,parse_local_dt,dt
from independent_forecast import V37_VERSION,V38_VERSION as VERSION
from physics_v38 import components,height,bracket
from physics_v33 import FT
from dataclasses import asdict
from collections import Counter,defaultdict
from statistics import median
from zoneinfo import ZoneInfo
cut=dt.datetime(2026,12,27,22,tzinfo=ZoneInfo('Asia/Bangkok'))
allowed={'estimated_cloud_top_ft','cloud_type_hint','physics_diagnostics','confidence_note','mos_values'}
C=Counter();spans=defaultdict(list);examples=defaultdict(list);sites=set()
def metrics(r,tag):
 d=r.physics_diagnostics
 L,M,H=[v>=10 for v in (r.cloud_cover_low,r.cloud_cover_mid,r.cloud_cover_high)]
 if not L or M or H:return
 b,t=r.estimated_cloud_base_ft,r.estimated_cloud_top_ft
 C[tag+'_low_only']+=1
 names=[n for n in d['cloud_genus_candidates'] if components(n)]
 if len(d['cloud_genus_candidates'])==1 and len(names)==1 and all(n in ('St','Cu fra') for n in components(names[0])):
  if b is not None and t is not None:
   C[tag+'_St_fra_numeric']+=1
   if (t-b)/FT>850:C[tag+'_St_fra_deep']+=1
 for k,kind in [('cloud_base_band_ft','base'),('cloud_top_band_ft','top')]:
  band0=bracket(d.get(k))
  if band0 and band0[1] is not None:
   width=(band0[1]-band0[0])/FT
   C[tag+'_finite_'+kind+'_bands']+=1
   C[tag+'_wide_'+kind+'_bands']+=width>=2000
   spans[tag+'_'+kind].append(width)
  elif band0:C[tag+'_open_'+kind+'_bands']+=1
  elif (b if kind=='base' else t) is None:C[tag+'_unknown_'+kind]+=1
 if t is not None:C[tag+'_numeric_top']+=1
 if len(names)==1 and names[0]=='St?' and band0 and band0[1] is not None and b is not None:
  spans[tag+'_St_top_band_upper'].append((band0[1]-b)/FT)
for rec in read_files('raw/intcheck_*'):
 u=unpack(rec);s=S[rec['name']];sites.add(s['code'])
 a,qa=calculate_independent(u.inputs,s,cycle=u.cycle,version=V37_VERSION)
 b,qb=calculate_independent(u.inputs,s,cycle=u.cycle,version=VERSION)
 assert qa==qb
 C['valid']+=qb['valid_hours'];C['raw']+=qb['raw_hours'];C['skipped']+=qb['skipped_hours']
 for x,y in zip(a,b,strict=True):
  xx,yy=asdict(x),asdict(y);d=y.physics_diagnostics
  diff=[k for k in xx if k not in allowed and xx[k]!=yy[k]]
  assert not diff,(s['code'],x.forecast_time,diff)
  assert d['visibility_low_scenario_m']==x.physics_diagnostics['visibility_low_scenario_m']
  assert d.get('ceiling_low_scenario_ft')==x.physics_diagnostics.get('ceiling_low_scenario_ft')
  bb,tt=y.estimated_cloud_base_ft,y.estimated_cloud_top_ft
  if bb is not None and tt is not None:assert tt>=bb,(s['code'],y.forecast_time,bb,tt)
  if y.estimated_ceiling_ft is not None and tt is not None:assert tt>=y.estimated_ceiling_ft
  if y.cloud_cover<5:assert bb is None and tt is None
  for k in ('cloud_base_band_ft','cloud_top_band_ft','low_deck_top_band_ft'):
   v=d.get(k)
   if v is not None:assert bracket(v),(s['code'],y.forecast_time,k,v)
  baseband=bracket(d.get('cloud_base_band_ft'));topband=bracket(d.get('cloud_top_band_ft'))
  if topband and topband[1] is not None:
   assert topband[1]>=max([v for v in (bb,y.estimated_ceiling_ft,baseband[0] if baseband else None) if v is not None],default=0)
  if y.weather_code in (45,48) and y.visibility_m<1000:assert y.estimated_ceiling_ft is None
  for n in d.get('cloud_v38_layers',[]):
   if n['source']=='Hồ sơ DATA' and height(n.get('base_ft')) and height(n.get('top_ft')):assert n['top_ft']>=n['base_ft']
   if n['source']=='Ước lượng DATA nền':assert n.get('top_ft') is None
  if parse_local_dt(y.forecast_time)<cut:continue
  C['future']+=1
  C['profile_hours']+=bool(d['cloud_v36_profile_available'])
  C['changed_base_band']+=d['cloud_base_band_ft']!=x.physics_diagnostics['cloud_base_band_ft']
  C['changed_top']+=tt!=x.estimated_cloud_top_ft
  C['changed_top_band']+=d['cloud_top_band_ft']!=x.physics_diagnostics['cloud_top_band_ft']
  C['changed_labels']+=y.cloud_type_hint!=x.cloud_type_hint
  C['old_known_top']+=x.estimated_cloud_top_ft is not None;C['new_known_top']+=tt is not None
  C['recovered_profile_top']+=('top_matching_profile' in d['cloud_v38_geometry_qc'])
  for k in set(d['cloud_v38_geometry_qc']):C[k]+=1
  metrics(x,'old');metrics(y,'new')
  if x.cloud_type_hint.startswith(('St?','Cu fra/St?')) and x.estimated_cloud_base_ft is not None and x.estimated_cloud_top_ft is not None and (x.estimated_cloud_top_ft-x.estimated_cloud_base_ft)/FT>1200 and tt is None and topband and topband[1] is not None and len(examples['shallow'])<8:
   examples['shallow'].append((s['code'],y.forecast_time,x.cloud_type_hint,y.cloud_type_hint,round(bb/FT),round(x.estimated_cloud_top_ft/FT),[round(t/FT) for t in topband]))
  if s['code']=='X-SUBI' and x.physics_diagnostics['cloud_base_band_ft'] and d['cloud_base_band_ft']!=x.physics_diagnostics['cloud_base_band_ft'] and len(examples['subi'])<4:
   examples['subi'].append((s['code'],y.forecast_time,y.cloud_type_hint,x.physics_diagnostics['cloud_base_band_ft'],d['cloud_base_band_ft'],d['cloud_top_band_ft']))
assert len(sites)==45
print('SITES',len(sites),'COUNTS',dict(C))
for k,v in spans.items():print(k,len(v),round(median(v)),round(min(v)),round(max(v)))
for k,v in examples.items():print(k,v)
