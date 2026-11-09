#!/usr/bin/env python3
"""Frozen cheap local candidate bank, public selection, paired held-out evaluation."""
import os
for key in ['OMP_NUM_THREADS','OPENBLAS_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS','NUMEXPR_NUM_THREADS']:os.environ[key]='2'
import argparse
from collections import Counter,defaultdict
import json
from pathlib import Path
import random
import resource
import sys
import time
sys.dont_write_bytecode=True
import numpy as np
from scipy.sparse import csr_matrix
from sklearn.feature_extraction.text import TfidfVectorizer
from threadpoolctl import threadpool_limits,threadpool_info
from case_utils import HERE,sha,save,read_csv,write_csv,inventory
from grader import citations,per_query,grade
from search import open_index,search,extract


def pack(values):
    out=[];seen=set();length=0
    for value in values:
        if value in seen or not value:continue
        n=len(value)+(1 if out else 0)
        if length+n>10000:continue
        out.append(value);seen.add(value);length+=n
        if len(out)==200:break
    return out


def ranklists(c,query,train,vectorizer,matrix,popular,n_docs,qid):
    lexical={kind:search(c,query,200,kind) for kind in ['text','title','focused']}
    ext=extract(c,query)
    similarity=(vectorizer.transform([query])@matrix.T).toarray()[0]
    nn=sorted(range(len(train)),key=lambda i:(-similarity[i],train[i]['query_id']))[:10]
    votes=defaultdict(float)
    for i in nn:
        for cit in citations(train[i]['gold_citations']):votes[cit]+=float(similarity[i])
    neighbor=sorted(votes,key=lambda cit:(-votes[cit],cit))
    lists={k:[cit for cit,_ in v] for k,v in lexical.items()};lists['extraction']=ext;lists['neighbors']=neighbor
    fusion=defaultdict(float)
    for kind,weight in [('text',1.),('title',1.),('focused',1.),('neighbors',2.),('extraction',3.)]:
        for rank,cit in enumerate(lists[kind]):fusion[cit]+=weight/(20+rank)
    lists['hybrid']=sorted(fusion,key=lambda x:(-fusion[x],x))
    # Generic hierarchy expansion applies equally to every retrieved document,
    # independent of reference labels; no held-out query links exist in the DB.
    expanded=defaultdict(float,fusion)
    for cit in lists['hybrid'][:100]:
        rows=c.execute('''select distinct s.alias_citation from documents d join document_members m on m.doc_id=d.doc_id
            join source_rows s on s.source_row=m.source_row where d.citation=? and s.alias_citation is not null''',(cit,)).fetchall()
        for row in rows:expanded[row[0]]+=fusion[cit]*.6
    lists['hybrid_expanded']=sorted(expanded,key=lambda x:(-expanded[x],x))
    rng=random.Random('2026:'+qid);random_ids=rng.sample(range(1,n_docs+1),200)
    lists['random_200']=[c.execute('select citation from documents where doc_id=?',(i,)).fetchone()[0] for i in random_ids]
    lists['largest_legal_200']=pack(lists['hybrid_expanded']+lists['text']+lists['title']+popular)
    for k in [1,5,25,200]:lists['popularity_'+str(k)]=popular[:k]
    strengths={k:[max(0.,-score) for _,score in v] for k,v in lexical.items()}
    strengths['neighbors']=[votes[x] for x in neighbor]
    strengths['hybrid']=[fusion[x] for x in lists['hybrid']]
    strengths['hybrid_expanded']=[expanded[x] for x in lists['hybrid_expanded']]
    return lists,strengths


def predict(rows,c,train,spec,out):
    vectorizer=TfidfVectorizer(lowercase=True,strip_accents='unicode',ngram_range=(1,2),max_features=80000,min_df=1,sublinear_tf=True)
    matrix=vectorizer.fit_transform([x['query'] for x in train])
    pop=Counter(x for row in train for x in citations(row['gold_citations']))
    popular=sorted(pop,key=lambda x:(-pop[x],x))
    n_docs=c.execute('select max(doc_id) from documents').fetchone()[0]
    bank=defaultdict(list);start=time.monotonic()
    for index,row in enumerate(rows):
        lists,strengths=ranklists(c,row['query'],train,vectorizer,matrix,popular,n_docs,row['query_id'])
        def add(name,values):bank[name].append({'query_id':row['query_id'],'predicted_citations':';'.join(pack(values))})
        for method in spec['retrievers']:
            for k in spec['top_k']:add(method+'_k'+str(k),lists[method][:k])
            if method in strengths:
                scores=strengths[method]
                for ratio in spec['stopping_ratios']:
                    chosen=[cit for cit,s in zip(lists[method],scores) if scores and s>=scores[0]*ratio]
                    add(method+'_ratio'+str(ratio),chosen)
        for method in ['random_200','largest_legal_200','popularity_1','popularity_5','popularity_25','popularity_200']:add(method,lists[method])
        if (index+1)%25==0:print('Predicted',index+1,'queries',round(time.monotonic()-start,1),'seconds',flush=True)
    for name,pred in bank.items():write_csv(out/(name+'.csv'),pred,['query_id','predicted_citations'])
    return bank


def scores(bank,truth):
    return {name:{rule:np.array([per_query(citations(row['predicted_citations']),citations(g['gold_citations']),rule) for row,g in zip(rows,truth)]) for rule in ['A','B']} for name,rows in bank.items()}


def bootstrap(diff,groups):
    unique=sorted(set(groups));sums=np.array([diff[np.array(groups)==g].sum() for g in unique]);sizes=np.array([groups.count(g) for g in unique])
    rng=np.random.default_rng(2026);draws=rng.integers(0,len(unique),size=(2000,len(unique)))
    values=sums[draws].sum(axis=1)/sizes[draws].sum(axis=1)
    return {'mean':float(diff.mean()),'ci95':[float(x) for x in np.quantile(values,[.025,.975])],'positive_fraction':float((values>0).mean()),'groups':len(unique),'resamples':2000}


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=HERE/'packages-final');p.add_argument('--output',type=Path);a=p.parse_args()
    root=a.root.resolve();out=(a.output or root/'researcher-only/consequence-study').resolve()
    if not out.is_relative_to(HERE.parent) or out.exists():raise ValueError('Require fresh study directory within this competition')
    out.mkdir(parents=True);start=time.monotonic();spec=json.loads((HERE/'candidate_bank.json').read_text())
    save(out/'frozen-bank.json',{'spec':spec,'candidate_spec_sha256':sha(HERE/'candidate_bank.json'),'code_sha256':sha(HERE/'consequences.py'),'publicFiles':inventory(root/'public'),'test_labels_opened':False})
    train=read_csv(root/'public/train.csv');val=read_csv(root/'public/validation.csv');test=read_csv(root/'public/test.csv');c=open_index(root/'public/corpus.sqlite')
    with threadpool_limits(limits=2):
        # Predictions use queries and public train labels only. Test labels remain unopened.
        both=predict(val+test,c,train,spec,out/'predictions');n=len(val)
    vb={k:v[:n] for k,v in both.items()};tb={k:v[n:] for k,v in both.items()};vs=scores(vb,val)
    selected={rule:min(vs,key=lambda name:(-vs[name][rule].mean(),name)) for rule in ['A','B']}
    va={k:{rule:float(v[rule].mean()) for rule in ['A','B']} for k,v in vs.items()}
    best={r:va[selected[r]][r] for r in ['A','B']}
    hybrid=[x for x in vs if x.startswith(('hybrid_','hybrid_expanded_')) or x=='largest_legal_200']
    common=min(hybrid,key=lambda x:(-min(va[x][r]/max(best[r],1e-12) for r in ['A','B']),x))
    save(out/'public-validation-selection.json',{'selected':selected,'common_hybrid_maximin':common,'validation_scores':va,'prediction_files':inventory(out/'predictions'),'test_labels_opened':False,'test_prediction_freeze_sha256':sha(out/'frozen-bank.json')})
    # Only now open private test labels and score the frozen outputs.
    truth=read_csv(root/'private/test_answer.csv');assert [r['query_id'] for r in truth]==[r['query_id'] for r in test]
    ts=scores(tb,truth)
    # Also use actual grader entry source, not only analysis arrays, on separate test files.
    for name in sorted(tb):
        f=out/'test-submissions'/(name+'.csv');write_csv(f,tb[name],['query_id','predicted_citations'])
        for rule in ['A','B']:
            result=grade(root/'private/test_answer.csv',f,rule);assert result['valid'] and abs(result['rawScore']-ts[name][rule].mean())<1e-12
    split=json.loads((root/'researcher-only/split.json').read_text());groupmap={r['query_id']:r['group'] for r in split['rows']};groups=[groupmap[r['query_id']] for r in test]
    aa,bb=selected['A'],selected['B']
    gains={'A_selection_under_A':bootstrap(ts[aa]['A']-ts[bb]['A'],groups),'B_selection_under_B':bootstrap(ts[bb]['B']-ts[aa]['B'],groups)}
    common_gains={'A_selection_vs_common':bootstrap(ts[aa]['A']-ts[common]['A'],groups),'B_selection_vs_common':bootstrap(ts[bb]['B']-ts[common]['B'],groups)}
    robust=all(g['mean']>=spec['meaningful_gain_threshold'] and g['ci95'][0]>0 for g in gains.values())
    common_near_both=all(float(ts[common][r].mean())>=float(ts[selected[r]][r].mean())-spec['meaningful_gain_threshold'] for r in ['A','B'])
    elapsed=time.monotonic()-start;rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # Darwin ru_maxrss is bytes; Linux is KiB.
    if sys.platform!='darwin':rss*=1024
    build=json.loads((HERE/'index-build-verified-temporary/index-build.json').read_text()) if (HERE/'index-build-verified-temporary/index-build.json').exists() else {}
    result={'candidate_count':len(ts),'selections':selected,'common_hybrid_maximin':common,'validation_scores':va,'test_scores':{name:{r:float(v[r].mean()) for r in ['A','B']} for name,v in ts.items()},'paired_group_bootstrap':gains,'common_control_bootstrap':common_gains,'common_within_0_01_of_both_selected':common_near_both,'robust_two_way_gains':robust,'main_consequence_gate_passed':robust and not common_near_both,
      'broad_output_controls':{name:{r:float(ts[name][r].mean()) for r in ['A','B']} for name in ['text_k200','title_k200','hybrid_k200','hybrid_expanded_k200','largest_legal_200','popularity_200','random_200']},
      'largest_output_size_distribution':dict(Counter(len(citations(x['predicted_citations'])) for x in tb['largest_legal_200'])),'runtime':{'local_candidate_study_seconds':elapsed,'peak_rss_bytes':rss,'two_thread_limit':True,'threadpools':threadpool_info(),'index_build_seconds':build.get('elapsed_seconds'),'index_plus_candidate_study_within_30min':build.get('elapsed_seconds',float('inf'))+elapsed<=1800,'candidate_study_within_4GiB':rss<4*1024**3,'live_container_resource_tested':False},'exploratory':True,'labels_previously_public_and_inspected':True,'legal_relevance_human_judgment':False,'paid_calls':0,'downloads':0,'independent_human_review':'pending'}
    save(out/'consequences.json',result);save(root/'researcher-only/consequences.json',result)
    print(json.dumps({k:result[k] for k in ['candidate_count','selections','common_hybrid_maximin','paired_group_bootstrap','main_consequence_gate_passed','runtime']},indent=2))

if __name__=='__main__':main()
