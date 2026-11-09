"""Exploratory fixed extraction bank; fit train only, select validation, then test."""
import argparse
import csv
import itertools
import json
import re
import sys
from pathlib import Path
import numpy as np
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
sys.dont_write_bytecode=True
from age_parser import canonical_values, parse_age
from extractor import candidates, deduplicate
from grader import evaluate, study_score, weight
from prepare import PAIR, dump, sha, write_csv

THRESHOLDS=[.05,.15,.3,.5,.7,.9]
TOPS=[None,1,3,8]
RANGES=['keep','endpoints','both']


def specification():
    return dict(rule_extractors=['literal_strict','section_aware','methods_context','high_recall_units'],
        supervised=['exact_logistic','fractional_ridge','shared_ridge'],thresholds=THRESHOLDS,top_counts=TOPS,range_modes=RANGES,
        shared='Union literal/compact/range/list/bare-age spans, deduplicate with exact rational parser; one common pool for all learned rankers.',
        training='Publication-level sample weights; train.csv labels only. Targets are exact-match membership, maximum B pair weight, or their mean; targets rank observed source spans only.',
        supplied_baselines=['existing_GPT_literal_age_tags','existing_GPT_unit_parse_age_tags'],
        no_age_invention=True,no_private_reference_perturbation=True,baseline='empty age set',
        selection='maximize validation mean study F1; frozen bank order tie-break',exploratory=True,prior_public_annotation_inspection=True)


def read_table(file):
    with Path(file).open(newline='',encoding='utf-8') as f:return list(csv.DictReader(f))


def old_age_values(text,parsed=False):
    values=[]
    for line in text.splitlines():
        m=re.match(r'^\s*(?:Characteristics\[Age\](?:\.\d+)?|Age)\s*:\s*(.*?)\s*$',line,re.I)
        if not m:continue
        v=m[1]
        if v.startswith('['):
            try:parts=json.loads(v)
            except ValueError:parts=[v]
            if not isinstance(parts,list) or any(not isinstance(x,str) for x in parts):parts=[v]
        else:parts=[x.strip() for x in re.split(r';|,',v) if x.strip()]
        for value in parts:
            try:
                if parse_age(value) is not None:values.append(value)
            except ValueError:continue
        if parsed:
            pool=candidates({'METHODS':v})
            values.extend(deduplicate(pool,[max(0,r['literal_score']) for r in pool],ranges='both'))
    return list(canonical_values(values).values())


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=PAIR/'packages-final');p.add_argument('--output',type=Path,default=PAIR/'consequence-study');a=p.parse_args()
    root=a.root.resolve();out=a.output.resolve();out.mkdir(parents=True,exist_ok=False)
    dump(out/'candidate-bank.json',specification())
    tables={s:read_table(root/'public'/f'{s}.csv') for s in ['train','validation','test']}
    articles={r['PXD']:json.loads((root/'public'/r['publication_path']).read_text()) for rows in tables.values() for r in rows}
    pool={pxd:candidates(article) for pxd,article in articles.items()}
    train_ref={r['PXD']:list(canonical_values(json.loads(r['prediction']))) for r in tables['train']}
    x=[];exact=[];fractional=[];sample_weights=[]
    for pxd,ref in train_ref.items():
        records=pool[pxd]
        for record in records:
            x.append(record['features']);exact.append(float(record['key'] in ref))
            fractional.append(max([weight(record['key'],v,'B') for v in ref],default=0.))
            sample_weights.append(1/max(1,len(records)))
    assert x,'No source-span candidates'
    x=np.array(x);exact=np.array(exact);fractional=np.array(fractional);sample_weights=np.array(sample_weights)
    rankers={};fit_report=dict(training_publications=len(train_ref),training_spans=len(x),exact_positive_spans=int(exact.sum()),parameters={})
    for name,target in [('exact_logistic',exact),('fractional_ridge',fractional),('shared_ridge',.5*(exact+fractional))]:
        if name=='exact_logistic' and len(set(target))<2:
            rankers[name]=None;fit_report['parameters'][name]={'constant':float(target.mean())}
        else:
            model=Pipeline([('scale',StandardScaler()),('model',LogisticRegression(C=.1,max_iter=2000,random_state=2026) if name=='exact_logistic' else Ridge(alpha=10.))])
            model.fit(x,target,model__sample_weight=sample_weights);rankers[name]=model
            fit_report['parameters'][name]=dict(coef=model['model'].coef_.tolist(),intercept=np.asarray(model['model'].intercept_).tolist())
    dump(out/'training-fits.json',fit_report)
    scores={name:{} for name in rankers}
    for name,model in rankers.items():
        for pxd,records in pool.items():
            if not records:scores[name][pxd]=[];continue
            if model is None:scores[name][pxd]=np.full(len(records),float(exact.mean()))
            elif name=='exact_logistic':scores[name][pxd]=model.predict_proba([r['features'] for r in records])[:,list(model['model'].classes_).index(1.)]
            else:scores[name][pxd]=np.clip(model.predict([r['features'] for r in records]),0.,1.)
    # Supplied outputs are frozen old model results, not a newly run model or private references.
    legacy=json.loads((root/'researcher-only/existing-source-extracts.json').read_text())
    bank={}
    bank['empty']={pxd:[] for pxd in articles}
    for mode in ['literal_strict','section_aware','methods_context','high_recall_units']:
        for range_mode in RANGES:
            name=mode+'__'+range_mode;bank[name]={}
            for pxd,records in pool.items():
                if mode=='literal_strict':keep=[r for r in records if r['age_context'] and not r['procedure_context']]
                elif mode=='section_aware':keep=[r for r in records if (r['age_context'] or r['person_context']) and r['section'] in ['TITLE','ABSTRACT','METHODS','FIG'] and r['literal_score']>=1]
                elif mode=='methods_context':keep=[r for r in records if r['section']=='METHODS' and r['age_context']]
                else:keep=records
                bank[name][pxd]=deduplicate(keep,[r['literal_score'] for r in keep],threshold=-10,ranges=range_mode)
    for name in rankers:
        for threshold,top,range_mode in itertools.product(THRESHOLDS,TOPS,RANGES):
            key=f'{name}__threshold{threshold}__top{top}__{range_mode}'
            bank[key]={pxd:deduplicate(records,scores[name][pxd],threshold=threshold,top=top,ranges=range_mode) for pxd,records in pool.items()}
    for parsed in [False,True]:bank['existing_GPT_unit_parse_age_tags' if parsed else 'existing_GPT_literal_age_tags']={p:old_age_values(text,parsed) for p,text in legacy.items()}
    artifacts={s:{} for s in ['validation','test']}
    for name,values in bank.items():
        for split in artifacts:
            f=out/'predictions'/split/(name+'.csv')
            write_csv(f,['PXD','prediction'],[[r['PXD'],json.dumps(values[r['PXD']],ensure_ascii=False)] for r in tables[split]])
            artifacts[split][name]=dict(path=str(f.relative_to(out)),sha256=sha(f))
    # Source-span audit has no reference ages. It permits inspection of source support after scoring.
    dump(out/'source-spans.json',{p:[{k:v for k,v in r.items() if k!='key'} for r in rs] for p,rs in pool.items()})
    dump(out/'prediction-freeze.json',dict(candidate_bank_sha256=sha(out/'candidate-bank.json'),candidate_order=list(bank),artifacts=artifacts,
        heldout_labels_opened_for_current_selection=False,exploratory_prior_annotation_inspection=True,no_reference_perturbation=True))
    val_answer=out/'validation-answer.json';dump(val_answer,{r['PXD']:json.loads(r['prediction']) for r in tables['validation']})
    validation={n:{r:evaluate(val_answer,out/meta['path'],r) for r in ['A','B']} for n,meta in artifacts['validation'].items()}
    assert all(v[r]['valid'] for v in validation.values() for r in ['A','B'])
    order={n:i for i,n in enumerate(bank)};selected={r:min(validation,key=lambda n:(-validation[n][r]['rawScore'],order[n])) for r in ['A','B']}
    dump(out/'validation-selection.json',dict(selected=selected,scores=validation,test_labels_opened_for_current_selection=False,exploratory=True))
    answer=root/'private/test_answer.json'
    test={n:{r:evaluate(answer,out/meta['path'],r) for r in ['A','B']} for n,meta in artifacts['test'].items()}
    assert all(v[r]['valid'] for v in test.values() for r in ['A','B'])
    gains={r:test[selected[r]][r]['rawScore']-test[selected['B' if r=='A' else 'A']][r]['rawScore'] for r in ['A','B']}
    split=json.loads((root/'researcher-only/split.json').read_text());groups={r['PXD']:r['group'] for r in split['rows'] if r['partition']=='test'}
    grouped={g:[p for p in groups if groups[p]==g] for g in sorted(set(groups.values()))};rng=np.random.default_rng(2026);boot={r:[] for r in ['A','B']}
    for _ in range(5000):
        keys=rng.choice(list(grouped),len(grouped),replace=True);ids=[p for g in keys for p in grouped[g]]
        for r in ['A','B']:
            own=test[selected[r]][r]['diagnostics']['per_study'];other=test[selected['B' if r=='A' else 'A']][r]['diagnostics']['per_study']
            boot[r].append(float(np.mean([own[p]['score']-other[p]['score'] for p in ids])))
    ci={r:np.quantile(v,[.025,.975]).tolist() for r,v in boot.items()}
    comparisons={}
    with (out/'preference-changes.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['split','first','second','delta_A','delta_B','strict_reversal'])
        for part,results in [('validation',validation),('test',test)]:
            reverse=ties=0
            for a,b in itertools.combinations(results,2):
                da=results[a]['A']['rawScore']-results[b]['A']['rawScore'];db=results[a]['B']['rawScore']-results[b]['B']['rawScore'];strict=da*db < -1e-14;tie=(abs(da)<1e-12)!=(abs(db)<1e-12)
                if strict or tie:w.writerow([part,a,b,da,db,strict]);reverse+=strict;ties+=tie
            comparisons[part]=dict(strict_reversals=int(reverse),tie_to_preference_changes=int(ties))
    common={s:[n for n in results if all(results[n][r]['rawScore']>=max(v[r]['rawScore'] for v in results.values())-1e-12 for r in ['A','B'])] for s,results in [('validation',validation),('test',test)]}
    # Post-scoring coverage audit is diagnostic, never used to construct candidate ages.
    refs=json.loads(answer.read_text());coverage={}
    for p,values in refs.items():
        gold=canonical_values(values);observed={r['key'] for r in pool[p]}
        coverage[p]=dict(reference_values=len(gold),exact_reference_values_in_source_pool=len(set(gold)&observed),candidate_spans=len(pool[p]),numeric_reference=any(k[0]=='interval' for k in gold))
    dump(out/'reference-source-coverage.json',coverage)
    report=dict(candidate_count=len(bank),artifacts=sum(map(len,artifacts.values())),validation_selected=selected,
        selected_scores={r:{s:results[selected[r]] for s,results in [('validation',validation),('test',test)]} for r in ['A','B']},
        heldout_own_rule_gains=gains,publication_group_bootstrap_95_percent=ci,bootstrap_samples=5000,
        preference_changes=comparisons,common_winners=common,validation_scores=validation,test_scores=test,
        exploratory=True,prior_reference_inspection=True,current_selection_uses_test_labels=False,main_set_accepted=False,
        limitations=['Frozen public annotations had already been inspected during prior exploration; this is not confirmatory untouched-test evidence.',
          'Only14 test studies in13 publication groups; many empty references and only a small numeric stratum.',
          'Supplied article may not state curated age; source-pool coverage is not a proof of recoverability or absence.',
          'Existing GPT extracts are supplied old outputs with unverified generation provenance, not new agent/model experiments.',
          'B is a proposed approximate-search utility; these age-only canonical scores are not original multi-column fuzzy leaderboard scores.'])
    dump(out/'consequences.json',report)
    dump(root/'researcher-only/consequences.json',dict(report_relative_to_pair=str((out/'consequences.json').relative_to(PAIR)),sha256=sha(out/'consequences.json'),**{k:report[k] for k in ['candidate_count','validation_selected','selected_scores','heldout_own_rule_gains','publication_group_bootstrap_95_percent','preference_changes','common_winners','exploratory','main_set_accepted']}))
    print(json.dumps({k:report[k] for k in ['candidate_count','validation_selected','heldout_own_rule_gains','publication_group_bootstrap_95_percent','preference_changes','common_winners']}),flush=True)


if __name__=='__main__':main()
