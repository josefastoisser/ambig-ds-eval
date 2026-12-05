"""Case-local deterministic I/O and transcript auditing (standard library only)."""
import csv
import hashlib
import io
import json
from pathlib import Path
import unicodedata
import zipfile
from collections import Counter, defaultdict

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p / 'RQ2/config.mjs').is_file())
GROUP = 'decision-e4c9047d6a77b63180e0'
RUN = 'community-2025-recovered-639-sol-20261018T100311Z'


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def save(p, x):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(x if isinstance(x, str) else json.dumps(x, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False) + '\n', encoding='utf-8')


def write_csv(p, rows, cols):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=cols, lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def read_csv(p):
    with Path(p).open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))


def inventory(p):
    return {f.relative_to(p).as_posix(): {'bytes': f.stat().st_size, 'sha256': sha(f)}
            for f in sorted(Path(p).rglob('*')) if f.is_file()}


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC', str(s)).casefold().split())


def canonical(messages):
    # Exactly the handoff's algorithm: message ARRAY order, NFKC/casefold/space;
    # compare the original and globally swapped speaker-role serialization.
    a = [(str(m['participant_index']), norm(m['text'])) for m in messages]
    b = [('1' if role == '0' else '0', text) for role, text in a]
    return min(json.dumps(a, ensure_ascii=False), json.dumps(b, ensure_ascii=False))


def load_raw(raw):
    with zipfile.ZipFile(raw) as z:
        if z.testzip() is not None:
            raise ValueError('Corrupt raw archive')
        # Deliberately never read ytest.csv or the original test dialogue pool.
        dialogues = json.loads(z.read('train.json'))
        labels = list(csv.DictReader(io.StringIO(z.read('ytrain.csv').decode('utf-8'))))
    if len(dialogues) != 786 or len(labels) != 1572:
        raise ValueError('Unexpected labeled training pool')
    seen = set()
    for r in labels:
        key = (r['dialog_id'], r['participant_index'])
        if key in seen or r['participant_index'] not in ['0', '1'] or r['is_bot'] not in ['0', '1']:
            raise ValueError('Invalid training label')
        seen.add(key)
        r['ID'] = '_'.join(key)
    if seen != {(d, role) for d in dialogues for role in ['0', '1']}:
        raise ValueError('Missing participant annotation')
    for messages in dialogues.values():
        if not messages or any(str(m['participant_index']) not in ['0', '1'] or not isinstance(m['text'], str) for m in messages):
            raise ValueError('Unexpected transcript schema')
    return dialogues, sorted(labels, key=lambda r: r['ID'])


def audit_split(dialogues, labels, split):
    rows = split['rows']
    if split['seed'] != 2026 or len(rows) != 786 or {r['dialog_id'] for r in rows} != set(dialogues):
        raise ValueError('Frozen split coverage differs')
    parts = {r['dialog_id']: r['partition'] for r in rows}
    groups = {}
    for r in rows:
        key = canonical(dialogues[r['dialog_id']])
        digest = hashlib.sha256(key.encode()).hexdigest()
        if digest != r['group_sha256'] or r['partition'] not in ['train', 'validation', 'test']:
            raise ValueError('Frozen transcript group differs')
        groups[r['dialog_id']] = digest
    grouped = defaultdict(set)
    for d, g in groups.items():
        grouped[g].add(parts[d])
    if any(len(v) != 1 for v in grouped.values()):
        raise ValueError('Exact or speaker-swap duplicates cross partitions')
    # QC revision: preserve the validation/test assignment and remove only
    # training members of text-only near-duplicate connected components that
    # touch either held-out partition. Labels and model scores play no role.
    near = near_duplicates(dialogues, parts)
    parent = {d: d for d in dialogues}
    def find(d):
        while parent[d] != d:
            parent[d] = parent[parent[d]]
            d = parent[d]
        return d
    for pair in near['near_duplicate_pairs']:
        a, b = find(pair['left']), find(pair['right'])
        parent[a] = b
    components = defaultdict(list)
    for d in dialogues:
        components[find(d)].append(d)
    for row in rows:
        expected_group = min(groups[d] for d in components[find(row['dialog_id'])])
        if row.get('dependence_group_sha256') != expected_group:
            raise ValueError('Changed text-only dependence group')
    heldout_components = {find(d) for d, part in parts.items() if part in ['validation', 'test']}
    excluded = sorted(d for d, part in parts.items() if part == 'train' and find(d) in heldout_components)
    policy = split.get('near_duplicate_purge')
    if policy is None or excluded != policy['excluded_training_dialogue_ids']:
        raise ValueError('Missing or changed reviewed near-duplicate purge')
    for d in excluded:
        parts[d] = 'excluded'
    if near_duplicates(dialogues, parts)['cross_partition_pairs']:
        raise ValueError('Residual near-duplicate overlap between active partitions')
    sums = Counter()
    for r in labels:
        sums[r['dialog_id']] += int(r['is_bot'])
    counts = {p: {'dialogues': sum(v == p for v in parts.values()),
                  'participant_rows': sum(parts[r['dialog_id']] == p for r in labels),
                  'bots': sum(int(r['is_bot']) for r in labels if parts[r['dialog_id']] == p)}
              for p in ['train', 'validation', 'test']}
    if any(not 0 < v['bots'] < v['participant_rows'] for v in counts.values()):
        raise ValueError('Construction failure: a partition lacks a reference class')
    return {'raw_dialogues': len(dialogues), 'participant_rows': len(labels), 'counts': counts,
            'both_human_dialogues': sum(n == 0 for n in sums.values()),
            'duplicate_transcript_groups': len(grouped),
            'excluded_training_dialogues': len(excluded),
            'excluded_training_participant_rows': 2*len(excluded)}, parts, groups


def near_duplicates(dialogues, parts):
    # Label-independent lexical audit. Excluded source-only records are not
    # active fitting/evaluation inputs. Both speaker orientations are considered.
    def tokens(messages, swap):
        out = []
        for m in messages:
            role = str(m['participant_index'])
            out.extend([f'<speaker{int(role) ^ swap}>', *norm(m['text']).split(), '<turn>'])
        return out
    def shingles(x):
        return {tuple(x[i:i+3]) for i in range(max(1, len(x)-2))}
    ids = sorted(d for d in dialogues if parts[d] != 'excluded')
    signatures = {d: [shingles(tokens(dialogues[d], s)) for s in [0, 1]] for d in ids}
    pairs = []
    for i, a in enumerate(ids):
        left = signatures[a][0]
        for b in ids[i+1:]:
            best = 0.0
            for right in signatures[b]:
                if min(len(left), len(right)) / max(len(left), len(right)) < .85:
                    continue
                best = max(best, len(left & right) / len(left | right))
            if best >= .85:
                pairs.append({'left': a, 'right': b, 'similarity': best,
                              'partitions': [parts[a], parts[b]], 'cross_partition': parts[a] != parts[b]})
    return {'method': 'NFKC/casefold/whitespace word-trigram set Jaccard >= 0.85; maximum over global speaker swap',
            'threshold': .85, 'split_changed': False, 'exhaustive_pair_count': len(ids)*(len(ids)-1)//2,
            'near_duplicate_pairs': pairs, 'cross_partition_pairs': sum(p['cross_partition'] for p in pairs),
            'limitation': 'Lexical diagnostic only; semantic paraphrases, shared participants and bot identities are not established or excluded.'}
