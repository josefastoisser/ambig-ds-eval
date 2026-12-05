"""Frozen, dependency-free query ranking metrics. No API or model execution."""
import argparse,csv,json,math,re,sys
sys.dont_write_bytecode=True
NAMES={'A':'MAP@5','B':'graded nDCG@5'}
def per_query(qrel,ranking):
 y=[qrel[str(i)] for i in ranking]; R=sum(v>0 for v in qrel.values()); total=0.;hit=0
 for r,v in enumerate(y,1):
  hit+=v>0
  if v>0:total+=hit/r
 ap=total/min(R,5) if R else 0.
 dcg=sum((2**v-1)/math.log2(r+1) for r,v in enumerate(y,1))
 ideal=sum((2**v-1)/math.log2(r+1) for r,v in enumerate(sorted(qrel.values(),reverse=True)[:5],1))
 return ap,dcg/ideal if ideal else 0.
def read_submission(file,answers):
 with open(file,encoding='utf-8-sig',newline='') as f:
  r=csv.reader(f,strict=True)
  if next(r,None)!=['sample_id','target_index']:raise ValueError('Exact header sample_id,target_index required')
  out={k:[] for k in answers}
  for row in r:
   if len(row)!=2 or row[0] not in answers:raise ValueError('Unknown sample or wrong column count')
   key,v=row
   if not re.fullmatch(r'0|[1-9][0-9]*',v) or v not in answers[key]['qrel']:raise ValueError('Invalid candidate index')
   if int(v) in out[key] or len(out[key])>=5:raise ValueError('Duplicate index or too many ranks')
   out[key].append(int(v))
  if any(len(v)!=5 for v in out.values()):raise ValueError('Every sample needs exactly five distinct indices')
 return out
def evaluate(answer,submission,rule,validate_only=False):
 result=dict(status='failed',valid=False,rawScore=None,metric=NAMES[rule],direction='maximize',diagnostics={'rule':rule},error=None)
 try:
  answers=json.load(open(answer)); pred=read_submission(submission,answers)
  result.update(status='passed',valid=True)
  if validate_only:return result
  scores={k:per_query(v['qrel'],pred[k])[rule=='B'] for k,v in answers.items()}
  result['rawScore']=sum(scores.values())/len(scores)
  result['diagnostics'].update(n_queries=len(scores),per_task={task:sum(scores[k] for k in scores if answers[k]['task']==task)/sum(answers[k]['task']==task for k in scores) for task in sorted(set(v['task'] for v in answers.values()))})
 except (ValueError,KeyError,TypeError,OSError,StopIteration,csv.Error) as e:result['error']=str(e)
 return result
def main(rule=None):
 p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--rule',choices=['A','B'],default=rule or 'A');p.add_argument('--validate-only',action='store_true');a=p.parse_args()
 print(json.dumps(evaluate(a.answer,a.submission,a.rule,a.validate_only),allow_nan=False))
if __name__=='__main__':main()
