"""V3 reuses the completed fixed v2 study; no model fitting or reselection."""
from common import HERE,read,sha,verified_sources
import json

def empirical_decoders(prices,weights):
 """Mean and lower weighted median of the SAME empirical distribution."""
 if len(prices)!=len(weights) or not prices or min(weights)<0 or sum(weights)<=0:raise ValueError('Invalid distribution')
 total=sum(weights);mean=sum(p*w for p,w in zip(prices,weights))/total
 cumulative=0
 for price,weight in sorted(zip(prices,weights)):
  cumulative+=weight
  if cumulative>=total/2:return float(mean),float(price)
 raise AssertionError('Unreachable')


def verify_reuse():
 verified_sources()
 p=read(HERE/'study-reuse-provenance.json')
 for name,item in p['copied_files'].items():
  assert sha(HERE/name)==item['sha256']==sha(item['source_path']),name
 result=read(HERE/'reused-v2-study/evaluation/results.json')
 assert not result['two_way_diagnostic_passed']
 return {'ok':True,'new_model_fits':0,'new_model_selection':False,'new_heldout_study':False,'original_case':p['reused_from_case'],'original_result':result}
if __name__=='__main__':print(json.dumps(verify_reuse(),indent=2))
