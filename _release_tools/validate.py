"""Offline structural validation; never execute a builder or contact a provider."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from datetime import datetime, timezone
import ast
import hashlib
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    cases = [json.loads(line) for line in (ROOT / 'cases.jsonl').open()]
    manifest = [json.loads(line) for line in (ROOT / 'release_manifest.jsonl').open()]
    restored = {item['restoration_path']: ROOT / item['path'] for item in manifest}
    failures = []
    captured_source_fragments = []
    counts = Counter()
    assert len(cases) == 50 and len({c['case_id'] for c in cases}) == 50
    assert len({c['competition_id'] for c in cases}) == 42
    for item in manifest:
        path = ROOT / item['path']
        if not path.is_file() or sha(path) != item['sha256'] or path.stat().st_size != item['bytes']:
            failures.append({'check': 'source_copy_hash', 'path': item['path']})
        counts['source_copy_hashes'] += 1
    for case in cases:
        for condition, subdir in [('ambiguous', 'ambig'), ('full_A', 'A'), ('full_B', 'B')]:
            info = case['prompts'][condition]
            path = ROOT / info['path']
            package_path = ROOT / case['primary_package_root'] / subdir / 'prompt.md'
            if sha(path) != info['sha256'] or path.read_text() != info['text'] or sha(path) != sha(package_path):
                failures.append({'check': 'prompt_identity', 'case': case['case_number'], 'condition': condition})
            counts['primary_prompts'] += 1
        if not (ROOT / case['preparation_script']).is_file():
            failures.append({'check': 'preparation_source', 'case': case['case_number']})
        for package in case['package_revisions']:
            base = ROOT / package['path']
            required = ['run.mjs', 'private/grader.py', 'private/grade_A.py', 'private/grade_B.py',
                        'private/answerer_A.md', 'private/answerer_B.md']
            required += [f'{variant}/{leaf}' for variant in ['ambig', 'A', 'B'] for leaf in ['prompt.md', 'manifest.json']]
            for name in required:
                if not (base / name).is_file():
                    failures.append({'check': 'package_core', 'path': str((base / name).relative_to(ROOT))})
            counts['package_revisions'] += 1
    for path in ROOT.rglob('*.py'):
        try:
            ast.parse(path.read_bytes(), filename=str(path.relative_to(ROOT)))
        except (SyntaxError, ValueError) as exc:
            if path.name == 'torchmetrics-functional-dice-v1.8.2.browser.py' and path.parent.name == 'sources':
                captured_source_fragments.append({'path': str(path.relative_to(ROOT)), 'sha256': sha(path), 'reason': 'historical browser-captured source excerpt, not an executable module'})
            else:
                failures.append({'check': 'python_syntax', 'path': str(path.relative_to(ROOT)), 'error': str(exc)})
        counts['python_syntax'] += 1
    node = shutil.which('node')
    if not node:
        failures.append({'check': 'node_available'})
    else:
        def check_node(path):
            result = subprocess.run([node, '--check', str(path)], capture_output=True, text=True, timeout=30)
            return path, result
        with ThreadPoolExecutor(max_workers=6) as pool:
            for path, result in pool.map(check_node, list(ROOT.rglob('*.mjs'))):
                counts['javascript_syntax'] += 1
                if result.returncode:
                    failures.append({'check': 'javascript_syntax', 'path': str(path.relative_to(ROOT)), 'error': result.stderr[:1000]})
    forbidden = {'.csv', '.tsv', '.jsonl', '.parquet', '.npy', '.npz', '.pkl', '.pickle', '.joblib',
                 '.pt', '.pth', '.h5', '.hdf5', '.sqlite', '.db', '.zip', '.gz', '.tgz', '.tar',
                 '.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.obj', '.stl', '.ply', '.xlsx',
                 '.xls', '.pdf', '.ipynb', '.bin', '.mlp', '.data'}
    high_confidence_tokens = re.compile(rb'(?:hf_[A-Za-z0-9]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{40,}|AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)')
    for path in ROOT.rglob('*'):
        if path.is_symlink():
            failures.append({'check': 'symlink_in_release', 'path': str(path.relative_to(ROOT))})
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT)
        if rel.parts[0] == 'benchmark' and path.suffix.lower() in forbidden:
            failures.append({'check': 'data_payload_extension', 'path': str(rel)})
        if path.name.lower() in {'kaggle.json', 'auth.json', 'credentials.json', '.env'}:
            failures.append({'check': 'credential_file', 'path': str(rel)})
        if path.name not in ('validate.py', 'test_release.py') and b'novo-genai' in path.read_bytes():
            failures.append({'check': 'hardcoded_gateway_host', 'path': str(rel)})
        if path.name != 'validate.py' and high_confidence_tokens.search(path.read_bytes()):
            failures.append({'check': 'possible_credential_literal', 'path': str(rel)})
        if path.suffix == '.json':
            try:
                json.loads(path.read_text())
                counts['json_syntax'] += 1
            except ValueError as exc:
                failures.append({'check': 'json_syntax', 'path': str(rel), 'error': str(exc)[:200]})
    plans = []
    for number in [f'{n:03d}' for n in range(1, 51)]:
        for verb in ['download', 'fetch', 'prepare', 'run']:
            extra = ['--condition', 'evaluation'] if verb == 'run' else []
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'release.py'), verb, number, '--plan', *extra], capture_output=True, text=True, timeout=30)
            plans.append({'case': number, 'command': verb, 'exit_code': result.returncode})
            if result.returncode:
                failures.append({'check': 'plan_command', 'case': number, 'command': verb, 'error': result.stderr[:500]})
    unit = subprocess.run([sys.executable, '-B', '-m', 'unittest', '_release_tools.test_release'], cwd=ROOT, capture_output=True, text=True, timeout=600)
    counts['release_helper_tests'] = int(re.search(r'Ran (\d+) tests', unit.stderr).group(1)) if re.search(r'Ran (\d+) tests', unit.stderr) else 0
    if unit.returncode:
        failures.append({'check': 'release_helper_tests', 'error': unit.stderr[-800:]})
    # Use a resolved forbidden path to check that users cannot download into the release.
    result = subprocess.run([sys.executable, '-B', str(ROOT / 'release.py'), 'download', '001', '--plan', '--data-root', str(ROOT / 'data')], capture_output=True, text=True, timeout=30)
    if result.returncode == 0 or 'outside the upload folder' not in result.stderr:
        failures.append({'check': 'external_data_boundary'})
    material_hashes_checked = 0
    for case in cases:
        folder = (ROOT / case['preparation_script']).parent
        original_folder = Path(case['restoration_preparation_script']).parent
        lock = folder / 'construction.lock.json'
        if not lock.is_file():
            continue
        materials = json.loads(lock.read_text()).get('materials', {})
        for name, expected in materials.items():
            path = restored.get(str(original_folder / name))
            if path is not None and path.is_file():
                expected = expected['sha256'] if isinstance(expected, dict) else expected
                material_hashes_checked += 1
                if sha(path) != expected:
                    failures.append({'check': 'construction_material_hash', 'case': case['case_number'], 'path': str(path.relative_to(ROOT))})
    invalid_names = [str(path.relative_to(ROOT)) for path in ROOT.rglob('*')
                     if 'v3' in path.name.lower() or path.name in {'RQ1', 'RQ2'}]
    if invalid_names:
        failures.append({'check': 'public_layout_names', 'paths': invalid_names})
    report = {'validated_utc': datetime.now(timezone.utc).isoformat(), 'counts': dict(counts),
              'cases': len(cases), 'competitions': 42, 'failures': failures, 'plan_commands': plans,
              'nonexecutable_captured_source_fragments': captured_source_fragments,
              'present_construction_material_hashes_checked': material_hashes_checked,
              'descriptive_public_layout': not invalid_names,
              'external_data_boundary_enforced': result.returncode != 0,
              'network_requests': 0, 'model_calls': 0, 'data_builds_performed': 0,
              'verification_scope': 'source hashes, prompt identity, package core, syntax, excluded payload formats, credential literal scan and offline helper plans'}
    if '--write-report' in sys.argv[1:]:
        (ROOT / 'validation_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'counts': dict(counts), 'failures': failures, 'plans': len(plans)}, indent=2))
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
