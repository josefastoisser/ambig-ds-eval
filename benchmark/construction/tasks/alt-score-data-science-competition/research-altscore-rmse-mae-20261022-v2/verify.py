"""Source, independent metric, matching and byte-rebuild checks; no models."""
import argparse,decimal,importlib.util,math,random,tempfile,time
from common import *
from grader import evaluate
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--root',type=pathlib.Path,default=HERE/'packages-ready-20261022-v2');ap.add_argument('--output',type=pathlib.Path,required=True);ap.add_argument('--reproduce',action='store_true');args=ap.parse_args();root=args.root;out=args.output
 if out.exists():raise FileExistsError(out)
 out.mkdir(parents=True);start=time.monotonic();b=read(root/'researcher-only/BUILD.json')
 for category,directory in [('publicFiles','public'),('privateFiles','private')]:assert inventory(root/directory)==b[category]
 for p in ['ambig','A','B']:assert inventory(root/p)==b['conditionFiles'][p]
 for n,e in b['researcherFiles'].items():assert sha(root/'researcher-only'/n)==e['sha256']
 lock=read(HERE/'construction.lock.json');assert sha(HERE/'construction.lock.json')==b['construction_lock_sha256']
 for n,h in lock['materials'].items():assert sha(HERE/n)==h
 for n,h in lock['inputs'].items():assert sha(REPO/n)==h
 assets=read(HERE/'sources/assets.json');source={r['hex_id']:r['cost_of_living'] for r in rows(assets['train.csv']['path'])};tr=rows(root/'public/train.csv');va=rows(root/'public/validation.csv');te=rows(root/'private/test_answer.csv');combined=tr+va+te
 assert len(combined)==len(source)==510 and {r['hex_id']:r['cost_of_living'] for r in combined}==source
 ids=[{r['hex_id'] for r in rr} for rr in [tr,va,te]];parents=[{parent(x,5) for x in ss} for ss in ids]
 for i in range(3):
  for j in range(i):assert not(ids[i]&ids[j]) and not(parents[i]&parents[j])
 f=rows(root/'public/cell_features.csv');assert len(f)==1021 and len({r['hex_id'] for r in f})==1021
 for r in f:assert [int(r[c]) for c in ['h3_base_cell']+['h3_digit_'+str(i) for i in range(1,9)]]==digits(r['hex_id'])
 audit=read(root/'public/mobility_summary.json');assert audit['rows_all_scanned']==audit['rows_aggregated']==340411133 and audit['excluded_rows']==0 and not audit['GPS_to_H3_conversion_performed']
 grid=rows(root/'public/mobility_grid_context.csv');assert sum(int(r['events']) for r in grid)==340411133
 # Independent high-precision score oracle on random valid vectors.
 rng=random.Random(2026);N=23;case=out/'metric-fixtures';case.mkdir();keys=[f'id{i}' for i in range(N)];csvout(case/'ids.csv',['hex_id'],[[k] for k in keys]);D=decimal.Decimal;ctx=decimal.getcontext();ctx.prec=70
 for trial in range(100):
  truth=[D(rng.randrange(1000001))/D(1000000) for _ in keys];p=[D(rng.randrange(1000001))/D(1000000) for _ in keys]
  csvout(case/'answer.csv',['hex_id','cost_of_living'],zip(keys,map(str,truth)));csvout(case/'prediction.csv',['hex_id','cost_of_living'],zip(keys,map(str,p)));errors=[a-t for a,t in zip(p,truth)];expected={'A':float((sum(x*x for x in errors)/N).sqrt()),'B':float(sum(abs(x) for x in errors)/N)}
  for rule in ['A','B']:
   result=evaluate(case/'prediction.csv',case/'ids.csv',case/'answer.csv',rule);assert result['valid'] and abs(result['rawScore']-expected[rule])<2e-15
 invalids=['hex_id,cost_of_living\n'+keys[0]+',0.5\n','hex_id,cost_of_living\n'+''.join(k+',nan\n' for k in keys),'hex_id,cost_of_living\n'+''.join(k+',1.1\n' for k in keys),'hex_id,wrong\n'+''.join(k+',0.5\n' for k in keys)]
 for i,text in enumerate(invalids):
  (case/'invalid.csv').write_text(text)
  for rule in ['A','B']:
   z=evaluate(case/'invalid.csv',case/'ids.csv',case/'answer.csv',rule);assert not z['valid'] and z['rawScore'] is None
 reproduced=None
 if args.reproduce:
  rebuild=out/'rebuild';subprocess.run([sys.executable,'-B',str(HERE/'prepare.py'),'--output',str(rebuild)],check=True);left=inventory(root);right=inventory(rebuild);assert left==right;save(out/'reproduction-inventory.json',right);reproduced=len(left)
 save(out/'checks.json',{'ok':True,'independent_decimal_score_checks':200,'invalid_checks':8,'genuine_labels_exactly_preserved':510,'complete_raw_rows_summarized':340411133,'input_h3_feature_rows':1021,'all_source_and_material_hashes_verified':True,'per_cell_GPS_matching_claimed':False,'actual_parent_group_split_disjoint':True,'geographic_independence_certified':False,'reproduced_files':reproduced,'seconds':time.monotonic()-start,'no_models_or_network':True})
 print(json.dumps(read(out/'checks.json'),indent=2))
if __name__=='__main__':main()
