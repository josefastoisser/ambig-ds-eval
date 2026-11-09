"""Frozen evidence, deterministic archive inventory and build utilities."""
import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path
import zipfile

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
REPO = V3.parent
COMPETITION = 'cvpr-metafood-3d-food-reconstruction-challenge'
GROUP = 'decision-4096bca8c7bd8895dde9'
REPORT = V3/'RQ1/reports/manual-community-2024-20261020T201500Z'
REASSESSMENT = V3/'RQ1/reports/preparation-reassessment-20261021T065630Z'
ARCHIVE = V3/'downloads'/COMPETITION/(COMPETITION+'.zip')


def digest_bytes(x): return hashlib.sha256(x).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def canonical(x): return digest_bytes(json.dumps(x, sort_keys=True, ensure_ascii=False).encode())
def read(p): return json.loads(Path(p).read_text())
def save(p, x): Path(p).write_text(json.dumps(x, sort_keys=True, ensure_ascii=False, indent=2)+'\n')
def inventory(root):
    out = {}
    for p in sorted(Path(root).rglob('*')):
        if p.is_symlink(): raise ValueError('Symlink: '+str(p))
        if p.is_file(): out[p.relative_to(root).as_posix()] = {'bytes': p.stat().st_size, 'sha256': sha(p)}
    return out

def write_csv(file, fields, rows):
    with Path(file).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fields, lineterminator='\n'); w.writeheader(); w.writerows(rows)


def verify_evidence(lock):
    for name, expected in lock['inputs'].items():
        if sha(REPO/name) != expected: raise ValueError('Frozen input changed; researcher review required: '+name)
    for name, expected in lock['materials'].items():
        if sha(HERE/name) != expected: raise ValueError('Construction changed; review required: '+name)
    plan = read(REASSESSMENT/'plans/P16.json')
    e = read(REPO/plan['evidence_bundle_path'])
    assert sha(REPO/plan['evidence_bundle_path']) == plan['evidence_bundle_sha256']
    assert plan['source_group_id'] == e['decision_group']['group_id'] == GROUP
    assert plan['competition_id'] == e['competition_id'] == COMPETITION
    sources = {}
    index = read(REPORT/'source_index.json')
    for sid, path in e['source_paths'].items():
        d = read(REPO/path)
        found = [r for r in d.get('discussion', []) + d.get('task_documents', []) if r['source_id'] == sid]
        assert len(found) == 1, sid
        r = found[0]
        assert canonical(r) == e['evidence_source_hashes'][sid] == index[sid]['record_sha256'], sid
        assert index[sid]['path'] == path, sid
        sources[sid] = r
    assembled = e['task_documents'] + e['discussion'] + e['additional_evidence']
    assert {r['source_id']: canonical(r) for r in assembled} == e['evidence_source_hashes']
    quotes = []
    def visit(x, origin):
        if isinstance(x, dict):
            if 'source_id' in x and 'quote' in x:
                sid = x['source_id']; assert sid in sources, sid
                assert x['quote'] in sources[sid]['text'], sid
                if 'source_path' in x: assert x['source_path'] == e['source_paths'][sid]
                quotes.append({'origin': origin, 'source_id': sid, 'quote_sha256': digest_bytes(x['quote'].encode()), 'verified': True})
            for v in x.values(): visit(v, origin)
        elif isinstance(x, list):
            for v in x: visit(v, origin)
    for p in [REASSESSMENT/'plans/P16.json', REPO/plan['evidence_bundle_path'], REPO/plan['historical_claim']['original_assessment_path'], REASSESSMENT/'natural_stage3'/COMPETITION/(GROUP+'.json'), REPORT/'stage1'/COMPETITION/'509899.json']:
        visit(read(p), p.relative_to(REPO).as_posix())
    active = [x for x in read(REPORT/'assessment_index.json') if x['group_id'] == GROUP]
    assert len(active) == 1 and active[0]['evidence_path'] == plan['evidence_bundle_path']
    # Also check upstream saved API payload hashes using the collector's canonical encoding.
    raw_checks = []
    for name in lock['inputs']:
        if '/raw/' in name:
            raw = read(REPO/name)
            if 'sha256' in raw and 'data' in raw:
                assert canonical(raw['data']) == raw['sha256'], name
                raw_checks.append(name)
    return {'ok': True, 'source_records': len(sources), 'quotes': quotes, 'raw_payload_hashes_verified': raw_checks,
            'evidence_bundle_sha256': plan['evidence_bundle_sha256'], 'active_index_verified': True}


