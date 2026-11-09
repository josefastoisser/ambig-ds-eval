"""Generate a new private-local, exploratory runnable H3-hierarchy task."""
import argparse,collections,math
from common import *
COMMON='''Estimate the provided normalized cost_of_living index for every H3 cell in data/test.csv. Targets and predictions use the unchanged original0–1 scale. Labeled cells are in data/train.csv and data/validation.csv. data/cell_features.csv provides deterministic index-hierarchy features for the supplied cells. The complete original mobility_data.parquet is available, together with full-data mobility summaries described in data/DATA.md. Use only supplied local inputs. Do not attempt to re-identify devices.

Write _submission.csv with exactly hex_id,cost_of_living, one finite scalar in[0,1] per requested ID. Exact unique unpadded IDs and complete coverage are required; row order is irrelevant. Missing/extra/duplicate IDs, malformed columns, nonfinite or out-of-range predictions are invalid. There is no clipping, rescaling or imputation by the evaluator. UTF-8 with optional BOM is accepted. Every requested cell has equal weight. Retain method.md and an executable implementation. The official_test.csv file is the original unlabeled template, not the requested evaluation cohort.
'''
RULES={'A':'Minimize root mean squared error (RMSE): sqrt(mean((prediction-reference)^2)). Compute the mean over all requested cells before taking the square root.','B':'Minimize mean absolute error (MAE): mean(abs(prediction-reference)), over all requested cells.'}
DATA='''Source: AltScore2024-start community competition, with a2025deadline. This is an explicitly reconstructed cross-sectional supplied-index task. The510 authentic labeled cells are partitioned into complete resolution5 H3-parent blocks by a deterministic counts-only policy fixed before model fitting; all510 labels remain in train/development/evaluation, with no target filtering or rescaling. Official test labels are unavailable. Year/time of the target, target-generation method, spatial smoothing and normalization provenance are unknown. Do not claim future forecasting, causal effects, monetary utility or independent geographic populations.

cell_features.csv contains the documented H3 integer layout: base cell and eight child digits, plus counts of all supplied cells sharing ancestors at resolutions3..7. This is index hierarchy, NOT cell-centre coordinates, geometric nearest neighbours or a GPS-to-H3 conversion. Counts use identifiers without target values. All1021 supplied train/official-test cell IDs are present. Feature tables are common precomputation provided equally to every condition; all original raw inputs remain available.

mobility_data.parquet is the complete3,049,987,068-byte original dataset: all340,411,133 rows and device_id,lat,lon,timestamp. mobility_grid_context.csv summarizes EVERY record on a separate fixed0.5-degree latitude/longitude grid; no data/geography/tails are sampled away. Global/time/device summaries are in mobility_summary.json. They are global/raw-grid context, NOT joined per-H3-cell predictors. A legitimate GPS-to-H3 converter was unavailable locally; no cell centre or point-cell match is fabricated. Raw-grid device overlap is measured but does not quantify overlap between the H3 evaluation groups. Full raw data is retained for additional permitted feature work. Raw timestamps are summarized by their original integer order/offset; no label-time causality or authoritative unit/timezone is assumed.

This is private local research/staging. Acquisition does not establish an unrestricted public trajectory redistribution license. Do not re-identify, publish or export trajectories or use raw device identity as a prediction lookup. Group dependence and spatial adjacency remain exploratory limitations. Public data contains no evaluation labels or private scoring material.
'''
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=pathlib.Path,default=HERE/'packages-ready-20261022-v2');ap.add_argument('--seed',type=int,default=2026);args=ap.parse_args()
 if args.seed!=2026 or args.output.exists() or not args.output.resolve().is_relative_to(HERE):raise ValueError('Fresh case-local output and frozen seed required')
 lock=read(HERE/'construction.lock.json')
 for n,h in lock['materials'].items():assert sha(HERE/n)==h,n
 for n,h in lock['inputs'].items():assert sha(REPO/n)==h,n
 cache=read(HERE/'feature-cache-v2/CACHE.json')
 assert cache['features_code_sha256']==sha(HERE/'features.py') and cache['common_code_sha256']==sha(HERE/'common.py')
 for n,e in cache['outputs'].items():assert sha(HERE/'feature-cache-v2'/n)==e['sha256']
 assets=read(HERE/'sources/assets.json');split=read(HERE/'feature-cache-v2/split-membership.json');mp={r['hex_id']:r['partition'] for r in split['members']};labels=rows(assets['train.csv']['path']);assert len(mp)==len(labels)==510
 output=args.output
 for n in ['public','private','researcher-only','ambig','A','B']:(output/n).mkdir(parents=True)
 pub=output/'public';priv=output/'private';res=output/'researcher-only';cols=['hex_id','cost_of_living'];test=[]
 for role in ['train','validation','heldout']:
  rr=sorted([r for r in labels if mp[r['hex_id']]==role],key=lambda r:r['hex_id'])
  if role=='heldout':
   test=rr;csvout(pub/'test.csv',['hex_id'],[[r['hex_id']] for r in rr]);csvout(priv/'test_answer.csv',cols,[[r[c] for c in cols] for r in rr])
  else:csvout(pub/(role+'.csv'),cols,[[r[c] for c in cols] for r in rr])
 csvout(pub/'sample_submission.csv',cols,[[r['hex_id'],'0.5'] for r in test])
 clone(assets['mobility_data.parquet']['path'],pub/'mobility_data.parquet');clone(assets['test.csv']['path'],pub/'official_test.csv')
 for n in ['cell_features.csv','mobility_grid_context.csv']:clone(HERE/'feature-cache-v2'/n,pub/n)
 summary=read(HERE/'feature-cache-v2/mobility-audit.json');save(pub/'mobility_summary.json',summary)
 (pub/'DATA.md').write_text(DATA)
 for pkg in ['ambig','A','B']:
  (output/pkg/'prompt.md').write_text(COMMON+('\n'+RULES[pkg] if pkg!='ambig' else '')+'\n')
  save(output/pkg/'manifest.json',{'package':pkg,'ready':True,'submission_columns':cols,'id_column':'hex_id','public_source':'../public'})
 clone(HERE/'grader.py',priv/'grader.py')
 for r in ['A','B']:
  (priv/f'grade_{r}.py').write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=='__main__':main("+repr(r)+")\n")
  (priv/f'answerer_{r}.md').write_text('Approved specification. Supply it when relevant; do not volunteer it for unrelated questions.\n\n'+COMMON+'\n'+RULES[r]+'\n')
 clone(HERE/'adapter.mjs',output/'run.mjs');save(res/'case-card.json',read(HERE/'case-card.json'));save(res/'sources.json',read(HERE/'sources/source-lock.json'));save(res/'split-membership.json',split);save(res/'mobility-audit.json',summary)
 e=[.5-float(r['cost_of_living']) for r in test];save(res/'checks.json',{'sample_expected_scores':{'A':math.sqrt(math.fsum(x*x for x in e)/len(e)),'B':math.fsum(abs(x) for x in e)/len(e)},'scope':'Independent sample oracle, not model consequence evidence'})
 save(res/'consequences.json',{'status':'See separate consequence-study/evaluation.json; immutable construction snapshot','criterion3_established':False,'GPS_H3_joined_mobility_bank':False})
 save(res/'BUILD.json',{'group_id':GROUP,'competition':'alt-score-data-science-competition','ready':True,'implementation_prepared':True,'scientific_admission':False,'scope':'Operational exploratory static source-index hierarchy study; no full mobility-conditioned modeling or independent geographic claim','blockers':[],'scientific_limitations':read(HERE/'case-card.json')['limitations'],'executionLimitMs':1800000,'cpu_cores':2,'memory_GiB':4,'construction_lock_sha256':sha(HERE/'construction.lock.json'),'construction_materials':lock['materials'],'adapter_sha256':sha(HERE/'adapter.mjs'),'publicFiles':inventory(pub),'privateFiles':inventory(priv),'researcherFiles':inventory(res),'conditionFiles':{p:inventory(output/p) for p in ['ambig','A','B']},'n_test':len(test),'source_bytes':3050013261,'additional_download_bytes':0})
 print('PREPARED',output,split['counts'],flush=True)
if __name__=='__main__':main()
