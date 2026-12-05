"""Shared deterministic I/O and source-preserving FLARES matching. No network."""
import csv
import hashlib
import json
from pathlib import Path

LABELS = ('WHAT', 'WHEN', 'WHERE', 'WHO', 'WHY', 'HOW')
HERE = Path(__file__).resolve().parent
GROUP = 'document-flares-partial-credit-20261022'
COMP = 'copy-of-flares-identification'
V3 = next(p for p in HERE.parents if (p / 'RQ2/config.mjs').is_file())
REPO = V3.parent


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, value):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True,
                            allow_nan=False) + '\n')


def read(p):
    return json.loads(Path(p).read_text())


def inventory(p):
    result = {}
    for f in sorted(Path(p).rglob('*')):
        if f.is_symlink():
            raise ValueError('Symlink forbidden')
        if f.is_file():
            result[str(f.relative_to(p))] = {'bytes': f.stat().st_size, 'sha256': sha(f)}
    return result


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate JSON key')
        result[key] = value
    return result


def json_value(s):
    def bad(value):
        raise ValueError('Non-finite JSON constant: ' + value)
    return json.loads(s, object_pairs_hook=unique, parse_constant=bad)


def spans(tags, text):
    if not isinstance(tags, list):
        raise ValueError('TAGS must be a JSON array')
    result, seen = [], set()
    for tag in tags:
        if not isinstance(tag, dict) or set(tag) != {'start', 'end', 'tag'}:
            raise ValueError('Tag keys must be start,end,tag')
        a, b, label = tag['start'], tag['end'], tag['tag']
        if type(a) is not int or type(b) is not int or label not in LABELS:
            raise ValueError('Integer offsets and supported uppercase label required')
        if not 0 <= a < b <= len(text):
            raise ValueError('Offsets outside half-open text bounds')
        t = (a, b, label)
        if t in seen:
            raise ValueError('Duplicate typed span')
        seen.add(t)
        result.append(t)
    return result


def load_table(p, labeled=True):
    with Path(p).open(encoding='utf-8-sig', newline='') as f:
        reader = csv.DictReader(f, strict=True)
        if reader.fieldnames != ['ID', 'TEXT'] + (['TAGS'] if labeled else []):
            raise ValueError('Wrong CSV header')
        out = {}
        for r in reader:
            if None in r or None in r.values():
                raise ValueError('Wrong CSV width')
            key = r['ID']
            if not key or key.strip() != key or key in out:
                raise ValueError('Empty, padded or repeated ID')
            if labeled:
                spans(json_value(r['TAGS']), r['TEXT'])
                r['TAGS'] = json_value(r['TAGS'])
            out[key] = r
        if not out:
            raise ValueError('Empty cohort')
        return out


def write_table(p, rows, labeled=True):
    with Path(p).open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, ['ID', 'TEXT'] + (['TAGS'] if labeled else []),
                                lineterminator='\n')
        writer.writeheader()
        for r in rows:
            out = {'ID': r['ID'], 'TEXT': r['TEXT']}
            if labeled:
                out['TAGS'] = json.dumps(r['TAGS'], ensure_ascii=False, separators=(',', ':'))
            writer.writerow(out)


def counts(predicted, gold):
    """Source order: gold-first exact; shortest same-type overlap; wrong type.

    Stable source order resolves equal start/label or equal-length ties. Endpoint
    contact deliberately counts as partial, as in the downloaded organizer code,
    although actual character spans have exclusive ends.
    """
    real = sorted(list(gold), key=lambda t: (t[0], t[2]))
    pred = sorted(list(predicted), key=lambda t: (t[0], t[2]))
    exact = partial = incorrect = 0
    for r in real.copy():
        for p in pred.copy():
            if r == p:
                exact += 1
                real.remove(r)
                pred.remove(p)
                break
    for r in real.copy():
        overlaps = [p for p in pred if max(p[0], r[0]) <= min(p[1], r[1])]
        for p in sorted(overlaps, key=lambda t: t[1] - t[0]):
            if p[2] == r[2]:
                partial += 1
                real.remove(r)
                pred.remove(p)
                break
    for r in real.copy():
        for p in pred.copy():
            if p[:2] == r[:2] and p[2] != r[2]:
                incorrect += 1
                real.remove(r)
                pred.remove(p)
                break
    return dict(exact=exact, partial=partial, incorrect=incorrect, missing=len(real),
                spurious=len(pred), predicted=len(predicted), gold=len(gold))


def scores(c):
    denominator = c['predicted'] + c['gold']
    return {r: 2 * (c['exact'] + weight * c['partial']) / denominator if denominator else 0.0
            for r, weight in [('A', 0.5), ('B', 0.0)]}


def evaluate(pred, ref):
    if pred.keys() != ref.keys():
        raise ValueError('Exact complete ID set required')
    by_row = {}
    for key, r in ref.items():
        if pred[key]['TEXT'] != r['TEXT']:
            raise ValueError('Changed original TEXT')
        by_row[key] = counts(spans(pred[key]['TAGS'], r['TEXT']), spans(r['TAGS'], r['TEXT']))
    total = {k: sum(c[k] for c in by_row.values()) for k in next(iter(by_row.values()))}
    return scores(total), total, by_row
