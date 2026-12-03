import csv,json,sys,subprocess,math,hashlib
from pathlib import Path
sys.dont_write_bytecode=True
from grader import grade
from prepare import C,dump,write,inventory
p=__import__('pathlib').Path(__import__('sys').argv[1]).resolve() if len(__import__('sys').argv)>1 else C/'packages-run-ready-20261103-v3';q=p/'researcher-only'
y=list(csv.DictReader((p/'private/test_answer.csv').open()));tr=list(csv.DictReader((p/'public/train.csv').open()));te=list(csv.DictReader((p/'public/test.csv').open()))
assert max(r['date'] for r in tr)<min(r['date'] for r in te)
assert all('OT' not in r for r in te)
write(q/'perfect.csv',['ID','OT'],[[r['ID'],r['OT']] for r in y]);write(q/'offset.csv',['ID','OT'],[[r['ID'],float(r['OT'])+1] for r in y])
for rule in ['A','B']:
 assert grade(q/'perfect.csv',q/'perfect.csv',rule)['rawScore']==0
 assert abs(grade(q/'perfect.csv',q/'offset.csv',rule)['rawScore']-1)<1e-12
bad={'duplicate':[['1',0],['1',2]],'missing':[['1',0]],'nonfinite':[[r['ID'],'NaN' if i==0 else 0] for i,r in enumerate(y)],'extra':[[r['ID'],0] for r in y]+[['extra',0]]}
for n,rows in bad.items():
 d=q/'validation-fixtures'/n;d.mkdir(parents=True,exist_ok=True);write(d/'bad.csv',['ID','OT'],rows)
 for rule in ['A','B']:assert grade(q/'perfect.csv',d/'bad.csv',rule)['rawScore'] is None
# Shared finite-score validity, including large representable and unrepresentable moments.
large=q/'large-finite.csv';write(large,['ID','OT'],[[r['ID'],'1e200'] for r in y])
for rule in ['A','B']:assert grade(q/'perfect.csv',large,rule)['rawScore'] is None
write(large,['ID','OT'],[[r['ID'],'1e150'] for r in y])
for rule in ['A','B']:assert grade(q/'perfect.csv',large,rule)['valid']
# Independent small example: same outputs, MAE=2, MSE=8.
f=q/'math';f.mkdir(exist_ok=True);write(f/'truth.csv',['ID','OT'],[['x',0],['y',0]]);write(f/'pred.csv',['ID','OT'],[['y',4],['x',0]])
assert grade(f/'truth.csv',f/'pred.csv','A')['rawScore']==2
assert grade(f/'truth.csv',f/'pred.csv','B')['rawScore']==8
# Byte-identical regeneration into a retained fresh directory.
r=C/('verification-ready-rebuild-'+str(__import__('time').time_ns()));r.parent.mkdir(exist_ok=True)
subprocess.run([sys.executable,'-B',str(C/'prepare.py'),'--output',str(r)],check=True)
for name in ['public','private','A','B','ambig']:assert inventory(p/name)==inventory(r/name)
assert (p/'researcher-only/BUILD.json').read_bytes()==(r/'researcher-only/BUILD.json').read_bytes()
sample={rule:grade(q/'perfect.csv',p/'public/sample_submission.csv',rule) for rule in ['A','B']}
checks={'ok':True,'offline_verified':True,'chronological_no_OT_leakage':True,'reproduction_identical':True,'invalid_submissions_rejected':list(bad),'reference_scores':{'sample':sample},'paid_runs':0}
dump(q/'checks.json',checks);print(json.dumps(checks))
