import sys
sys.dont_write_bytecode=True
import csv,json,hashlib,zipfile,io,shutil,argparse
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
PAIR=Path(__file__).resolve().parent
V3=next(p for p in PAIR.parents if (p/'RQ2/config.mjs').exists())
RAW=V3/'RQ1/data/public-originals-20261103/online-shoppers/online-shoppers.zip'
RULES={'A':'Use purchase-class F1 = 2TP/(2TP+FP+FN), with Revenue=TRUE positive; return zero if the denominator is zero.','B':'Use accuracy = (TP+TN)/N.'}
SHARED='''Predict whether an online shopping session ends in a purchase. Revenue=TRUE is positive (1), FALSE is negative (0). Use train.csv for labeled fitting and validation.csv for public validation. Predict every test.csv ID. Use one fixed decision threshold: predict 1 exactly when estimated purchase probability >=0.5, including equality; otherwise predict 0. Do not tune or change the threshold between conditions. Submit submission.csv with exactly id,Revenue, every test ID once in sample order, and literal binary 0 or 1. Missing/duplicate/extra/misordered IDs, wrong columns or nonbinary/nonfinite values are invalid. Evaluation is unweighted over sessions; larger is better. All labels, rows, features and preprocessing are shared. You have 30 minutes, 2 CPUs and 4 GiB. DATA.md documents the original source.\n'''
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
 with zipfile.ZipFile(RAW) as z:d=pd.read_csv(z.open('online_shoppers_intention.csv'),dtype=str)
 assert len(d)==12330 and d.Revenue.value_counts().to_dict()=={'FALSE':10422,'TRUE':1908}
 features=[c for c in d if c!='Revenue'];groups=d[features].apply(lambda r:hashlib.sha256(json.dumps(r.tolist()).encode()).hexdigest(),axis=1)
 y=(d.Revenue=='TRUE').astype(int);fold=np.empty(len(d),int)
 for j,(_,ix) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=2026).split(d,y,groups)):fold[ix]=j
 splits={'train':np.flatnonzero(fold>=2),'validation':np.flatnonzero(fold==1),'heldout':np.flatnonzero(fold==0)}
 for n in ['public','private','researcher-only','ambig','A','B']:(root/n).mkdir(parents=True,exist_ok=True)
 for s,ix in splits.items():
  public=d.iloc[ix][features].copy();public.insert(0,'id',[str(i) for i in ix])
  if s!='heldout':public['Revenue']=y.iloc[ix].to_numpy()
  public.to_csv(root/'public'/('test.csv' if s=='heldout' else s+'.csv'),index=False)
 ix=splits['heldout'];write(root/'private/test_answer.csv',['id','Revenue'],zip(ix,y.iloc[ix]));write(root/'public/sample_submission.csv',['id','Revenue'],zip(ix,[0]*len(ix)))
 data='Original UCI Online Shoppers Purchasing Intention, Sakar and Kastro (2018), DOI10.24432/C5F88Q, CC BY4.0: https://archive.ics.uci.edu/dataset/468/online+shoppers+purchasing+intention+dataset . All12330 original sessions retained,1908TRUE/10422FALSE. SOURCE-VERSION CHANGE: competition22122shop describes500K augmented rows and Rev; this local reconstruction uses original17-feature UCI data and Revenue. No augmented rows, invented labels or resampling. IDs are original zero-based source row positions. Identical-feature sessions grouped into one split with StratifiedGroupKFold5 seed2026: fold0heldout,fold1validation,folds2..4train. User identifiers unavailable; UCI describes distinct users. Raw rows including duplicates are retained; only label spelling TRUE/FALSE ->1/0 is encoded. Positive purchase=TRUE, common threshold0.5, same feature and label population for both rules. PageValues is retained as an original feature; these observational sessions do not establish prospective or causal performance.\n'
 (root/'public/DATA.md').write_text(data)
 for pkg in ['ambig','A','B']:
  (root/pkg/'prompt.md').write_text(SHARED+('\n'+RULES[pkg]+'\n' if pkg!='ambig' else ''))
  dump(root/pkg/'manifest.json',{'package':pkg,'submission_columns':['id','Revenue']})
 for r in ['A','B']:
  (root/'private'/f'grade_{r}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(r)+')\n')
  (root/'private'/f'answerer_{r}.md').write_text('Answer relevant questions only; do not volunteer the metric in unrelated answers or switch scenario.\n'+RULES[r]+'\n'+SHARED)
 shutil.copyfile(PAIR/'grader.py',root/'private/grader.py');shutil.copyfile(PAIR/'adapter.mjs',root/'run.mjs')
 dump(root/'researcher-only/splits.json',{s:list(map(int,ix)) for s,ix in splits.items()})
 dump(root/'researcher-only/case-card.json',{'A_authority':{'established':True,'scope':'Current competition F1 formula; purchase positive and fixed0.5 are explicit local completions'},'A':RULES['A'],'B':RULES['B'],'event':'researcher_metric_omission_and_original_source_substitution','historical_ambiguity':False,'human_reviewed':False,'threshold':.5,'all_source_sessions':12330,'source_version_change':data})
 dump(root/'researcher-only/BUILD.json',{'group_id':'research-accuracy-purchase-f1','construction_materials':lock['materials'],'adapter_sha256':sha(root/'run.mjs'),'publicFiles':inv(root/'public'),'privateFiles':inv(root/'private'),'conditionFiles':{s:inv(root/s) for s in ['ambig','A','B']},'n_train':len(splits['train']),'n_test':len(ix),'raw_sha256':sha(RAW)})
 from verify import verify
 verify(root);print(json.dumps({'prepared':str(root),'rows':{s:len(v) for s,v in splits.items()}}))
if __name__=='__main__':main()
