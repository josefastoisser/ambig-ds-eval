#!/usr/bin/env python3
"""Audit forecast feature timing, reject future inputs, reproduce fixed outputs."""
import os
for key in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[key] = '2'
import argparse
import ast
import copy
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
import numpy as np
from case_utils import HERE, TARGET, FEATURES, ordinal, read_csv, write_csv, save, sha
from forecasts import forecast_bank, _panel, _ar_features


def run(root, consequence_root):
    public = root/'public'
    train, validation, test = (read_csv(public/(name+'.csv')) for name in ['train', 'validation', 'test'])
    future_validation = [{k: r[k] for k in FEATURES} for r in validation]
    reports = []
    for label, history, future, origin in [('validation', train, future_validation, '2022-07'),
                                           ('test', train+validation, test, '2023-07')]:
        old = json.dumps(history, sort_keys=True)
        bank, audit = forecast_bank(history, future, origin)
        assert old == json.dumps(history, sort_keys=True), 'Forecast mutated source history'
        assert audit['history_last_month'] == origin and not audit['future_actuals_used']
        for row in audit['recursive_lineage']:
            assert row['lag12_month'] <= origin
            assert row['lag1_source'] == ('observed_history' if row['horizon'] == 1 else 'own_recursive_forecast')
        rejected = []
        for name, extra in [('future_target', {TARGET: '12345'}), ('future_transaction_covariate', {'price_new_house_transactions': '12345'}),
                            ('future_zero_provenance', {'reference_origin': 'observed'})]:
            injected = [{**r, **extra} for r in future]
            try:
                forecast_bank(history, injected, origin)
            except ValueError:
                rejected.append(name)
            else:
                raise AssertionError('Accepted '+name)
        injected_row = {**future[0], TARGET: '999999999'}
        try:
            forecast_bank(history+[injected_row], future, origin)
        except ValueError:
            rejected.append('post_origin_actual_in_history')
        else:
            raise AssertionError('Post-origin actual was accepted')
        values, months, _, _ = _panel(history, future, origin)
        scale = np.maximum(1, values[-12:].mean(axis=0))
        poisoned_tail = np.vstack([values, np.full((12, 96), 1e99)])
        for mode in ['raw_scaled', 'log1p']:
            for t in [12, len(values)]:
                a = _ar_features(values, t, ordinal(months[0]), scale, mode)
                b = _ar_features(poisoned_tail, t, ordinal(months[0]), scale, mode)
                assert np.array_equal(a, b), 'Feature uses observations at/after its forecast time'
        # Compare every recomputed forecast with the CSV bank frozen before
        # holdout scoring. Read no private labels in this verification script.
        expected = consequence_root/'predictions'/label
        assert {p.stem for p in expected.glob('*.csv')} == set(bank)
        reproduced = []
        for name, p in sorted(bank.items()):
            rows = read_csv(expected/(name+'.csv'))
            actual = np.array([float(r[TARGET]) for r in rows]).reshape(12, 96)
            assert np.array_equal(actual, p), name+' predictions are not deterministic'
            assert [r['id'] for r in rows] == [r['id'] for r in future]
            reproduced.append(name)
        reports.append({'partition': label, 'origin': origin, 'history_unchanged': True,
                        'future_inputs_rejected': rejected, 'AR_future_tail_poisoning_invariant': True,
                        'forecast_CSVs_reproduced': len(reproduced), 'audit': audit})
    tree = ast.parse((HERE/'forecasts.py').read_text())
    forbidden = {'open', 'read_csv', 'read_text', 'read_bytes', 'load_panel', 'grade'}
    called = {n.func.id if isinstance(n.func, ast.Name) else n.func.attr for n in ast.walk(tree)
              if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))}
    assert not called & forbidden, 'Forecast module has direct data/label I/O'
    result = {'ok': True, 'forecast_module_has_no_direct_data_IO': True,
              'private_reference_read_by_this_verifier': False, 'known_calendar_only': True,
              'reports': reports, 'forecast_source_sha256': sha(HERE/'forecasts.py'),
              'scope': 'Verifies this frozen local bank and staged inputs. It cannot establish behavior of unrun agents or real historical data-release lags.'}
    save(HERE/'verification/forecast-leakage-checks.json', result)
    print(json.dumps({'ok': True, 'forecasts_reproduced_each_origin': len(bank), 'origins_checked': 2,
                      'future_actual_covariate_provenance_injections_rejected': True}))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=HERE/'packages-final')
    p.add_argument('--consequences', type=Path, default=HERE/'verification/consequences')
    a = p.parse_args()
    run(a.root.resolve(), a.consequences.resolve())


if __name__ == '__main__':
    main()
