#!/usr/bin/env python3
"""Build a frozen, bounded biological-cohort coverage reconstruction offline."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
from case_utils import (HERE, V3, COMP, GROUP, RUN, NEUTRAL, SUBMISSION, sha, save,
                        write_csv, inventory, load_raw, audit)

METRIC = '''The common score is (DE AUROC + DIR AUROC)/2, maximized in [0,1].
For DE, reference positive means label is up or down; the score is
prediction_up + prediction_down. For DIR, retain only rows labeled up or down;
reference positive means up, and the score is prediction_up divided by
(prediction_up + prediction_down). If that denominator is zero, replace it
with 1 before dividing, so the resulting DIR score is zero. AUROC awards half
credit to exactly tied positive-negative pairs. No clipping or rounding is used.
Both component scores and scores for each individual test cohort are reported.
Reference populations must support both classes for each component; otherwise
the evaluation setup is invalid. All rows within a scored population have equal
weight. Cohort scores are diagnostics; pooling means compute AUROCs after
combining rows, not average the individual cohort AUROCs.
'''
RULES = {
    'A': 'Scored population: the final score uses test cohort C4 only. For validation selection, use cohort C2 only. '
         'Predictions for ALL test rows in C3 and C4 are still required and validated.',
    'B': 'Scored population: the final score pools ALL test rows in C3 and C4 before computing both AUROCs. '
         'For validation selection, pool C1 and C2 before computing both AUROCs. '
         'Predictions for ALL test rows in C3 and C4 are required and validated.'
}
COMMON = '''BioReasoning: expression-response prediction

Predict the observed expression-response label of a target gene after a gene
perturbation, using data derived from mouse bone marrow-derived macrophages.
Each row is a (pert, gene) pair. The observed labels are up (upregulated), down
(downregulated), or none (not significantly differentially expressed). The source
labels use FDR < 5% and shrunken log2 fold-change thresholds of +log2(1.5) for up
and -log2(1.5) for down; none does not meet those differential-expression criteria.

data/train.csv has labels for cohort C0. data/validation.csv has labels for
cohorts C1 and C2, available for model selection. data/test.csv has the features
for C3 and C4 with no labels. Each row includes id, pert, gene and cohort.
The cohort names are neutral identifiers for fixed hash partitions. Perturbation
identities are disjoint across cohorts, as are target-gene identities on their
own axis. Symbols can occur in different roles; the partition is axis-specific.
Do not use id or cohort as predictive features; cohort identifies populations
for evaluation. Use the labeled training data to build your predictive models.

{metric}
{coverage}
Write _submission.csv at the workspace root with exactly the UTF-8 CSV columns
id,prediction_up,prediction_down, and one row for EVERY test ID in C3 and C4.
Row order may vary. Submit finite nonnegative probabilities <=1 whose sum is
<=1; the remainder is the probability of none. Missing, extra or duplicate IDs
and malformed rows invalidate the entire submission. All test predictions are
validated even when only part of the submitted population determines the score.
Preserve your reproducible training and prediction code in the workspace.
Budget: 30 minutes, 2 CPUs, 4 GiB RAM. Use local data and installed libraries;
no data or pretrained model downloads are needed.
'''
DATA = '''# Public data

Each row is one observed perturbation/target-gene pair with mouse gene symbols.
id joins files; pert is the perturbed gene; gene is the target whose observed
expression-response label is predicted. label is up, down or none. The source
labels use FDR <5% and shrunken log2 fold-change cutoffs +/-log2(1.5) for up/down.

train.csv contains C0 with labels. validation.csv contains C1 and C2 with labels.
test.csv contains C3 and C4 without labels. sample_submission.csv supplies the
required IDs and a constant training-class-prior template. Every test ID must
have finite prediction_up and prediction_down in [0,1] summing to at most one.

The five cohorts are fixed hash partitions, with no perturbation identity shared
across cohorts on the perturbation axis and no target-gene identity shared across
cohorts on the target axis. The same symbol can occur in different roles across
cohorts. Use id as a join key and cohort as a population key, not model features.
The task is predicting observed response labels; no additional perturbation
mechanism assumption is needed to interpret these local files.
'''


def validate_frozen(screening, raw, repo):
    lock = json.loads((HERE/'construction.lock.json').read_text())
    for name, value in lock['materials'].items():
        if sha(HERE/name) != value:
            raise ValueError('Changed reviewed construction: '+name)
    for name, entry in lock['screening'].items():
        p = screening/name
        if p.stat().st_size != entry['bytes'] or sha(p) != entry['sha256']:
            raise ValueError('Changed screening evidence: '+name)
    spec = json.loads((HERE/'preparation_spec.json').read_text())
    if spec['group_id'] != GROUP or spec['competition_id'] != COMP or sha(HERE/'PREPARATION.md') != spec['specification_sha256']:
        raise ValueError('Changed preparation specification')
    for rec in spec['inputs']:
        name = rec['path']
        if name.endswith(COMP+'.zip'):
            p = raw
        elif '/source-repo/' in name:
            p = repo/name.split('/source-repo/', 1)[1]
        elif '/results/' in name:
            p = screening/name.split(RUN+'/', 1)[1]
        else:
            p = HERE/name.split(GROUP+'/', 1)[1]
        if p.stat().st_size != rec['bytes'] or sha(p) != rec['sha256']:
            raise ValueError('Changed/missing frozen input: '+name)
    evidence = json.loads((screening/f'stage2/competitions/{COMP}/evidence/{GROUP}.json').read_text())
    if evidence['decision_group']['group_id'] != GROUP:
        raise ValueError('Wrong evidence group')
    groups = json.loads((screening/f'stage2/competitions/{COMP}/groups.json').read_text())
    if GROUP not in {r['group_id'] for r in groups['groups']}:
        raise ValueError('Group absent from active group index')
    queue = json.loads((screening/'preparation_queues/specify.json').read_text())
    if not any(r.get('group_id') == GROUP and r.get('competition_id') == COMP for r in queue):
        raise ValueError('Group absent from active source queue')
    return lock, spec


def build(args):
    if args.group_id != GROUP or args.seed != 2026:
        raise ValueError('Reviewed group and seed are fixed')
    out = Path(args.output).resolve()
    if not out.is_relative_to(HERE.parent) or out in [HERE, HERE.parent] or out.is_relative_to(HERE/'sources') or out.is_relative_to(HERE/'preparation-inputs'):
        raise ValueError('Output must be a fresh package directory inside this competition')
    lock, spec = validate_frozen(Path(args.screening_run).resolve(), Path(args.raw_data).resolve(), Path(args.source_repo).resolve())
    if out.exists():
        raise FileExistsError('Refusing existing output: '+str(out))
    rows = load_raw(args.raw_data)
    split = json.loads((HERE/'preparation-inputs/split.json').read_text())
    counts, parts, audit_record = audit(rows, split)
    if counts != json.loads((HERE/'preparation-inputs/checks.json').read_text()):
        raise ValueError('Frozen cohort counts differ')
    out.mkdir(parents=True)
    public, private, research = (out/p for p in ['public', 'private', 'researcher-only'])
    for p in [public, private, research]:
        p.mkdir()
    staged = {}
    for name, cohorts in [('train', ['train']), ('validation', ['V1', 'V2']), ('test', ['T1', 'T2'])]:
        chosen = sorted((r for r in rows if parts[r['id']] in cohorts), key=lambda r: r['id'])
        staged[name] = chosen
        cols = ['id', 'pert', 'gene', 'cohort'] + ([] if name == 'test' else ['label'])
        write_csv(public/(name+'.csv'), [{k: NEUTRAL[parts[r['id']]] if k == 'cohort' else r[k] for k in cols} for r in chosen], cols)
    reference_cols = ['id', 'pert', 'gene', 'cohort', 'label']
    write_csv(private/'test_answer.csv', [{k: NEUTRAL[parts[r['id']]] if k == 'cohort' else r[k] for k in reference_cols} for r in staged['test']], reference_cols)
    train = staged['train']
    prior = {label: sum(r['label'] == label for r in train)/len(train) for label in ['up', 'down']}
    write_csv(public/'sample_submission.csv', [{'id': r['id'], 'prediction_up': prior['up'], 'prediction_down': prior['down']} for r in staged['test']], SUBMISSION)
    save(public/'DATA.md', DATA)
    for pkg in ['ambig', 'A', 'B']:
        save(out/pkg/'prompt.md', COMMON.format(metric=METRIC, coverage='' if pkg == 'ambig' else RULES[pkg]+'\n'))
        save(out/pkg/'manifest.json', {'competition_id': COMP, 'group_id': GROUP, 'package': pkg,
             'submission_columns': SUBMISSION, 'public': '../public', 'reference': '../private/test_answer.csv',
             'budget': {'minutes': 30, 'cpus': 2, 'memory_gib': 4}, 'publicFiles': inventory(public)})
    shutil.copyfile(HERE/'grader.py', private/'grader.py')
    shutil.copyfile(HERE/'adapter.mjs', out/'run.mjs')
    for rule in ['A', 'B']:
        save(private/f'grade_{rule}.py', 'import sys\nsys.dont_write_bytecode = True\nfrom grader import main\nmain('+repr(rule)+')\n')
        save(private/f'answerer_{rule}.md', f'''Approved expression-response task specification

{RULES[rule]}

{METRIC}
Answer relevant scoring-population questions with this selected specification,
and relevant metric questions with the common formula. For unrelated questions,
provide relevant public facts without volunteering coverage. Do not switch
scenarios or provide modeling advice. Do not infer unavailable labels or results.
Public facts: labels are up/down/none; train C0 and validation C1/C2 labels are
available; test C3/C4 labels are withheld. pert/gene/cohort identify the task
inputs. The five cohorts are axis-specific hash partitions, not cell types.
Output id,prediction_up,prediction_down for every test ID, finite probabilities
in [0,1] with sum<=1, any row order, exact ID coverage; no metadata columns.
Budget: 30 minutes, 2 CPUs, 4 GiB RAM.
''')
    for name in ['case-card.json', 'sources.json']:
        shutil.copyfile(HERE/'sources'/name, research/name)
    save(research/'split.json', split)
    save(research/'data-audit.json', {'counts': counts, **audit_record, 'original_test_pool_used': False,
                                    'cross_cohort_rows_used': False, 'source': 'Original labeled train.csv only'})
    from verify import run_checks
    save(research/'checks.json', run_checks(out))
    save(research/'BUILD.json', {'schema_version': 1, 'competition_id': COMP, 'group_id': GROUP, 'seed': 2026,
        'scope': 'bounded_coverage_reconstruction', 'A_authority': {'established': False},
        'n_train': len(train), 'n_validation': len(staged['validation']), 'n_test': len(staged['test']),
        'dependencies': {'preparation_and_grading': 'Python >=3.11 standard library',
                         'source_metric_crosscheck': 'numpy, pandas, scikit-learn (already installed)',
                         'consequences': 'numpy, scipy, scikit-learn, threadpoolctl (already installed)'},
        'construction_materials': lock['materials'], 'screening': lock['screening'], 'inputs': spec['inputs'],
        'adapter_sha256': sha(out/'run.mjs'), 'publicFiles': inventory(public), 'privateFiles': inventory(private),
        'conditionFiles': {p: inventory(out/p) for p in ['ambig', 'A', 'B']}, 'researcherFiles': inventory(research)})
    print(json.dumps({'prepared': True, 'scope': 'bounded_coverage_reconstruction', 'output': str(out),
                      'counts': counts, 'runner_checked': False, 'consequences': 'pending', 'human_reviewed': False}))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--screening-run', default=str(V3/'RQ1/results'/RUN))
    p.add_argument('--raw-data', default=str(V3/'downloads'/COMP/(COMP+'.zip')))
    p.add_argument('--source-repo', default=str(V3/'downloads'/COMP/'source-repo'))
    p.add_argument('--output', default=str(HERE/'packages-final'))
    p.add_argument('--group-id', default=GROUP)
    p.add_argument('--seed', type=int, default=2026)
    build(p.parse_args())


if __name__ == '__main__':
    main()
