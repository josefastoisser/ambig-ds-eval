"""Case-local deterministic I/O and frozen two-axis cohort audit."""
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile
from collections import Counter

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
COMP = 'ml-gen-x-bioreasoning-challenge-track-c'
GROUP = 'decision-4d708c1a0044e413d98d'
RUN = 'community-2026-batch-05'
COHORTS = ['train', 'V1', 'V2', 'T1', 'T2']
NEUTRAL = dict(zip(COHORTS, ['C0', 'C1', 'C2', 'C3', 'C4']))
LABELS = ['none', 'up', 'down']
SUBMISSION = ['id', 'prediction_up', 'prediction_down']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, value):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(value if isinstance(value, str) else json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)+'\n', encoding='utf-8')


def write_csv(p, rows, cols):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator='\n')
        w.writeheader(); w.writerows(rows)


def read_csv(p):
    with Path(p).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def inventory(p):
    return {f.relative_to(p).as_posix(): {'bytes': f.stat().st_size, 'sha256': sha(f)}
            for f in sorted(Path(p).rglob('*')) if f.is_file()}


def cohort(identifier, axis):
    b = int(hashlib.sha256(f'2026:{axis}:{identifier}'.encode()).hexdigest(), 16) % 8
    return 'train' if b < 4 else COHORTS[b-3]


def load_raw(p):
    with zipfile.ZipFile(p) as z:
        if z.testzip() is not None:
            raise ValueError('Corrupt archive')
        # Never use the original unlabeled test pool or repository outputs.
        rows = list(csv.DictReader(io.StringIO(z.read('train.csv').decode('utf-8'))))
    if len(rows) != 7705 or len({r['id'] for r in rows}) != len(rows):
        raise ValueError('Unexpected source rows or duplicate IDs')
    if len({(r['pert'], r['gene']) for r in rows}) != len(rows):
        raise ValueError('Duplicate biological pair')
    for r in rows:
        if set(r) != {'id', 'pert', 'gene', 'label'} or r['label'] not in LABELS or r['id'] != r['pert']+'_'+r['gene']:
            raise ValueError('Invalid source row')
    return rows


ASSIGNMENT = 'SHA256(2026:axis:identifier) mod8:0..3 train;4 V1;5 V2;6 T1;7 T2; retain diagonal cohorts only'


def audit(raw, split=None):
    if split is not None and (split['seed'] != 2026 or len(split['rows']) != len(raw)):
        raise ValueError('Frozen split seed/coverage differs')
    expected = []
    for r in raw:
        p, g = cohort(r['pert'], 'pert'), cohort(r['gene'], 'gene')
        expected.append({'id': r['id'], 'pert': r['pert'], 'gene': r['gene'],
                         'pert_cohort': p, 'gene_cohort': g, 'cohort': p if p == g else 'unused_cross_cohort'})
    if split is not None and expected != split['rows']:
        raise ValueError('Frozen cohort algorithm, source order or membership differs')
    parts = {r['id']: r['cohort'] for r in expected}
    counts = {'source_rows': len(raw), 'source_genes': len({r['gene'] for r in raw}),
              'source_perturbations': len({r['pert'] for r in raw}),
              'cohort_labels': {p: dict(Counter(r['label'] for r in raw if parts[r['id']] == p)) for p in COHORTS},
              'unused_cross_cohort_rows': sum(v == 'unused_cross_cohort' for v in parts.values())}
    if any(set(v) != set(LABELS) for v in counts['cohort_labels'].values()):
        raise ValueError('Construction failure: cohort lacks an AUROC reference class')
    axes = {axis: {p: {r[axis] for r in raw if parts[r['id']] == p} for p in COHORTS} for axis in ['pert', 'gene']}
    for axis in axes:
        for i, p in enumerate(COHORTS):
            if any(axes[axis][p] & axes[axis][q] for q in COHORTS[i+1:]):
                raise ValueError('Identity crosses cohorts on '+axis+' axis')
    cross = [{'perturbation_cohort': p, 'target_gene_cohort': q, 'symbols': sorted(axes['pert'][p] & axes['gene'][q])}
             for p in COHORTS for q in COHORTS if p != q and axes['pert'][p] & axes['gene'][q]]
    return counts, parts, {'split': {'seed': 2026, 'assignment': ASSIGNMENT, 'rows': expected}, 'frozen_membership_preserved': True, 'same_axis_overlap': {'pert': 0, 'gene': 0},
        'cohort_sizes': {p: {'rows': sum(counts['cohort_labels'][p].values()), 'genes': len(axes['gene'][p]),
                            'perturbations': len(axes['pert'][p])} for p in COHORTS},
        'cross_role_symbol_overlap': cross,
        'scope': 'Separate axis-specific hashes guarantee per-axis disjointness. They do not guarantee disjointness of the UNION of perturbation and target-gene symbols across roles.',
        'cohorts_are': 'Random hash cohorts, not identified functional cell types or validated biological difficulty levels.'}
