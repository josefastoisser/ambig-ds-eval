"""Audit frozen outputs and validation selection without fitting or changing a model."""
import sys
sys.dont_write_bytecode=True
import argparse
import itertools
import json
from pathlib import Path
import numpy as np
import pandas as pd
from prepare import P, sha, dump, inventory
from grader import metrics, evaluate, COLUMNS


def component_scores(y, p):
    result=metrics(y.tolist(),p.tolist())
    return np.array([[result['targets'][target][rule]['F1_positive'] for rule in ['A','B']]
                     for target in COLUMNS[1:]])


def audit(root, study):
    lock=json.loads((P/'construction.lock.json').read_text())
    for name,expected in lock['materials'].items(): assert sha(P/name)==expected,name
    build=json.loads((root/'researcher-only/BUILD.json').read_text())
    assert build['construction_materials']==lock['materials']
    for folder in ['public','private']:
        assert inventory(root/folder)==build[folder+'Files']
    for folder in ['ambig','A','B']:
        assert inventory(root/folder)==build['conditionFiles'][folder]
    frozen=json.loads((study/'predictions_frozen_before_test.json').read_text())
    selection=json.loads((study/'selection_before_test.json').read_text())
    assert sha(study/'selection_before_test.json')==frozen['selection_sha256']
    assert sha(study/'protocol.json')==frozen['protocol_sha256']
    # Study dump sorts object keys; compare source semantics separately from the
    # byte hash that freezes the actual study copy.
    assert json.loads((study/'protocol.json').read_text())==json.loads((P/'candidate-protocol.json').read_text())
    probs={}
    for name,expected in frozen['files'].items():
        assert sha(study/'predictions'/name)==expected,name
        z=np.load(study/'predictions'/name,allow_pickle=False)
        assert set(z.files)=={'validation','test'}
        probs[name[:-4]]={key:z[key] for key in z.files}
        assert all(a.ndim==2 and a.shape[1]==2 and np.isfinite(a).all() and (a>=0).all() and (a<=1).all()
                   for a in probs[name[:-4]].values())
    public_val=pd.read_csv(root/'public/validation.csv',dtype={'participant_id':str})
    yv=public_val[COLUMNS[1:]].to_numpy(dtype=int)
    bank=json.loads((study/'validation-components.json').read_text())
    policies=bank['policies']
    val=np.stack([component_scores(yv,(probs[p['model']]['validation']>=p['threshold']).astype(int))
                  for p in policies])
    assert np.allclose(val,np.array(bank['target_scores_A_B']),atol=1e-12,rtol=0)
    selected={rule:[min(range(len(policies)),key=lambda i:(-val[i,j,k],policies[i]['model'],policies[i]['threshold']))
                    for j in [0,1]] for k,rule in enumerate(['A','B'])}
    assert selected==selection['selected_indices']
    # Predictions are reconstructed from feature-derived probabilities and frozen
    # public-validation choices; the prediction function takes no held-out labels.
    def predict(pair):
        return np.column_stack([(probs[policies[i]['model']]['test'][:,j]>=policies[i]['threshold']).astype(int)
                                for j,i in enumerate(pair)])
    selected_predictions={rule:predict(pair) for rule,pair in selected.items()}
    test=pd.read_csv(root/'public/test.csv',dtype={'participant_id':str})
    assert not set(COLUMNS[1:])&set(test.columns)
    answer=pd.read_csv(root/'private/test_answer.csv',dtype={'participant_id':str})
    assert test.participant_id.tolist()==answer.participant_id.tolist()
    yt=answer[COLUMNS[1:]].to_numpy(dtype=int)
    scored={};artifact_hashes={}
    for rule,pred in selected_predictions.items():
        file=study/'predictions'/f'selected_{rule}.csv'
        saved=pd.read_csv(file,dtype={'participant_id':str})
        assert saved.participant_id.tolist()==test.participant_id.tolist()
        assert np.array_equal(saved[COLUMNS[1:]].to_numpy(),pred)
        artifact_hashes[rule]=sha(file)
        scored[rule]={r:evaluate(root/'private/test_answer.csv',file,r) for r in ['A','B']}
        assert all(v['status']=='passed' for v in scored[rule].values())
    gains={'A':scored['A']['A']['rawScore']-scored['B']['A']['rawScore'],
           'B':scored['B']['B']['rawScore']-scored['A']['B']['rawScore']}
    raw=json.loads((study/'consequences.json').read_text())
    assert abs(gains['A']-raw['own_rule_gains']['A_selected_minus_B_selected_under_A'])<1e-12
    assert abs(gains['B']-raw['own_rule_gains']['B_selected_minus_A_selected_under_B'])<1e-12
    common_indices=[i for i,p in enumerate(policies) if p['threshold']==.5]
    common={}
    for k,rule in enumerate(['A','B']):
        i=min(common_indices,key=lambda i:(-val[i,:,k].mean(),policies[i]['model']))
        pp=(probs[policies[i]['model']]['test']>=.5).astype(int)
        common[rule]=dict(policy=policies[i],validation_A_B=val[i].mean(axis=0).tolist(),
                          heldout=metrics(yt.tolist(),pp.tolist()))
    # A candidate with a different model/threshold for each target is retained even
    # when it is a strong common winner under both rules.
    joint=np.load(study/'all_joint_scores.npz',allow_pickle=False)
    assert joint['validation'].shape==joint['heldout'].shape==(len(policies),len(policies),2)
    assert np.allclose(joint['validation'],np.stack([(val[:,0,k,None]+val[None,:,1,k])/2 for k in [0,1]],axis=2))
    for rule,pair in selected.items():
        for k,r in enumerate(['A','B']):
            assert abs(joint['heldout'][pair[0],pair[1],k]-scored[rule][r]['rawScore'])<1e-12
    max_each=joint['validation'].max(axis=(0,1))
    common_winner=np.argwhere(np.all(np.abs(joint['validation']-max_each)<1e-12,axis=2))
    report=dict(ok=True,construction_lock_sha256=sha(P/'construction.lock.json'),
                frozen_probabilities_verified=True,validation_selection_recomputed=True,
                selected_predictions_reconstructed_without_private_labels=True,
                native_grader_cross_checks=scored,artifact_hashes=artifact_hashes,
                heldout_own_rule_gains=gains,best_fixed_half_common_by_public_validation=common,
                joint_validation_common_winner_count=len(common_winner),
                joint_validation_common_winner_examples=common_winner[:10].tolist(),
                scientific_claim='Single fixed participant split, no prompt/agent causal effect; retain null and negative own-rule gains.',
                original_evaluator_verified=False,human_reviewed=False,agent_experiments=0,downloads=0)
    dump(P/'verification/final-audit.json',report)
    for name in ['consequences.json','selection_before_test.json','predictions_frozen_before_test.json']:
        (root/'researcher-only'/name).write_bytes((study/name).read_bytes())
    dump(root/'researcher-only/final-audit.json',report)
    print(json.dumps(dict(ok=True,gains=gains,common_winner_count=len(common_winner),best_common={r:v['policy'] for r,v in common.items()})))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=P/'packages-final');p.add_argument('--study',type=Path,default=P/'consequence-study')
    a=p.parse_args();audit(a.root,a.study)
