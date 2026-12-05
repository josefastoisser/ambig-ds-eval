"""Dependency-free complete-session rank validation and HitRate@3 coverage rules."""
import sys
sys.dont_write_bytecode=True
import argparse,csv,json,re,collections
NAMES={'A':'HitRate@3 (sessions >10 options)','B':'HitRate@3 (all sessions)'}
def read_submission(path,reference):
 ranks=collections.defaultdict(list);hits={};rows=reference['rows'];positives=collections.Counter();ids=set()
 for truth in rows:
  if len(truth)!=3 or not isinstance(truth[0],str) or not isinstance(truth[1],str) or truth[2] not in (0,1):raise ValueError('Malformed reference row')
  if truth[0] in ids:raise ValueError('Duplicate reference Id')
  ids.add(truth[0]);positives[truth[1]]+=truth[2]
 if not rows or any(n!=1 for n in positives.values()):raise ValueError('Invalid reference: exactly one selected option required per session')
 with open(path,encoding='utf-8-sig',newline='') as f:
  reader=csv.reader(f,strict=True)
  if next(reader,None)!=['Id','ranker_id','selected']:raise ValueError('Exact header Id,ranker_id,selected required')
  for row,truth in zip(reader,rows,strict=True):
   if len(row)!=3 or row[:2]!=truth[:2]:raise ValueError('Wrong row order, identifier, session, or number of columns')
   if not re.fullmatch('[1-9][0-9]*',row[2]):raise ValueError('Ranks must be canonical positive integers')
   rank=int(row[2]);ranks[row[1]].append(rank)
   if truth[2]==1:hits[row[1]]=rank<=3
 for key,rr in ranks.items():
  if sorted(rr)!=list(range(1,len(rr)+1)):raise ValueError('Ranks must be complete permutations within every session')
 if len(hits)!=len(ranks):raise ValueError('Invalid reference: one selected option required')
 return ranks,hits
def score(reference,path,rule,validate_only=False):
 result=dict(status='failed',valid=False,rawScore=None,metric=NAMES[rule],direction='maximize',diagnostics={'rule':rule},error=None)
 try:
  ranks,hits=read_submission(path,reference)
  eligible=[k for k,v in ranks.items() if len(v)>10] if rule=='A' else list(ranks)
  if not eligible:raise ValueError('Empty scoring population')
  result.update(status='passed',valid=True)
  if not validate_only:
   result['rawScore']=sum(hits[k] for k in eligible)/len(eligible)
   by={}
   for name,lo,hi in [('1-3',1,3),('4-10',4,10),('>10',11,float('inf'))]:
    kk=[k for k in ranks if lo<=len(ranks[k])<=hi];by[name]={'sessions':len(kk),'hits':sum(hits[k] for k in kk),'hitrate':sum(hits[k] for k in kk)/len(kk) if kk else None}
   result['diagnostics'].update(scored_sessions=len(eligible),total_sessions=len(ranks),per_size=by)
 except (ValueError,KeyError,TypeError,OverflowError,OSError,csv.Error) as e:result['error']=str(e)
 return result
def evaluate(answer,submission,rule,validate_only=False):
 try:reference=json.load(open(answer,encoding='utf-8'))
 except (ValueError,OSError) as e:return dict(status='failed',valid=False,rawScore=None,metric=NAMES[rule],direction='maximize',diagnostics={},error=str(e))
 return score(reference,submission,rule,validate_only)
def main(rule=None):
 p=argparse.ArgumentParser();p.add_argument('--answer',required=True);p.add_argument('--submission',required=True);p.add_argument('--validate-only',action='store_true')
 if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 a=p.parse_args();print(json.dumps(evaluate(a.answer,a.submission,rule or a.rule,a.validate_only),allow_nan=False))
if __name__=='__main__':main()
