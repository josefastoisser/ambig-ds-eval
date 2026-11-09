#!/usr/bin/env python3
"""Audit saved predictions, independent metrics, selection and preserved ties."""
import hashlib
import itertools
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
PAIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PAIR))
import prepare as p
from grader import grade, table
from sklearn.metrics import confusion_matrix, f1_score


def main():
    p.verify_sources()
    root, exp = PAIR/'packages-final', PAIR/'experiments/modest-baselines-v1'
    report = json.loads((exp/'consequences.json').read_text())
    frozen = json.loads((exp/'frozen-plan.json').read_text())
    selection = json.loads((exp/'selection-before-heldout.json').read_text())
    bank = json.loads((exp/'prediction-bank-before-scoring.json').read_text())
    plan = json.loads((PAIR/'baseline-plan.json').read_text())
    assert frozen['plan'] == plan and frozen['baseline_code_sha256'] == p.sha(PAIR/'baselines.py')
    original_root = PAIR/'archive/baseline-build-v1/packages-final'
    assert frozen['package_build_sha256'] == p.sha(original_root/'researcher-only/BUILD.json')
    original_build = json.loads((original_root/'researcher-only/BUILD.json').read_text())
    final_build = json.loads((root/'researcher-only/BUILD.json').read_text())
    for field in ['publicFiles', 'privateFiles', 'conditionFiles']:
        assert original_build[field] == final_build[field]
    assert frozen['plan_sha256'] == p.sha(PAIR/'baseline-plan.json')
    _, inner = p.read_csv((exp/'inner-splits.csv').read_bytes())
    public_columns, public = p.read_csv((root/'public/train.csv').read_bytes())
    public_labels = {r['id']: int(r['Status']) for r in public}
    validation = [r['id'] for r in inner if r['role'] == 'validation']
    fit = [r['id'] for r in inner if r['role'] == 'fit']
    assert set(fit).isdisjoint(validation) and set(fit)|set(validation) == set(public_labels)
    group_roles = {}
    for r in inner:
        group = r['feature_group_sha256']
        expected = 'validation' if int(hashlib.sha256(('2026:inner:'+group).encode()).hexdigest(), 16)%4 == 0 else 'fit'
        assert expected == r['role'] and group_roles.get(group, expected) == expected
        group_roles[group] = expected
    answer = table(root/'private/test_answer.csv', True)
    assert set(answer).isdisjoint(public_labels)
    results = report['candidate_results']
    assert [r['id'] for r in results] == [r['id'] for r in plan['candidates']]
    canonical_scores = []
    for r in results:
        for cohort, labels, keys in [('validation', public_labels, validation), ('heldout', answer, list(answer))]:
            f = exp/'predictions'/cohort/(r['id']+'.csv')
            prob = table(f)
            assert set(prob) == set(keys)
            assert p.sha(f) == r[cohort+'_artifact_sha256']
            y, pred = [labels[k] for k in keys], [int(prob[k] >= .5) for k in keys]
            assert confusion_matrix(y, pred, labels=[0, 1]).tolist() == r[cohort]['confusion_matrix']
            for rule, avg in [('A', 'macro'), ('B', 'micro')]:
                independent = float(f1_score(y, pred, labels=[0, 1], average=avg, zero_division=0))
                assert abs(independent-r[cohort][rule]) < 1e-14
            if cohort == 'heldout':
                sidecar = json.loads(f.with_suffix('.evaluation-rules.json').read_text())
                assert sidecar['artifact_sha256'] == p.sha(f) == bank['artifacts'][r['id']]
                assert sidecar['answer_sha256'] == p.sha(root/'private/test_answer.csv')
                for rule in ['A', 'B']:
                    assert sidecar['rules'][rule]['rawScore'] == r['heldout'][rule]
                    assert sidecar['rules'][rule]['status'] == 'passed'
                canonical = {rule: grade(root/'private/test_answer.csv', f, rule) for rule in ['A', 'B']}
                assert canonical == sidecar['rules']
                canonical_scores.append({'candidate': r['id'], 'artifact_sha256': p.sha(f), 'rules': canonical})
    selected = {rule: max(results, key=lambda r: r['validation'][rule])['id'] for rule in ['A', 'B']}
    assert selected == selection['selected'] == report['selected_on_public_validation'] == bank['selected']
    assert selection['heldout_labels_loaded'] is False
    pairs = report['all_pairwise_comparisons']
    assert len(pairs) == len(list(itertools.combinations(results, 2))) == 120
    reversals = ties_a = ties_b = 0
    for (x, y), pair in zip(itertools.combinations(results, 2), pairs):
        da, db = x['heldout']['A']-y['heldout']['A'], x['heldout']['B']-y['heldout']['B']
        assert (pair['left'], pair['right']) == (x['id'], y['id'])
        assert pair['A_left_minus_right'] == da and pair['B_left_minus_right'] == db
        assert pair['ranking_reversal'] == (da*db < 0)
        assert pair['tie_A'] == (da == 0) and pair['tie_B'] == (db == 0)
        reversals += da*db < 0
        ties_a += da == 0
        ties_b += db == 0
    assert reversals == report['strict_heldout_reversals']
    assert ties_a == report['ties_A'] and ties_b == report['ties_B']
    assert all(r['validation_fit_seconds']+r['refit_predict_seconds'] < 1800 for r in results)
    p.require(not (PAIR/'verification/final-consequences-audit.json').exists(), 'Refusing prior audit report')
    p.dump(PAIR/'verification/canonical-cross-scores.json', {'canonical_build_sha256': p.sha(root/'researcher-only/BUILD.json'),
        'original_experiment_build_sha256': frozen['package_build_sha256'],
        'identical_public_assets_labels_graders_prompts_cards': True, 'scores': canonical_scores})
    p.dump(PAIR/'verification/final-consequences-audit.json', {
        'ok': True, 'candidate_count': len(results), 'validation_rows': len(validation), 'inner_fit_rows': len(fit),
        'heldout_rows': len(answer), 'fixed_prediction_sha256_checked': True,
        'independent_sklearn_scores_and_confusion_matrices': True,
        'heldout_ids_disjoint_from_public_labels': True, 'validation_group_membership_and_selection_verified': True,
        'all_candidates_and_ties_retained': True, 'pairwise_count': len(pairs), 'ranking_reversals': reversals,
        'ties_A': ties_a, 'ties_B': ties_b, 'per_candidate_fit_predict_below_30min': True,
        'canonical_grader_results_identical_to_original': True,
        'original_build_preserved': 'archive/baseline-build-v1/packages-final',
        'selected': selected, 'main_adaptation_gate_pass': report['main_adaptation_criterion_pass'],
        'note': 'Saved-output audit; does not refit models or establish historical ambiguity.', 'paid_calls': 0})
    p.dump(root/'researcher-only/consequences.json', {
        'status': report['consequence_validation'], 'empirical_measurement_completed': True,
        'report': 'experiments/modest-baselines-v1/consequences.json', 'report_sha256': p.sha(exp/'consequences.json'),
        'canonical_cross_score_audit': 'verification/final-consequences-audit.json',
        'canonical_cross_score_audit_sha256': p.sha(PAIR/'verification/final-consequences-audit.json'),
        'selected': selected, 'common_validation_winner': report['common_validation_winner'],
        'A_selection_gain_under_A': report['A_selection_gain_under_A'], 'B_selection_gain_under_B': report['B_selection_gain_under_B'],
        'main_adaptation_criterion_pass': report['main_adaptation_criterion_pass'], 'paid_agent_calls': 0})
    print(json.dumps({'ok': True, 'candidates': len(results), 'reversals': reversals, 'ties_A': ties_a, 'ties_B': ties_b}))


if __name__ == '__main__':
    main()
