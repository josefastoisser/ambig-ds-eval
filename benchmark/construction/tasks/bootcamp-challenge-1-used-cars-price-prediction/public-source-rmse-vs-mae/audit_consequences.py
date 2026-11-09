import csv,json,hashlib,itertools,sys
import numpy as np
from sklearn.metrics import root_mean_squared_error,mean_absolute_error
sys.dont_write_bytecode=True
from prepare import C,V,dump,sha
p=C/'packages-final';o=C/'experiments/baselines';report=json.loads((o/'consequences.json').read_text());y=list(csv.DictReader((p/'private/test_answer.csv').open()));ids=[r['Id'] for r in y];truth=np.array([float(r['Price']) for r in y]);vy=list(csv.DictReader((o/'validation-answer.csv').open()));vids=[r['Id'] for r in vy];vtruth=np.array([float(r['Price']) for r in vy])
for r in report['records']:
 for scope,expected,yt in [('test',ids,truth),('validation',vids,vtruth)]:
  f=o/(r['name']+'-'+scope+'.csv');pred=list(csv.DictReader(f.open()));assert [v['Id'] for v in pred]==expected
  vals=np.array([float(v['Price']) for v in pred]);assert np.isfinite(vals).all() and (vals>=0).all()
  for rule,score in [('A',root_mean_squared_error(yt,vals)),('B',mean_absolute_error(yt,vals))]:assert np.isclose(score,r[scope][rule]['rawScore'],rtol=1e-13)
  if scope=='test':assert sha(f)==r['artifact_sha256']
for rule in ['A','B']:assert report['selected_on_validation'][rule]==min(report['records'],key=lambda r:(r['validation'][rule]['rawScore'],r['name']))['name']
reversals=ties=common=0
for a,b in itertools.combinations(report['records'],2):
 da=a['test']['A']['rawScore']-b['test']['A']['rawScore'];db=a['test']['B']['rawScore']-b['test']['B']['rawScore']
 if abs(da)<1e-12 or abs(db)<1e-12:ties+=1
 elif da*db<0:reversals+=1
 else:common+=1
assert reversals==len(report['heldout_pairwise_reversals']) and ties==len(report['ties']) and common==len(report['common_preferences'])
raw=json.loads((C/'raw.lock.json').read_text());assert sha(V/raw['path'])==raw['sha256']
effects=report['selected_heldout_effects'];ci_support=effects['A']['paired_group_bootstrap_95_interval'][0]>0 and effects['B']['paired_group_bootstrap_95_interval'][1]<0
assert report['preprocessing_fit_statistic_checks_passed']
result={'passed':True,'preprocessing_fit_statistic_checks':True,'all_saved_validation_and_test_outputs_independently_scored':True,'candidate_count':len(report['records']),'pairwise_reversals':reversals,'common_preferences':common,'ties':ties,'selected_on_validation':report['selected_on_validation'],'selected_effects':effects,'two_way_point_gains':report['two_way_point_gains'],'two_way_uncertainty_support':ci_support,'main_adaptation_acceptance':'pending human assessment of effect sizes and uncertainty; point reversal alone does not establish acceptance','raw_unchanged':True,'human_reviewed':False,'paid_runs':0};dump(o/'consequence-qc.json',result);print(json.dumps(result))
