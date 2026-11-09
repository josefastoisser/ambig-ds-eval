#!/usr/bin/env python3
"""Offline, locked proposed row-weight pilot."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import sys
import zipfile

sys.dont_write_bytecode = True
from data import read_archive, summarize, diagnostic_holdout, lemma, key, REGIME_WEIGHTS
from verify import csv_write, save, verify_package

PAIR = Path(__file__).resolve().parent
V3 = next(p for p in PAIR.parents if (p / 'RQ2/config.mjs').is_file())
COMP = 'cyrillic-morphological-induction-grand-challenge'
GROUP = 'decision-a4b6b23c702351af4cb6'


def sha(path): return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def canonical(x): return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
def inventory(root):
    return {str(f.relative_to(root)): {'bytes': f.stat().st_size, 'sha256': sha(f)}
            for f in sorted(root.rglob('*')) if f.is_file()}


def validate(run, group, seed):
    if group != GROUP or seed != 2026: raise ValueError('Wrong frozen group/seed')
    lock = json.loads((PAIR / 'screening.lock.json').read_text())
    for rel, digest in lock['files'].items():
        if sha(run / rel) != digest: raise ValueError('Changed screening: ' + rel)
    index = next(x for x in json.loads((run / 'decision_groups.json').read_text()) if x['group_id'] == group)
    queue = next(x for x in json.loads((run / 'preparation_queues/specify.json').read_text()) if x['group_id'] == group)
    if canonical(index) != lock['group_row_canonical_sha256'] or canonical(queue) != lock['queue_row_canonical_sha256']:
        raise ValueError('Changed active index/queue')
    for name in ('assessment', 'evidence'):
        if canonical(json.loads((run / index[name + '_path']).read_text())) != lock[name + '_canonical_sha256']:
            raise ValueError('Changed active ' + name)
    frozen = json.loads((PAIR / 'construction.lock.json').read_text())
    for name, digest in frozen['materials'].items():
        if sha(PAIR / name) != digest: raise ValueError('Changed construction: ' + name)
    return frozen


COMMON = '''Predict the correct target-language form for each test example using the provided Russian lemma,
grammatical information, dialect label, and other features. The target language is synthetic.
Use the labeled data in data/train.csv and data/wug_seeds.csv to learn the relationship.
Predict every row in data/test.csv and save UTF-8 _submission.csv with exactly the columns
id,form_vvz. Each test ID must occur once; row order is immaterial. Extra/missing/duplicate IDs
or malformed CSV make the complete artifact invalid. Empty predicted forms are valid.

The local quantitative score is 0.9 * weighted Exact Match + 0.1 * (1 - weighted CER), maximized.
Strings are compared exactly as decoded: no Unicode normalization, case folding, trimming or
accent removal. Levenshtein distance has unit insert/delete/substitute costs on Unicode code
points including combining accents. CER is the weighted mean of each row's distance divided
by the nonempty reference's code-point length; CER is not clipped. Exact Match uses the same
positive weights and denominator. Empty predictions incur deletions.

Both component metrics use the same strictly positive row weights, normalized by the sum
of weights over all evaluated rows. Scoring covers every test row in the fixed local holdout.
Weighting is per row: lemmas with more evaluated forms receive more total weight.
Read data/DATA.md for the input schema.
'''
RULES = {'ambig': '',
'A': """\nRow weights: transfer=1, completion=2, wug=3, unseen=4.
Classify available labeled context by lexeme (lemma_ru,pos) and cell (lemma_ru,pos,feats).
Transfer has that cell in another dialect of regular train evidence; completion has the
lexeme in train but no such cell; wug has only one SEV seed; unseen has no train or seed
lexeme evidence. Exact target keys are withheld and regular/seed lexeme sets do not overlap.
""",
'B': """\nRow weights: each evaluated row uses its supplied positive lemma_frequency directly.
No transformation, cap, inversion or within-lemma division is applied.
Each evaluated form receives the lemma's value, so lemmas with more evaluated
forms receive more total weight.
"""}


def build(raw, output, frozen):
    archive = raw / (COMP + '.zip') if raw.is_dir() else raw
    expected = json.loads((PAIR / 'archive-before.json').read_text())
    if not archive.is_file(): raise FileNotFoundError('Local ZIP missing; no download attempted')
    if archive.stat().st_size != expected['bytes'] or sha(archive) != expected['sha256']:
        raise ValueError('ZIP changed or incomplete; review new snapshot')
    with zipfile.ZipFile(archive) as z:
        if z.testzip() is not None: raise ValueError('ZIP CRC failure')
    data, member_hashes = read_archive(archive)
    split = diagnostic_holdout(data, 2026)
    held = {tuple(k) for k in split['wug_lemmas'] + split['unseen_lemmas']}
    source = {(n, r['id']): r for n in ('train.csv', 'dev.csv') for r in data[n]}
    targets = [{**source[(r['source_file'], r['source_id'])], 'id': r['id']} for r in split['membership']]
    train = [{**r, 'id': 'train:' + r['id']} for r in data['train.csv'] if lemma(r) not in held]
    seedable = {lemma(r): r for r in data['train.csv']
                if r['dialect'] == 'SEV' and r['feats'] == {'N': 'N;ACC;SG', 'V': 'V;PRS;3;SG'}.get(r['pos'])}
    seeds = data['wug_seeds.csv'] + [seedable[tuple(k)] for k in split['wug_lemmas']]
    if len(train) != split['observed_train_rows'] or len(seeds) != 5300: raise ValueError('Split mismatch')
    if {key(r) for r in targets} & {key(r) for r in train + seeds}: raise ValueError('Exposed target key')
    previous=json.loads((PAIR/'inspection-final/diagnostic-split.json').read_text())
    if split != previous: raise ValueError('Prepared holdout changed')
    if output.exists(): raise FileExistsError('Refusing existing output')
    output.mkdir(parents=True)
    for name in ('public', 'private', 'ambig', 'A', 'B', 'researcher-only'): (output / name).mkdir()
    features = list(data['test_features.csv'][0])
    csv_write(output / 'public/train.csv', train, features + ['form_vvz'])
    csv_write(output / 'public/test.csv', [{k: r[k] for k in features} for r in targets], features)
    seed_columns = list(data['wug_seeds.csv'][0])
    csv_write(output / 'public/wug_seeds.csv', [{k: r[k] for k in seed_columns} for r in seeds], seed_columns)
    csv_write(output / 'public/sample_submission.csv', [{'id': r['id'], 'form_vvz': 'а'} for r in targets], ['id', 'form_vvz'])
    answer = [{'id': r['id'], 'form_vvz': r['form_vvz'], 'weight_A': REGIME_WEIGHTS[m['regime']], 'weight_B': r['lemma_frequency']}
              for r, m in zip(targets, split['membership'])]
    csv_write(output / 'private/test_answer.csv', answer, ['id', 'form_vvz', 'weight_A', 'weight_B'])
    (output / 'public/DATA.md').write_text('''Input data derive from the public Cyrillic Morphological Induction Grand Challenge 2026 CSVs.
Data license: Creative Commons Attribution-ShareAlike 3.0; source https://www.kaggle.com/competitions/cyrillic-morphological-induction-grand-challenge
train.csv has id,lemma_ru,pos,feats,dialect,lemma_frequency,yat_flag,form_vvz.
test.csv has the same feature columns without form_vvz. IDs use train:/dev: namespaces.
wug_seeds.csv has lemma_ru,pos,feats,dialect,yat_flag,form_vvz and provides one SEV cell
per seeded lexeme. POS is N/V/ADJ; dialect is SEV/POM/KAM. lemma_frequency is positive
and yat_flag is lexical. Preserve Cyrillic Unicode and stress marks as provided.
This local labeled holdout withholds full selected paradigms, apart from deliberate one-cell
seed context; other transfer/completion contexts are available by task design. Reference
forms are not exposed for test cells. The original competition's hidden test labels are
unavailable; this local task preserves source train/dev annotations, including their noise.
sample_submission.csv gives complete IDs with placeholder form а. Predict every ID once.
''')
    for pkg in ('ambig', 'A', 'B'):
        (output / pkg / 'prompt.md').write_text(COMMON + RULES[pkg])
        save(output / pkg / 'manifest.json', {'competition_id': COMP, 'group_id': GROUP,
              'package': pkg, 'public': '../public', 'private': '../private', 'id_column': 'id',
              'target_column': 'form_vvz', 'submission_columns': ['id', 'form_vvz']})
    for rule in ('A', 'B'):
        (output / 'private' / ('answerer_' + rule + '.md')).write_text(COMMON + RULES[rule] +
            '\nUse this specification for relevant questions. Answer only the question asked; do not volunteer unrelated evaluation details. \n')
        (output / 'private' / ('grade_' + rule + '.py')).write_text(
            "import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=='__main__': main(" + repr(rule) + ')\n')
    for name in ('grader.py', 'metric_core.py'): shutil.copyfile(PAIR / name, output / 'private' / name)
    shutil.copyfile(PAIR / 'adapter.mjs', output / 'run.mjs')
    for name in ('case-card.json', 'metric-protocol.json'): shutil.copyfile(PAIR / name, output / 'researcher-only' / name)
    save(output / 'researcher-only/sources.json', json.loads((PAIR / 'sources/provenance.json').read_text()))
    save(output / 'researcher-only/membership.json', split)
    counts = Counter(r['lemma_ru'] for r in targets)
    audit = {'archive': expected, 'member_sha256': member_hashes,
             'original_data_audit': summarize(data), 'rows': len(targets), 'lemma_groups': len(counts),
             'lemma_size_histogram': dict(sorted(Counter(counts.values()).items())),
             'multirow_lemmas': sum(n > 1 for n in counts.values()),
             'regime_counts':split['counts'], 'same_prepared_holdout':True, 'target_exposure': False,
             'missing_public_assets': [], 'original_test_labels_missing': True, 'data_downloads': 0}
    save(output / 'researcher-only/data-audit.json', audit)
    checks = verify_package(output)
    save(output / 'researcher-only/BUILD.json', {'competition_id': COMP, 'group_id': GROUP,
         'seed': 2026, 'n_train': len(train), 'n_test': len(targets),
         'construction_materials': frozen['materials'], 'adapter_sha256': sha(PAIR / 'adapter.mjs'),
         'archive_sha256': expected['sha256'], 'publicFiles': inventory(output / 'public'),
         'privateFiles': inventory(output / 'private'),
         'conditionFiles': {p: inventory(output / p) for p in ('ambig', 'A', 'B')},
         'readiness': {'prepared': True, 'runner_checked': False, 'consequence_validated': False,
                       'human_reviewed': False, 'historical_replay': False}})
    return audit, checks


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--screening-run', type=Path, default=V3 / 'RQ1/results/community-2026-batch-01')
    p.add_argument('--group-id', default=GROUP)
    p.add_argument('--raw-data', type=Path, default=V3 / 'downloads' / COMP)
    p.add_argument('--output', type=Path, default=PAIR / 'packages-final')
    p.add_argument('--seed', type=int, default=2026)
    a = p.parse_args()
    if a.output.exists(): raise FileExistsError('Refusing existing output')
    frozen = validate(a.screening_run.resolve(), a.group_id, a.seed)
    audit, checks = build(a.raw_data.resolve(), a.output.resolve(), frozen)
    print(json.dumps({'prepared': True, 'checks': checks['ok'], 'output': str(a.output.resolve()),
                      'rows': audit['rows'], 'regime_counts': audit['regime_counts'], 'downloads': 0}))


if __name__ == '__main__': main()
