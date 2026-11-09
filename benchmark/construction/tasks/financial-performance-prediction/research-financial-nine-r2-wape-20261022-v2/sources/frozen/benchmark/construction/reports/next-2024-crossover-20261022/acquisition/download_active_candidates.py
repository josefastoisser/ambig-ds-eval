#!/usr/bin/env python3
"""Acquire the active7 queue, without extraction, submissions or accepting terms.

Default: real acquisition using existing authorized Kaggle/HF authentication.
--dry-run: local plan only; no SDK imports, authentication or network.
--inventory-only: authenticated metadata/integrity review, never payload transfer.
Budget is strict advertised ADDITIONAL SOURCE bytes per competition, not wire
overhead, decompressed size, or a hard bandwidth limit. Failed transfer attempts
conservatively consume their full source-file reservation within the invocation.
"""
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
RQ = HERE.parent
DOWNLOADS = REPO / 'Ambig-DS-v3/downloads'
LIMIT = 10_000_000_000
IDS = ('copy-of-flares-identification', 'education-leaving-uncertain-future',
       'car-price-prediction-x', 'icdar-2025-ColiE_Task2',
       'alt-score-data-science-competition', 'financial-performance-prediction',
       'ViTextVQA-evaluation')
HF_ID = 'minhquan6203/ViTextVQA'
PAP = 'pap-smear-cell-classification-challenge'

class CheckError(ValueError):
    pass

@contextmanager
def quiet_sdk():
    """Discard Python AND native SDK output; never capture signed URLs/tokens."""
    sys.stdout.flush(); sys.stderr.flush()
    saved = [os.dup(1), os.dup(2)]
    with open(os.devnull, 'w') as sink:
        try:
            os.dup2(sink.fileno(), 1); os.dup2(sink.fileno(), 2)
            yield
        finally:
            sys.stdout.flush(); sys.stderr.flush()
            os.dup2(saved[0], 1); os.dup2(saved[1], 2)
            os.close(saved[0]); os.close(saved[1])

def utc():
    return datetime.now(timezone.utc).isoformat()

def digest(path, algo='sha256', prefix=b''):
    h = hashlib.new(algo); h.update(prefix)
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()

def atomic_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix='.checkpoint-', dir=path.parent)
    with os.fdopen(fd, 'w') as f:
        json.dump(value, f, ensure_ascii=False, indent=2); f.write('\n')
        f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)

def safe_name(name):
    if not isinstance(name, str) or not name or '\\' in name:
        raise CheckError('UNSAFE_SOURCE_NAME')
    p = PurePosixPath(name)
    if p.is_absolute() or any(x in ('..', '.') for x in p.parts):
        raise CheckError('UNSAFE_SOURCE_NAME')
    return name

def fingerprint(item):
    return hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()

def sanitized_error(e):
    r = {'error_type': type(e).__name__}
    if isinstance(e, CheckError):
        r['error_code'] = str(e)
    status = getattr(getattr(e, 'response', None), 'status_code', None)
    if isinstance(status, int): r['http_status'] = status
    if isinstance(e, OSError): r['os_errno'] = e.errno
    # Never persist exception strings: these can contain signed URLs/tokens.
    return r

def inventory(api, competition):
    files, names, seen, token = [], set(), set(), None
    while True:
        page = api.competition_list_files(competition, page_token=token, page_size=200)
        for row in page.files or []:
            name, n = safe_name(row.name), row.total_bytes
            if name in names or isinstance(n, bool) or not isinstance(n, int) or n < 0:
                raise CheckError('INVALID_OR_DUPLICATE_SOURCE_METADATA')
            names.add(name)
            date = getattr(row, 'creation_date', None)
            files.append({'name': name, 'bytes': n,
                          'creation_date': date.isoformat() if hasattr(date, 'isoformat') else str(date) if date else None})
        token = page.next_page_token
        if not token: break
        if token in seen: raise CheckError('REPEATED_PAGINATION_TOKEN')
        seen.add(token)
    if not files: raise CheckError('EMPTY_FILE_INVENTORY')
    return sorted(files, key=lambda f: f['name'])

def checked_path(path):
    p = Path(path)
    if p.is_symlink() or not p.is_file(): raise CheckError('PAYLOAD_NOT_REGULAR_FILE')
    return p

def check_payload(path, item, expected_sha=None):
    p = checked_path(path)
    actual_sha = digest(p)
    if expected_sha and actual_sha != expected_sha: raise CheckError('LOCAL_SHA256_MISMATCH')
    result = {'path': str(p.resolve()), 'downloaded_bytes': p.stat().st_size,
              'sha256': actual_sha, 'integrity_checked': True}
    if zipfile.is_zipfile(p):
        with zipfile.ZipFile(p) as z:
            if z.testzip() is not None: raise CheckError('ZIP_CRC_FAILURE')
            members = [x for x in z.infolist() if not x.is_dir()]
            result['zip_crc_verified'] = True
            if not item['name'].lower().endswith('.zip'):
                if len(members) != 1 or members[0].file_size != item['bytes']:
                    raise CheckError('WRAPPED_SOURCE_SIZE_MISMATCH')
                if PurePosixPath(members[0].filename).name != PurePosixPath(item['name']).name:
                    raise CheckError('WRAPPED_SOURCE_NAME_MISMATCH')
                result['archive_member'] = members[0].filename
                return result
    if p.stat().st_size != item['bytes']: raise CheckError('SOURCE_SIZE_MISMATCH')
    if item.get('sha256') and actual_sha != item['sha256']:
        raise CheckError('REMOTE_SHA256_MISMATCH')
    if item.get('git_blob_id'):
        pre = ('blob %d\0' % item['bytes']).encode()
        if digest(p, 'sha1', pre) != item['git_blob_id']:
            raise CheckError('REMOTE_GIT_BLOB_MISMATCH')
    return result

class Receipts:
    """Only source-bound acquisition reports; never discover files by basename."""
    def __init__(self, paths):
        self.entries = []; self.archive_cache = {}
        for path in paths:
            try: self._read(Path(path))
            except (OSError, ValueError, TypeError, KeyError): continue

    def _read(self, path):
        a = json.loads(path.read_text())
        rows = a if isinstance(a, list) else a.get('results', []) + ([a['active_result']] if a.get('active_result') else [])
        for row in rows:
            cid = row.get('competition_id', row.get('competition', row.get('item')))
            if cid not in IDS: continue
            if 'results' in row: continue
            for f in row.get('downloads', []):
                if isinstance(a, dict) and a.get('schema'):
                    if f.get('status') not in ('downloaded_verified', 'reused_verified'):
                        continue
                if f.get('sha256') and f.get('path') and f.get('item'):
                    self.entries.append({'cid': cid, 'item': f['item'], 'payload': f,
                                         'report': str(path.resolve()), 'route': f.get('route', 'kaggle')})
                # Old helper records source_name, inventory metadata and SHA.
                elif f.get('sha256') and f.get('path') and f.get('source_name'):
                    item = next((i for i in row.get('inventory', []) if i['name'] == f['source_name']), None)
                    if item:
                        self.entries.append({'cid': cid, 'item': item, 'payload': f,
                                             'report': str(path.resolve()), 'route': 'kaggle'})
            sha = row.get('sha256', row.get('archiveSha256'))
            p = row.get('path', row.get('archive'))
            if sha and p and ('verified' in row.get('status', '') or row.get('archiveCrcVerified')):
                self.entries.append({'cid': cid, 'archive': p, 'sha256': sha,
                                     'report': str(path.resolve()), 'route': row.get('source', 'kaggle')})

    def find(self, cid, item, route='kaggle'):
        for e in self.entries:
            if e['cid'] != cid or e['route'] != route: continue
            try:
                if 'payload' in e and e['item'] == item:
                    result = check_payload(e['payload']['path'], item, e['payload']['sha256'])
                    result.update(receipt=e['report'], reuse='source_metadata_and_sha256')
                    return result
                if 'archive' in e and route == 'kaggle':
                    p = checked_path(e['archive']); key = (str(p), e['sha256'])
                    if key not in self.archive_cache:
                        if digest(p) != e['sha256']: raise CheckError('PRIOR_ARCHIVE_SHA_MISMATCH')
                        with zipfile.ZipFile(p) as z:
                            if z.testzip() is not None: raise CheckError('PRIOR_ARCHIVE_CRC_FAILURE')
                            self.archive_cache[key] = [(i.filename, i.file_size) for i in z.infolist() if not i.is_dir()]
                    matches = [(n, b) for n, b in self.archive_cache[key]
                               if n == item['name'] and b == item['bytes']]
                    if len(matches) == 1:
                        return {'path': str(p.resolve()), 'archive_member': matches[0][0],
                                'sha256': e['sha256'], 'integrity_checked': True,
                                'zip_crc_verified': True, 'receipt': e['report'],
                                'reuse': 'prior_authenticated_competition_archive_exact_member_name_size',
                                'current_remote_bytes_identity': 'unverified; Kaggle inventory exposes no source digest'}
            except (OSError, ValueError, zipfile.BadZipFile):
                continue
        return None

class Live:
    def __init__(self): self.api = None
    def kaggle(self):
        if self.api is None:
            try:
                from kaggle.api.kaggle_api_extended import KaggleApi
                self.api = KaggleApi(); self.api.authenticate()
            except SystemExit:
                self.api = None
                raise CheckError('KAGGLE_AUTHENTICATION_UNAVAILABLE') from None
        return self.api
    def inventory(self, cid): return inventory(self.kaggle(), cid)
    def download(self, cid, item, slot, route):
        if route == 'kaggle':
            self.kaggle().competition_download_file(cid, item['name'], path=str(slot),
                force=False, quiet=True)
            files = [p for p in slot.rglob('*') if p.is_file()]
            if len(files) != 1: raise CheckError('EXPECTED_ONE_PAYLOAD_IN_NEW_SLOT')
            return files[0]
        from huggingface_hub import hf_hub_download
        token = os.environ.get('HF_TOKEN') or os.environ.get('HUGGING_FACE_HUB_TOKEN') or False
        return Path(hf_hub_download(repo_id=HF_ID, filename=item['name'], repo_type='dataset',
                    revision=item['revision'], local_dir=str(slot), token=token))
    def hf_inventory(self):
        from huggingface_hub import HfApi
        token = os.environ.get('HF_TOKEN') or os.environ.get('HUGGING_FACE_HUB_TOKEN') or False
        api = HfApi(token=token)
        revision = api.dataset_info(HF_ID, token=token).sha
        if not isinstance(revision, str) or len(revision) != 40: raise CheckError('HF_UNPINNED_REVISION')
        files, names = [], set()
        for row in api.list_repo_tree(HF_ID, repo_type='dataset', revision=revision,
                                     recursive=True, expand=True, token=token):
            if not hasattr(row, 'blob_id'): continue
            name = safe_name(row.path); n = row.size
            if name in names or not isinstance(n, int) or n < 0: raise CheckError('HF_INVALID_FILE_METADATA')
            names.add(name)
            lfs = row.lfs
            remote_sha = lfs.get('sha256') if isinstance(lfs, dict) else getattr(lfs, 'sha256', None)
            files.append({'name': name, 'bytes': n, 'revision': revision,
                          'sha256': remote_sha, 'git_blob_id': None if lfs else row.blob_id})
        if not files: raise CheckError('HF_EMPTY_INVENTORY')
        names = [f['name'].lower() for f in files]
        if not any('image' in n and n.endswith('.zip') for n in names):
            raise CheckError('HF_REQUIRED_SHARED_IMAGE_ZIP_MISSING')
        for split in ('train', 'dev'):
            if not any(split in n and n.endswith('.json') for n in names):
                raise CheckError('HF_REQUIRED_ANNOTATION_MISSING')
        # All official files, including docs and available test refs, when under
        # cap. Acquisition does not expose test GT to model development.
        return sorted(files, key=lambda f: f['name'])

def report_paths(downloads, output):
    patterns = ['*-candidates-download-*.json', 'kaggle-top4/acquisition-*/results.json',
                'direct-retry-*/results.json', 'requested-*/download-results.json',
                'acquisition-seven-*/results.json']
    return sorted({p for pat in patterns for p in downloads.glob(pat)} |
                  set((output/'runs').glob('*/receipt.json')))

def verify_icdar(card, receipts, downloads):
    rows = card.get('underlying_manual_assessment', {}).get('local_asset_inventory', [])
    if not card.get('data', {}).get('required_existing_labeled_inputs_complete') or not rows:
        raise CheckError('ICDAR_REQUIRED_ASSET_PROOF_MISSING')
    results = []
    for row in rows:
        p = REPO/row['path']
        if not p.is_file() or p.stat().st_size != row['bytes']:
            raise CheckError('ICDAR_EXISTING_ASSET_MISSING_OR_CHANGED')
        e = next((e for e in receipts.entries if e['cid'] == IDS[3]
                  and 'archive' in e and Path(e['archive']).resolve() == p.resolve()), None)
        if e is None: raise CheckError('ICDAR_AUTHENTIC_ACQUISITION_RECEIPT_MISSING')
        result = check_payload(p, {'name': p.name, 'bytes': row['bytes']}, e['sha256'])
        result.update(receipt=e['report'], proof='card_complete_labeled_inputs_plus_authentic_archive_receipt')
        results.append(result)
    return results

def acquire_case(cid, cards, backend, receipts, output, checkpoint, inventory_only=False):
    result = {'competition_id': cid, 'started_utc': utc(), 'downloads': [],
              'additional_source_bytes_reserved': 0, 'failures': []}
    if cid == PAP:
        result.update(status='EXCLUDED_KNOWN_OVER_CAP', advertised_training_archive_bytes=16087644759,
                      evidence='Ambig-DS-v3/downloads/kaggle-top4/acquisition-20261021T124433Z/results.json',
                      no_metadata_or_payload_requests=True)
        return result
    if cid == IDS[3]:
        result['local_asset_verification'] = verify_icdar(cards[cid], receipts, DOWNLOADS)
        result['status'] = 'already_local_verified'; result['additional_source_bytes'] = 0
        return result
    routes = {}
    try: routes['kaggle'] = backend.inventory(cid)
    except Exception as e: result['failures'].append({'stage': 'kaggle_inventory', **sanitized_error(e)})
    if cid == IDS[6]:
        try: routes['huggingface'] = backend.hf_inventory()
        except Exception as e: result['failures'].append({'stage': 'official_hf_inventory', **sanitized_error(e)})
    if not routes:
        result['status'] = 'failed_inventory_or_access'
        if cid == IDS[0]: result['official_fallback'] = 'https://github.com/rsepulveda911112/Flares-dataset; current190 versus saved570 articles, explicit cohort reconstruction required'
        return result
    result['inventories'] = routes
    # Prefer authentic, version-pinned official complete image+annotation route
    # for ViTextVQA; Kaggle listing still gathered above for full coverage.
    ordered = ['huggingface', 'kaggle'] if cid == IDS[6] else ['kaggle']
    selected = None
    for route in ordered:
        if route not in routes: continue
        plans = []
        for item in routes[route]:
            reuse = receipts.find(cid, item, route)
            plans.append({'item': item, 'route': route, 'reuse': reuse})
        missing = sum(p['item']['bytes'] for p in plans if not p['reuse'])
        if missing >= LIMIT:
            result['failures'].append({'stage': 'budget_preflight', 'route': route,
                                       'error_code': 'ADDITIONAL_SOURCE_BYTES_REACH_OR_EXCEED_LIMIT',
                                       'additional_source_bytes': missing})
            continue
        selected = plans; result['selected_route'] = route
        result['selected_source_bytes'] = sum(p['item']['bytes'] for p in plans)
        result['additional_source_bytes'] = missing
        break
    if selected is None:
        result['status'] = 'skipped_over_budget'; return result
    result['plans'] = selected; checkpoint(result)
    failed = False
    for plan in selected:
        item, route = plan['item'], plan['route']
        record = {'item': item, 'route': route, 'source_name': item['name']}
        if plan['reuse']:
            record.update(plan['reuse'], status='reused_verified')
        elif inventory_only:
            record['status'] = 'inventory_only_not_downloaded'
        else:
            slot = output/'payloads'/cid/route/fingerprint(item)
            if slot.exists() and any(slot.iterdir()):
                record.update(status='blocked_existing_unverified_slot', error_code='PRESERVED_NO_OVERWRITE')
                failed = True
            else:
                slot.mkdir(parents=True, exist_ok=True)
                result['additional_source_bytes_reserved'] += item['bytes']
                record.update(status='transfer_starting', slot=str(slot.resolve()))
                result['downloads'].append(record); checkpoint(result)
                try:
                    # SDK output may include service/signed URLs even in errors.
                    # Suppress it; report only whitelisted diagnostics.
                    with quiet_sdk():
                        p = backend.download(cid, item, slot, route)
                    record.update(check_payload(p, item), status='downloaded_verified')
                except Exception as e:
                    record.update(status='failed_preserved', **sanitized_error(e)); failed = True
                checkpoint(result)
                continue
        result['downloads'].append(record); checkpoint(result)
    result['status'] = ('failed_some_files' if failed else
                        'inventory_checked' if inventory_only else 'acquired_verified')
    if cid == PAP:
        result['status'] = 'incomplete_missing_original_labeled_training_images'
        result['missing_requirements'] = ['Authentic matching85080 labeled training images and source/slide joins; Kaggle CSVs are not the complete labeled image task.']
        result['known_prior_training_archive_bytes'] = 16087644759
        result['training_archive_not_requested_over_cap'] = True
    if cid == IDS[6] and result.get('selected_route') == 'kaggle':
        # Kaggle success is not assumed to contain the full shared official
        # image/annotation release; contents need an explicit inspected join.
        result['status'] = 'incomplete_hf_route_unavailable_kaggle_assets_require_join_audit'
    return result

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--queue', type=Path, default=RQ/'active_preparation_queue.json')
    parser.add_argument('--output-root', type=Path, default=DOWNLOADS/'active-candidates-20261022')
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--dry-run', action='store_true')
    modes.add_argument('--inventory-only', action='store_true')
    args = parser.parse_args(argv)
    queue = json.loads(args.queue.read_text())
    rows = queue.get('remaining_candidates', queue.get('candidates'))
    if tuple(r['competition_id'] for r in rows) != IDS: raise CheckError('QUEUE_IDS_OR_ORDER_CHANGED_REVIEW_REQUIRED')
    if queue['additional_download_limit_bytes_per_competition'] != LIMIT:
        raise CheckError('QUEUE_BUDGET_CHANGED_REVIEW_REQUIRED')
    cards = {r['competition_id']: json.loads((REPO/r['assessment_path']).read_text()) for r in rows}
    if args.dry_run:
        print(json.dumps({'mode': 'dry-run', 'network': False, 'authentication': False,
            'queue_sha256': digest(args.queue), 'competition_ids': list(IDS),
            'output_root': str(args.output_root.resolve()), 'budget': LIMIT,
            'budget_basis': 'additional advertised source bytes; strict less-than, after receipt-verified reuse',
            'icdar': 'verify existing complete source-card assets and authenticated archive SHA/CRC, then skip transfer',
            'vitextvqa': 'complete Kaggle inventory plus preferred official gated HF pinned inventory; no terms acceptance',
            'pap': 'EXCLUDED_KNOWN_OVER_CAP: original training archive16087644759bytes, no requests',
            'flares': 'Kaggle inventory; if inaccessible record official fallback/cohort difference, no silent replacement'}, indent=2))
        return 0
    # Respect user-configured CA; no credential files are read by this script.
    # Kaggle SDK uses its existing supported authentication. HF explicitly uses
    # env token or anonymous(False), never implicit credential-file discovery.
    if Path('/etc/ssl/cert.pem').is_file():
        os.environ.setdefault('REQUESTS_CA_BUNDLE', '/etc/ssl/cert.pem')
        os.environ.setdefault('SSL_CERT_FILE', '/etc/ssl/cert.pem')
    os.environ.setdefault('HF_HUB_DISABLE_PROGRESS_BARS', '1')
    os.environ.setdefault('HF_HUB_DISABLE_TELEMETRY', '1')
    os.environ.setdefault('HF_HUB_DISABLE_XET', '1')
    stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    run = args.output_root/'runs'/stamp; run.mkdir(parents=True, exist_ok=False)
    path = run/'receipt.json'
    report = {'schema': 'active-seven-acquisition-v1', 'created_utc': utc(),
              'mode': 'inventory-only' if args.inventory_only else 'acquire',
              'queue_path': str(args.queue.resolve()), 'queue_sha256': digest(args.queue),
              'helper_sha256': digest(__file__), 'limit_bytes_per_competition': LIMIT,
              'budget_basis': 'additional advertised source-file bytes, not wire/protocol/extracted bytes',
              'no_extraction': True, 'no_rule_or_gate_acceptance': True,
              'no_package_or_consequence_readiness_claim': True, 'results': [],
              'excluded': [{'competition_id': PAP, 'status': 'EXCLUDED_KNOWN_OVER_CAP',
                 'advertised_training_archive_bytes': 16087644759,
                 'evidence_path': 'Ambig-DS-v3/downloads/kaggle-top4/acquisition-20261021T124433Z/results.json',
                 'no_metadata_or_payload_requests': True}]}
    receipts = Receipts(report_paths(DOWNLOADS, args.output_root)); backend = Live()
    for cid in IDS:
        def checkpoint(row):
            copy = dict(report); copy['active_result'] = row
            atomic_json(path, copy)
        try:
            with quiet_sdk():
                row = acquire_case(cid, cards, backend, receipts, args.output_root, checkpoint, args.inventory_only)
        except Exception as e:
            row = {'competition_id': cid, 'status': 'failed', **sanitized_error(e)}
        row['finished_utc'] = utc(); report['results'].append(row)
        atomic_json(path, report)
        print(cid+': '+row['status'], flush=True)
    report['finished_utc'] = utc(); atomic_json(path, report)
    print('Receipt: '+str(path.resolve()))
    good = {'already_local_verified', 'inventory_checked'} if args.inventory_only else {'already_local_verified', 'acquired_verified'}
    return 0 if all(r['status'] in good for r in report['results']) else 1

if __name__ == '__main__':
    try: sys.exit(main())
    except Exception as e:
        print(json.dumps({'status': 'fatal_local_preflight', **sanitized_error(e)}), file=sys.stderr)
        sys.exit(2)
