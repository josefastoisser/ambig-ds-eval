"""Verify independent primitives, data gates and deterministic diagnostic split.

No operational B exists; this does not verify A/B packages or consequences.
"""
import argparse
import csv
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
from prepare import PAIR,V3,save,inspect,sha,validate_evidence,GROUP,COMP
from metric_core import distance,losses,aggregate,read_predictions
from data import read_archive,Evidence,key,lemma


def write(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.writer(f);w.writerows(rows)


def main(output):
    if output.exists():raise FileExistsError('Refusing existing verification output')
    output.mkdir(parents=True)
    examples=[('','',0),('','а',1),('кот','кит',1),('а\u0301','а',1),
              ('а\u0301б','аб\u0301',2),('ѣ','е',1),('аб','ба',2),('кот','',3)]
    for a,b,n in examples:assert distance(a,b)==n,(a,b,n)
    raw=losses({'x':'й'},{'x':'и\u0306'},normalization='none')
    canonical=losses({'x':'й'},{'x':'и\u0306'},normalization='NFC')
    assert raw['x']['exact']==0 and canonical['x']['exact']==1
    l=losses({'a':'а','b':'абвг'},{'a':'','b':'абвг'},normalization='none')
    row=aggregate(l,{'a':1,'b':3},cer_aggregation='row_mean')
    chars=aggregate(l,{'a':1,'b':3},cer_aggregation='character_ratio')
    assert abs(row['weighted_exact_match']-.75)<1e-15
    assert abs(row['weighted_cer']-.25)<1e-15 and abs(row['score']-.75)<1e-15
    assert abs(chars['weighted_cer']-1/13)<1e-15
    scaled=aggregate(l,{'a':7,'b':21},cer_aggregation='row_mean')
    assert row==scaled
    perfect=aggregate(losses({'x':'а\u0301'},{'x':'а\u0301'},normalization='none'),{'x':1},cer_aggregation='row_mean')
    empty=aggregate(losses({'x':'а\u0301'},{'x':''},normalization='none'),{'x':1},cer_aggregation='row_mean')
    assert perfect['score']==1 and empty['score']==0
    rejected=[]
    for name,fun in [
        ('empty_reference',lambda:losses({'x':''},{'x':''},normalization='none')),
        ('missing_prediction',lambda:losses({'x':'а'},{},normalization='none')),
        ('zero_weight',lambda:aggregate(l,{'a':0,'b':1},cer_aggregation='row_mean')),
        ('nonfinite_weight',lambda:aggregate(l,{'a':float('nan'),'b':1},cer_aggregation='row_mean')),
        ('undefined_CER',lambda:aggregate(l,{'a':1,'b':1},cer_aggregation='undefined'))]:
        try:fun()
        except ValueError:rejected.append(name)
        else:raise AssertionError(name)
    submission=output/'predictions.csv'
    write(submission,[['id','form_vvz'],['b','абвг'],['a','']])
    assert read_predictions(submission,{'a','b'})=={'a':'','b':'абвг'}
    for name,rows in [('duplicate',[['id','form_vvz'],['a','а'],['a','б']]),
                      ('missing',[['id','form_vvz'],['a','а']]),
                      ('extra',[['id','form_vvz'],['a','а'],['b','б'],['c','в']]),
                      ('wrong_header',[['id','form'],['a','а'],['b','б']])]:
        write(submission,rows)
        try:read_predictions(submission,{'a','b'})
        except ValueError:rejected.append('submission_'+name)
        else:raise AssertionError(name)
    # The stored proposal must reproduce exactly and never expose target cells.
    first=json.loads((PAIR/'inspection-final/diagnostic-split.json').read_text())
    audit,second=inspect(V3/'downloads'/COMP,output/'inspection-reproduced',2026)
    assert first==second
    data,_=read_archive(V3/'downloads'/COMP/(COMP+'.zip'))
    held={tuple(k) for k in first['wug_lemmas']+first['unseen_lemmas']}
    observed=[r for r in data['train.csv'] if lemma(r) not in held]
    wug={tuple(k) for k in first['wug_lemmas']}
    retained=[r for r in data['train.csv'] if lemma(r) in wug and r['dialect']=='SEV' and
              r['feats']=={'N':'N;ACC;SG','V':'V;PRS;3;SG'}.get(r['pos'])]
    evidence=Evidence(observed,data['wug_seeds.csv']+retained)
    lookup={name:{r['id']:r for r in data[name]} for name in ['train.csv','dev.csv']}
    for member in first['membership']:
        r=lookup[member['source_file']][member['source_id']]
        assert key(r) not in evidence.regular_keys and key(r) not in evidence.seed_keys
        assert evidence.classify(r)==member['regime']
    assert audit['test_regimes_under_proposed_classifier']=={'transfer':18000,'completion':15000,'wug':18260,'unseen':8740}
    validate_evidence(V3/'RQ1/results/community-2026-batch-01',GROUP)
    before=json.loads((PAIR/'archive-before.json').read_text())
    archive=V3/'downloads'/COMP/(COMP+'.zip')
    assert archive.stat().st_size==before['bytes'] and sha(archive)==before['sha256'] and archive.stat().st_mtime_ns==before['mtime_ns']
    save(output/'checks.json',{'ok':True,'hand_checked_edit_examples':len(examples),
        'unicode_raw_vs_canonical_behavior_verified':True,'row_mean_vs_character_ratio_distinguished':True,
        'positive_weight_scaling_invariant':True,'empty_prediction_is_valid_and_deletion_scored':True,
        'invalid_cases_rejected':rejected,'diagnostic_split_reproduced':True,
        'target_reference_keys_not_exposed':True,'test_regimes_match_participant_counts':True,
        'archive_preserved':True,'shared_metric_protocol':'Researcher primitive verification only; no official evaluator recovered.',
        'B_function_selected':False,'task_packages_prepared':False,'runner_checked':False,
        'real_A_B_consequences_scored':False,'dataset_downloads':0,'paid_model_calls':0})
    print(json.dumps({'ok':True,'edit_examples':len(examples),'invalid_cases_rejected':len(rejected),
        'split_rows':first['target_rows'],'packages_prepared':False}))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True)
    main(p.parse_args().output.resolve())
