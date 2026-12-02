"""Offline structural validation of the release. Never executes a builder or contacts a provider."""
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import ast
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
CAPTURED_EXCERPT = 'torchmetrics-functional-dice-v1.8.2.browser.py'  # browser-captured text, not an executable module


def main():
    cases = [json.loads(line) for line in (ROOT / 'cases.jsonl').open()]
    layout = [json.loads(line) for line in (ROOT / 'layout.jsonl').open()]
    failures, counts = [], Counter()
    assert len(cases) == 50 and len({c['case_id'] for c in cases}) == 50
    assert len({c['competition_id'] for c in cases}) == 42

    # layout: every released file exists and maps to a unique original path
    restorations = [item['restoration'] for item in layout]
    if len(set(restorations)) != len(restorations):
        failures.append({'check': 'layout_not_one_to_one'})
    for item in layout:
        if not (ROOT / item['public']).is_file():
            failures.append({'check': 'layout_file_missing', 'path': item['public']})
        counts['layout_files'] += 1

    # prompts: the released text, the copy in cases/ and the copy in each package must be identical
    for case in cases:
        for key, subdir in [('ambiguous', 'ambig'), ('full_A', 'A'), ('full_B', 'B')]:
            info = case['prompts'][key]
            path = ROOT / info['path']
            package_path = ROOT / case['primary_package_root'] / subdir / 'prompt.md'
            if not path.is_file() or path.read_text() != info['text'] or not package_path.is_file() or package_path.read_text() != info['text']:
                failures.append({'check': 'prompt_identity', 'case': case['case_number'], 'condition': key})
            counts['primary_prompts'] += 1
        for package in case['package_revisions']:
            base = ROOT / package['path']
            required = ['run.mjs', 'private/grader.py', 'private/grade_A.py', 'private/grade_B.py',
                        'private/answerer_A.md', 'private/answerer_B.md']
            required += [f'{variant}/{leaf}' for variant in ['ambig', 'A', 'B'] for leaf in ['prompt.md', 'manifest.json']]
            for name in required:
                if not (base / name).is_file():
                    failures.append({'check': 'package_core', 'path': str((base / name).relative_to(ROOT))})
            counts['package_revisions'] += 1

    # syntax
    captured = []
    for path in ROOT.rglob('*.py'):
        try:
            ast.parse(path.read_bytes(), filename=str(path.relative_to(ROOT)))
        except (SyntaxError, ValueError) as exc:
            if path.name == CAPTURED_EXCERPT:
                captured.append(str(path.relative_to(ROOT)))
            else:
                failures.append({'check': 'python_syntax', 'path': str(path.relative_to(ROOT)), 'error': str(exc)})
        counts['python_syntax'] += 1
    node = shutil.which('node')
    if not node:
        failures.append({'check': 'node_available'})
    else:
        def check_node(path):
            return path, subprocess.run([node, '--check', str(path)], capture_output=True, text=True, timeout=30)
        with ThreadPoolExecutor(max_workers=6) as pool:
            for path, result in pool.map(check_node, list(ROOT.rglob('*.mjs'))):
                counts['javascript_syntax'] += 1
                if result.returncode:
                    failures.append({'check': 'javascript_syntax', 'path': str(path.relative_to(ROOT)), 'error': result.stderr[:1000]})

    # forbidden payloads, links, credentials, the old gateway host, JSON syntax
    forbidden = {'.csv', '.tsv', '.jsonl', '.parquet', '.npy', '.npz', '.pkl', '.pickle', '.joblib',
                 '.pt', '.pth', '.h5', '.hdf5', '.sqlite', '.db', '.zip', '.gz', '.tgz', '.tar',
                 '.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.obj', '.stl', '.ply', '.xlsx',
                 '.xls', '.pdf', '.ipynb', '.bin', '.mlp', '.data'}
    credential = re.compile(rb'(?:hf_[A-Za-z0-9]{30,}|sk-(?:proj-)?[A-Za-z0-9_-]{40,}|AKIA[0-9A-Z]{16}|-----BEGIN (?:RSA |OPENSSH |EC )?PRIVATE KEY-----)')
    for path in ROOT.rglob('*'):
        if path.is_symlink():
            failures.append({'check': 'symlink_in_release', 'path': str(path.relative_to(ROOT))})
        if not path.is_file() or '.git' in path.parts:
            continue
        rel = path.relative_to(ROOT)
        if rel.parts[0] == 'benchmark' and path.suffix.lower() in forbidden:
            failures.append({'check': 'data_payload_extension', 'path': str(rel)})
        if path.name.lower() in {'kaggle.json', 'auth.json', 'credentials.json', '.env'}:
            failures.append({'check': 'credential_file', 'path': str(rel)})
        if path.name not in ('validate.py', 'test_release.py') and path.suffix in ('.py', '.mjs', '.md', '.json', '.txt'):
            if b'novo-genai' in path.read_bytes():
                failures.append({'check': 'hardcoded_gateway_host', 'path': str(rel)})
        if path.name != 'validate.py' and credential.search(path.read_bytes()):
            failures.append({'check': 'possible_credential_literal', 'path': str(rel)})
        if path.suffix == '.json':
            try:
                json.loads(path.read_text())
                counts['json_syntax'] += 1
            except ValueError as exc:
                failures.append({'check': 'json_syntax', 'path': str(rel), 'error': str(exc)[:200]})

    # command plans for every case
    for number in [f'{n:03d}' for n in range(1, 51)]:
        for verb in ['download', 'fetch', 'prepare', 'run']:
            extra = ['--condition', 'evaluation'] if verb == 'run' else []
            result = subprocess.run([sys.executable, '-B', str(ROOT / 'release.py'), verb, number, '--plan', *extra],
                                    capture_output=True, text=True, timeout=60)
            counts['plans'] += 1
            if result.returncode:
                failures.append({'check': 'plan_command', 'case': number, 'command': verb, 'error': result.stderr[:500]})
    result = subprocess.run([sys.executable, '-B', str(ROOT / 'release.py'), 'download', '001', '--plan', '--data-root', str(ROOT / 'data')],
                            capture_output=True, text=True, timeout=60)
    if result.returncode == 0 or 'outside the upload folder' not in result.stderr:
        failures.append({'check': 'external_data_boundary'})

    # the helper's own tests
    unit = subprocess.run([sys.executable, '-B', '-m', 'unittest', '_release_tools.test_release'], cwd=ROOT,
                          capture_output=True, text=True, timeout=600)
    found = re.search(r'Ran (\d+) tests', unit.stderr)
    counts['release_helper_tests'] = int(found.group(1)) if found else 0
    if unit.returncode:
        failures.append({'check': 'release_helper_tests', 'error': unit.stderr[-800:]})

    # public names: no version labels in file or folder names
    invalid_names = [str(p.relative_to(ROOT)) for p in ROOT.rglob('*')
                     if '.git' not in p.parts and ('v3' in p.name.lower() or p.name in {'RQ1', 'RQ2'})]
    if invalid_names:
        failures.append({'check': 'public_layout_names', 'paths': invalid_names})

    print(json.dumps({'counts': dict(counts), 'captured_excerpts': captured, 'failures': failures}, indent=2))
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
