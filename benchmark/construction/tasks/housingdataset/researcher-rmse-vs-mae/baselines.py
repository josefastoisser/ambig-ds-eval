import os
os.environ.setdefault('OMP_NUM_THREADS','2')
os.environ.setdefault('OPENBLAS_NUM_THREADS','2')
import json,csv,hashlib
from pathlib import Path
import numpy as np
import sklearn
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge,HuberRegressor
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from grader import score
from prepare import COLS,write,sha
HERE=Path(__file__).resolve().parent;P=HERE/'packages-final';OUT=HERE/'consequence-validation'
def load(p):
 with p.open() as f:r=list(csv.DictReader(f))
 return r,np.array([[float(x[k]) for k in COLS[1:-1]] for x in r]),np.array([float(x['MedHouseVal']) for x in r]) if 'MedHouseVal' in r[0] else None
def main():
 OUT.mkdir(exist_ok=False)
 tr,X,y=load(P/'public/train.csv');vr,V,vy=load(P/'public/validation.csv');te,T,_=load(P/'public/test.csv')
 va=OUT/'validation-answer.csv';write(va,['id','MedHouseVal'],vr)
 models={'mean':None,'median':None,'ridge':make_pipeline(StandardScaler(),Ridge(alpha=10)),'huber':make_pipeline(StandardScaler(),HuberRegressor(max_iter=500))}
 for loss in ['squared_error','absolute_error']:
  for leaves in [15,31]:models[f'hgb-{loss}-{leaves}']=HistGradientBoostingRegressor(loss=loss,max_leaf_nodes=leaves,max_iter=150,learning_rate=.08,min_samples_leaf=30,early_stopping=False,random_state=2026)
 results=[]
 for name,m in models.items():
  if m is not None:m.fit(X,y)
  scores={};hashes={}
  for split,rs,x,answer in [('validation',vr,V,va),('heldout',te,T,P/'private/test_answer.csv')]:
   pred=m.predict(x) if m is not None else np.full(len(x),np.mean(y) if name=='mean' else np.median(y))
   file=OUT/f'{name}-{split}.csv';write(file,['id','MedHouseVal'],[{'id':r['id'],'MedHouseVal':repr(float(z))} for r,z in zip(rs,pred)])
   scores[split]={k:score(file,answer,k) for k in ['A','B']};hashes[split]=sha(file)
  results.append({'candidate':name,'scores':scores,'prediction_sha256':hashes})
 selected={k:min(results,key=lambda r:r['scores']['validation'][k]['rawScore'])['candidate'] for k in ['A','B']}
 a,b=[next(r for r in results if r['candidate']==selected[k]) for k in ['A','B']]
 # Paired geographic-cell bootstrap; reflects within-heldout cell uncertainty,
 # not robustness across independent regional holdouts.
 targets=np.array(list(__import__('grader').table(P/'private/test_answer.csv').values()))
 predictions={r['candidate']:np.array(list(__import__('grader').table(OUT/f"{r['candidate']}-heldout.csv").values())) for r in [a,b]}
 groups={}
 for i,r in enumerate(te):groups.setdefault((int(np.floor(float(r['longitude']))),int(np.floor(float(r['latitude'])))),[]).append(i)
 cells=list(groups.values());rng=np.random.default_rng(2026);deltas={'A':[],'B':[]}
 for _ in range(500):
  ix=np.concatenate([cells[j] for j in rng.integers(len(cells),size=len(cells))]);ea=predictions[a['candidate']][ix]-targets[ix];eb=predictions[b['candidate']][ix]-targets[ix]
  deltas['A'].append(float(np.sqrt(np.mean(eb**2))-np.sqrt(np.mean(ea**2))))
  deltas['B'].append(float(np.mean(abs(ea))-np.mean(abs(eb))))
 report={'candidate_bank_frozen_before_heldout_selection':True,'selection_only':'public validation; no refit','selection':selected,'common_winner':selected['A']==selected['B'],'candidates':results,'selected_heldout_gains':{'A':b['scores']['heldout']['A']['rawScore']-a['scores']['heldout']['A']['rawScore'],'B':a['scores']['heldout']['B']['rawScore']-b['scores']['heldout']['B']['rawScore']},'geographic_cell_bootstrap_95pct':{k:np.quantile(v,[.025,.975]).tolist() for k,v in deltas.items()},'uncertainty_limit':'One regional extrapolation split; cells are not independent guarantees','numpy':np.__version__,'sklearn':sklearn.__version__,'paid_runs':0}
 (OUT/'consequences.json').write_text(json.dumps(report,indent=2));print(json.dumps({k:report[k] for k in ['selection','common_winner','selected_heldout_gains','geographic_cell_bootstrap_95pct']}))
if __name__=='__main__':main()
