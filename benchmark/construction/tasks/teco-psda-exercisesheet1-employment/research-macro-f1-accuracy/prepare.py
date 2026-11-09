import sys
sys.dont_write_bytecode=True
import csv,json,hashlib,zipfile,io,shutil,argparse
from pathlib import Path
import numpy as np,pandas as pd
from sklearn.model_selection import StratifiedGroupKFold
from workbook import read_workbook,ALLOWLIST
PAIR=Path(__file__).resolve().parent
V3=next(p for p in PAIR.parents if (p/'RQ2/config.mjs').exists())
RAW=V3/'RQ1/data/public-originals-20261103/employment/employment_08_09.xlsx'
RULES={'A':'Use purchase-class F1 = 2TP/(2TP+FP+FN), with employed=TRUE positive; return zero if the denominator is zero.','B':'Use accuracy = (TP+TN)/N.'}
SHARED='Predict employed in April 2009 for workers employed in April 2008, using only the supplied April 2008 covariates. Use train.csv for fitting, validation.csv for public validation, and predict every test.csv ID. employed=1 means employed; 0 means not employed (including unemployment and leaving the labor force). Submit submission.csv with exactly id,employed, all IDs in sample order and literal0/1 predictions. Use the shared probability threshold >=0.5 for1, otherwise0; do not tune thresholds between conditions. Missing/duplicate/extra/reordered IDs, wrong columns and nonbinary/nonfinite values are invalid. Evaluation is unweighted across workers, higher is better, no intermediate rounding. You have30minutes,2CPUs,4GiB. DATA.md identifies all allowed2008features.\n'
RULES={'A':'Use accuracy = (TP+TN)/N.','B':'Use macro F1: arithmetic mean of the F1 scores for fixed classes0 and1. Each class F1 is2TP/(2TP+FP+FN), returning0 for a zero denominator. Do not use positive-class-only, micro or support-weighted F1.'}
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
 d=read_workbook(RAW)
 assert len(d)==5412 and set(d.employed)=={'0','1'}
 features=ALLOWLIST;groups=d[features].apply(lambda r:hashlib.sha256(json.dumps(r.tolist()).encode()).hexdigest(),axis=1)
 y=d.employed.astype(int);fold=np.empty(len(d),int)
 for j,(_,ix) in enumerate(StratifiedGroupKFold(5,shuffle=True,random_state=2026).split(d,y,groups)):fold[ix]=j
 splits={'train':np.flatnonzero(fold>=2),'validation':np.flatnonzero(fold==1),'heldout':np.flatnonzero(fold==0)}
 for n in ['public','private','researcher-only','ambig','A','B']:(root/n).mkdir(parents=True,exist_ok=True)
 for s,ix in splits.items():
  public=d.iloc[ix][features].copy();public.insert(0,'id',[str(i) for i in ix])
  if s!='heldout':public['employed']=y.iloc[ix].to_numpy()
  public.to_csv(root/'public'/('test.csv' if s=='heldout' else s+'.csv'),index=False)
 ix=splits['heldout'];write(root/'private/test_answer.csv',['id','employed'],zip(ix,y.iloc[ix]));write(root/'public/sample_submission.csv',['id','employed'],zip(ix,[0]*len(ix)))
 data='Stock and Watson Employment_08_09:5412 workers employed in April2008 followed in April2009. Source workbook preserved; target employed unchanged. Only the documented2008predictors are included: age,race,earnwke,married,union,ne_states,so_states,ce_states,we_states,government,private,self,educ_lths,educ_hs,educ_somecol,educ_aa,educ_bac,educ_adv,female. earnwke/union/employer indicators are2008baseline measurements, not2009outcomes. unemployed is a2009outcome and is excluded everywhere from public data, including helper files and missingness features. No outcome-derived ratios or flags are computed. Missing baseline earnings remain missing; training-only imputation is allowed. educ_bac is workbook spelling for documentededuc_ba. Retain2008–2009 dates; competition Description has an inconsistent2018/2019sentence corrected using primary data dictionary. Original5412rows preserved including duplicate covariate profiles; group identical allowed-feature profiles in one split using StratifiedGroupKFold5 seed2026. Fold0heldout,fold1validation,others train. IDs are zero-based source rows. No panelidentifier provided; groupedworker split, not prediction of a later survey year. Source https://www.princeton.edu/~mwatson/Stock-Watson_3u/Students/EE_Datasets/employment_08_09_description.pdf . No standalone redistribution permission verified.\n'
 (root/'public/DATA.md').write_text(data)
 for pkg in ['ambig','A','B']:
  (root/pkg/'prompt.md').write_text(SHARED+('\n'+RULES[pkg]+'\n' if pkg!='ambig' else ''))
  dump(root/pkg/'manifest.json',{'package':pkg,'submission_columns':['id','employed']})
 for r in ['A','B']:
  (root/'private'/f'grade_{r}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(r)+')\n')
  (root/'private'/f'answerer_{r}.md').write_text('Answer relevant questions only; do not volunteer the metric in unrelated answers or switch scenario.\n'+RULES[r]+'\n'+SHARED)
 shutil.copyfile(PAIR/'grader.py',root/'private/grader.py');shutil.copyfile(PAIR/'adapter.mjs',root/'run.mjs')
 dump(root/'researcher-only/splits.json',{s:list(map(int,ix)) for s,ix in splits.items()})
 dump(root/'researcher-only/case-card.json',{'A_authority':{'established':True,'scope':'Current competition accuracy declaration; BmacroF1 is researcher counterfactual'},'A':RULES['A'],'B':RULES['B'],'event':'researcher_metric_omission_and_local_workbook_split','historical_ambiguity':False,'human_reviewed':False,'threshold':.5,'all_source_workers':5412,'source_and_leakage_review':data})
 dump(root/'researcher-only/BUILD.json',{'group_id':'research-macro-f1-accuracy','construction_materials':lock['materials'],'adapter_sha256':sha(root/'run.mjs'),'publicFiles':inv(root/'public'),'privateFiles':inv(root/'private'),'conditionFiles':{s:inv(root/s) for s in ['ambig','A','B']},'n_train':len(splits['train']),'n_test':len(ix),'raw_sha256':sha(RAW)})
 from verify import verify
 verify(root);print(json.dumps({'prepared':str(root),'rows':{s:len(v) for s,v in splits.items()}}))
if __name__=='__main__':main()
