"""Independent frozen-interval/selection audit. Never fits or retunes a model."""
import sys
sys.dont_write_bytecode=True
import argparse,json
from pathlib import Path
import numpy as np
import pandas as pd
from prepare import P,sha,dump,inventory
from grader import metrics,evaluate,COLUMNS


def audit(root,study):
    lock=json.loads((P/'construction.lock.json').read_text())
    for name,h in lock['materials'].items():assert sha(P/name)==h,name
    b=json.loads((root/'researcher-only/BUILD.json').read_text())
    assert b['construction_materials']==lock['materials']
    for folder in ['public','private']:assert inventory(root/folder)==b[folder+'Files']
    frozen=json.loads((study/'frozen_before_test.json').read_text())
    assert sha(study/'selection_before_test.json')==frozen['selection_sha256']
    assert sha(study/'protocol.json')==frozen['protocol_sha256']
    assert json.loads((study/'protocol.json').read_text())==json.loads((P/'candidate-protocol.json').read_text())
    assert sha(P/'candidates.py')==frozen['code_sha256']
    arrays={}
    for split,h in frozen['files'].items():
        path=study/'predictions'/(split+'.npz');assert sha(path)==h
        z=np.load(path,allow_pickle=False)
        assert set(z.files)=={'candidate_ids','ids','bounds'}
        assert np.isfinite(z['bounds']).all() and np.all(z['bounds'][:,:,0]<=z['bounds'][:,:,1])
        arrays[split]={name:z[name] for name in z.files}
    names=arrays['validation']['candidate_ids'].tolist()
    assert names==arrays['test']['candidate_ids'].tolist()
    val=pd.read_csv(root/'public/validation.csv',dtype={'id':str});test=pd.read_csv(root/'public/test.csv',dtype={'id':str})
    assert 'sale_price' not in test and val.id.tolist()==arrays['validation']['ids'].tolist() and test.id.tolist()==arrays['test']['ids'].tolist()
    vs={cid:metrics(val.sale_price.to_list(),a[:,0].tolist(),a[:,1].tolist()) for cid,a in zip(names,arrays['validation']['bounds'])}
    selected={'A':min(names,key=lambda cid:(vs[cid]['mean_winkler_loss'],cid)),
              'B':min(names,key=lambda cid:(-vs[cid]['B_utility'],cid))}
    selection=json.loads((study/'selection_before_test.json').read_text())
    assert selected==selection['selected']
    for cid in names:
        assert abs(vs[cid]['mean_winkler_loss']-selection['validation_scores'][cid]['mean_winkler_loss'])<=max(1e-8,vs[cid]['mean_winkler_loss']*1e-12)
        assert vs[cid]['covered_count']==selection['validation_scores'][cid]['covered_count']
    # Selected interval outputs are recovered from frozen feature-only predictions;
    # no held-out label enters this selection or prediction reconstruction.
    selected_arrays={rule:arrays['test']['bounds'][names.index(cid)] for rule,cid in selected.items()}
    cross={};hashes={}
    for rule,pred in selected_arrays.items():
        file=study/'predictions'/f'test_selected_{rule}.csv';saved=pd.read_csv(file,dtype={'id':str})
        assert saved.id.tolist()==test.id.tolist()
        assert np.allclose(saved[['pi_lower','pi_upper']].to_numpy(),pred,atol=1e-8,rtol=1e-14)
        cross[rule]={r:evaluate(root/'private/test_answer.csv',file,r) for r in ['A','B']}
        assert all(v['status']=='passed' and v['valid'] for v in cross[rule].values())
        hashes[rule]=sha(file)
    report=json.loads((study/'consequences.json').read_text())
    for rule,cid in selected.items():
        for r in ['A','B']:
            actual=cross[rule][r]['rawScore'];expected=report['heldout_selected'][rule]['mean_winkler_loss'] if r=='A' else report['heldout_selected'][rule]['B_utility']
            assert abs(actual-expected)<=max(1e-10,abs(expected)*1e-12)
    # Retain strong shared alternatives selected solely on validation, including a
    # more conservative public-validation safety margin. This does not alter bank
    # or rule-specific choices after test inspection.
    shared={}
    for floor in [.9,.925,.95]:
        eligible=[cid for cid in names if vs[cid]['coverage']>=floor]
        if eligible:
            cid=min(eligible,key=lambda cid:(vs[cid]['mean_winkler_loss'],cid))
            shared[str(floor)]=dict(candidate=cid,validation=vs[cid],heldout=report['heldout_all_candidates'][cid])
    result=dict(ok=True,validation_choices_recomputed=True,frozen_interval_hashes_verified=True,
                selected_intervals_reconstructed_without_heldout_labels=True,
                independent_grader_results=cross,selected_artifact_hashes=hashes,
                validation_selected_shared_alternatives=shared,
                heldout_own_rule_gains=report['heldout_own_rule_gains'],
                interpretation='A is lower raw loss; B is higher gate utility. No subtraction across those different score scales. Below-floor format-valid artifacts remain valid, ineligible and tied under B.',
                shared_alternative_audit='Post-study descriptive audit of the already frozen bank, using public-validation criteria only; not a new experiment or a revised rule-specific selection.',
                original_evaluator_code_verified=False,historical_replay=False,human_reviewed=False,paid_agent_runs=0)
    dump(P/'verification/final-audit.json',result)
    dump(root/'researcher-only/final-audit.json',result)
    for name in ['consequences.json','selection_before_test.json','frozen_before_test.json']:(root/'researcher-only'/name).write_bytes((study/name).read_bytes())
    print(json.dumps(dict(ok=True,selected=selected,gains=report['heldout_own_rule_gains'],shared_candidates={k:v['candidate'] for k,v in shared.items()})))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,default=P/'packages-final');ap.add_argument('--study',type=Path,default=P/'consequence-study');a=ap.parse_args();audit(a.root,a.study)
