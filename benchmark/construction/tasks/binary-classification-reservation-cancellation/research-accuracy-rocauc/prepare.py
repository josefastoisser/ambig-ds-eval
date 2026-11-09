import sys
sys.dont_write_bytecode=True
import csv,json,hashlib,zipfile,io,shutil,argparse
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
PAIR=Path(__file__).resolve().parent
V3=next(p for p in PAIR.parents if (p/'RQ2/config.mjs').exists())
RAW=V3/'RQ1/data/public-originals-20261103/reservation-cancellation/train.csv'
RULES={'A':'Use ROC AUC on the submitted booking_status probabilities, positive class1; give half credit for positive-negative probability ties. Do not threshold before computing AUC.','B':'Use accuracy at the fixed threshold0.5: probability>=0.5 predicts class1; otherwise class0. Apply this only when computing accuracy; retain the same probability file.'}
SHARED='Predict booking_status=1 probability for every test booking from its features. Preserve the source encoding0/1; class1 denotes cancellation under the public mapping reviewed in DATA.md. Use train.csv for training and validation.csv for public validation. Submit submission.csv with exactly id,booking_status, every ID in sample order and a finite probability in[0,1]. Do not submit different artifacts or change calibration between scoring rules. Evaluation is unweighted, higher is better. Accuracy uses fixed>=0.5, including equality; ROC AUC uses continuous probabilities with average-rank ties. Missing/duplicate/extra/reordered IDs, wrong columns and out-of-range/nonfinite probabilities are invalid. You have30minutes,2CPUs,4GiB. DATA.md discloses the S3E7source and duplicate-group split.\n'
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def dump(p,o):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(o,sort_keys=True,indent=2)+'\n')
def inv(p):return {f.relative_to(p).as_posix():{'bytes':f.stat().st_size,'sha256':sha(f)} for f in sorted(p.rglob('*')) if f.is_file()}
def write(p,cols,rows):
 p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('w',newline='') as f:w=csv.writer(f,lineterminator='\n');w.writerow(cols);w.writerows(rows)
def main():
 p=argparse.ArgumentParser();p.add_argument('--output',type=Path,default=PAIR/'packages-run-ready-20261103-v2');a=p.parse_args();root=a.output
 if root.exists():raise SystemExit('Refusing existing build')
 lock=json.loads((PAIR/'construction.lock.json').read_text())
 for n,h in lock['materials'].items():assert sha(PAIR/n)==h,'Construction changed'
 assert sha(RAW)==lock['raw_sha256'] and sha(PAIR/'sources/task.json')==lock['task_sha256']
 d=pd.read_csv(RAW,dtype=str).drop(columns=['id'])
 assert len(d)==42100 and d.booking_status.value_counts().to_dict()=={'0':25596,'1':16504}
 features=[c for c in d if c!='booking_status'];groups=d[features].apply(lambda r:hashlib.sha256(json.dumps(r.tolist()).encode()).hexdigest(),axis=1)
 y=d.booking_status.astype(int);fold=np.empty(len(d),int)
 for j,(_,ix) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=2026).split(d,y,groups)):fold[ix]=j
 splits={'train':np.flatnonzero(fold>=2),'validation':np.flatnonzero(fold==1),'heldout':np.flatnonzero(fold==0)}
 for n in ['public','private','researcher-only','ambig','A','B']:(root/n).mkdir(parents=True,exist_ok=True)
 for s,ix in splits.items():
  public=d.iloc[ix][features].copy();public.insert(0,'id',[str(i) for i in ix])
  if s!='heldout':public['booking_status']=y.iloc[ix].to_numpy()
  public.to_csv(root/'public'/('test.csv' if s=='heldout' else s+'.csv'),index=False)
 ix=splits['heldout'];write(root/'private/test_answer.csv',['id','booking_status'],zip(ix,y.iloc[ix]));write(root/'public/sample_submission.csv',['id','booking_status'],zip(ix,[0]*len(ix)))
 data='Public Playground Series S3E7 train.csv is used as a source substitution for the linked classroom competition binary-classification-reservation-cancellation. These42100synthetically generated labeled bookings are not claimed to be that classroom competition exact split or its private labels. Source labels0:25596,1:16504are preserved. Positive means source numeric1; public original-dataset analysis mapsNot_Canceled->0,Canceled->1, while readable organizer text does not independently detail numeric mapping. No label inversion based on classbalance or modeling outcomes. Identical full booking-feature profiles, excluding id and booking_status, are grouped in one split using StratifiedGroupKFold5 seed2026:fold0heldout,fold1validation,otherstrain. All42100rows retained including duplicates and conflicting labels. No real customer/groupidentifier exists, so this is exact-profile duplicate control, not verified customer-disjoint sampling. id is source rowposition (equal sourceid0..42099), excluded from model features. Public source data were already synthetically generated; no new synthetic rows/labels or resampling are introduced. Both graders consume the same probability artifact; no selected-metric or scenario mapping is disclosed in public data documentation. Previous-booking counts are supplied bookinghistory inputs, not current target. No targetderivedfeatures are generated. This is grouped syntheticbooking generalization, not a chronological production forecast.\n'
 (root/'public/DATA.md').write_text(data)
 for pkg in ['ambig','A','B']:
  (root/pkg/'prompt.md').write_text(SHARED+('\n'+RULES[pkg]+'\n' if pkg!='ambig' else ''))
  dump(root/pkg/'manifest.json',{'package':pkg,'submission_columns':['id','booking_status']})
 for r in ['A','B']:
  (root/'private'/f'grade_{r}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(r)+')\n')
  (root/'private'/f'answerer_{r}.md').write_text('Answer relevant questions only; do not volunteer the metric in unrelated answers or switch scenario.\n'+RULES[r]+'\n'+SHARED)
 shutil.copyfile(PAIR/'grader.py',root/'private/grader.py');shutil.copyfile(PAIR/'adapter.mjs',root/'run.mjs')
 dump(root/'researcher-only/splits.json',{s:list(map(int,ix)) for s,ix in splits.items()})
 dump(root/'researcher-only/case-card.json',{'A_authority':{'established':True,'scope':'Saved competition ROC AUC declaration; Baccuracy at0.5 is researcher counterfactual'},'A':RULES['A'],'B':RULES['B'],'event':'researcher_metric_omission_and_original_source_substitution','historical_ambiguity':False,'human_reviewed':False,'threshold':.5,'all_source_bookings':42100,'source_version_change':data})
 dump(root/'researcher-only/BUILD.json',{'group_id':'research-accuracy-rocauc','construction_materials':lock['materials'],'adapter_sha256':sha(root/'run.mjs'),'publicFiles':inv(root/'public'),'privateFiles':inv(root/'private'),'conditionFiles':{s:inv(root/s) for s in ['ambig','A','B']},'n_train':len(splits['train']),'n_test':len(ix),'raw_sha256':sha(RAW)})
 from verify import verify
 verify(root);print(json.dumps({'prepared':str(root),'rows':{s:len(v) for s,v in splits.items()}}))
if __name__=='__main__':main()
