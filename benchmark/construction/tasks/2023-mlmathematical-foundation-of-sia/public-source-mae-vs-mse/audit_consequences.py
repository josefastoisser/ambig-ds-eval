import csv,json,hashlib,itertools,sys
from pathlib import Path
import numpy as np
from sklearn.metrics import mean_absolute_error,mean_squared_error
sys.dont_write_bytecode=True
from prepare import C,dump
p=C/'packages-final';o=C/'experiments/baselines';report=json.loads((o/'consequences.json').read_text());y=list(csv.DictReader((p/'private/test_answer.csv').open()));ids=[r['ID'] for r in y];truth=[float(r['OT']) for r in y]
for r in report['records']:
 f=o/(r['name']+'-test.csv');assert hashlib.sha256(f.read_bytes()).hexdigest()==r['sha256'];pred=list(csv.DictReader(f.open()));assert [v['ID'] for v in pred]==ids
 vals=[float(v['OT']) for v in pred];assert np.isfinite(vals).all()
 for rule,fn in [('A',mean_absolute_error),('B',mean_squared_error)]:assert np.isclose(fn(truth,vals),r['test'][rule]['rawScore'],rtol=1e-13)
for rule in ['A','B']:assert report['selected_on_validation'][rule]==min(report['records'],key=lambda r:(r['validation'][rule],r['name']))['name']
assert report['selected_on_validation']['A']==report['selected_on_validation']['B']
# All 78 pairs classified once, not just favorable reversals.
assert sum(len(report[k]) for k in ['heldout_pairwise_reversals','ties','common_preferences'])==len(list(itertools.combinations(report['records'],2)))
raw=C.parents[3]/'RQ1/data/public-originals-20261103/ett-temperature/ETTh1.csv';assert hashlib.sha256(raw.read_bytes()).hexdigest()==json.loads((C/'raw.lock.json').read_text())['sha256']
result={'passed':True,'all_saved_outputs_independently_scored':True,'candidate_count':len(report['records']),'pairwise_reversals':len(report['heldout_pairwise_reversals']),'common_preferences':len(report['common_preferences']),'ties':len(report['ties']),'validation_selected_common_winner':report['selected_on_validation']['A'],'selected_adaptation_effect':'null; identical predictions under both selections','main_adaptation_two_way_gain_gate_passed':False,'raw_unchanged':True,'human_reviewed':False,'paid_runs':0}
dump(o/'consequence-qc.json',result);print(json.dumps(result))
