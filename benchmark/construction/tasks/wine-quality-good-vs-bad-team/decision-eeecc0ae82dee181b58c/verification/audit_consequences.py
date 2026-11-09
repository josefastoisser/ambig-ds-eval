#!/usr/bin/env python3
"""Independent saved-output, integer contract, fixed-threshold and preference audit."""
from fractions import Fraction
import hashlib
import itertools
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
PAIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PAIR))
import numpy as np
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
import prepare as p
from grader import table


def fraction(cm, rule):
    (tn, fp), (fn, tp) = cm
    d0, d1 = 2*tn+fp+fn, 2*tp+fp+fn
    a = Fraction(2*tn, d0) if d0 else Fraction(0)
    b = Fraction(2*tp, d1) if d1 else Fraction(0)
    return Fraction(tn+tp, tn+fp+fn+tp) if rule == 'A' else b


def main():
    p.verify_sources()
    p.validate_archive(p.RAW)
    root, exp = PAIR/'packages-final', PAIR/'experiments/modest-baselines-v1'
    r = json.loads((exp/'consequences.json').read_text())
    frozen = json.loads((exp/'frozen-plan.json').read_text())
    selected = json.loads((exp/'selection-before-heldout.json').read_text())
    bank = json.loads((exp/'prediction-bank-before-scoring.json').read_text())
    plan = json.loads((PAIR/'baseline-plan.json').read_text())
    assert frozen['plan'] == plan and frozen['code_sha256'] == p.sha(PAIR/'baselines.py')
    assert frozen['package_build_sha256'] == p.sha(root/'researcher-only/BUILD.json')
    assert frozen['plan_sha256'] == p.sha(PAIR/'baseline-plan.json')
    assert frozen['heldout_labels_loaded'] is False and selected['heldout_labels_loaded'] is False and bank['heldout_labels_loaded'] is False
    train = pd.read_csv(root/'public/train.csv', usecols=['id', 'quality'], dtype={'id': str, 'quality': 'int8'}).set_index('id')['quality']
    membership = pd.read_csv(exp/'fit-membership.csv', dtype={'id': str, 'feature_group_sha256': str})
    assert set(train.index) == set(membership.id)
    assert membership.groupby('feature_group_sha256').validation.nunique().max() == 1
    for row in membership.itertuples(index=False):
        expected = int(hashlib.sha256(('2026:inner:'+row.feature_group_sha256).encode()).hexdigest(), 16)%4 == 0
        assert bool(row.validation) == expected
        assert not (row.validation and row.in_validation_fit)
    validation_ids = membership.loc[membership.validation == 1, 'id'].tolist()
    assert int(membership.in_validation_fit.sum()) <= plan['fit_cap'] and int(membership.in_refit.sum()) <= plan['fit_cap']
    splits = pd.read_csv(root/'researcher-only/splits.csv', dtype=str)
    assert set(splits.loc[splits.split == 'train','feature_group_sha256']).isdisjoint(splits.loc[splits.split == 'heldout','feature_group_sha256'])
    assert int(membership.in_validation_fit.sum()) == int((membership.validation == 0).sum())
    assert int(membership.in_refit.sum()) == len(train)
    reference = table(root/'private/test_answer.csv', True)
    assert set(reference).isdisjoint(train.index)
    expected_ids = {'validation': validation_ids, 'heldout': list(reference)}
    labels = {'validation': {k: int(train[k]) for k in validation_ids}, 'heldout': reference}
    prob_cache = {}
    for model in plan['models']:
        for cohort in ['validation', 'heldout']:
            with np.load(exp/'probabilities'/(model['id']+'-'+cohort+'.npz'), allow_pickle=False) as npz:
                ids, probability = npz['id'], npz['probability']
            assert list(ids) == expected_ids[cohort]
            assert np.isfinite(probability).all() and ((probability >= 0) & (probability <= 1)).all()
            prob_cache[(model['id'], cohort)] = probability
    results = r['candidate_results']
    assert len(results) == plan['expected_binary_candidates'] == 51
    for result in results:
        spec = result['spec']
        for cohort in ['validation', 'heldout']:
            f = exp/cohort/(result['id']+'.csv')
            pred = table(f)
            assert list(pred) == expected_ids[cohort]
            yy, pp = [labels[cohort][k] for k in pred], list(pred.values())
            assert confusion_matrix(yy, pp, labels=[0, 1]).tolist() == result[cohort]['confusion_matrix']
            assert p.sha(f) == result[cohort+'_sha256']
            if 'constant' in spec:
                assert all(v == spec['constant'] for v in pp)
            else:
                assert spec['threshold'] in plan['thresholds']
                assert np.array_equal(np.asarray(pp), prob_cache[(spec['model_id'], cohort)] >= spec['threshold'])
            for rule in ['A', 'B']:
                independent = accuracy_score(yy, pp) if rule == 'A' else f1_score(yy, pp, pos_label=1, average='binary', zero_division=0)
                assert abs(float(independent)-result[cohort][rule]) < 1e-14
            if cohort == 'heldout':
                sidecar = json.loads(f.with_suffix('.evaluation-rules.json').read_text())
                assert sidecar['artifact_sha256'] == p.sha(f) == bank['artifacts'][result['id']]
                assert sidecar['reference_sha256'] == p.sha(root/'private/test_answer.csv')
                for rule in ['A', 'B']:
                    assert abs(sidecar['rules'][rule]['rawScore']-result['heldout'][rule]) < 1e-14
                    assert sidecar['rules'][rule]['status'] == 'passed' and sidecar['rules'][rule]['direction'] == 'maximize'
    recomputed = {rule: max(results, key=lambda z: fraction(z['validation']['confusion_matrix'], rule))['id'] for rule in ['A', 'B']}
    assert recomputed == selected['selected'] == bank['selected'] == r['selected_on_validation']
    pairs = r['all_pairwise_comparisons']
    assert len(pairs) == 1275
    for (x, y), pair in zip(itertools.combinations(results, 2), pairs):
        da = fraction(x['heldout']['confusion_matrix'], 'A')-fraction(y['heldout']['confusion_matrix'], 'A')
        db = fraction(x['heldout']['confusion_matrix'], 'B')-fraction(y['heldout']['confusion_matrix'], 'B')
        assert pair['A_left_minus_right'] == float(da) and pair['B_left_minus_right'] == float(db)
        assert pair['ranking_reversal'] == (da*db < 0)
        assert pair['tie_A'] == (da == 0) and pair['tie_B'] == (db == 0)
        assert pair['tie_becomes_preference'] == ((da == 0) != (db == 0))
    changes = [x for x in pairs if x['ranking_reversal'] or x['tie_becomes_preference']]
    assert bool(changes) == r['real_output_consequence_demonstrated']
    assert (changes[0] if changes else None) == r['representative_first_changed_pair']
    report = {'ok': True, 'candidates': len(results), 'pairwise_comparisons': len(pairs),
        'reference_ids_rows_labels_identical_across_rules': True, 'all_binary_artifact_hashes_and_dual_sidecars_verified': True,
        'independent_confusion_matrices_and_sklearn_scores': True, 'no_grader_probability_threshold': True,
        'every_model_threshold_matches_frozen_saved_probabilities': True, 'validation_selection_and_tie_policy_verified': True,
        'all_ties_and_nulls_retained': True, 'strong_two_way_gains_required': False,
        'ranking_reversals': sum(x['ranking_reversal'] for x in pairs), 'ties_becoming_preferences': sum(x['tie_becomes_preference'] for x in pairs),
        'common_validation_winner': recomputed['A'] == recomputed['B'], 'real_output_consequence_demonstrated': bool(changes),
        'original_zip_hash_unchanged': True, 'paid_calls': 0, 'historical_ambiguity_verified': False, 'researcher_policy_intervention': True,
        'numeric_duplicate_groups_disjoint_across_both_folds': True, 'all_eligible_fitting_rows_used': True, 'human_reviewed': False}
    dest = PAIR/'verification/consequences-audit.json'
    assert not dest.exists()
    p.dump(dest, report)
    print(json.dumps(report))


if __name__ == '__main__':
    main()
