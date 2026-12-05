"""Test train-only cell-line context, retaining the original bank and outcomes.

No API calls, new labels or test-driven candidate edits. Exact A/B scoring,
public validation and the original held-out studies are unchanged. This is an
exploratory source-support improvement, not automatic main-set acceptance.
"""
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import sys
import zipfile

sys.dont_write_bytecode = True
import numpy as np
from age_parser import canonical_values
from grader import study_score

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p/'RQ2/config.mjs').exists())
OUT = HERE/'context-study-v2'
PLAN = {
    'revision': 'train-cell-line-context-v2',
    'knowledge_fit': 'Training SDRF rows only; no validation or test SDRF values',
    'knowledge': 'Cell-line name, age strings, count of distinct source studies',
    'matching': 'NFKC/case-folded article word boundaries; strip terminal cells/cell line in dictionary alias; optional hyphens/spaces',
    'candidate_grid': {'minimum_support_studies': [1, 2],
                       'matching_sections': ['methods', 'all'],
                       'prediction_policy': ['union', 'majority_age', 'all_values_same_age_only']},
    'original_bank': 'Retain every existing output and the empty/common solutions',
    'selection': 'Maximize public-validation score; fixed original-then-new candidate order resolves ties',
    'test_policy': 'Freeze new predictions and validation choices before reading held-out references',
    'prior_test_exposure': True,
    'meaning': 'Training associations are supporting evidence, not proof of a study-specific age; no source facts invented',
}


def save(p, obj):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True)+'\n')


def rows(p):
    with p.open() as f:
        return list(csv.DictReader(f))


def context(archive, training_ids):
    records = {}
    with zipfile.ZipFile(archive) as z:
        for pxd in sorted(training_ids):
            member = f'Training_SDRFs/HarmonizedFiles/Harmonized_{pxd}.csv'
            for row in csv.DictReader(io.StringIO(z.read(member).decode('utf-8-sig'))):
                cell = row.get('Characteristics[CellLine]', '').strip()
                if cell.casefold() in ['', 'not applicable', 'not available']:
                    continue
                ages = sorted({value for key, value in row.items()
                               if re.fullmatch(r'Characteristics\[Age\](?:\.\d+)?', key)
                               and canonical_values([value])})
                if not ages:
                    continue
                for age in ages:
                    record = records.setdefault((cell, age), set())
                    record.add(pxd)
    return [{'cell_line': cell, 'age': age, 'source_training_studies': sorted(ids)}
            for (cell, age), ids in sorted(records.items())]


def predictions(publication, knowledge, support, section, policy):
    import unicodedata
    text = json.dumps({k: v for k, v in publication.items()
                       if k != 'Raw Data Files' and (section == 'all' or k.upper() == 'METHODS')}, ensure_ascii=False)
    text = unicodedata.normalize('NFKC', text).casefold()
    matched = []
    for rec in knowledge:
        if len(rec['source_training_studies']) < support:
            continue
        alias = re.sub(r'\s+(?:cells?|cell lines?)$', '', rec['cell_line'], flags=re.I)
        chunks = re.split(r'[-\s]+', unicodedata.normalize('NFKC', alias).casefold())
        if re.search(r'(?<!\w)' + r'[-\s]*'.join(map(re.escape, chunks)) + r'(?!\w)', text):
            matched.append(rec)
    values = sorted({r['age'] for r in matched})
    if not values:
        return []
    if policy == 'majority_age':
        support_by_age = {v: len({p for r in matched if r['age'] == v for p in r['source_training_studies']}) for v in values}
        return [min(values, key=lambda v: (-support_by_age[v], v))]
    if policy == 'all_values_same_age_only' and len(canonical_values(values)) != 1:
        return []
    return values


def main():
    if OUT.exists():
        raise SystemExit('Refusing existing study')
    OUT.mkdir()
    save(OUT/'plan.json', PLAN)
    root = HERE/'packages-final'
    train = rows(root/'public/train.csv')
    knowledge = context(V3/'downloads/harmonizing-the-data-of-your-data/harmonizing-the-data-of-your-data.zip', {r['PXD'] for r in train})
    save(OUT/'training-cell-line-context.json', knowledge)
    bank = {}
    old = json.loads((HERE/'consequence-study/prediction-freeze.json').read_text())['candidate_order']
    for name in old:
        bank[name] = {part: {r['PXD']: json.loads(r['prediction']) for r in rows(HERE/'consequence-study/predictions'/part/(name+'.csv'))}
                      for part in ['validation', 'test']}
    tables = {part: rows(root/'public'/(part+'.csv')) for part in ['validation', 'test']}
    for support in [1, 2]:
        for section in ['methods', 'all']:
            for policy in ['union', 'majority_age', 'all_values_same_age_only']:
                name = f'cell_context__support{support}__{section}__{policy}'
                bank[name] = {part: {r['PXD']: predictions(json.loads((root/'public'/r['publication_path']).read_text()), knowledge, support, section, policy)
                                    for r in table} for part, table in tables.items()}
    save(OUT/'predictions.json', bank)
    validation_truth = {r['PXD']: json.loads(r['prediction']) for r in tables['validation']}
    def score(pred, truth, rule):
        return float(np.mean([study_score(pred[k], v, rule)[0] for k, v in truth.items()]))
    val = {n: {rule: score(pred['validation'], validation_truth, rule) for rule in ['A', 'B']} for n, pred in bank.items()}
    order = {n: i for i, n in enumerate(bank)}
    selected = {r: min(bank, key=lambda n: (-val[n][r], order[n])) for r in ['A', 'B']}
    save(OUT/'selection-before-test.json', {'selected': selected, 'validation_scores': val,
         'test_labels_opened_this_run': False,
         'prediction_sha256': hashlib.sha256((OUT/'predictions.json').read_bytes()).hexdigest()})
    truth = json.loads((root/'private/test_answer.json').read_text())
    test = {n: {r: score(pred['test'], truth, r) for r in ['A', 'B']} for n, pred in bank.items()}
    gains = {r: test[selected[r]][r]-test[selected['B' if r == 'A' else 'A']][r] for r in ['A', 'B']}
    result = {'knowledge_records': len(knowledge), 'knowledge_cell_lines': len({r['cell_line'] for r in knowledge}),
              'candidates': len(bank), 'selected': selected, 'gains': gains, 'selected_test': {r: test[n] for r,n in selected.items()},
              'new_candidates': {n: {'validation': val[n], 'test': test[n]} for n in bank if n.startswith('cell_context__')},
              'test_scores': test, 'original_case_unchanged': True, 'main_set_accepted': False,
              'scope': 'Exploratory fixed extension; no assertion of significance or untouched labels'}
    save(OUT/'results.json', result)
    print(json.dumps({k: v for k, v in result.items() if k not in ['test_scores', 'new_candidates']}, indent=2))


if __name__ == '__main__':
    main()
