"""Streaming Parquet audit/extraction; runs with an existing PyArrow interpreter.

Sampling uses session IDs and request dates, never labels or observed scores.
The source is immutable. All option rows and all supplied feature columns are
retained for each selected session; the Pandas serialization index is omitted.
"""
import argparse
import collections
import csv
import hashlib
import json
from pathlib import Path
import pyarrow as pa
import pyarrow.parquet as pq


def digest(path):
    h = hashlib.sha256()
    with path.open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def summarize(path, labeled):
    pf = pq.ParquetFile(path)
    columns = ['ranker_id', 'requestDate'] + (['selected'] if labeled else [])
    groups = {}
    for batch in pf.iter_batches(batch_size=65536, columns=columns, use_threads=False):
        keys = batch.column(0).to_pylist()
        times = batch.column(1).cast(pa.timestamp('us')).to_pylist()
        labels = batch.column(2).to_pylist() if labeled else [0] * len(keys)
        for key, timestamp, label in zip(keys, times, labels):
            if key is None or timestamp is None or label not in (0, 1):
                raise ValueError('Null session/date or nonbinary target')
            stamp = timestamp.isoformat()
            if key not in groups:
                groups[key] = [0, 0, stamp]
            item = groups[key]
            if item[2] != stamp:
                raise ValueError('A session has inconsistent requestDate values')
            item[0] += 1
            item[1] += label
    if labeled and any(value[1] != 1 for value in groups.values()):
        raise ValueError('Every source session must have exactly one selected option')
    return groups, {'rows': pf.metadata.num_rows, 'sessions': len(groups),
        'sizes': dict(collections.Counter('1-3' if x[0] <= 3 else '4-10' if x[0] <= 10 else '>10' for x in groups.values())),
        'request_date_min': min(x[2] for x in groups.values()),
        'request_date_max': max(x[2] for x in groups.values()),
        'sha256': digest(path)}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--raw-data', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--seed', type=int, default=2026)
    args = p.parse_args()
    if args.output.exists():
        raise FileExistsError(args.output)
    args.output.mkdir(parents=True)
    groups, train_audit = summarize(args.raw_data / 'train.parquet', True)
    _, test_audit = summarize(args.raw_data / 'test.parquet', False)
    print(json.dumps({'source_train': train_audit, 'source_test': test_audit}), flush=True)
    dates = sorted(set(value[2][:10] for value in groups.values()))
    first, second = dates[int(len(dates) * .6)], dates[int(len(dates) * .8)]
    populations = {'train': [], 'validation': [], 'test': []}
    for key, (_, _, stamp) in groups.items():
        split = 'train' if stamp[:10] < first else 'validation' if stamp[:10] < second else 'test'
        populations[split].append(key)
    # Fixed before viewing any consequence scores: bounded, complete-session pilot.
    limits = {'train': 3000, 'validation': 1000, 'test': 1000}
    membership = {}
    splits = {}
    for split, keys in populations.items():
        ordered = sorted(keys, key=lambda k: hashlib.sha256(f'{args.seed}:{k}'.encode()).hexdigest())
        chosen = ordered[:limits[split]]
        if len(chosen) < limits[split]:
            raise ValueError('Insufficient sessions for frozen split plan')
        sizes = collections.Counter('1-3' if groups[k][0] <= 3 else '4-10' if groups[k][0] <= 10 else '>10' for k in chosen)
        if not sizes['4-10'] or not sizes['>10']:
            raise ValueError('Pilot lacks sessions needed for the coverage contrast')
        splits[split] = {'sessions': len(chosen), 'rows': sum(groups[k][0] for k in chosen),
            'sizes': dict(sizes), 'request_date_min': min(groups[k][2] for k in chosen),
            'request_date_max': max(groups[k][2] for k in chosen), 'population_sessions': len(keys)}
        membership.update({k: split for k in chosen})
    pf = pq.ParquetFile(args.raw_data / 'train.parquet')
    columns = [name for name in pf.schema_arrow.names if name != '__index_level_0__']
    handles = {s: (args.output / f'{s}.csv').open('w', newline='', encoding='utf-8') for s in splits}
    writers = {s: csv.DictWriter(f, fieldnames=columns) for s, f in handles.items()}
    for writer in writers.values():
        writer.writeheader()
    seen = set()
    counts = collections.Counter()
    try:
        for batch in pf.iter_batches(batch_size=65536, columns=columns, use_threads=False):
            keys = batch.column(columns.index('ranker_id')).to_pylist()
            take = [i for i, key in enumerate(keys) if key in membership]
            if not take:
                continue
            selected = batch.take(pa.array(take, type=pa.int64()))
            # Timestamp nanoseconds would otherwise require optional pandas.
            date_idx = columns.index('requestDate')
            selected = selected.set_column(date_idx, 'requestDate', selected.column(date_idx).cast(pa.timestamp('us')))
            for row in selected.to_pylist():
                if row['Id'] in seen:
                    raise ValueError('Duplicate source Id in pilot')
                seen.add(row['Id'])
                split = membership[row['ranker_id']]
                writers[split].writerow(row)
                counts[split] += 1
    finally:
        for f in handles.values():
            f.close()
    for split in splits:
        if counts[split] != splits[split]['rows']:
            raise ValueError('Incomplete session extraction')
    sample_pf = pq.ParquetFile(args.raw_data / 'sample_submission.parquet')
    report = {'seed': args.seed, 'source_train': train_audit, 'source_test': test_audit,
        'sample_submission_rows': sample_pf.metadata.num_rows,
        'sample_submission_columns': sample_pf.schema_arrow.names,
        'sample_submission_sha256': digest(args.raw_data / 'sample_submission.parquet'),
        'boundaries': [first, second], 'limits': limits, 'splits': splits,
        'columns': columns, 'exactly_one_positive_per_source_session': True,
        'complete_sessions_retained': True, 'pilot_ids_unique': True,
        'all_source_feature_columns_retained': True,
        'files': {s + '.csv': digest(args.output / f'{s}.csv') for s in splits},
        'membership': membership}
    (args.output / 'extraction.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'splits': splits, 'boundaries': report['boundaries']}), flush=True)


if __name__ == '__main__':
    main()
