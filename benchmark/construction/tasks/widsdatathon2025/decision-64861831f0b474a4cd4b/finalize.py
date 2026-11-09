"""Audit the frozen study and collect reports; never fit or retune a model."""
import sys
sys.dont_write_bytecode = True
import json
import shutil
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.metrics import f1_score
from prepare import P, dump, sha, inventory


def main():
    root = P / 'packages-final'
    study = P / 'consequence-study'
    private = root / 'researcher-only'
    build = json.loads((private / 'BUILD.json').read_text())
    result = json.loads((study / 'consequences.json').read_text())
    selection = json.loads((study / 'selection_before_test.json').read_text())
    frozen = json.loads((study / 'predictions_frozen_before_test.json').read_text())
    validation = json.loads((study / 'validation-components.json').read_text())
    resources = json.loads((P / 'consequence-study-resource.json').read_text())
    values = np.array(validation['target_scores_A_B'])
    policies = validation['policies']
    assert sha(study / 'selection_before_test.json') == frozen['selection_sha256']
    assert sha(study / 'protocol.json') == frozen['protocol_sha256'] == selection['protocol_sha256']
    assert sha(root / 'public/train.csv') == frozen['training_labels_sha256']
    assert sha(root / 'public/validation.csv') == frozen['validation_labels_sha256']
    assert sha(root / 'public/test.csv') == frozen['heldout_features_sha256']
    assert sha(root / 'private/test_answer.csv') == result['heldout_labels_sha256']
    initial = json.loads((P / 'sources/initial-construction/construction.lock.json').read_text())
    for name in ['candidates.py', 'candidate-protocol.json', 'data.py', 'grader.py', 'prepare.py']:
        assert sha(P / name) == initial['materials'][name], name
    probabilities = {}
    for name, expected in frozen['files'].items():
        assert sha(study / 'predictions' / name) == expected, name
        with np.load(study / 'predictions' / name, allow_pickle=False) as saved:
            assert set(saved.files) == {'validation', 'test'}
            probabilities[name[:-4]] = {split: saved[split] for split in saved.files}
    # Recompute the selection inputs from public labels and frozen predictions,
    # rather than trusting the saved validation-score table alone.
    public_validation = pd.read_csv(root / 'public/validation.csv',
                                    dtype={'participant_id': str})
    yv = public_validation[['ADHD_Outcome', 'Sex_F']].to_numpy(dtype=int)
    validation_weights = 1 + yv[:, 0] * yv[:, 1]
    independent_validation = np.empty_like(values)
    for i, policy in enumerate(policies):
        pv = probabilities[policy['model']]['validation']
        assert pv.shape == yv.shape and np.isfinite(pv).all()
        assert (pv >= 0).all() and (pv <= 1).all()
        predicted = (pv >= policy['threshold']).astype(int)
        for j in [0, 1]:
            for k, average in enumerate(['binary', 'weighted']):
                independent_validation[i, j, k] = f1_score(
                    yv[:, j], predicted[:, j], sample_weight=validation_weights,
                    average=average, labels=[0, 1], pos_label=1, zero_division=0)
    assert np.allclose(values, independent_validation, atol=1e-12, rtol=0)
    values = independent_validation
    for folder, key in [('public', 'publicFiles'), ('private', 'privateFiles')]:
        assert inventory(root / folder) == build[key]
        assert inventory(root / folder) == inventory(P / 'packages-old/pre-runner-fix' / folder)
    for rule, k in [('A', 0), ('B', 1)]:
        indices = [min(range(len(policies)), key=lambda i:
                       (-values[i, j, k], policies[i]['model'], policies[i]['threshold']))
                   for j in [0, 1]]
        assert indices == selection['selected_indices'][rule]
        assert [policies[i] for i in indices] == result['selected'][rule]
    reconstructed = {
        rule: np.column_stack([
            (probabilities[policies[i]['model']]['test'][:, j]
             >= policies[i]['threshold']).astype(int)
            for j, i in enumerate(selection['selected_indices'][rule])])
        for rule in ['A', 'B']
    }
    answer = pd.read_csv(root / 'private/test_answer.csv', dtype={'participant_id': str})
    y = answer[['ADHD_Outcome', 'Sex_F']].to_numpy()
    weights = 1 + y[:, 0] * y[:, 1]
    predictions = {}
    independent = {}
    for chosen in ['A', 'B']:
        frame = pd.read_csv(study / 'predictions' / ('selected_' + chosen + '.csv'),
                            dtype={'participant_id': str})
        assert frame.participant_id.tolist() == answer.participant_id.tolist()
        pred = frame[['ADHD_Outcome', 'Sex_F']].to_numpy()
        assert np.array_equal(pred, reconstructed[chosen])
        predictions[chosen] = pred
        independent[chosen] = {}
        for rule, average in [('A', 'binary'), ('B', 'weighted')]:
            score = sum(f1_score(y[:, j], pred[:, j], sample_weight=weights,
                                 average=average, labels=[0, 1], pos_label=1,
                                 zero_division=0) for j in [0, 1]) / 2
            assert abs(score - result['selected_scores'][chosen][rule]) < 1e-12
            independent[chosen][rule] = score
    gains = result['own_rule_gains']
    assert abs(gains['A_selected_minus_B_selected_under_A'] -
               (independent['A']['A'] - independent['B']['A'])) < 1e-12
    assert abs(gains['B_selected_minus_A_selected_under_B'] -
               (independent['B']['B'] - independent['A']['B'])) < 1e-12
    # Descriptive common baselines from the already-frozen bank. Selection uses
    # public validation only, with the same .5 policy in both targets.
    common = {}
    scores = np.load(study / 'all_joint_scores.npz', allow_pickle=False)
    fixed = [i for i, policy in enumerate(policies) if policy['threshold'] == .5]
    for rule, k in [('A', 0), ('B', 1)]:
        i = min(fixed, key=lambda i: (-values[i, :, k].mean(), policies[i]['model']))
        common[rule] = {'policy': policies[i],
                        'validation_A_B': values[i].mean(axis=0).tolist(),
                        'heldout_A_B': scores['heldout'][i, i].tolist()}
    checks = json.loads((private / 'checks.json').read_text())
    runner = json.loads((private / 'runner-checks/latest.json').read_text())
    dry = json.loads((private / 'dry-runs/summary.json').read_text())
    assert checks['ok'] and runner['ok'] and dry['ok']
    assert resources['status'] == 'complete' and resources['wall_seconds'] < 1800
    assert resources['peak_rss_bytes'] < 4 * 1024**3
    report = {
        'prepared': True, 'runner_checked': True, 'consequences_measured': True,
        'consequence_validated': bool(result['strict_crossover']),
        'consequence_validation_criterion': 'Both public-validation-selected outputs have positive held-out own-rule gains; uncertainty reported separately.',
        'real_output_preference_changes_observed': result['representative_strict_reversals'] > 0,
        'two_sided_heldout_own_rule_gain_established': result['strict_crossover'],
        'human_reviewed_final_acceptance': False, 'original_evaluator_verified': False,
        'A_authority_established': False, 'historical_replay': False,
        'interpretation': 'Local proposed rules; negative B own-rule gain retained; no prompt/agent effect estimated.',
        'independent_selected_scores_sklearn': independent,
        'own_rule_gains': gains,
        'paired_bootstrap': result['paired_participant_bootstrap'],
        'changed_predictions_by_target': dict(zip(['ADHD_Outcome', 'Sex_F'],
            np.sum(predictions['A'] != predictions['B'], axis=0).tolist())),
        'fixed_half_threshold_common_baselines_selected_on_validation': common,
        'bank': {'fitted_models': 13, 'blends': 2, 'thresholds': 15,
                 'policies_per_target': len(policies), 'joint_policies': len(policies)**2},
        'checks': {'scoring_oracle_cases': checks['random_oracle_cases'],
                   'invalid_submission_types': len(checks['invalid_submissions_rejected']),
                   'runner_scenarios': len(runner['reports']), 'dry_runs': len(dry['reports']),
                   'probability_hashes_verified': len(frozen['files']),
                   'validation_selection_recomputed': True,
                   'validation_scores_independently_recomputed': True,
                   'selected_predictions_reconstructed_without_private_labels': True,
                   'canonical_data_matches_studied_data': True},
        'resource': resources,
        'build_sha256': sha(private / 'BUILD.json'),
        'study_files': inventory(study),
        'supplementary_materials': {name: sha(P / name) for name in
            ['bounded_sweep.py', 'source-verification.json', 'runner-repair.json',
             'MISSING_ASSETS.md', 'finalize.py', 'requirements.txt', 'README.md']},
        'initial_build_retained': 'packages-old/pre-runner-fix',
        'no_agent_runs': True, 'downloads': 0,
    }
    for name in ['consequences.json']:
        shutil.copyfile(study / name, private / name)
    shutil.copyfile(P / 'source-verification.json', private / 'source-verification.json')
    dump(P / 'REPORT.json', report)
    dump(private / 'completion.json', report)
    print(json.dumps({'ok': True, 'own_rule_gains': gains, 'strict_crossover': result['strict_crossover']}))


if __name__ == '__main__':
    main()
