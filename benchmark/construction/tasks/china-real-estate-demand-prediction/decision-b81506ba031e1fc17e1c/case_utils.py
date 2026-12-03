"""Deterministic case-local I/O and chronological panel reconstruction."""
from collections import Counter
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
COMP = 'china-real-estate-demand-prediction'
GROUP = 'decision-b81506ba031e1fc17e1c'
RUN = 'community-2025-recovered-639-sol-20261018T100311Z'
TARGET = 'new_house_transaction_amount'
RAW_TARGET = 'amount_new_house_transactions'
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
FEATURES = ['id', 'month', 'sector', 'year', 'month_of_year']


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, value):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(value if isinstance(value, str) else json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False)+'\n', encoding='utf-8')


def read_csv(p):
    with Path(p).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def write_csv(p, rows, columns):
    p = Path(p); p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=columns, lineterminator='\n'); w.writeheader(); w.writerows(rows)


def inventory(p):
    return {f.relative_to(p).as_posix(): {'bytes': f.stat().st_size, 'sha256': sha(f)} for f in sorted(Path(p).rglob('*')) if f.is_file()}


def ordinal(month):
    y, m = map(int, month.split('-'))
    if not 1 <= m <= 12:
        raise ValueError('Invalid month')
    return y*12+m-1


def month_name(number):
    year, m = divmod(number, 12)
    return f'{year:04d}-{m+1:02d}'


def identifier(month, sector):
    y, m = map(int, month.split('-'))
    return f'{y:04d} {MONTHS[m-1]}_{sector}'


def calendar_row(row):
    y, m = map(int, row['month'].split('-'))
    return {'id': row['id'], 'month': row['month'], 'sector': row['sector'], 'year': y, 'month_of_year': m}


def load_panel(raw, split=None):
    with zipfile.ZipFile(raw) as z:
        if z.testzip() is not None:
            raise ValueError('Corrupt raw archive')
        # Read only the target file and original output domain/template.
        observed = list(csv.DictReader(io.StringIO(z.read('train/new_house_transactions.csv').decode('utf-8-sig'))))
        test = list(csv.DictReader(io.StringIO(z.read('test.csv').decode('utf-8-sig'))))
        sample = list(csv.DictReader(io.StringIO(z.read('sample_submission.csv').decode('utf-8-sig'))))
    if [r['id'] for r in test] != [r['id'] for r in sample] or len(test) != 1152:
        raise ValueError('Original domain/template differs')
    sectors = sorted({r['id'].rsplit('_', 1)[1] for r in test}, key=lambda s: int(s.split()[-1]))
    if sectors != [f'sector {i}' for i in range(1, 97)] or len(observed) != 5433:
        raise ValueError('Unexpected sector/source domain')
    amounts = {}
    for row in observed:
        year, abbrev = row['month'].split('-')
        month = f'{int(year):04d}-{MONTHS.index(abbrev)+1:02d}'
        key = month, row['sector']
        value = float(row[RAW_TARGET])
        if key in amounts or not math.isfinite(value) or value < 0 or row['sector'] not in sectors:
            raise ValueError('Invalid or duplicate target observation')
        if not ordinal('2019-01') <= ordinal(month) <= ordinal('2024-07'):
            raise ValueError('Unexpected source target date')
        amounts[key] = value
    expected = []
    for t in range(ordinal('2019-01'), ordinal('2024-07')+1):
        month = month_name(t)
        part = 'train' if month < '2022-08' else 'validation' if month < '2023-08' else 'test'
        for sector in sectors:
            expected.append({'id': identifier(month, sector), 'month': month, 'sector': sector, 'partition': part,
                 'reference_origin': 'observed' if (month, sector) in amounts else 'source_documented_zero_for_missing_month_sector'})
    if split is not None and split != {'rows': expected, 'validation_origin': '2022-07', 'test_origin': '2023-07'}:
        raise ValueError('Changed frozen chronological membership/provenance')
    shifted = [str(int(r['id'][:4])-1)+r['id'][4:] for r in sample]
    if shifted != [r['id'] for r in expected if r['partition'] == 'test']:
        raise ValueError('Frozen row order differs from shifted original sample order')
    panel = [{**r, TARGET: amounts.get((r['month'], r['sector']), 0.)} for r in expected]
    counts = {'observed_rows': len(observed), 'sector_universe': len(sectors),
              'source_months': len({m for m, s in amounts}), 'counts': dict(Counter(r['partition'] for r in panel)),
              'implicit_zero_rows': sum(r['reference_origin'] != 'observed' for r in panel)}
    return panel, counts
