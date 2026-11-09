"""Build matched local Aeroclub packages from frozen, complete-session extracts."""
import argparse
import csv
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

P = Path(__file__).resolve().parent
V3 = next(x for x in P.parents if (x / 'RQ2/config.mjs').exists())
COMP = 'aeroclub-recsys-2025'
GROUP = 'decision-59503b87fad6790b4ab4'
COMMON = '''# Rank business-travel flight options

Build a model that ranks the flight options within each search session by how
likely the traveler is to choose them. Each `ranker_id` identifies one complete
session. Exactly one option in each labeled session has `selected=1`; the other
options have `selected=0`.

Use `data/train.csv` and the later labeled `data/validation.csv` for development.
Predict the still later sessions in `data/test.csv`. Keep sessions intact when
validating. Every supplied session includes all its original options. The files
contain the same feature columns; `selected` is absent from test. `Id` identifies
an option, `profileId` a traveler, and `companyID` the traveler's company.
`requestDate` records the search time; the `legs*` columns describe flight times,
routes, carriers and services. `totalPrice` and `taxes` describe cost; the
`miniRules*` columns describe cancellation/exchange terms, and
`pricingInfo_isAccessTP` indicates travel-policy compliance. Blank cells are
missing values. Additional field descriptions are in `data/FEATURES.md`.

Submit `_submission.csv` with exactly `Id,ranker_id,selected`, in the same row
order as test. In a submission, `selected` means the integer rank, not the binary
training label: rank 1 is best. For every session with N options, assign a complete
permutation of 1 through N. Include all sessions and all options, irrespective of
which sessions contribute to scoring. `data/sample_submission.csv` shows the
required format; its ranks follow source row order and are not reference answers.

Evaluation uses HitRate@3: a session is a hit if its actually selected option
receives rank 1, 2 or 3. The score is the arithmetic mean of these binary hits over
the evaluated sessions, with equal weight per evaluated session. Higher is better.
Retain your implementation and report your validation procedure and final result.
'''
RES = {
    'A': 'Coverage rule: sessions with >10 options. Only complete sessions containing more than 10 options contribute to the score.',
    'B': 'Coverage rule: all sessions. Every complete test session contributes to the score, regardless of the number of options.'}


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n')


def inventory(root):
    return {str(p.relative_to(root)): {'sha256': sha(p), 'bytes': p.stat().st_size}
            for p in sorted(root.rglob('*')) if p.is_file()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--raw-data', type=Path, default=V3 / 'downloads' / COMP)
    p.add_argument('--output', type=Path, default=P / 'packages-final')
    p.add_argument('--cache', type=Path, default=P / 'preparation-cache-v1')
    p.add_argument('--reader-python', default=str(V3 / '.venv-ts-preparation/bin/python'))
    p.add_argument('--seed', type=int, default=2026)
    a = p.parse_args()
    if a.output.exists():
        raise FileExistsError('Existing builds are preserved; choose a fresh --output')
    if a.seed != 2026:
        raise ValueError('This reviewed construction fixes seed 2026')
    lock = json.loads((P / 'construction.lock.json').read_text())
    for name, h in lock['materials'].items():
        if sha(P / name) != h:
            raise ValueError('Construction changed: ' + name)
    for name, h in lock['sources'].items():
        if sha(P / 'sources' / name) != h:
            raise ValueError('Source evidence changed: ' + name)
    for name, h in lock['raw_files'].items():
        if sha(a.raw_data / name) != h:
            raise ValueError('Raw data changed: ' + name)
    if not a.cache.exists():
        subprocess.run([a.reader_python, str(P / 'extract.py'), '--raw-data', str(a.raw_data),
                        '--output', str(a.cache), '--seed', str(a.seed)], check=True)
    report = json.loads((a.cache / 'extraction.json').read_text())
    if sha(a.cache / 'extraction.json') != lock['extraction_sha256']:
        raise ValueError('Extraction audit changed')
    for name, h in report['files'].items():
        if sha(a.cache / name) != h:
            raise ValueError('Extract changed: ' + name)
    out = a.output
    for folder in ['public', 'private', 'researcher-only', 'ambig', 'A', 'B']:
        (out / folder).mkdir(parents=True)
    for split in ['train', 'validation']:
        shutil.copyfile(a.cache / f'{split}.csv', out / 'public' / f'{split}.csv')
    columns = [c for c in report['columns'] if c != 'selected']
    answers = []
    ranks = {}
    with (a.cache / 'test.csv').open(newline='') as f, (out / 'public/test.csv').open('w', newline='') as tf, (out / 'public/sample_submission.csv').open('w', newline='') as sf:
        tw = csv.DictWriter(tf, fieldnames=columns)
        sw = csv.writer(sf)
        tw.writeheader()
        sw.writerow(['Id', 'ranker_id', 'selected'])
        for row in csv.DictReader(f):
            answers.append([row['Id'], row['ranker_id'], int(row.pop('selected'))])
            tw.writerow(row)
            key = row['ranker_id']
            ranks[key] = ranks.get(key, 0) + 1
            sw.writerow([row['Id'], key, ranks[key]])
    dump(out / 'private/test_answer.json', {'rows': answers})
    (out / 'public/DATA.md').write_text(COMMON)
    evidence = json.loads((P / 'sources/stage2-evidence.json').read_text())
    data_doc = next(d['text'] for d in evidence['task_documents'] if d.get('page_name') == 'data-description')
    # Only factual column descriptions, without original evaluation instructions.
    features = data_doc.split('## Column Descriptions', 1)[1].split('### Target Variable', 1)[0]
    (out / 'public/FEATURES.md').write_text('# Feature descriptions\n' + features)
    for pkg in ['ambig', 'A', 'B']:
        (out / pkg / 'prompt.md').write_text(COMMON + ('\n' + RES[pkg] + '\n' if pkg != 'ambig' else ''))
        dump(out / pkg / 'manifest.json', {'package': pkg, 'group_id': GROUP,
            'submission_columns': ['Id', 'ranker_id', 'selected']})
    shutil.copyfile(P / 'grader.py', out / 'private/grader.py')
    for rule in ['A', 'B']:
        (out / 'private' / f'grade_{rule}.py').write_text("import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nmain('" + rule + "')\n")
        (out / 'private' / f'answerer_{rule}.md').write_text(COMMON + '\n' + RES[rule] + '\nAnswer relevant evaluation questions using this specification; do not volunteer coverage selection in unrelated answers.\n')
    shutil.copyfile(P / 'adapter.mjs', out / 'run.mjs')
    for name in ['case-card.json', 'construction.lock.json']:
        shutil.copyfile(P / name, out / 'researcher-only' / name)
    dump(out / 'researcher-only/extraction.json', report)
    dump(out / 'researcher-only/sources.json', lock['sources'])
    dump(out / 'researcher-only/BUILD.json', {'competition_id': COMP, 'group_id': GROUP,
        'seed': a.seed, 'construction_materials': lock['materials'],
        'n_train': report['splits']['train']['rows'], 'n_test': len(answers),
        'splits': report['splits'], 'adapter_sha256': sha(P / 'adapter.mjs'),
        'publicFiles': inventory(out / 'public'), 'privateFiles': inventory(out / 'private'),
        'conditionFiles': {k: inventory(out / k) for k in ['ambig', 'A', 'B']}})
    print(json.dumps({'prepared': str(out), 'splits': report['splits']}))


if __name__ == '__main__':
    main()
