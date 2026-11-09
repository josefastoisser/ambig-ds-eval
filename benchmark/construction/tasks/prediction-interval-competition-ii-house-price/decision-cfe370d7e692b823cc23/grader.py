"""Common Winkler loss; B adds a reconstructed empirical coverage gate."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json,math
COLUMNS=['id','pi_lower','pi_upper']

def metrics(y,lower,upper):
 if not y or len(y)!=len(lower) or len(y)!=len(upper):raise ValueError('Nonempty aligned intervals required')
 if any(not math.isfinite(float(v)) for seq in [y,lower,upper] for v in seq):raise ValueError('Finite labels/bounds required')
 if any(l>u for l,u in zip(lower,upper)):raise ValueError('Lower bound exceeds upper bound')
 loss=[(u-l)+20*max(l-v,0)+20*max(v-u,0) for v,l,u in zip(y,lower,upper)]
 if not all(math.isfinite(x) for x in loss):raise ValueError('Numerically unrepresentable interval loss')
 winkler=math.fsum(v/len(y) for v in loss)
 covered=sum(l<=v<=u for v,l,u in zip(y,lower,upper));qualifies=10*covered>=9*len(y)
 utility=1/(1+winkler)
 return {'mean_winkler_loss':winkler,'coverage':covered/len(y),'covered_count':covered,'n':len(y),'required_covered_count':(9*len(y)+9)//10,'coverage_qualified':qualifies,'A_utility':utility,'B_utility':utility if qualifies else 0.}

def read_submission(path):
 with open(path,encoding='utf-8-sig',newline='') as f:
  r=csv.reader(f,strict=True)
  if next(r,None)!=COLUMNS:raise ValueError('Expected exact header id,pi_lower,pi_upper')
  rows=list(r)
 if not rows or any(len(x)!=3 or not x[0] for x in rows):raise ValueError('Nonempty rows with ID and two bounds required')
 if len({r[0] for r in rows})!=len(rows):raise ValueError('Duplicate ID')
 lo=[float(r[1]) for r in rows];up=[float(r[2]) for r in rows]
 if not all(math.isfinite(x) for x in lo+up):raise ValueError('Bounds must be finite')
 if any(l>u for l,u in zip(lo,up)):raise ValueError('Crossed intervals')
 return [r[0] for r in rows],lo,up

def evaluate(answer,submission,rule,validate_only=False):
 out={'status':'failed','valid':False,'rawScore':None,'metric':'mean Winkler loss' if rule=='A' else 'coverage-gated Winkler ranking utility','direction':'minimize' if rule=='A' else 'maximize','diagnostics':{'rule':rule},'error':None}
 try:
  with open(answer,newline='',encoding='utf-8') as f:
   reader=csv.DictReader(f);truth=list(reader)
  ids,lower,upper=read_submission(submission)
  if ids!=[r['id'] for r in truth]:raise ValueError('IDs/order must exactly match the sample submission')
  if not validate_only:
   result=metrics([float(r['sale_price']) for r in truth],lower,upper)
   out['rawScore']=result['mean_winkler_loss'] if rule=='A' else result['B_utility'];out['diagnostics'].update(result)
   out['diagnostics']['eligibility']='ranked' if rule=='A' or result['coverage_qualified'] else 'coverage_failed'
   out['diagnostics']['coverage_failure_is_malformed']=False
  out.update(status='passed',valid=True)
 except (OSError,ValueError,KeyError,TypeError,OverflowError,csv.Error) as exc:out.update(status='failed',valid=False,rawScore=None,error=str(exc))
 return out

def main(rule=None):
 p=argparse.ArgumentParser();p.add_argument('--submission',required=True);p.add_argument('--answer',required=True);p.add_argument('--validate-only',action='store_true')
 if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 a=p.parse_args();print(json.dumps(evaluate(a.answer,a.submission,rule or a.rule,a.validate_only),allow_nan=False))
if __name__=='__main__':main()
