"""Fixed offline validation-first consequence study. Never calls an LLM/API.

This bank is a substantive classical baseline bank, not verified equivalence to
strong Spanish pretrained models. Source-article grouping is verified; no result here alone
certifies main-set acceptance. A common validation winner remains a null.
"""
import argparse
import hashlib
import json
import platform
import time
from pathlib import Path
import joblib
import numpy as np
from core import *
import baseline
from prepare import validate_frozen


def mapping(rows):
    return {r['ID']:r for r in rows}


def candidate_id(name,penalty):
    return f'{name}_p{penalty:+.1f}'


def study(root,out):
    validate_frozen()
    if out.exists():raise ValueError('Fresh study output required; preserve prior studies')
    out.mkdir(parents=True)
    protocol=read(HERE/'study-protocol.json')
    save(out/'protocol.json',protocol)
    train=list(load_table(root/'public/train.csv').values())
    validation=list(load_table(root/'public/validation.csv').values())
    validation_inputs=[{'ID':r['ID'],'TEXT':r['TEXT']} for r in validation]
    candidates={}; models=[]; probabilities=[]; fitting=[]
    started=time.monotonic()
    for config in protocol['bank']:
        t=time.monotonic()
        model=baseline.fit(train,config['alpha'],config['balanced'])
        token_lists,probs=baseline.probabilities(model,validation_inputs)
        model_path=out/(config['id']+'.joblib')
        joblib.dump(model,model_path,compress=3)
        models.append((config['id'],model));probabilities.append(probs)
        fitting.append({**config,'seconds':time.monotonic()-t,
                        'model_sha256':sha(model_path),'training_projection_conflicts':model[2]})
        for penalty in protocol['penalties']:
            name=candidate_id(config['id'],penalty)
            predictions=baseline.predictions(validation_inputs,token_lists,probs,penalty)
            file=out/(name+'.validation.csv');write_table(file,predictions)
            result,counts_,_=evaluate(mapping(predictions),mapping(validation))
            candidates[name]={'validation':result,'counts':counts_,'file_sha256':sha(file)}
        save(out/'checkpoint.json',{'phase':'validation','completed_models':fitting,'candidates':candidates,
                                    'heldout_predictive_evaluation_performed':False})
        print(json.dumps({'completed_model':config['id'],'seconds':fitting[-1]['seconds']}),flush=True)
    ensemble=[[np.mean([p[i][j] for p in probabilities],axis=0) for j in range(6)] for i in range(len(validation_inputs))]
    for penalty in protocol['penalties']:
        name=candidate_id('common_probability_ensemble',penalty)
        predictions=baseline.predictions(validation_inputs,token_lists,ensemble,penalty)
        file=out/(name+'.validation.csv');write_table(file,predictions)
        result,counts_,_=evaluate(mapping(predictions),mapping(validation))
        candidates[name]={'validation':result,'counts':counts_,'file_sha256':sha(file)}
    assert len(candidates)==protocol['candidate_count']
    selected={r:min(candidates,key=lambda n:(-candidates[n]['validation'][r],n)) for r in ('A','B')}
    a,b=selected['A'],selected['B']
    gains={'A':candidates[a]['validation']['A']-candidates[b]['validation']['A'],
           'B':candidates[b]['validation']['B']-candidates[a]['validation']['B']}
    selection={'selected':selected,'validation_own_rule_gains':gains,'candidates':candidates,
               'fitting':fitting,'frozen_protocol_sha256':sha(HERE/'study-protocol.json'),
               'baseline_code_sha256':sha(HERE/'baseline.py'),'construction_lock_sha256':sha(HERE/'construction.lock.json')}
    save(out/'selection-frozen.json',selection)
    result={**selection,'elapsed_seconds':time.monotonic()-started,'criterion3_established':False,
            'article_disjoint_verified':True,'strong_pretrained_bank_included':False,
            'human_reviewed':False,'heldout_predictive_evaluation_performed':False,
            'scope':'Classical supervised models; source-article components; researcher reconstruction with disclosed v2 validation exposure'}
    if a==b or any(v<=protocol['threshold_absolute_f1'] for v in gains.values()):
        result['status']='validation_common_winner_or_insufficient_two_way_gain'
        result['reason']='Predeclared validation gate failed; retain null, do not inspect predictive heldout scores or change bank.'
        save(out/'results.json',result)
        return result
    # No private reference is loaded until every candidate test output is frozen.
    inputs=list(load_table(root/'public/test.csv',False).values())
    test_predictions={};test_probs=[]
    for name,model in models:
        ts,probs=baseline.probabilities(model,inputs);test_probs.append(probs)
        for penalty in protocol['penalties']:
            n=candidate_id(name,penalty)
            test_predictions[n]=baseline.predictions(inputs,ts,probs,penalty)
    common=[[np.mean([p[i][j] for p in test_probs],axis=0) for j in range(6)] for i in range(len(inputs))]
    for penalty in protocol['penalties']:
        n=candidate_id('common_probability_ensemble',penalty)
        test_predictions[n]=baseline.predictions(inputs,ts,common,penalty)
    test_hashes={}
    for name,rows in test_predictions.items():
        file=out/(name+'.heldout.csv');write_table(file,rows);test_hashes[name]=sha(file)
    save(out/'heldout-outputs-frozen.json',{'selection_sha256':sha(out/'selection-frozen.json'),'outputs':test_hashes})
    reference=load_table(root/'private/test_answer.csv')
    test_scores={};by_row={}
    for name,rows in test_predictions.items():
        test_scores[name],_,by_row[name]=evaluate(mapping(rows),reference)
    result['heldout_predictive_evaluation_performed']=True
    result['heldout_scores']=test_scores
    result['heldout_own_rule_gains']={'A':test_scores[a]['A']-test_scores[b]['A'],
                                      'B':test_scores[b]['B']-test_scores[a]['B']}
    membership={x['ID']:x['group'] for x in read(root/'researcher-only/splits.json')}
    groups=sorted({membership[k] for k in reference})
    arrays={}
    for name in (a,b):
        arrays[name]=np.array([[sum(by_row[name][k][key] for k in reference if membership[k]==group)
                               for key in ('exact','partial','predicted','gold')] for group in groups],dtype=float)
    rng=np.random.default_rng(protocol['seed']);samples=[]
    for _ in range(protocol['bootstrap_draws']):
        indices=rng.integers(0,len(groups),len(groups))
        def metric(name,weight):
            c=arrays[name][indices].sum(axis=0);den=c[2]+c[3]
            return 2*(c[0]+weight*c[1])/den if den else 0.
        samples.append([metric(a,.5)-metric(b,.5),metric(b,0)-metric(a,0)])
    ci=np.quantile(samples,[.025,.975],axis=0)
    result['article_cluster_95_intervals']={r:[float(ci[0,i]),float(ci[1,i])] for i,r in enumerate(('A','B'))}
    result['status']='heldout_article_grouped_diagnostic_completed'
    result['elapsed_seconds']=time.monotonic()-started
    save(out/'results.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root',type=Path,default=HERE/'packages-final')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(study(a.root,a.output),indent=2))
