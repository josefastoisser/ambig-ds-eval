"""Local dating models and frozen selection on internal public validation.

The released evaluation labels are PREVIOUSLY EXPOSED, never freshly untouched.
No external pretrained model, network call, boundary filtering or private tuning.
"""
import argparse
import csv
import json
from pathlib import Path
import platform
import sys
import time
import zipfile
sys.dont_write_bytecode=True
import numpy as np
import scipy
import sklearn
from sklearn.feature_extraction.text import HashingVectorizer,TfidfTransformer
from sklearn.linear_model import SGDClassifier
from sklearn.naive_bayes import MultinomialNB
from threadpoolctl import threadpool_limits
from common import HERE,read,save,sha,write_csv
from grader import COLUMNS

GRID=np.array([(c,d) for c in range(1,6) for d in range(1,11)])

def rows(p):
 with Path(p).open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))
def truncated(text):return ' '.join(text.split()[:600])
def decode(p,method):
 p=np.asarray(p,dtype=np.float64);p=p/p.sum(axis=1,keepdims=True)
 if method=='joint_mode':return GRID[np.argmax(p,axis=1)]
 if method=='timeline_lower_median':return GRID[(np.cumsum(p,axis=1)>=.5).argmax(axis=1)]
 if method=='component_lower_medians':
  cube=p.reshape(-1,5,10)
  return np.column_stack(((np.cumsum(cube.sum(axis=2),axis=1)>=.5).argmax(axis=1)+1,
                          (np.cumsum(cube.sum(axis=1),axis=1)>=.5).argmax(axis=1)+1))
 raise ValueError('Unknown decoder')
def posterior(model,x,n):
 p=np.zeros((x.shape[0],n),dtype=np.float32)
 p[:,np.asarray(model.classes_,dtype=int)]=model.predict_proba(x)
 if not np.isfinite(p).all() or (p<0).any() or (p.sum(axis=1)<=0).any():raise ValueError('Invalid model posterior')
 return p
def product(c,d):return (c[:,:,None]*d[:,None,:]).reshape(-1,50)
def score(labels,pred):
 delta=np.abs(labels-pred)
 return {'A':float(-np.abs((10*labels[:,0]+labels[:,1])-(10*pred[:,0]+pred[:,1])).mean()),
         'B':float(-(delta[:,0]/4+delta[:,1]/9).mean()/2)}
def prediction(path,ids,array):
 write_csv(path,COLUMNS,[{'id':k,'century_label':str(c),'decade_label':str(d)} for k,(c,d) in zip(ids,array)])

def select(root,out):
 if out.exists():raise FileExistsError('Require fresh study output')
 for n,h in read(HERE/'construction.lock.json')['materials'].items():assert sha(HERE/n)==h,n
 bank=read(HERE/'candidate-bank.json');out.mkdir(parents=True)
 (out/'validation').mkdir();(out/'evaluation-exposed').mkdir();(out/'posteriors').mkdir()
 public=root/'public';tr=rows(public/'train.csv');va=rows(public/'validation.csv');te=rows(public/'test.csv')
 y=np.array([[int(r[c]) for c in COLUMNS[1:]] for r in tr]);yv=np.array([[int(r[c]) for c in COLUMNS[1:]] for r in va])
 joint=(y[:,0]-1)*10+y[:,1]-1
 feature_start=time.monotonic()
 vectorizer=HashingVectorizer(n_features=65536,alternate_sign=False,norm=None,dtype=np.float32,preprocessor=truncated,lowercase=True)
 # A custom preprocessor overrides sklearn's lowercase stage; explicitly lowercase
 # inside the generator to keep the frozen representation unambiguous.
 counts=[]
 with zipfile.ZipFile(public/'texts.zip') as z:
  for name,data in [('train',tr),('validation',va),('evaluation-exposed',te)]:
   start=time.monotonic()
   counts.append(vectorizer.transform(z.read(r['text_path']).decode('utf-8').lower() for r in data))
   print('Vectorized',name,len(data),'seconds',round(time.monotonic()-start,2),flush=True)
 transformer=TfidfTransformer();tfidf=[transformer.fit_transform(counts[0]),transformer.transform(counts[1]),transformer.transform(counts[2])]
 feature_seconds=time.monotonic()-feature_start
 post={};timing={}
 def fit(name,model,x,target,inputs,size):
  start=time.monotonic();model.fit(x,target);result=[posterior(model,t,size) for t in inputs]
  timing[name]=time.monotonic()-start;print('Fitted',name,round(timing[name],2),'seconds',flush=True);return result
 def sgd(alpha):return SGDClassifier(loss='log_loss',alpha=alpha,max_iter=8,tol=None,average=True,random_state=2026,n_jobs=2)
 with threadpool_limits(limits=2):
  for alpha in (.1,1):
   name='joint_nb_alpha_'+str(alpha);post[name]=fit(name,MultinomialNB(alpha=alpha),counts[0],joint,counts[1:],50)
  for alpha in (1e-5,1e-4):
   name='joint_sgd_alpha_'+('1e-5' if alpha==1e-5 else '1e-4')
   post[name]=fit(name,sgd(alpha),tfidf[0],joint,tfidf[1:],50)
  post['joint_ensemble']=[np.mean([p[i] for p in post.values()],axis=0) for i in (0,1)]
  heads={}
  for family,model_kind,matrices in [('nb',lambda:MultinomialNB(alpha=1),counts),('sgd',lambda:sgd(1e-5),tfidf)]:
   heads[family]=[fit('specialist_'+family+str(j),model_kind(),matrices[0],y[:,j]-1,matrices[1:],size) for j,size in [(0,5),(1,10)]]
   post['component_'+family]=[product(heads[family][0][i],heads[family][1][i]) for i in (0,1)]
  post['hybrid_sgdC_nbD']=[product(heads['sgd'][0][i],heads['nb'][1][i]) for i in (0,1)]
  post['hybrid_nbC_sgdD']=[product(heads['nb'][0][i],heads['sgd'][1][i]) for i in (0,1)]
  post['common_ensemble']=[(post['joint_ensemble'][i]+post['component_sgd'][i])/2 for i in (0,1)]
 assert set(post)==set(bank['posterior_models'])
 scores={}
 for name,pair in sorted(post.items()):
  np.savez_compressed(out/'posteriors'/(name+'.npz'),validation=pair[0],evaluation_exposed=pair[1])
  for decoder in bank['decoders']:
   key=name+'__'+decoder
   pv=decode(pair[0],decoder);pe=decode(pair[1],decoder)
   prediction(out/'validation'/(key+'.csv'),[r['id'] for r in va],pv)
   prediction(out/'evaluation-exposed'/(key+'.csv'),[r['id'] for r in te],pe)
   scores[key]=score(yv,pv)
 chosen={r:sorted(scores,key=lambda k:(-scores[k][r],k))[0] for r in ('A','B')}
 result={'phase':'internal_public_validation_selection','selected':chosen,'common_winner':chosen['A']==chosen['B'],'candidate_count':len(scores),
         'validation_scores':scores,'evaluation_labels_read_by_this_phase':False,'evaluation_previously_exposed':True,
         'bank_sha256':sha(HERE/'candidate-bank.json'),'code_sha256':sha(Path(__file__)),'build_sha256':sha(root/'researcher-only/BUILD.json'),
         'public_hashes':{p.name:sha(p) for p in public.iterdir() if p.is_file()},
         'prediction_hashes':{role:{p.name:sha(p) for p in sorted((out/role).glob('*.csv'))} for role in ('validation','evaluation-exposed')},
         'posterior_hashes':{p.name:sha(p) for p in sorted((out/'posteriors').glob('*.npz'))},
         'fit_seconds':timing,'feature_seconds':feature_seconds,'budget_seconds':1800,'versions':{'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__,'sklearn':sklearn.__version__},
         'training_examples':len(tr),'validation_examples':len(va),'evaluation_examples':len(te),'no_boundary_filter':True}
 save(out/'selection.json',result)
 print(json.dumps({'selected':chosen,'candidates':len(scores),'new_evaluation_labels_read':False,'prior_exposure':True}))

def evaluate(root,out):
 if (out/'evaluation-results.json').exists():raise FileExistsError('Preserve prior study result')
 selection=read(out/'selection.json');bank=read(HERE/'candidate-bank.json')
 assert selection['code_sha256']==sha(Path(__file__)) and selection['bank_sha256']==sha(HERE/'candidate-bank.json')
 assert selection['build_sha256']==sha(root/'researcher-only/BUILD.json')
 for role,entries in selection['prediction_hashes'].items():
  for name,h in entries.items():assert sha(out/role/name)==h
 for name,h in selection['posterior_hashes'].items():assert sha(out/'posteriors'/name)==h
 # First new model-performance use of the released/exposed labels in this study.
 refs=rows(root/'private/test_answer.csv');truth=np.array([[int(r[c]) for c in COLUMNS[1:]] for r in refs])
 values={};predictions={}
 for rule in ('A','B'):
  p={r['id']:r for r in rows(out/'evaluation-exposed'/(selection['selected'][rule]+'.csv'))}
  pred=np.array([[int(p[r['id']][c]) for c in COLUMNS[1:]] for r in refs])
  predictions[rule]=pred;diff=np.abs(truth-pred)
  values[rule]={'A':-np.abs((10*truth[:,0]+truth[:,1])-(10*pred[:,0]+pred[:,1])).astype(float),
                'B':-(diff[:,0]/4+diff[:,1]/9)/2}
 gains={'A':values['A']['A']-values['B']['A'],'B':values['B']['B']-values['A']['B']}
 group_map={}
 with (HERE/'audit/content-groups.jsonl').open() as f:
  for line in f:
   r=json.loads(line)
   if r['source_split']=='valid':group_map[r['id']]=r['normalized_content_sha256']
 names,index=np.unique([group_map[r['id']] for r in refs],return_inverse=True)
 counts=np.bincount(index);rng=np.random.default_rng(2026);intervals={}
 for rule,diff in gains.items():
  sums=np.bincount(index,weights=diff);cluster=[];chunk=[]
  for _ in range(bank['uncertainty']['replicates']):
   pick=rng.integers(0,len(names),size=len(names));cluster.append(sums[pick].sum()/counts[pick].sum())
   chunk.append(diff[rng.integers(0,len(diff),size=len(diff))].mean())
  se=diff.std(ddof=1)/np.sqrt(len(diff))
  intervals[rule]={'mean_gain':float(diff.mean()),'normalized_content_cluster_95':np.quantile(cluster,[.025,.975]).tolist(),
       'independent_chunk_95':np.quantile(chunk,[.025,.975]).tolist(),
       'assumed_dependence_inflation_95':{str(m):[float(diff.mean()-1.96*se*np.sqrt(m)),float(diff.mean()+1.96*se*np.sqrt(m))] for m in (10,100,1000)},
       'dependence_note':'Content groups are NOT books/authors. Inflations are assumptions, not recovered grouping.'}
 margin=bank['practical_margins']
 numerical=(intervals['A']['mean_gain']>margin['A_decade_bins'] and intervals['B']['mean_gain']>margin['B_normalized_components'] and all(x['normalized_content_cluster_95'][0]>0 for x in intervals.values()))
 result={'phase':'complete_exposed_evaluation_after_frozen_validation_selection','selection_sha256':sha(out/'selection.json'),
         'selected':selection['selected'],'common_winner':selection['common_winner'],'scores':{r:{s:float(x.mean()) for s,x in scores.items()} for r,scores in values.items()},
         'gains':intervals,'practical_margins':margin,'numerical_exploratory_two_way_gate_passed':bool(numerical),'criterion3_established':False,
         'scientific_gate':'Previously exposed public evaluation labels and missing book/author groups; no confirmatory independent heldout inference.',
         'evaluation_rows':len(refs),'content_clusters':len(names),'book_clusters_recovered':False,'evaluation_previously_exposed':True,
         'new_validation_selection_frozen_before_scoring':True,'new_evaluation_is_freshly_untouched':False,'human_reviewed':False,
         'null_common_and_one_way_outcomes_retained':True,'new_bank_after_evaluation':False}
 save(out/'evaluation-results.json',result);print(json.dumps(result,indent=2))

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=HERE/'packages-final');p.add_argument('--output',type=Path,required=True)
 m=p.add_mutually_exclusive_group(required=True);m.add_argument('--select',action='store_true');m.add_argument('--evaluate',action='store_true');a=p.parse_args()
 if not a.output.resolve().is_relative_to(HERE):raise ValueError('Study must remain in new construction')
 (select if a.select else evaluate)(a.root,a.output)
