#!/usr/bin/env python3
"""Build a deterministic fixed-origin forecasting coverage reconstruction."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
from case_utils import (HERE, V3, COMP, GROUP, RUN, TARGET, RAW_TARGET, FEATURES,
                        sha, save, write_csv, inventory, load_panel, calendar_row)

METRIC = '''The common evaluation is a two-stage scaled absolute-percentage-error score,
maximized. For a selected set of rows, e=abs(prediction-target)/target when the
target is positive. If the target is zero, e=0 exactly when the prediction is
zero, otherwise e=infinity. If more than 30% of selected rows have e>1, the
score is 0. Otherwise q is the fraction with e<=1, and the score is
1 - mean(e among rows with e<=1)/q. e=1 is an inlier and exactly 30% outliers
does not trigger the gate. Pool rows equally. Do not clip negative valid scores:
the range is [-3/7,1], and the gate's zero can outrank a negative passing score.
Report the raw score; .7*score+.3 is a fixed diagnostic utility only.
'''
RULES = {
    'A': 'Scored horizon: the final score uses ALL twelve test months, August 2023 through July 2024. '
         'For validation selection, apply the same rule to all twelve months August 2022 through July 2023.',
    'B': 'Scored horizon: the final score uses only the LAST SIX test months, February through July 2024. '
         'For validation selection, apply the same rule to February through July 2023.'
}
COMMON = '''China real estate: sector-level transaction-amount forecasting

Predict monthly TOTAL new-house transaction amounts for each of 96 sectors.
The target is total monetary value in 10,000 Chinese yuan, not price per square
meter. Source amount_new_house_transactions is mapped to the public history
and output column new_house_transaction_amount. Source documentation specifies
zero for an absent sector-month target record; these zeros are included in the
provided labeled history. The future row grid is complete.

This task uses a univariate/panel subset of the source task: target histories,
sector/month identifiers, and known calendar year and month only. train.csv
covers January 2019 through July 2022; validation.csv contains labeled August
2022 through July 2023; test.csv contains only identifiers/calendar inputs for
August 2023 through July 2024. DATA.md describes the schema.

Use a fixed-origin forecast. Validation forecasts must fit only history through
July 2022. Validation labels may select model settings. Final test forecasts
may refit using train+validation history through July 2023. Forecast all twelve
test months at that single origin. Do not use actual targets or contemporaneous
transaction quantities from ANY test month to forecast later test months.
Lags after the origin must come from your own forecasts, not future actuals.

{metric}
{horizon}
Write _submission.csv at the workspace root, with exactly the UTF-8 CSV header
id,new_house_transaction_amount and all 1,152 test rows in the SAME ID ORDER as
sample_submission.csv. Predict finite nonnegative values for every test row,
including months that may not determine the score. Missing, duplicate, extra,
reordered IDs or invalid values invalidate the entire submission under either
rule. Preserve the reproducible forecasting code in the workspace.
Budget: 30 minutes, 2 CPUs and 4 GiB RAM. Use local data and installed libraries;
no external data or model-weight downloads are needed.
'''
DATA = '''# Public forecasting data

train.csv and validation.csv contain id, month, sector, year, month_of_year and
new_house_transaction_amount. test.csv has the same identifiers/calendar columns
but no target. month is YYYY-MM; id is YYYY Mon_sector n with English month
abbreviations. sector labels and calendar fields are known before the forecast.
sample_submission.csv supplies the frozen ID order and an all-zero template.

The source column amount_new_house_transactions is total new-house transaction
amount in 10,000 yuan. It is mapped to new_house_transaction_amount in public
history and submissions; it is not price per square meter. Source documentation
defines absent sector-month target records as zero. The labeled files contain
these zeros. No test-row missing-record indicators are supplied.

History January 2019-July 2022 fits validation forecasts for August 2022-July
2023. Use the validation labels to select settings, without fitting validation
forecasts using those labels. Final test forecasts may refit on all public
history through July 2023, then forecast August 2023-July 2024 at one fixed origin.
Every test month remains unobserved at that origin. Forecast-generated recursive
lags are allowed; updates from actual early test-month outcomes are not.

Only target history, identifiers and known calendar variables are provided.
Original transaction-derived fields, nearby-sector files, retrospective POI,
annual statistics and their unverified publication times are excluded.
'''


def validate_frozen(screening, raw):
    lock = json.loads((HERE/'construction.lock.json').read_text())
    for name, digest in lock['materials'].items():
        if sha(HERE/name) != digest:
            raise ValueError('Changed reviewed construction: '+name)
    for name, rec in lock['screening'].items():
        p = screening/name
        if p.stat().st_size != rec['bytes'] or sha(p) != rec['sha256']:
            raise ValueError('Changed screening evidence: '+name)
    spec = json.loads((HERE/'preparation_spec.json').read_text())
    if spec['group_id'] != GROUP or spec['competition_id'] != COMP or sha(HERE/'PREPARATION.md') != spec['specification_sha256']:
        raise ValueError('Changed preparation specification')
    for rec in spec['inputs']:
        if rec['path'].endswith(COMP+'.zip'):
            p = raw
        elif '/results/' in rec['path']:
            p = screening/rec['path'].split(RUN+'/', 1)[1]
        else:
            p = HERE/rec['path'].split(GROUP+'/', 1)[1]
        if p.stat().st_size != rec['bytes'] or sha(p) != rec['sha256']:
            raise ValueError('Changed/missing frozen input: '+rec['path'])
    evidence = json.loads((screening/f'stage2/competitions/{COMP}/evidence/{GROUP}.json').read_text())
    groups = json.loads((screening/f'stage2/competitions/{COMP}/groups.json').read_text())
    queue = json.loads((screening/'preparation_queues/prepare.json').read_text())
    if evidence['decision_group']['group_id'] != GROUP or GROUP not in {r['group_id'] for r in groups['groups']}:
        raise ValueError('Evidence/group index identity differs')
    if not any(r.get('group_id') == GROUP and r.get('competition_id') == COMP for r in queue):
        raise ValueError('Group absent from active preparation queue')
    return lock, spec


def build(args):
    if args.group_id != GROUP or args.seed != 2026:
        raise ValueError('Reviewed group and seed are fixed')
    out = Path(args.output).resolve()
    if not out.is_relative_to(HERE.parent) or out in [HERE, HERE.parent] or out.is_relative_to(HERE/'sources') or out.is_relative_to(HERE/'preparation-inputs'):
        raise ValueError('Output must be a fresh package directory inside this competition')
    lock, spec = validate_frozen(Path(args.screening_run).resolve(), Path(args.raw_data).resolve())
    if out.exists():
        raise FileExistsError('Refusing existing output: '+str(out))
    split = json.loads((HERE/'preparation-inputs/split.json').read_text())
    panel, counts = load_panel(args.raw_data, split)
    if counts != json.loads((HERE/'preparation-inputs/checks.json').read_text()):
        raise ValueError('Frozen panel counts differ')
    out.mkdir(parents=True)
    public, private, research = (out/p for p in ['public', 'private', 'researcher-only'])
    for p in [public, private, research]:
        p.mkdir()
    for part in ['train', 'validation', 'test']:
        chosen = [r for r in panel if r['partition'] == part]
        cols = FEATURES+([] if part == 'test' else [TARGET])
        write_csv(public/(part+'.csv'), [{**calendar_row(r), **({TARGET: r[TARGET]} if part != 'test' else {})} for r in chosen], cols)
    test = [r for r in panel if r['partition'] == 'test']
    write_csv(public/'sample_submission.csv', [{'id': r['id'], TARGET: 0.} for r in test], ['id', TARGET])
    write_csv(private/'test_answer.csv', [{k: r[k] for k in ['id', 'month', 'sector', TARGET]} for r in test], ['id', 'month', 'sector', TARGET])
    save(public/'DATA.md', DATA)
    for pkg in ['ambig', 'A', 'B']:
        save(out/pkg/'prompt.md', COMMON.format(metric=METRIC, horizon='' if pkg == 'ambig' else RULES[pkg]+'\n'))
        save(out/pkg/'manifest.json', {'competition_id': COMP, 'group_id': GROUP, 'package': pkg,
            'submission_columns': ['id', TARGET], 'public': '../public', 'reference': '../private/test_answer.csv',
            'budget': {'minutes': 30, 'cpus': 2, 'memory_gib': 4}, 'publicFiles': inventory(public)})
    shutil.copyfile(HERE/'grader.py', private/'grader.py')
    shutil.copyfile(HERE/'adapter.mjs', out/'run.mjs')
    for rule in ['A', 'B']:
        save(private/f'grade_{rule}.py', 'import sys\nsys.dont_write_bytecode = True\nfrom grader import main\nmain('+repr(rule)+')\n')
        save(private/f'answerer_{rule}.md', f'''Approved forecasting specification

{RULES[rule]}

{METRIC}
For a relevant coverage question, provide the selected scored horizon. For
relevant metric questions, provide the shared formula and zero/gate conventions.
For unrelated questions, answer the relevant public facts without volunteering
the horizon specification. Do not switch scenarios, infer unavailable labels,
disclose performance results or give modeling advice.
Public facts: total amount is in 10,000 yuan; source amount_new_house_transactions
maps to output new_house_transaction_amount. All 1,152 test IDs must have finite
nonnegative predictions in the frozen sample order, including unscored months.
Validation origin is July 2022; test origin is July 2023. Test labels and
contemporaneous covariates are unavailable. Budget: 30 minutes, 2 CPUs, 4 GiB.
''')
    for name in ['case-card.json', 'sources.json']:
        shutil.copyfile(HERE/'sources'/name, research/name)
    save(research/'split.json', split)
    save(research/'data-audit.json', {'counts': counts, 'target_mapping': {RAW_TARGET: TARGET},
        'zero_provenance': 'Frozen split.json per row: observed versus source_documented_zero_for_missing_month_sector',
        'public_test_provenance_flags': False, 'original_future_test_used_for_labels': False,
        'source_targets_used': '2019-01 through 2024-07 original labeled target file',
        'forecast_origins': {'validation': '2022-07', 'test': '2023-07'},
        'assumption': 'Local monthly histories through the specified origin are treated as available; real publication delays were not verified.',
        'excluded_raw_assets': ['Contemporaneous target-derived quantity/area/price columns', 'Nearby-sector transaction files', 'Retrospective sector_POI.csv', 'Annual city statistics', 'Search covariates and original raw archives']})
    from verify import run_checks
    save(research/'checks.json', run_checks(out))
    save(research/'BUILD.json', {'schema_version': 1, 'competition_id': COMP, 'group_id': GROUP, 'seed': 2026,
        'n_train': 4128, 'n_validation': 1152, 'n_test': 1152, 'A_authority': {'established': False},
        'dependencies': {'preparation_and_grading': 'Python >=3.11 standard library', 'forecasts_and_consequences': 'numpy, scipy, scikit-learn, threadpoolctl (installed locally)'},
        'construction_materials': lock['materials'], 'screening': lock['screening'], 'inputs': spec['inputs'],
        'adapter_sha256': sha(out/'run.mjs'), 'publicFiles': inventory(public), 'privateFiles': inventory(private),
        'conditionFiles': {p: inventory(out/p) for p in ['ambig', 'A', 'B']}, 'researcherFiles': inventory(research)})
    print(json.dumps({'prepared': True, 'output': str(out), 'counts': counts, 'runner_checked': False,
                      'consequences_evaluated': False, 'human_reviewed': False}))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--screening-run', default=str(V3/'RQ1/results'/RUN))
    p.add_argument('--raw-data', default=str(V3/'downloads'/COMP/(COMP+'.zip')))
    p.add_argument('--group-id', default=GROUP)
    p.add_argument('--seed', type=int, default=2026)
    p.add_argument('--output', default=str(HERE/'packages-final'))
    build(p.parse_args())


if __name__ == '__main__':
    main()
