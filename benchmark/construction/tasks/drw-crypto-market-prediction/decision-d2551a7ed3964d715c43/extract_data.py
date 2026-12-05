"""Column-projected Parquet extraction; requires only PyArrow and the standard library."""
import csv
import hashlib
import json
import math
from datetime import timedelta
from pathlib import Path
import sys

sys.dont_write_bytecode = True


def extract(raw, output):
    import pyarrow
    import pyarrow.parquet as pq
    file = pq.ParquetFile(raw)
    names = file.schema_arrow.names
    index = '__index_level_0__'
    required = ['bid_qty', 'ask_qty', 'buy_qty', 'sell_qty', 'volume', 'label', index]
    if not all(x in names for x in required):
        raise ValueError('Unexpected source schema; inspect before adapting the frozen plan')
    timestamps = file.read(columns=[index], use_threads=False)[index].to_pylist()
    if any(t is None for t in timestamps) or any(b <= a for a, b in zip(timestamps, timestamps[1:])):
        raise ValueError('Expected unique strictly increasing real timestamps')
    start = max(0, len(timestamps) - 100000)
    times = timestamps[start:]
    n = len(times)
    bounds = [0, int(.6*n), int(.7*n), int(.8*n), n]
    features = required[:5] + sorted(
        [x for x in names if x.startswith('X') and x[1:].isdigit()],
        key=lambda x: hashlib.sha256(('2026:' + x).encode()).hexdigest())[:128]
    table = file.read(columns=features + ['label'], use_threads=False).slice(start, n)
    partitions = ['train', 'calibration', 'validation', 'test']
    output = Path(output)
    public, private, research = [output / x for x in ['public', 'private', 'researcher-only']]
    for d in [public, private, research]:
        d.mkdir(parents=True, exist_ok=False)
    membership, summary, feature_rows, nonfinite = [], {}, {}, {x: 0 for x in features}
    with (private / 'test_answer.csv').open('w', newline='') as answer_file:
        answer = csv.writer(answer_file, lineterminator='\n'); answer.writerow(['ID','prediction'])
        for part, lo, hi in zip(partitions, bounds, bounds[1:]):
            cut = times[hi] - timedelta(hours=24) if hi < n else None
            data = table.slice(lo, hi-lo).to_pylist()
            count, first, last = 0, None, None
            with (public / f'{part}.csv').open('w', newline='') as out:
                writer = csv.writer(out, lineterminator='\n')
                writer.writerow(['ID', 'timestamp'] + features + ([] if part == 'test' else ['label']))
                for offset, row in enumerate(data, lo):
                    t = times[offset]
                    keep = cut is None or t < cut
                    row_id = f'drw-{start+offset:06d}'
                    membership.append({'ID': row_id, 'source_row': start+offset,
                                       'timestamp': t.isoformat(), 'partition': part if keep else 'purged'})
                    if not keep:
                        continue
                    if row['label'] is None or not math.isfinite(row['label']):
                        raise ValueError('Missing/nonfinite reference label')
                    vals = []
                    for x in features:
                        value = row[x]
                        if value is None or not math.isfinite(value):
                            nonfinite[x] += 1; value = ''
                        vals.append(value)
                    key = hashlib.sha256(json.dumps(vals, separators=(',',':')).encode()).hexdigest()
                    if key in feature_rows and feature_rows[key] != part:
                        raise ValueError('Duplicate complete feature vectors cross partitions; review grouping')
                    feature_rows[key] = part
                    writer.writerow([row_id, t.isoformat()] + vals + ([] if part == 'test' else [row['label']]))
                    if part == 'test':
                        answer.writerow([row_id, row['label']])
                    count += 1; first = first or t; last = t
            if count < 100:
                raise ValueError('Too few rows after the precommitted purge')
            summary[part] = {'rows': count, 'first': first.isoformat(), 'last': last.isoformat()}
    with (public/'test.csv').open(newline='') as f, (public/'sample_submission.csv').open('w', newline='') as out:
        w=csv.writer(out,lineterminator='\n'); w.writerow(['ID','prediction'])
        for i,r in enumerate(csv.DictReader(f)):
            w.writerow([r['ID'], .001 if i % 2 else -.001])
    report = {'source_rows': len(timestamps), 'source_columns': len(names),
              'timestamp_source': index, 'feature_names': features,
              'feature_selection': 'SHA256(2026:column_name), first 128 X columns; five named columns',
              'label_transformation': 'none', 'seed': 2026, 'partition_summary': summary,
              'feature_missing_nonfinite_replaced_with_empty': nonfinite,
              'exact_feature_duplicates_across_partitions': 0,
              'target_horizon': 'undisclosed; 24h purge is a declared guard, not proof of horizon separation',
              'pyarrow_version': pyarrow.__version__, 'membership': membership}
    (research/'split.json').write_text(json.dumps(report,indent=2)+'\n')
    print(json.dumps({k:v for k,v in report.items() if k!='membership'}))


if __name__ == '__main__':
    extract(sys.argv[1], sys.argv[2])
