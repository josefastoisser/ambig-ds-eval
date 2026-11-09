"""Precommitted offline candidates. Private qrels are opened only after outputs freeze."""
import os
for k in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[k]='2'
import sys
sys.dont_write_bytecode=True
import csv,json,math,time,resource,hashlib,itertools,collections
from pathlib import Path
import numpy as np
from scipy import sparse
from sklearn.feature_extraction.text import CountVectorizer,TfidfTransformer,TfidfVectorizer
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression,Ridge
from sklearn.ensemble import HistGradientBoostingRegressor
from threadpoolctl import threadpool_limits
from grader import per_query,evaluate
from prepare import dump,csvwrite,sha
P=Path(__file__).resolve().parent

def run(root):
 start=time.monotonic();dest=root/'researcher-only/consequence-run'
 if dest.exists():raise SystemExit('Refusing prior consequence evidence')
 dest.mkdir();public=root/'public';rows={}
 for split in ['train','validation','test']:
  with (public/(split+'.csv')).open() as f:rows[split]=list(csv.DictReader(f))
 allrows=[dict(r,split=s) for s,rs in rows.items() for r in rs];features={}; base={};labels={r['sample_id']:json.loads(r['qrel']) for s in ['train','validation'] for r in rows[s]}
 bycorpus=collections.defaultdict(list)
 for r in allrows:bycorpus[r['corpus']].append(r)
 for corpus,rs in sorted(bycorpus.items()):
  cs=json.loads((public/'corpora'/(corpus+'.json')).read_text());inds=sorted(map(int,cs));texts=[cs[str(i)] for i in inds]
  if rs[0]['task']=='document':continue
  vector=CountVectorizer(stop_words='english',max_features=50000);counts=vector.fit_transform(texts).tocsr();lens=np.asarray(counts.sum(1)).ravel();N=len(inds);avg=max(lens.mean(),1)
  tfidf=TfidfTransformer();doc=tfidf.fit_transform(counts);df=np.asarray((counts>0).sum(0)).ravel();idf=np.log(1+(N-df+.5)/(df+.5))
  for r in rs:
   q=vector.transform([r['question']]);qt=q.indices; freqs=counts[:,qt].toarray();norm=1.5*(.25+.75*lens/avg)
   bm=(idf[qt]*(freqs*2.5/(freqs+norm[:,None]))).sum(1) if len(qt) else np.zeros(N)
   cos=(doc@tfidf.transform(q).T).toarray().ravel();cov=(freqs>0).mean(1) if len(qt) else np.zeros(N)
   bmnorm=bm/max(bm.max(),1e-9);cosnorm=cos/max(cos.max(),1e-9)
   F=np.column_stack([bmnorm,cosnorm,cov,np.log1p(lens)/10,np.arange(N)/N,np.log1p(bm),np.log1p((freqs>0).sum(1)),cov/(1+np.log1p(lens)),np.ones(N)*math.log1p(len(qt))])
   features[r['sample_id']]=(inds,F);base[r['sample_id']]={'bm25':bmnorm,'tfidf':cosnorm,'common':.5*bmnorm+.5*cosnorm}
 trainchunks=[r for r in rows['train'] if r['task']=='chunk'];X=np.vstack([features[r['sample_id']][1] for r in trainchunks]);y=np.array([labels[r['sample_id']][str(i)] for r in trainchunks for i in features[r['sample_id']][0]])
 scaler=StandardScaler();XX=scaler.fit_transform(X)
 binary=LogisticRegression(C=1,class_weight='balanced',max_iter=300,random_state=2026).fit(XX,y>0)
 graded=HistGradientBoostingRegressor(loss='squared_error',max_iter=100,max_leaf_nodes=15,l2_regularization=1,random_state=2026).fit(X,y)
 for k,(inds,F) in features.items():base[k]['binary']=binary.predict_proba(scaler.transform(F))[:,1];base[k]['graded']=graded.predict(F)
 # Fixed extension: matched model families differ only in binary/gain target.
 # Keep the earlier candidates and a shared strong competitor in the same pool.
 targets={'binary':(y>0).astype(float),'gain':2.**y-1}
 for target,z in targets.items():
  hgb=HistGradientBoostingRegressor(loss='squared_error',max_iter=100,max_leaf_nodes=15,l2_regularization=1,random_state=2026).fit(X,z)
  ridge=Ridge(alpha=10).fit(XX,z)
  for k,(inds,F) in features.items():base[k]['hgb_'+target]=hgb.predict(F);base[k]['ridge_'+target]=ridge.predict(scaler.transform(F))
 # Strong common document solutions use supervised question n-grams; corpus is always the same five types.
 tr=[r for r in rows['train'] if r['task']=='document'];dr=[r for r in allrows if r['task']=='document']
 vec=TfidfVectorizer(ngram_range=(1,2),sublinear_tf=True,min_df=2,max_features=40000);Q=vec.fit_transform([r['question'] for r in tr]);D=vec.transform([r['question'] for r in dr]);Y=np.array([[labels[r['sample_id']][str(i)] for i in range(5)] for r in tr]);models={}
 models['binary']=Ridge(alpha=10,solver='lsqr').fit(Q,(Y>0).astype(float)).predict(D);models['graded']=Ridge(alpha=10,solver='lsqr').fit(Q,2.**Y-1).predict(D)
 for j,r in enumerate(dr):
  base[r['sample_id']]={'bm25':(Y>0).mean(0),'tfidf':(2.**Y-1).mean(0),'common':models['graded'][j],'binary':models['binary'][j],'graded':models['graded'][j]};features[r['sample_id']]=(list(range(5)),None)
  for family in ['hgb','ridge']:
   base[r['sample_id']][family+'_binary']=models['binary'][j]
   base[r['sample_id']][family+'_gain']=models['graded'][j]
 def scale(v):return (v-v.min())/max(np.ptp(v),1e-9)
 for k,v in base.items():
  for w in [0,.25,.5,.75,1]:v['blend_'+str(w)]=(1-w)*scale(v['binary'])+w*scale(v['graded'])
  for w in [0,.25,.5,.75,1]:v['hgb_blend_'+str(w)]=(1-w)*scale(v['hgb_binary'])+w*scale(v['hgb_gain'])
 names=list(next(iter(base.values())));pred={name:{r['sample_id']:[features[r['sample_id']][0][i] for i in sorted(range(len(base[r['sample_id']][name])),key=lambda i:(-base[r['sample_id']][name][i],features[r['sample_id']][0][i]))[:5]] for r in allrows if r['split']!='train'} for name in names}
 val={name:{rule:sum(per_query(labels[r['sample_id']],pred[name][r['sample_id']])[j] for r in rows['validation'])/len(rows['validation']) for j,rule in enumerate(['A','B'])} for name in names}
 chosen={};per_task={}
 for j,rule in enumerate(['A','B']):
  per_task[rule]={task:max(names,key=lambda n:sum(per_query(labels[r['sample_id']],pred[n][r['sample_id']])[j] for r in rows['validation'] if r['task']==task)) for task in ['document','chunk']}
  chosen[rule]=max(names,key=lambda n:val[n][rule]);pred['validation_'+rule+'_task_winners']={r['sample_id']:pred[per_task[rule][r['task']]][r['sample_id']] for r in allrows if r['split']!='train'}
 # The task-wise combinations are candidates too; admit them to the shared pool.
 for name in ['validation_A_task_winners','validation_B_task_winners']:
  val[name]={rule:sum(per_query(labels[r['sample_id']],pred[name][r['sample_id']])[j] for r in rows['validation'])/len(rows['validation']) for j,rule in enumerate(['A','B'])}
 chosen={rule:max(val,key=lambda n:val[n][rule]) for rule in ['A','B']}
 selection={'validation':val,'selected_overall':chosen,'selected_by_task':per_task,'private_labels_loaded':False,'rule_sha256':sha(P/'rules.json'),'candidate_plan':'rules.json frozen before prediction measurement'};dump(dest/'selection-frozen.json',selection)
 for name,pp in pred.items():csvwrite(dest/(name+'.csv'),[{'sample_id':r['sample_id'],'target_index':i} for r in rows['test'] for i in pp[r['sample_id']]],['sample_id','target_index'])
 frozen={n:sha(dest/(n+'.csv')) for n in pred};dump(dest/'predictions-frozen.json',frozen)
 # All candidates and public-validation choices are immutable before this first private-label access.
 results={n:{rule:evaluate(root/'private/test_answer.json',dest/(n+'.csv'),rule) for rule in ['A','B']} for n in pred}
 assert all(v['status']=='passed' for r in results.values() for v in r.values())
 reps={}
 for n,h in frozen.items():reps.setdefault(h,n)
 pairs=[]
 for p,q in itertools.combinations(reps.values(),2):
  a=results[p]['A']['rawScore']-results[q]['A']['rawScore'];b=results[p]['B']['rawScore']-results[q]['B']['rawScore'];pairs.append({'p':p,'q':q,'A_p_minus_q':a,'B_p_minus_q':b,'strict_reversal':a*b < -1e-15,'tie_to_preference':(abs(a)<1e-12)!=(abs(b)<1e-12)})
 report={'scores':results,'distinct_artifacts':len(reps),'candidate_count':len(pred),'pairwise':pairs,'strict_reversals':sum(x['strict_reversal'] for x in pairs),'tie_to_preferences':sum(x['tie_to_preference'] for x in pairs),'private_winners':{rule:max(results,key=lambda n:results[n][rule]['rawScore']) for rule in ['A','B']},'public_selection':selection,'output_hashes':frozen,'wall_seconds':time.monotonic()-start,'max_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'threads':2,'agent_runs':0,'model_api_calls':0,'numpy':np.__version__,'interpretation':'Local supervised/lexical solutions only; no claim to match unavailable API/large-language-model performance. Candidate corpus is public feature data, shared across query splits; qrels stay query-disjoint.'}
 dump(root/'researcher-only/consequences.json',report);print(json.dumps({k:report[k] for k in ['strict_reversals','tie_to_preferences','private_winners','wall_seconds','max_rss_bytes']}))
if __name__=='__main__':
 with threadpool_limits(2):run(Path(sys.argv[1]) if len(sys.argv)>1 else P/'packages-final')
