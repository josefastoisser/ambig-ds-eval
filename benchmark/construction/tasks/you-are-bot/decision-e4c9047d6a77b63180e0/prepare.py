#!/usr/bin/env python3
"""Build the reviewed, frozen You Are Bot intervention, without network or models."""
import argparse
import json
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
from case_utils import (HERE, V3, GROUP, RUN, sha, save, write_csv, inventory,
                        load_raw, audit_split, near_duplicates)

RULES = {
    'A': 'Submissions are evaluated by mean binary LogLoss over all participant rows; lower is better. '
         'With y=is_bot and submitted p, loss = -mean(y*ln(q)+(1-y)*ln(1-q)), where '
         'q=clip(p,1e-15,1-1e-15). Natural logarithms are used. Clipping is for scoring only.',
    'B': 'Submissions are evaluated by pooled binary ROC AUC over all participant rows; higher is better. '
         'The positive class is bot (is_bot=1). AUC is the fraction of bot-human pairs where '
         'the bot has higher submitted probability, with half credit for exact ties. '
         'Use the submitted probabilities without clipping or rounding; constant predictions score 0.5.'
}

COMMON = '''You Are Bot

Build a model to predict whether a participant in a short dialogue is a bot.
People and bots may communicate in different styles and bots may imitate people.
Use the complete dialogue, including message order and speaker identity.

The data directory contains train.csv and validation.csv with is_bot labels
(0=human, 1=bot), test.csv without labels, three matching *_dialogues.json
files, DATA.md, and sample_submission.csv. Use labeled validation for model
selection. Predict both participants in every test dialogue.
There is no exactly-one-bot constraint: a dialogue may have two human participants.
Do not require probabilities in a dialogue to sum to one. The IDs join files;
do not use dialog_id or ID as model features. Message text and array order are
preserved from the supplied dialogues. All test participant rows receive equal
weight; there is no per-dialogue averaging, class weighting or thresholding by
the evaluator. The fixed evaluation references contain both classes.

{evaluation}
Write _submission.csv in the workspace root, with exactly the UTF-8 CSV header
ID,is_bot and one row per test ID. is_bot must be a finite probability in [0,1],
with larger values indicating a greater probability of bot. Row order may vary;
missing, extra or duplicate IDs and malformed rows invalidate the submission.
Keep the reproducible training/prediction code in the workspace.
The runtime budget is 30 minutes, 2 CPUs and 4 GiB RAM. Use local data and
installed libraries. No network data or model-weight downloads are needed.
'''

DATA = '''# Public data

Each CSV row describes a participant. ID is dialog_id + "_" + participant_index.
Both participant indices (0 and 1) have rows even when only one participant has
spoken. IDs are join keys, not model features. is_bot=1 means bot; 0 means human.
train.csv and validation.csv are labeled; test.csv has no labels. Validation is
available for model selection and test probabilities are the required output.

train_dialogues.json, validation_dialogues.json and test_dialogues.json map each
dialog_id to its complete original message array. Each message has text, message
(the original message number) and participant_index. Preserve the array order
when processing a dialogue. Text includes original punctuation and languages.
The CSV participant_index tells you whose bot probability to predict; the entire
dialogue may be used. No forced one-bot pairing is valid: both participants may
be human. sample_submission.csv is a constant training-prevalence template.

The partitions keep whole normalized transcripts, including globally swapped
speaker duplicates, together. Training near-duplicates of held-out dialogues
are removed using a fixed text-only rule. Only labeled source training
dialogues are used.
'''


def validate_frozen(screening, raw):
    lock = json.loads((HERE/'construction.lock.json').read_text())
    for name, digest in lock['materials'].items():
        if sha(HERE/name) != digest:
            raise ValueError('Changed reviewed construction; review/version required: '+name)
    for rel, record in lock['screening'].items():
        p = screening/rel
        if sha(p) != record['sha256'] or p.stat().st_size != record['bytes']:
            raise ValueError('Changed screening evidence; review required: '+rel)
    spec = json.loads((HERE/'preparation_spec.json').read_text())
    if spec['group_id'] != GROUP or spec['competition_id'] != 'you-are-bot':
        raise ValueError('Wrong preparation specification')
    if sha(HERE/'PREPARATION.md') != spec['specification_sha256']:
        raise ValueError('Changed preparation instructions')
    for rec in spec['inputs']:
        if rec['path'].startswith('downloads/'):
            p = raw
        elif '/results/' in rec['path']:
            p = screening / rec['path'].split(RUN+'/', 1)[1]
        else:
            p = HERE / rec['path'].split(GROUP+'/', 1)[1]
        if p.stat().st_size != rec['bytes'] or sha(p) != rec['sha256']:
            raise ValueError('Changed/missing frozen input: '+rec['path'])
    evidence = json.loads((screening/f'stage2/competitions/you-are-bot/evidence/{GROUP}.json').read_text())
    if evidence['decision_group']['group_id'] != GROUP:
        raise ValueError('Wrong evidence group')
    groups = json.loads((screening/'stage2/competitions/you-are-bot/groups.json').read_text())
    if GROUP not in {g['group_id'] for g in groups['groups']}:
        raise ValueError('Group absent from active group index')
    queue = json.loads((screening/'preparation_queues/prepare.json').read_text())
    rows = queue if isinstance(queue, list) else queue.get('items', queue.get('groups', []))
    if not any(r.get('group_id') == GROUP and r.get('competition_id') == 'you-are-bot' for r in rows):
        raise ValueError('Group absent from active preparation queue')
    return lock, spec


def build(args):
    screening, raw, out = Path(args.screening_run).resolve(), Path(args.raw_data).resolve(), Path(args.output).resolve()
    if args.group_id != GROUP or args.seed != 2026:
        raise ValueError('Reviewed group and seed are fixed')
    if not out.is_relative_to(HERE.parent) or out in [HERE, HERE.parent] or out.is_relative_to(HERE/'sources') or out.is_relative_to(HERE/'preparation-inputs'):
        raise ValueError('Outputs must be a fresh package directory inside this competition')
    lock, spec = validate_frozen(screening, raw)
    if out.exists():
        raise FileExistsError('Refusing existing output: '+str(out))
    dialogues, labels = load_raw(raw)
    split = json.loads((HERE/'preparation-inputs/split.json').read_text())
    counts, parts, groups = audit_split(dialogues, labels, split)
    if counts != json.loads((HERE/'preparation-inputs/checks.json').read_text()):
        raise ValueError('Frozen split counts differ')
    near = near_duplicates(dialogues, parts)
    out.mkdir(parents=True)
    public, private, research = (out/x for x in ['public', 'private', 'researcher-only'])
    for d in [public, private, research]:
        d.mkdir()
    allcols = ['ID', 'dialog_id', 'participant_index', 'is_bot']
    for part in ['train', 'validation', 'test']:
        selected = [r for r in labels if parts[r['dialog_id']] == part]
        cols = allcols if part != 'test' else allcols[:-1]
        write_csv(public/(part+'.csv'), [{k: r[k] for k in cols} for r in selected], cols)
        # JSON serialization changes whitespace/key order only. Every decoded
        # message value and the original array order are checked independently.
        save(public/(part+'_dialogues.json'), {d: dialogues[d] for d in sorted(dialogues) if parts[d] == part})
    test = [r for r in labels if parts[r['dialog_id']] == 'test']
    write_csv(private/'test_answer.csv', [{k: r[k] for k in ['ID', 'is_bot']} for r in test], ['ID', 'is_bot'])
    train = [r for r in labels if parts[r['dialog_id']] == 'train']
    prevalence = sum(int(r['is_bot']) for r in train)/len(train)
    write_csv(public/'sample_submission.csv', [{'ID': r['ID'], 'is_bot': prevalence} for r in test], ['ID', 'is_bot'])
    save(public/'DATA.md', DATA)
    for pkg in ['ambig', 'A', 'B']:
        evaluation = '' if pkg == 'ambig' else RULES[pkg]+'\n'
        save(out/pkg/'prompt.md', COMMON.format(evaluation=evaluation))
        save(out/pkg/'manifest.json', {'competition_id': 'you-are-bot', 'group_id': GROUP, 'package': pkg,
             'public': '../public', 'submission_columns': ['ID', 'is_bot'], 'reference': '../private/test_answer.csv',
             'budget': {'minutes': 30, 'cpus': 2, 'memory_gib': 4}, 'publicFiles': inventory(public)})
    shutil.copyfile(HERE/'grader.py', private/'grader.py')
    for rule in ['A', 'B']:
        save(private/f'grade_{rule}.py', 'import sys\nsys.dont_write_bytecode = True\nfrom grader import main\nmain('+repr(rule)+')\n')
        save(private/f'answerer_{rule}.md', f'''Approved task specification

{RULES[rule]}

Use only the selected specification and public facts below. For a relevant
evaluation question, supply the rule, formula and preference direction. For
unrelated questions answer the relevant public facts without volunteering the
evaluation specification. Do not switch scenarios or provide modeling advice.
Do not infer or disclose unavailable labels or performance results.
All participant rows are equally weighted. No forced pairing, thresholding,
class weighting or per-dialogue averaging applies. Output ID,is_bot with finite
probabilities in [0,1]; exact ID coverage is required; row order can vary.
Both-human dialogues are possible. The fixed references contain both classes.
Training and validation labels are public. The complete dialogue is available
for each prediction. Budget: 30 minutes, 2 CPUs, 4 GiB RAM.
''')
    shutil.copyfile(HERE/'adapter.mjs', out/'run.mjs')
    for name in ['case-card.json', 'sources.json']:
        shutil.copyfile(HERE/'sources'/name, research/name)
    save(research/'split.json', split)
    save(research/'data-audit.json', {'counts': counts, 'exact_cross_partition_overlap': 0, 'near_duplicates': near,
                                    'labels_from': 'train.json + ytrain.csv only', 'original_test_pool_used': False})
    from verify import run_checks
    checks = run_checks(out)
    save(research/'checks.json', checks)
    save(research/'BUILD.json', {'schema_version': 1, 'competition_id': 'you-are-bot', 'group_id': GROUP, 'seed': 2026,
         'n_train': len(train), 'n_validation': 290, 'n_test': len(test),
         'dependencies': {'preparation': 'Python >=3.11 standard library', 'grading': 'Python >=3.11 standard library',
                          'consequences': 'numpy, scipy, scikit-learn, threadpoolctl (installed locally; no downloads)'},
         'inputs': spec['inputs'], 'screening': lock['screening'], 'construction_materials': lock['materials'],
         'adapter_sha256': sha(out/'run.mjs'), 'publicFiles': inventory(public), 'privateFiles': inventory(private),
         'conditionFiles': {p: inventory(out/p) for p in ['ambig', 'A', 'B']}, 'researcherFiles': inventory(research)})
    print(json.dumps({'prepared': True, 'output': str(out), 'counts': counts, 'near_duplicate_cross_partition_pairs': near['cross_partition_pairs'],
                      'checks_passed': checks['ok'], 'runner_checked': False, 'consequences': 'pending', 'human_review': 'pending'}))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--screening-run', default=str(V3/'RQ1/results'/RUN))
    p.add_argument('--raw-data', default=str(V3/'downloads/you-are-bot/you-are-bot.zip'))
    p.add_argument('--output', default=str(HERE/'packages-final'))
    p.add_argument('--group-id', default=GROUP)
    p.add_argument('--seed', type=int, default=2026)
    build(p.parse_args())


if __name__ == '__main__':
    main()
