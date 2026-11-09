"""Post-scoring exploratory date-block uncertainty; never changes outputs or choices."""
import sys
sys.dont_write_bytecode=True
import json,collections
from pathlib import Path
import numpy as np
from prepare import P,dump,sha
from grader import read,metrics
ORDER=['H','L','None']
def run(root):
 report=json.loads((root/'researcher-only/consequences.json').read_text());folder=root/'researcher-only/consequence-run';selection=report['public_selection']['selected_candidate'];answers=read(root/'private/test_answer.csv');truth=[r[1] for r in answers];split=json.loads((root/'researcher-only/split.json').read_text());time={r['id']:r['t'] for r in split if r['partition']=='test'}
 for name,h in report['artifact_hashes'].items():assert sha(folder/(name+'.csv'))==h
 pairs=[(selection['A'],selection['B']),('all_None','balanced_boosting_minority_x1'),('all_None','balanced_logistic_minority_x1')];dates=sorted(set(time.values()));idx={d:i for i,d in enumerate(dates)};label={v:i for i,v in enumerate(ORDER)};details=[]
 for p,q in pairs:
  predictions={n:read(folder/(n+'.csv')) for n in [p,q]};cms={n:np.zeros((len(dates),3,3),dtype=np.int64) for n in [p,q]}
  for n in [p,q]:
   assert [r[0] for r in predictions[n]]==[r[0] for r in answers]
   for ref,pred in zip(answers,predictions[n],strict=True):cms[n][idx[time[ref[0]]],label[ref[1]],label[pred[1]]]+=1
  def scores(cm):
   den=cm.sum();acc=np.trace(cm)/den;div=cm.sum(0)+cm.sum(1);f1=np.divide(2*np.diag(cm),div,out=np.zeros(3,dtype=float),where=div>0).mean();return np.array([acc,f1])
  for n in [p,q]:assert np.max(np.abs(scores(cms[n].sum(0))-np.array([report['scores'][n][r]['rawScore'] for r in ['A','B']])))<1e-14
  rng=np.random.default_rng(2026);samples=[];length=10;D=len(dates)
  for _ in range(1000):
   starts=rng.integers(0,D,size=(D+length-1)//length);indices=np.array([(int(s)+i)%D for s in starts for i in range(length)])[:D];samples.append(scores(cms[p][indices].sum(0))-scores(cms[q][indices].sum(0)))
  ci=np.quantile(samples,[.025,.975],axis=0)
  details.append({'p':p,'q':q,'margins_p_minus_q':{r:report['scores'][p][r]['rawScore']-report['scores'][q][r]['rawScore'] for r in ['A','B']},'exploratory95_date_block_bootstrap':{r:ci[:,j].tolist() for j,r in enumerate(['A','B'])}})
 result={'pairs':details,'seed':2026,'replicates':1000,'block_length_unique_dates':10,'method':'Circular moving blocks of ten distinct global dates, preserve all tickers/rows for each resampled date; fixed three-class metric even if a replicate lacks a class','scope':'Exploratory uncertainty only. No additional data/rules/models/thresholds selected or tuned. Highly related candidate grid pairs are not independent replications.','minority_test_support':{'H':truth.count('H'),'L':truth.count('L'),'None':truth.count('None')}};dump(root/'researcher-only/consequence-details.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':run(Path(sys.argv[1]) if len(sys.argv)>1 else P/'packages-final')
