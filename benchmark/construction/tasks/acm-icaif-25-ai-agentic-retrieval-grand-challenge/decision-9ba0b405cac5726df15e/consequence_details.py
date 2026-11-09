"""Post-scoring diagnostics only. Never changes predictions, candidates or rules."""
import sys
sys.dont_write_bytecode=True
import json,collections,random,statistics
from pathlib import Path
from grader import per_query,read_submission
from prepare import sha,dump

def run(root):
 report=json.loads((root/'researcher-only/consequences.json').read_text());folder=root/'researcher-only/consequence-run';answers=json.loads((root/'private/test_answer.json').read_text());split=json.loads((root/'researcher-only/split.json').read_text());groups={r['sample_id']:r['question_key'] for r in split if r['partition']=='test'}
 for n,h in report['output_hashes'].items():assert sha(folder/(n+'.csv'))==h
 preds={n:read_submission(folder/(n+'.csv'),answers) for n in report['output_hashes']}
 selection=report['public_selection']['selected_overall'];pairs=list(dict.fromkeys([(selection['A'],selection['B']),('binary','graded'),('hgb_binary','hgb_gain'),('ridge_binary','ridge_gain')]+[(r['p'],r['q']) for r in report['pairwise'] if r['strict_reversal']]))
 details=[]
 for p,q in pairs:
  bygroup=collections.defaultdict(list);counts=collections.Counter()
  for key,a in answers.items():
   x=per_query(a['qrel'],preds[p][key]);y=per_query(a['qrel'],preds[q][key]);d=[u-v for u,v in zip(x,y)];bygroup[groups[key]].append(d)
   if d[0]*d[1]<-1e-15:counts['query_strict_reversal']+=1
   if (abs(d[0])<1e-12)!=(abs(d[1])<1e-12):counts['query_tie_to_preference']+=1
  gs=list(bygroup.values());sums=[[sum(x[j] for x in g) for j in [0,1]] for g in gs];rng=random.Random(2026);boot=[[],[]]
  for _ in range(1000):
   ii=rng.choices(range(len(gs)),k=len(gs));den=sum(len(gs[i]) for i in ii)
   for j in [0,1]:boot[j].append(sum(sums[i][j] for i in ii)/den)
  cis=[]
  for vs in boot:vs.sort();cis.append([vs[24],vs[974]])
  details.append({'p':p,'q':q,'aggregate_p_minus_q':{r:report['scores'][p][r]['rawScore']-report['scores'][q][r]['rawScore'] for r in ['A','B']},'query_counts':dict(counts),'cluster_bootstrap_percentile95':dict(zip(['A','B'],cis))})
 selected=details[0]
 result={'pairs':details,'selection_test':{'A_selected':selection['A'],'B_selected':selection['B'],'delta_A':selected['aggregate_p_minus_q']['A'],'delta_B':-selected['aggregate_p_minus_q']['B'],'interval_A':selected['cluster_bootstrap_percentile95']['A'],'interval_B':[-v for v in reversed(selected['cluster_bootstrap_percentile95']['B'])]},'bootstrap':{'seed':2026,'replicates':1000,'unit':'normalized question group; preserve per-row scoring within each resampled cluster','exploratory_not_a_significance_claim':True},'assessment':'Selection is frozen on public validation before held-out grading. Report the selected pair separately from post-scoring pairwise reversals; the latter are exploratory. This single-split expanded candidate-bank check uses a previously inspected test set and is not an independent confirmation.'}
 dump(root/'researcher-only/consequence-details.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':run(Path(sys.argv[1]))
