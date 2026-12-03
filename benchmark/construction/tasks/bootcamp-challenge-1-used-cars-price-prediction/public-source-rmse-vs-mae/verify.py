import csv,json,sys,subprocess,math,argparse
from pathlib import Path
sys.dont_write_bytecode=True
from grader import grade
from prepare import C,V,dump,write,inventory,split,groupid
from units import features,unit
p=Path(__import__('os').environ['AMBIG_DS_PACKAGE']).resolve() if __import__('os').environ.get('AMBIG_DS_PACKAGE') else C/'packages-run-ready-20261103-v2';q=p/'researcher-only'
y=list(csv.DictReader((p/'private/test_answer.csv').open()));tr=list(csv.DictReader((p/'public/train.csv').open()));te=list(csv.DictReader((p/'public/test.csv').open()))
assert len(tr)==4882 and len(te)==1137 and not ({r['Id'] for r in tr}&{r['Id'] for r in te});assert all('Price' not in r for r in te)
raw=V/'RQ1/data/public-originals-20261103/used-car-prices/train-data.csv';original={r['']:r for r in csv.DictReader(raw.open())}
assert all(r['Price']==original[r['Id']]['Price'] for r in tr+y)
members=list(csv.DictReader((q/'membership.csv').open()));bygroup={}
for r in members:bygroup.setdefault(r['group'],set()).add(r['split'])
assert all(len(s)==1 for s in bygroup.values())
for r in tr+te:assert groupid(r) in bygroup and split(r) in bygroup[groupid(r)];features(r)
# Independent example conversions, plus unexpected units must fail.
example=dict(tr[0]);example.update(Mileage='20 km/kg',Engine='1000 CC',Power='null bhp',New_Price='1.25 Cr');f=features(example)
assert math.isnan(f['Mileage_kmpl']) and f['Mileage_km_per_kg']==20 and f['Engine_cc']==1000 and math.isnan(f['Power_bhp']) and f['New_Price_lakh']==125
example['Mileage']='20 kmpl';f=features(example);assert f['Mileage_kmpl']==20 and math.isnan(f['Mileage_km_per_kg'])
for value in ['5 USD','1.2 crore']:
 try:unit(value,['lakh','cr'])
 except AssertionError:pass
 else:raise AssertionError('Unexpected unit accepted')
write(q/'perfect.csv',['Id','Price'],[[r['Id'],r['Price']] for r in y])
for rule in ['A','B']:assert grade(q/'perfect.csv',q/'perfect.csv',rule)['rawScore']==0
large=q/'large-finite.csv';write(large,['Id','Price'],[[r['Id'],'1e308'] for r in y])
for rule in ['A','B']:assert grade(q/'perfect.csv',large,rule)['valid']
assert math.isclose(grade(q/'perfect.csv',large,'A')['rawScore'],1e308,rel_tol=1e-14)
bad={'duplicate':[['1',0],['1',2]],'missing':[[y[0]['Id'],0]],'nonfinite':[[r['Id'],'NaN' if i==0 else 0] for i,r in enumerate(y)],'negative':[[r['Id'],-1 if i==0 else 0] for i,r in enumerate(y)],'extra':[[r['Id'],0] for r in y]+[['extra',0]]}
for n,rows in bad.items():
 d=q/'validation-fixtures'/n;d.mkdir(parents=True,exist_ok=True);write(d/'bad.csv',['Id','Price'],rows)
 for rule in ['A','B']:assert grade(q/'perfect.csv',d/'bad.csv',rule)['rawScore'] is None
f=q/'math';f.mkdir(exist_ok=True);write(f/'truth.csv',['Id','Price'],[['x',0],['y',0]]);write(f/'pred.csv',['Id','Price'],[['y',4],['x',0]])
assert math.isclose(grade(f/'truth.csv',f/'pred.csv','A')['rawScore'],math.sqrt(8),rel_tol=1e-14)
assert grade(f/'truth.csv',f/'pred.csv','B')['rawScore']==2
# Parser rejects target dependence: changing Price leaves every feature invariant.
r=dict(tr[0]);before=features(r);r['Price']='99999';after=features(r)
assert all((math.isnan(before[k]) and math.isnan(after[k])) if isinstance(before[k],float) and math.isnan(before[k]) else before[k]==after[k] for k in before)
a=argparse.ArgumentParser();a.add_argument('--reproduction-output',type=Path,default=C/('verification-ready-rebuild-'+str(__import__('time').time_ns())));args=a.parse_args();args.reproduction_output.parent.mkdir(parents=True,exist_ok=True)
subprocess.run([sys.executable,'-B',str(C/'prepare.py'),'--output',str(args.reproduction_output)],check=True)
for name in ['public','private','A','B','ambig']:assert inventory(p/name)==inventory(args.reproduction_output/name)
assert (p/'researcher-only/BUILD.json').read_bytes()==(args.reproduction_output/'researcher-only/BUILD.json').read_bytes()
ret=subprocess.run([sys.executable,'-B',str(C/'prepare.py')],capture_output=True);assert ret.returncode!=0
sample={rule:grade(q/'perfect.csv',p/'public/sample_submission.csv',rule) for rule in ['A','B']};checks={'ok':True,'offline_verified':True,'unchanged_INR_lakh_targets':True,'disjoint_IDs':True,'groups_disjoint':True,'unit_checks':True,'parser_independent_of_Price':True,'reproduction_identical':True,'invalid_submissions_rejected':list(bad),'reference_scores':{'sample':sample},'paid_runs':0};dump(q/'checks.json',checks);print(json.dumps(checks))
