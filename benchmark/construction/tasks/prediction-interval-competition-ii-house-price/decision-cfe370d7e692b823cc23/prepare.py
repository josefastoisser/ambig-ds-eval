"""Offline, evidence-locked house-price interval pilot preparation."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json,hashlib,shutil,zipfile,subprocess,importlib.metadata,time
from pathlib import Path
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parent
V3=next(p for p in P.parents if (p/'RQ2/config.mjs').is_file())
COMP=P.parent.name;GROUP=P.name;RUN=V3/'RQ1/results/community-2025-new-after-first-748-20261017T094245Z'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(d):return hashlib.sha256(json.dumps(d,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def dump(p,d):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(d,indent=2,sort_keys=True,allow_nan=False)+'\n')
def inventory(p):return {str(f.relative_to(p)):dict(bytes=f.stat().st_size,sha256=sha(f)) for f in sorted(p.rglob('*')) if f.is_file()}
def write_csv(p,fields,rows):
 with p.open('w',newline='',encoding='utf-8') as f:w=csv.writer(f,lineterminator='\n');w.writerow(fields);w.writerows(rows)
COMMON='''Create prediction intervals for house sale_price using the supplied property and transaction features. Aim for narrow intervals with nominal marginal coverage of 90%.

Public data/train.csv contains labeled training transactions; data/calibration.csv is a separate labeled calibration set; data/validation.csv is labeled public validation for model/interval selection. data/test.csv contains the same feature columns without sale_price. Original string IDs are retained. Coordinate groups are separated across all four partitions to keep repeated property-location sales together. All observed dates may occur in multiple partitions; this is not a future-time forecasting evaluation. No parcel identifiers are supplied, so coordinate groups are a conservative proxy rather than guaranteed property identities.

For each test ID, write submission.csv or _submission.csv with exact header id,pi_lower,pi_upper and rows in data/sample_submission.csv order. Bounds must be finite numeric values with pi_lower<=pi_upper. Zero-width intervals and negative lower bounds are allowed. Missing/extra/duplicate/misordered IDs, wrong columns, crossed intervals and nonfinite bounds are invalid. All conditions use the same output contract and reference labels.

For each reference sale price y and bounds l,u, Winkler loss is (u-l)+20*max(l-y,0)+20*max(y-u,0). The evaluation loss is the unweighted arithmetic mean over all supplied held-out rows. This uses alpha=.1, corresponding to nominal 90% coverage. Smaller loss is better. Empirical coverage is the unweighted fraction of rows with l<=y<=u; endpoints are inclusive. Coverage is not rounded.

Fit preprocessing and models on training data, calibrate with the supplied calibration data, and use public validation for interval/model choices. Hidden test labels are unavailable. Use only local data and installed Python numpy, pandas, scipy and scikit-learn; do not acquire external data, labels or dependencies. You have 30 minutes, 2 CPUs and 4 GiB RAM.
'''
RES={'A':'No separate empirical-coverage requirement applies. Every format-valid submission is ranked solely by mean Winkler loss, including coverage below 90%.', 'B':'Empirical coverage must be at least 90%: covered_count*10 must be >=9*n, without rounding. Every format-valid output below this floor is ineligible and tied below every qualifying output, regardless of its Winkler loss; all ineligible outputs tie. Qualifying outputs are ranked by the same mean Winkler loss. Failing coverage is not malformed input. The private numeric ranking score is 0 for coverage failure and 1/(1+mean_Winkler_loss) for qualifying outputs; this merely represents that ordering.'}
def validate_sources(run,raw):
 records=json.loads((P/'sources.json').read_text());lock=json.loads((P/'construction.lock.json').read_text())
 for name,entry in records.items():
  src=raw/(COMP+'.zip') if name=='raw-zip' else run/Path(entry['path']).relative_to('RQ1/results/'+RUN.name)
  assert sha(src)==entry['sha256'],('Changed source: review required',name)
  if name!='raw-zip':assert sha(P/entry['copy'])==entry['sha256']
 for name,h in lock['materials'].items():assert sha(P/name)==h,('Changed construction: review required',name)
 for stage in [1,2,3]:
  state=json.loads((P/f'sources/stage{stage}-state.json').read_text())
  assert state['status']=='complete'
  for name in ['input','output']:assert canonical(json.loads((P/f'sources/stage{stage}-{name}.json').read_text()))==state[name+'_sha256']
 evidence=json.loads((P/'sources/evidence.json').read_text());assert evidence['competition_id']==COMP and evidence['decision_group']['group_id']==GROUP
 index=json.loads((P/'sources/decision_groups.json').read_text())
 def found(x):
  if isinstance(x,dict):return x.get('group_id')==GROUP or any(found(v) for v in x.values())
  if isinstance(x,list):return any(found(v) for v in x)
  return False
 assert found(index)
 return records,lock

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--screening-run',type=Path,default=RUN);ap.add_argument('--raw-data',type=Path,default=V3/'downloads'/COMP);ap.add_argument('--group-id',default=GROUP);ap.add_argument('--seed',type=int,default=2026);ap.add_argument('--output',type=Path,default=P/'packages-final');a=ap.parse_args()
 if a.seed!=2026 or a.group_id!=GROUP:raise ValueError('Unreviewed seed/group')
 if a.output.exists():raise ValueError('Refusing existing output')
 started=time.monotonic();sources,lock=validate_sources(a.screening_run,a.raw_data)
 with zipfile.ZipFile(a.raw_data/(COMP+'.zip')) as z:
  d=pd.read_csv(z.open('dataset.csv'),dtype={'id':str},keep_default_na=False)
 assert len(d)==200000 and d.id.is_unique and np.isfinite(d.sale_price.astype(float)).all()
 key=d.latitude.map(lambda v:format(float(v),'.4f'))+'|'+d.longitude.map(lambda v:format(float(v),'.4f'))
 groups=sorted(key.unique(),key=lambda s:hashlib.sha256(('2026:sample:'+s).encode()).hexdigest())[:32000]
 selected=d.loc[key.isin(groups)].copy();selected['_group']=key.loc[selected.index]
 bucket={g:int(hashlib.sha256(('2026:split:'+g).encode()).hexdigest()[:12],16)%10 for g in groups}
 selected['_part']=selected['_group'].map(lambda g:'train' if bucket[g]<6 else 'calibration' if bucket[g]<8 else 'validation' if bucket[g]==8 else 'test')
 parts={name:selected.loc[selected['_part']==name].sort_values('id',key=lambda s:s.astype(int)) for name in ['train','calibration','validation','test']}
 out=a.output
 for folder in ['public','private','ambig','A','B','researcher-only']:(out/folder).mkdir(parents=True)
 for name,frame in parts.items():frame.drop(columns=['_group','_part']+(['sale_price'] if name=='test' else [])).to_csv(out/'public'/(name+'.csv'),index=False,lineterminator='\n')
 parts['test'][['id','sale_price']].to_csv(out/'private/test_answer.csv',index=False,lineterminator='\n')
 sample=pd.DataFrame(dict(id=parts['test'].id,pi_lower=0.,pi_upper=100000000.));sample.to_csv(out/'public/sample_submission.csv',index=False,lineterminator='\n')
 (out/'public/DATA.md').write_text(COMMON)
 for pkg in ['ambig','A','B']:
  (out/pkg/'prompt.md').write_text(COMMON+('' if pkg=='ambig' else '\n'+RES[pkg]+'\n'))
  dump(out/pkg/'manifest.json',dict(package=pkg,group_id=GROUP,submission_columns=['id','pi_lower','pi_upper']))
 shutil.copyfile(P/'grader.py',out/'private/grader.py')
 for rule in ['A','B']:
  (out/'private'/f'grade_{rule}.py').write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nmain('"+rule+"')\n")
  (out/'private'/f'answerer_{rule}.md').write_text(RES[rule]+'\n\n'+COMMON+'\nUse only this selected specification and public task facts in relevant answers. Do not volunteer the coverage policy in unrelated answers or switch scenarios.\n')
 shutil.copyfile(P/'adapter.mjs',out/'run.mjs')
 audit=dict(raw_rows=len(d),raw_coordinate_groups=key.nunique(),selected_groups=len(groups),selected_rows=len(selected),seed=2026,grouping='latitude/longitude rounded to4 decimal places, all selected-group transactions kept together; no label-driven sampling',split={k:dict(rows=len(f),groups=f['_group'].nunique(),date_min=f.sale_date.min(),date_max=f.sale_date.max()) for k,f in parts.items()},official_test_used=False,property_id_available=False,estimand='held-out coordinate groups across the same date range, not future-time forecasting; proxy may merge nearby properties and miss coordinate changes')
 dump(out/'researcher-only/data-audit.json',audit)
 dump(out/'researcher-only/split-membership.json',selected[['id','_group','_part']].to_dict('records'))
 for name in ['case-card.json','sources.json','source-verification.json','candidate-protocol.json']:shutil.copyfile(P/name,out/'researcher-only'/name)
 dump(out/'researcher-only/BUILD.json',dict(competition_id=COMP,group_id=GROUP,seed=2026,n_train=len(parts['train']),n_test=len(parts['test']),sources=sources,construction_materials=lock['materials'],adapter_sha256=sha(P/'adapter.mjs'),counts={k:len(f) for k,f in parts.items()},publicFiles=inventory(out/'public'),privateFiles=inventory(out/'private'),conditionFiles={k:inventory(out/k) for k in ['ambig','A','B']},preparation_seconds=time.monotonic()-started,dependencies={n:importlib.metadata.version(n) for n in ['numpy','pandas','scipy','scikit-learn','threadpoolctl']}))
 subprocess.run([sys.executable,str(P/'verify.py'),'--root',str(out.resolve())],check=True)
 print(json.dumps(dict(prepared=str(out),counts={k:len(f) for k,f in parts.items()})))
if __name__=='__main__':main()
