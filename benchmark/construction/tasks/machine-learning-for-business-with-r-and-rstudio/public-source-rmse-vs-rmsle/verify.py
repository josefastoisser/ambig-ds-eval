import csv,json,sys,subprocess,math
from pathlib import Path
sys.dont_write_bytecode=True
from grader import grade
from prepare import C,V,dump,write,inventory,sha
p=Path(__import__('os').environ['AMBIG_DS_PACKAGE']).resolve() if __import__('os').environ.get('AMBIG_DS_PACKAGE') else C/'packages-run-ready-20261103-v2';q=p/'researcher-only'
y=list(csv.DictReader((p/'private/test_answer.csv').open()));tr=list(csv.DictReader((p/'public/train.csv').open()));te=list(csv.DictReader((p/'public/test.csv').open()))
assert len(tr)==1168 and len(te)==292 and not ({r['Id'] for r in tr}&{r['Id'] for r in te});assert all('SalePrice' not in r for r in te)
raw=V/'RQ1/data/public-originals-20261103/ames-housing/train.csv';original={r['Id']:r['SalePrice'] for r in csv.DictReader(raw.open())}
assert all(r['SalePrice']==original[r['Id']] for r in tr+y)
write(q/'perfect.csv',['Id','SalePrice'],[[r['Id'],r['SalePrice']] for r in y])
for rule in ['A','B']:assert grade(q/'perfect.csv',q/'perfect.csv',rule)['rawScore']==0
large=q/'large-finite.csv';write(large,['Id','SalePrice'],[[r['Id'],'1e308'] for r in y])
for rule in ['A','B']:assert grade(q/'perfect.csv',large,rule)['valid']
assert math.isclose(grade(q/'perfect.csv',large,'A')['rawScore'],1e308,rel_tol=1e-14)
bad={'duplicate':[['1',0],['1',2]],'missing':[[y[0]['Id'],0]],'nonfinite':[[r['Id'],'NaN' if i==0 else 0] for i,r in enumerate(y)],'negative':[[r['Id'],-1 if i==0 else 0] for i,r in enumerate(y)],'extra':[[r['Id'],0] for r in y]+[['extra',0]]}
for n,rows in bad.items():
 d=q/'validation-fixtures'/n;d.mkdir(parents=True,exist_ok=True);write(d/'bad.csv',['Id','SalePrice'],rows)
 for rule in ['A','B']:assert grade(q/'perfect.csv',d/'bad.csv',rule)['rawScore'] is None
f=q/'math';f.mkdir(exist_ok=True);write(f/'truth.csv',['Id','SalePrice'],[['x',0],['y',3]]);write(f/'pred.csv',['Id','SalePrice'],[['y',0],['x',3]])
assert math.isclose(grade(f/'truth.csv',f/'pred.csv','A')['rawScore'],3,rel_tol=1e-14)
assert abs(grade(f/'truth.csv',f/'pred.csv','B')['rawScore']-math.log(4))<1e-14
# Shared domain includes zero; wrong headers are invalid for both.
write(f/'zero.csv',['Id','SalePrice'],[['x',0],['y',0]])
for rule in ['A','B']:assert grade(f/'truth.csv',f/'zero.csv',rule)['valid']
write(f/'wrong.csv',['Id','Wrong'],[['x',0],['y',0]])
for rule in ['A','B']:assert not grade(f/'truth.csv',f/'wrong.csv',rule)['valid']
import argparse
a=argparse.ArgumentParser();a.add_argument('--reproduction-output',type=Path,default=C/('verification-ready-rebuild-'+str(__import__('time').time_ns())));args=a.parse_args()
r=args.reproduction_output;r.parent.mkdir(parents=True,exist_ok=True)
subprocess.run([sys.executable,'-B',str(C/'prepare.py'),'--output',str(r)],check=True)
for name in ['public','private','A','B','ambig']:assert inventory(p/name)==inventory(r/name)
assert (p/'researcher-only/BUILD.json').read_bytes()==(r/'researcher-only/BUILD.json').read_bytes()
# Source-change and overwrite guards are exercised without mutating preserved inputs.
ret=subprocess.run([sys.executable,'-B',str(C/'prepare.py')],capture_output=True);assert ret.returncode!=0
sample={rule:grade(q/'perfect.csv',p/'public/sample_submission.csv',rule) for rule in ['A','B']}
checks={'ok':True,'offline_verified':True,'unchanged_dollar_targets':True,'disjoint_IDs':True,'reproduction_identical':True,'invalid_submissions_rejected':list(bad),'independent_boundary_formulas':True,'zero_valid_both_rules':True,'reference_scores':{'sample':sample},'paid_runs':0};dump(q/'checks.json',checks);print(json.dumps(checks))
