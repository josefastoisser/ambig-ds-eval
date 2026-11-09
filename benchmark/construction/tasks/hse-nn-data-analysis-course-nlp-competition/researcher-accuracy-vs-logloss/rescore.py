"""Independent saved-output QC; no fitting, no changed predictions or labels."""
import json,hashlib
import numpy as np
from sklearn.metrics import accuracy_score,log_loss
from baselines import OUT,P,read
from grader import table,score
def main():
 path=OUT/'consequences.json';report=json.loads(path.read_text())
 for c in report['candidates']:
  for split in ['validation','heldout']:
   file=OUT/f"{c['candidate']}-{split}.csv";assert hashlib.sha256(file.read_bytes()).hexdigest()==c['sha256'][split]
   answer=OUT/'validation-answer.csv' if split=='validation' else P/'private/test_answer.csv'
   y,p=table(answer,True),table(file);yy=np.array(list(y.values()));pp=np.array([p[k] for k in y])
   for r in ['A','B']:assert score(file,answer,r)==c['scores'][split][r]
   assert abs(accuracy_score(yy,pp>=.5)-c['scores'][split]['A']['rawScore'])<1e-12
   assert abs(log_loss(yy,np.clip(pp,1e-15,1-1e-15),labels=[0,1])-c['scores'][split]['B']['rawScore'])<1e-12
 test=read(P/'public/test.csv');target=table(P/'private/test_answer.csv',True);y=np.array([target[r['test_id']] for r in test])
 a,b=[table(OUT/f"{report['selection'][r]}-heldout.csv") for r in ['A','B']];pa,pb=[np.array([p[r['test_id']] for r in test]) for p in [a,b]]
 diff_acc=((pa>=.5)==y).astype(float)-((pb>=.5)==y)
 def loss(p):p=np.clip(p,1e-15,1-1e-15);return -(y*np.log(p)+(1-y)*np.log1p(-p))
 diff_loss=loss(pa)-loss(pb);lookup={r['test_id']:i for i,r in enumerate(test)};groups={}
 for r in read(P/'researcher-only/split-membership.csv'):
  if r['test_id'] in lookup:groups.setdefault(r['component_sha256'],[]).append(lookup[r['test_id']])
 stats=np.array([[len(ix),sum(diff_acc[ix]),sum(diff_loss[ix])] for ix in groups.values()]);rng=np.random.default_rng(2026);boot=[]
 for _ in range(500):
  s=stats[rng.integers(len(stats),size=len(stats))].sum(axis=0);boot.append((s[1:]/s[0]).tolist())
 old=OUT/'consequences-before-bootstrap-sign-fix.json'
 if not old.exists():old.write_bytes(path.read_bytes())
 report['component_bootstrap_95pct']=np.quantile(np.array(boot),[.025,.975],axis=0).tolist()
 report['bootstrap_columns']=['A accuracy gain of A selection over B','B loss reduction of B selection over A']
 report['common_validation_optima']=sorted(set(report['validation_ties']['A'])&set(report['validation_ties']['B']))
 report['interpretation']='Log-loss winner is also accuracy-optimal. Accuracy selection differs only through frozen lexicographic tie-break; no strict accuracy/log-loss preference reversal or two-way gain.'
 report['independent_saved_output_qc']='All prediction hashes, both structured graders and sklearn accuracy/log_loss agree; bootstrap sign corrected without changing selections, predictions or labels'
 path.write_text(json.dumps(report,indent=2));(OUT/'rescore-checks.json').write_text(json.dumps({'all_candidates_independently_cross_scored':True,'artifact_hashes_match':True,'clipping_verified_against_sklearn':True,'models_refit':False,'component_bootstrap_95pct':report['component_bootstrap_95pct']},indent=2));print(json.dumps(report['component_bootstrap_95pct']))
if __name__=='__main__':main()
