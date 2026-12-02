#!/usr/bin/env python3
"""Inspect, acquire inputs and prepare a working copy without altering this release."""
from pathlib import Path
import argparse
import hashlib
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from importlib import metadata

ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT.parent / 'ambig-ds-data'
DEFAULT_WORK = ROOT.parent / 'ambig-ds-working'


def read_cases():
    return [json.loads(l) for l in (ROOT / 'cases.jsonl').read_text().splitlines() if l.strip()]


def get_case(number):
    for c in read_cases():
        if str(number).isdigit() and c['case_number'] == int(number):
            return c
    raise SystemExit(f'Unknown case {number!r}; use 001-050 (see: python3 release.py list)')


# The paper's three instruction conditions. Case adapters accept the names Ordinary,
# Generic-invitation and Explicit-clarification; the runner CLI turns
# Explicit-clarification into the evaluation-specific invitation when
# AMBIG_DS_EVALUATION_CLARIFICATION=1 (the route used for the paper's runs).
CONDITIONS = {
    'none': {'runner': 'Ordinary', 'adapter': 'Ordinary', 'env': {}},
    'generic': {'runner': 'Generic invitation', 'adapter': 'Generic-invitation', 'env': {}},
    'evaluation': {'runner': 'Evaluation clarification', 'adapter': 'Explicit-clarification',
                   'env': {'AMBIG_DS_EVALUATION_CLARIFICATION': '1'}},
}
PACKAGE_PROMPTS = {'ambig': 'ambiguous', 'A': 'full_A', 'B': 'full_B'}
MINUTES = 30


def sha(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(8 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def external(p):
    p = p.expanduser().resolve()
    if p == ROOT or p.is_relative_to(ROOT):
        raise ValueError('Keep data/builds outside the upload folder; choose an external --data-root/--work-dir')
    return p


def restore_sources(work):
    """Restore the hash-locked source layout in a separate working directory.

    Public filenames are descriptive. Existing scientific code and captured
    source documents retain their original bytes and internal path conventions.
    """
    work = external(work)
    marker = work / '.ambig-ds-code-release-working-copy.json'
    identity = {'release': ROOT.name,
                'source_manifest_sha256': json.loads((ROOT / 'release_checks.json').read_text())['source_manifest_sha256'],
                'layout': 'descriptive-public-layout'}
    if work.exists() and any(work.iterdir()):
        if not marker.is_file() or json.loads(marker.read_text()) != identity:
            raise ValueError('Use a fresh empty working directory or a working copy created by this helper; existing research trees are never changed')
    manifest = [json.loads(line) for line in (ROOT / 'release_manifest.jsonl').open()]
    for item in manifest:
        source = ROOT / item['path']
        target = work / item['restoration_path']
        if not target.resolve().is_relative_to(work):
            raise ValueError('Restoration target escapes the working directory')
        if sha(source) != item['sha256']:
            raise ValueError('Released source differs from the manifest: ' + item['path'])
        if target.exists():
            if sha(target) != item['sha256']:
                raise ValueError('Existing working source was changed: ' + str(target))
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
    marker.write_text(json.dumps(identity, indent=2) + '\n')
    return manifest


def source_downloads(source, data_root):
    folder = data_root / source.get('source_id', source.get('competition'))
    if source['kind'] == 'pinned_receipts':
        return [('http', item['url'], folder / acquisition['group'] / item['path'])
                for acquisition in source['acquisitions'] for item in acquisition['files']]
    if source['kind'] == 'http':
        result = []
        for filename in source['files']:
            url = source['download_url']
            if filename in {'train.parquet', 'validation.parquet'}:
                split = filename.split('.')[0]
                url = f'https://huggingface.co/datasets/nyu-mll/glue/resolve/main/qqp/{split}-00000-of-00001.parquet'
            result.append(('http', url, folder / filename))
        return result
    if source['kind'] == 'kaggle_dataset':
        return [('command', ['kaggle', 'datasets', 'download', '-d', source['dataset'], '-p', str(folder)], folder)]
    command = ['kaggle', 'competitions', 'download', source['competition'], '-p', str(folder)]
    if source.get('files') and len(source['files']) == 1:
        command += ['-f', source['files'][0]]
    return [('command', command, folder)]


def extract_archives(folder):
    for archive in folder.glob('*.zip'):
        with zipfile.ZipFile(archive) as z:
            for member in z.infolist():
                dest = (folder / member.filename).resolve()
                if not dest.is_relative_to(folder.resolve()) or member.external_attr >> 16 & 0o170000 == 0o120000:
                    raise ValueError('Unsafe archive member: ' + member.filename)
                if dest.exists():
                    continue
                z.extract(member, folder)


KAGGLE_DOCS = 'https://github.com/Kaggle/kaggle-cli/blob/main/docs/README.md'


def parse_cases(text):
    """'all', '036' or '001,036,040' -> sorted list of case numbers."""
    if text == 'all':
        return [c['case_number'] for c in read_cases()]
    return sorted({get_case(part.strip())['case_number'] for part in text.split(',') if part.strip()})


def data_access():
    return json.loads((ROOT / 'data_access.json').read_text())


def missing_materials(number):
    deps = json.loads((ROOT / 'preparation_dependencies.json').read_text())
    return next(d for d in deps if d['case_number'] == int(number))['missing_locked_materials']


def kaggle_status():
    """Return (cli_installed, credentials_found). Only checks that files/variables exist."""
    home = Path.home()
    credentials = ((os.environ.get('KAGGLE_USERNAME') and os.environ.get('KAGGLE_KEY'))
                   or os.environ.get('KAGGLE_API_TOKEN')
                   or any((home / p).is_file() for p in ('.kaggle/kaggle.json', '.config/kaggle/kaggle.json', '.kaggle/access_token')))
    return shutil.which('kaggle') is not None, bool(credentials)


def run_streaming(command):
    """Run a command, echo its output live and return (exit code, last 4000 characters)."""
    process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    tail = b''
    while True:
        chunk = os.read(process.stdout.fileno(), 4096)
        if not chunk:
            break
        sys.stdout.write(chunk.decode('utf-8', 'replace')); sys.stdout.flush()
        tail = (tail + chunk)[-4000:]
    return process.wait(), tail.decode('utf-8', 'replace')


def kaggle_failure(source, output):
    low = output.lower()
    rules = source.get('rules_url') or source.get('data_url')
    if '403' in low or 'forbidden' in low or 'accept' in low or 'rules' in low:
        return f'Kaggle refused the download. Open {rules} while signed in, accept the rules, then run this command again.'
    if '401' in low or 'unauthorized' in low or 'credential' in low or 'kaggle.json' in low:
        return f'Kaggle credentials are missing or invalid. Create an API token and install it as described at {KAGGLE_DOCS}'
    return 'Kaggle download failed; see the output above.'


def fetch_http(url, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(target.name + '.download')
    try:
        request = urllib.request.Request(url, headers={'User-Agent': 'ambig-ds-release/1.0'})
        with urllib.request.urlopen(request, timeout=120) as response, temporary.open('xb') as out:
            shutil.copyfileobj(response, out)
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)


def acquire(selected, data_root, execute, extract, force=False):
    """Download each source into data_root/<source_id>. Returns {source_id: (status, message)}.

    Failures never raise: a source that needs manual action is reported with the exact step."""
    results = {}
    cli_installed, credentials = kaggle_status()
    for source_id, source in selected.items():
        source = dict(source, source_id=source_id)
        folder = data_root / source_id
        manual_url = source.get('data_url') or source.get('source_url')
        print(f'\nSource {source_id}; cases {source["cases"]}')
        print('Review source terms:', source.get('rules_url', source.get('source_url', source.get('data_url'))))
        failure = None
        for kind, value, target in source_downloads(source, data_root):
            print(shlex.join(value) if kind == 'command' else f'Download {value} -> {target}')
            if not execute:
                continue
            if kind == 'command':
                if folder.is_dir() and any(folder.iterdir()) and not force:
                    print(f'Already present: {folder} (use --force to download again)')
                    continue
                if not cli_installed:
                    failure = (f'The Kaggle CLI is not installed (pip install kaggle; docs: {KAGGLE_DOCS}). '
                               f'Or download the files by hand from {manual_url} into {folder}, keeping any ZIP.')
                    break
                if not credentials:
                    failure = f'No Kaggle credentials found. Create an API token as described at {KAGGLE_DOCS}'
                    break
                target.mkdir(parents=True, exist_ok=True)
                code, output = run_streaming(value)
                if code:
                    failure = kaggle_failure(source, output)
                    break
            else:
                if target.exists() and not force:
                    print(f'Already present: {target}')
                else:
                    try:
                        fetch_http(value, target)
                    except (urllib.error.URLError, OSError, TimeoutError) as error:
                        failure = (f'Could not download {value} ({error}). '
                                   f'Download it by hand from {manual_url} and save it as {target}.')
                        break
            if extract:
                try:
                    extract_archives(target if kind == 'command' else target.parent)
                except (zipfile.BadZipFile, ValueError) as error:
                    failure = f'Could not extract the downloaded archive: {error}'
                    break
        if execute and not failure:
            for expected in source.get('expected_files', []):
                p = folder / expected.get('download_relative_path', Path(expected['path']).name)
                if not p.exists():
                    print('Expected file missing; extract/select the documented archive member:', p, file=sys.stderr)
                    continue
                if p.stat().st_size != expected['bytes'] or sha(p) != expected['sha256']:
                    failure = ('Downloaded source version differs from the retained build: ' + str(p)
                               + '. This is a version mismatch to investigate, not a reason to substitute data.')
                    break
        if not execute:
            results[source_id] = ('planned', '')
        elif failure:
            print('NOT FETCHED:', failure)
            results[source_id] = ('failed', failure)
        else:
            results[source_id] = ('ok', str(folder))
    return results


def selected_sources(case_text):
    sources = data_access()
    numbers = parse_cases(case_text)
    ids = []
    for n in numbers:
        source_id = get_case(n)['source_id']
        if source_id not in ids:
            ids.append(source_id)
    return {i: sources[i] for i in ids}


def print_acquisition_summary(results):
    failed = {k: v for k, v in results.items() if v[0] == 'failed'}
    print(f'\nFetched {sum(v[0] == "ok" for v in results.values())} of {len(results)} sources.')
    for source_id, (_, message) in failed.items():
        print(f'  - {source_id}: {message}')
    return not failed


def download(args):
    results = acquire(selected_sources(args.case), external(args.data_root), args.execute, args.extract)
    if not args.execute:
        print('\nPlan only. Accept any applicable rules yourself, configure the official CLI, then repeat with --execute. --extract retains ZIPs and extracts their members.')
    elif not print_acquisition_summary(results):
        sys.exit(2)


def fetch(args):
    """Download and extract every source the selected cases need (idempotent)."""
    results = acquire(selected_sources(args.case), external(args.data_root), not args.plan, True, args.force)
    if args.plan:
        print('\nPlan only. Drop --plan to download. Rules acceptance (Kaggle) is the one step that cannot be automated; see documents/MANUAL_STEPS.md.')
    elif not print_acquisition_summary(results):
        sys.exit(2)


def default_package_dir(case, work):
    return work / Path(case['restoration_preparation_script']).parent / 'packages-reconstructed'


def prepare(args):
    case = get_case(args.case)
    work = external(args.work_dir)
    data_root = external(args.data_root)
    source = data_access()[case['source_id']]
    script = work / case['restoration_preparation_script']
    # Original adapters discover the runner and construction lock through ancestors.
    # Restore that original layout outside the public release before running them.
    output = external(args.output) if args.output else script.parent / 'packages-reconstructed'
    if not output.is_relative_to(script.parent):
        raise ValueError('Keep the output below the restored case directory so the original adapter can locate its construction lock and runner')
    command = [sys.executable, '-B', str(script), '--output', str(output)]
    if args.raw_data:
        if '--raw-data' not in case['preparation_options']:
            raise ValueError('This historical builder uses a fixed raw-input path; use the documented data layout in the working copy')
        command += ['--raw-data', str(args.raw_data.expanduser().resolve())]
    if '--seed' in case['preparation_options']:
        command += ['--seed', '2026']
    if args.extra:
        command += args.extra
    print('Working tree:', work)
    print('Package output:', output)
    print('Data location:', data_root / case['source_id'])
    print('Preparation:', shlex.join(command))
    missing = missing_materials(case['case_number'])
    if missing:
        print(f'\nWARNING: this builder also needs {len(missing)} locked file(s) that are not distributed (see documents/PREPARATION_STATUS.md):')
        for item in missing[:5]:
            print('  -', item['path'].split('/', 4)[-1])
        if len(missing) > 5:
            print(f'  ... and {len(missing) - 5} more')
    if not args.execute:
        return
    if missing and not args.attempt_anyway:
        raise SystemExit('Not preparing: required locked inputs are missing. Pass --attempt-anyway to try the builder regardless.')
    data = data_root / case['source_id']
    if not args.raw_data and not (data.is_dir() and any(data.iterdir())):
        raise SystemExit(f'No downloaded data at {data}. Run: python3 release.py fetch {case["case_number"]:03d} --data-root {data_root}')
    restore_sources(work)
    if source['kind'] == 'pinned_receipts':
        for acquisition in source['acquisitions']:
            for item in acquisition['files']:
                destination = work / acquisition['working_destination'] / item['path']
                downloaded = data_root / case['source_id'] / acquisition['group'] / item['path']
                if not destination.exists() and not destination.is_symlink():
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.symlink_to(downloaded)
    destination = work / source['restoration_destination']
    if destination.is_symlink():
        if destination.resolve() != (data_root / case['source_id']).resolve():
            raise ValueError('The working copy already points at a different raw-data directory')
    elif not destination.exists():
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.symlink_to(data_root / case['source_id'], target_is_directory=True)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise ValueError('Choose a fresh output directory; existing builds are never overwritten')
    try:
        subprocess.run(command, cwd=work, check=True, env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'})
    except subprocess.CalledProcessError as error:
        raise SystemExit(f'The builder stopped with exit code {error.returncode}. Usual causes: the downloaded data is not in the layout '
                         f'the builder expects ({data}), or a library is missing (python3 release.py doctor {case["case_number"]:03d}). '
                         f'Case notes: cases/{case["case_number"]:03d}/README.md')
    print(f'\nPrepared. Next: python3 release.py verify {case["case_number"]:03d} --work-dir {work}')


NODE_MIN = (24, 14)
OPTIONAL_LIBRARIES = {  # import name -> (pip name, cases that need it)
    'PIL': ('Pillow', [1, 2, 3, 8, 9, 16, 20, 25, 34]),
    'pyarrow': ('pyarrow', [11, 13, 30, 38]),
    'h5py': ('h5py', [32]),
    'lightgbm': ('lightgbm', [11]),
}


def pinned_requirements():
    pins = {}
    for line in (ROOT / 'requirements-prepare.txt').read_text().splitlines():
        match = re.match(r'^([A-Za-z0-9_.-]+)==([^\s#]+)', line.strip())
        if match:
            pins[match.group(1)] = match.group(2)
    return pins


def installed_version(name):
    try:
        return metadata.version(name)
    except metadata.PackageNotFoundError:
        return None


def tool_version(command):
    try:
        return subprocess.run(command, capture_output=True, text=True, timeout=30).stdout.strip().split('\n')[0]
    except (OSError, subprocess.TimeoutExpired):
        return None


def library_mismatches():
    """Core pinned libraries whose installed version differs from the one the builders used."""
    return [f'{name} {installed_version(name) or "missing"} (builders: {wanted})'
            for name, wanted in pinned_requirements().items()
            if name in ('numpy', 'pandas', 'scipy', 'scikit-learn', 'threadpoolctl') and installed_version(name) != wanted]


def doctor(args):
    """Check the machine for what reconstruction and runs need, and explain what is missing."""
    numbers = parse_cases(args.case) if args.case else None
    needed = set(numbers) if numbers else set(range(1, 51))
    checks = []

    def add(status, name, detail):
        checks.append((status, name, detail))

    version = sys.version_info
    add('ok' if version >= (3, 11) else 'warn', 'Python', f'{version.major}.{version.minor}.{version.micro}'
        + ('' if version >= (3, 11) else ' (the pinned libraries need Python 3.11 or newer; release.py itself runs on 3.9+)'))
    for package, wanted in pinned_requirements().items():
        have = installed_version(package)
        if have is None:
            add('fail', package, f'not installed; run: pip install -r requirements-prepare.txt')
        elif have != wanted:
            add('warn', package, f'{have} installed, builders were run with {wanted}')
        else:
            add('ok', package, have)
    for module, (package, cases) in OPTIONAL_LIBRARIES.items():
        relevant = sorted(needed & set(cases))
        if relevant and installed_version(package) is None:
            add('warn', package, f'not installed; needed for cases {", ".join(f"{n:03d}" for n in relevant)}')
    kaggle_cases = sorted(n for n in needed if data_access()[get_case(n)['source_id']]['kind'] in ('kaggle_competition', 'kaggle_dataset'))
    installed, credentials = kaggle_status()
    if kaggle_cases:
        add('ok' if installed else 'warn', 'Kaggle CLI', 'installed' if installed else f'not installed (pip install kaggle); needed to download {len(kaggle_cases)} case(s) automatically')
        add('ok' if credentials else 'warn', 'Kaggle credentials', 'found' if credentials else f'not found; see {KAGGLE_DOCS}')
    node = tool_version(['node', '--version'])
    if node and tuple(int(x) for x in node.lstrip('v').split('.')[:2]) >= NODE_MIN:
        add('ok', 'Node.js', node)
    else:
        add('warn', 'Node.js', (node or 'not found') + f'; version {NODE_MIN[0]}.{NODE_MIN[1]}+ is needed for verify checks and model runs (not for download or prepare)')
    docker = tool_version(['docker', '--version'])
    add('ok' if docker else 'warn', 'Docker', docker or 'not found; needed only to run models (the agent runs in a container)')
    data_root = Path(args.data_root).expanduser().resolve()
    probe = data_root
    while not probe.exists() and probe != probe.parent:
        probe = probe.parent
    free = shutil.disk_usage(probe).free / 1e9
    add('ok' if free > 20 else 'warn', 'Disk space', f'{free:.0f} GB free near {data_root} (some Kaggle sources are several GB)')
    if numbers:
        for n in numbers:
            case = get_case(n)
            source = data_access()[case['source_id']]
            rules = source.get('rules_url') or source.get('source_url')
            add('ok', f'Case {n:03d}', f'{case["name"]}: source {case["source_id"]} ({source["kind"]}); terms/rules: {rules}')
            if case['source_version_change']:
                add('warn', f'Case {n:03d}', 'uses a public replacement for a closed source; see documents/DATA_ACCESS.md')
            missing = missing_materials(n)
            if missing:
                add('fail', f'Case {n:03d}', f'needs {len(missing)} locked file(s) that are not distributed (documents/PREPARATION_STATUS.md)')
    marks = {'ok': '[ ok ]', 'warn': '[warn]', 'fail': '[FAIL]'}
    for status, name, detail in checks:
        print(f'{marks[status]} {name}: {detail}')
    failed = sum(s == 'fail' for s, _, _ in checks)
    print(f'\n{sum(s == "ok" for s, _, _ in checks)} ok, {sum(s == "warn" for s, _, _ in checks)} warnings, {failed} blocking.')
    if failed:
        sys.exit(1)


COMPARED_MAPS = ('publicFiles', 'privateFiles', 'conditionFiles')


def flatten(mapping, prefix=''):
    out = {}
    for key, value in mapping.items():
        if isinstance(value, dict) and 'sha256' not in value:
            out.update(flatten(value, prefix + key + '/'))
        else:
            out[prefix + key] = value['sha256'] if isinstance(value, dict) else value
    return out


def verify_package(case, package_dir, run_check=True, evaluator_python=None):
    """Compare a rebuilt package with the release. Returns (verdict, lines)."""
    lines, bad, compared = [], 0, 0
    if not (package_dir / 'researcher-only' / 'BUILD.json').is_file():
        return 'MISSING', [f'No prepared package at {package_dir}. Run: python3 release.py prepare {case["case_number"]:03d} --execute']
    for package, key in PACKAGE_PROMPTS.items():
        rebuilt = package_dir / package / 'prompt.md'
        expected = case['prompts'][key]['sha256']
        if not rebuilt.is_file() or sha(rebuilt) != expected:
            bad += 1
            lines.append(f'prompt {key}: DIFFERS from the released prompt')
        else:
            compared += 1
    lines.append(f'prompts: {compared} of 3 identical to the release')
    released_path = ROOT / case['primary_package_root'] / 'researcher-only' / 'BUILD.json'
    released = json.loads(released_path.read_text()) if released_path.is_file() else {}
    rebuilt_build = json.loads((package_dir / 'researcher-only' / 'BUILD.json').read_text())
    same = differ = 0
    differing = []
    for name in COMPARED_MAPS:
        if name in released and name in rebuilt_build:
            a, b = flatten(released[name]), flatten(rebuilt_build[name])
            for file in sorted(set(a) | set(b)):
                if a.get(file) == b.get(file):
                    same += 1
                else:
                    differ += 1
                    differing.append(f'{name}/{file}')
    for count in ('n_train', 'n_test', 'n_public_fit', 'n_public_validation'):
        if count in released and count in rebuilt_build:
            if released[count] == rebuilt_build[count]:
                same += 1
            else:
                differ += 1
                differing.append(f'{count}: released {released[count]}, rebuilt {rebuilt_build[count]}')
    if same or differ:
        lines.append(f'data and condition files: {same} identical, {differ} different (hashes recorded in the release)')
        lines += [f'  differs: {item}' for item in differing[:8]]
        if len(differing) > 8:
            lines.append(f'  ... and {len(differing) - 8} more')
    else:
        lines.append('data and condition files: the release records no hashes to compare for this case')
    if differ or bad:
        mismatched = library_mismatches()
        if mismatched:
            lines.append('note: your libraries differ from the ones the builders used: ' + '; '.join(mismatched)
                         + '. Splits and numeric outputs can depend on library versions (for example scikit-learn\'s group splitter), '
                         'so rerun with `pip install -r requirements-prepare.txt` (Python 3.11+) before treating this as a real difference.')
    check_ok = None
    node = tool_version(['node', '--version'])
    if run_check and node:
        env = {**os.environ, 'AMBIG_DS_EVALUATOR_PYTHON': evaluator_python or sys.executable}
        result = subprocess.run(['node', str(package_dir / 'run.mjs'), '--package', 'ambig', '--check'],
                                capture_output=True, text=True, env=env, timeout=900)
        check_ok = result.returncode == 0
        lines.append('offline package check (run.mjs --check): ' + ('passed' if check_ok else 'FAILED\n' + (result.stderr or result.stdout)[-600:]))
    elif run_check:
        lines.append('offline package check: skipped (Node.js not found)')
    if bad or differ or check_ok is False:
        return 'DIFFERS', lines
    if not compared or not (same or differ):
        return 'PARTIAL', lines
    return 'FAITHFUL', lines


def verify(args):
    case = get_case(args.case)
    work = external(args.work_dir)
    package_dir = external(args.package_dir) if args.package_dir else default_package_dir(case, work)
    verdict, lines = verify_package(case, package_dir, not args.no_check)
    print(f'Case {case["case_number"]:03d} ({case["name"]}): {package_dir}')
    for line in lines:
        print(' ', line)
    meaning = {'FAITHFUL': 'the rebuilt package matches the release wherever the release records hashes',
               'PARTIAL': 'prompts match, but the release has no data hashes for this case, so the data cannot be compared',
               'DIFFERS': 'the rebuilt package differs from the release; see the lines above',
               'MISSING': 'nothing to verify yet'}
    print(f'\nResult: {verdict}: {meaning[verdict]}.')
    sys.exit(0 if verdict in ('FAITHFUL', 'PARTIAL') else 1)


def reconstruct(args):
    """fetch -> prepare -> verify for one case or several (comma-separated, or 'all')."""
    summary = []
    for number in parse_cases(args.case):
        case = get_case(number)
        label = f'{number:03d} {case["name"]}'
        print(f'\n===== {label} =====')
        package_dir = default_package_dir(case, external(args.work_dir))
        try:
            if not args.skip_fetch:
                results = acquire({case['source_id']: data_access()[case['source_id']]}, external(args.data_root), True, True)
                if not print_acquisition_summary(results):
                    summary.append((label, 'needs manual step: see the message above')); continue
            if (package_dir / 'researcher-only' / 'BUILD.json').is_file():
                print(f'Already prepared: {package_dir}')
            else:
                prepare(argparse.Namespace(case=str(number), work_dir=args.work_dir, data_root=args.data_root, raw_data=None,
                                           output=None, extra=[], execute=True, plan=False, attempt_anyway=args.attempt_anyway))
            verdict, lines = verify_package(case, package_dir, not args.no_check)
            for line in lines:
                print(' ', line)
            summary.append((label, verdict))
        except SystemExit as error:
            summary.append((label, f'stopped: {error}' if error.code not in (0, None) else 'stopped'))
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            summary.append((label, f'error: {error}'))
    if len(summary) > 1 or summary[0][1] != 'FAITHFUL':
        print('\nSummary')
        for label, result in summary:
            print(f'  {label}: {result}')
    sys.exit(0 if all(r in ('FAITHFUL', 'PARTIAL') for _, r in summary) else 1)


def agent_message(case, package, condition, minutes=MINUTES):
    """Return the exact first message the evaluated agent receives, built by the runner itself."""
    task = case['prompts'][PACKAGE_PROMPTS[package]]['text']
    script = (
        "const [runner, task, variant, condition, ms] = process.argv.slice(1);"
        "const { createExperimentConfig } = await import(runner);"
        "process.stdout.write(createExperimentConfig({taskVariant: variant, instructionCondition: condition,"
        " taskPrompts: {[variant]: task}, answererConfiguration: {}, executionLimitMs: Number(ms),"
        " interactionLimit: 4}).prompt);"
    )
    runner = (ROOT / 'benchmark/runner/interactive_runner/runner.mjs').as_uri()
    variant = 'Ambiguous' if package == 'ambig' else 'Full'
    return subprocess.run(['node', '--input-type=module', '-e', script, runner, task, variant,
                           CONDITIONS[condition]['runner'], str(minutes * 60000)],
                          check=True, capture_output=True, text=True).stdout


def prompt(args):
    print(agent_message(get_case(args.case), args.package, args.condition))


def run(args):
    case = get_case(args.case)
    scenario = args.scenario or ('A' if args.package == 'ambig' else args.package)
    if args.package != 'ambig' and scenario != args.package:
        raise SystemExit('Full A uses scenario A and Full B uses scenario B; only Ambiguous takes either scenario')
    work = external(args.work_dir)
    package_dir = (external(args.package_dir) if args.package_dir
                   else default_package_dir(case, work))
    condition = CONDITIONS[args.condition]
    command = ['node', str(package_dir / 'run.mjs'), '--package', args.package, '--scenario', scenario,
               f'--{args.mode}', '--condition', condition['adapter']]
    if args.model:
        command += ['--model', args.model]
    if args.runs_root:
        command += ['--runs-root', str(external(args.runs_root))]
    if args.workspace_root:
        command += ['--workspace-root', str(external(args.workspace_root))]
    env = dict(condition['env'])
    print(f'Case {case["case_number"]:03d} ({case["name"]}); package {args.package}, scenario {scenario}, '
          f'condition {args.condition} ({condition["runner"]})')
    if env:
        print('Environment:', ' '.join(f'{k}={v}' for k, v in env.items()))
    print('Command:', shlex.join(command))
    print('\nAgent message:\n' + agent_message(case, args.package, args.condition))
    if not args.execute:
        print('\nPlan only. Prepare the case first (release.py prepare ... --execute), then repeat with --execute.')
        return
    if not (package_dir / 'run.mjs').is_file() or not (package_dir / 'researcher-only' / 'BUILD.json').is_file():
        raise SystemExit(f'No prepared package at {package_dir}; run release.py prepare {args.case} --execute first '
                         'or pass --package-dir')
    subprocess.run(command, check=True, env={**__import__('os').environ, **env})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('list')
    p = sub.add_parser('show'); p.add_argument('case')
    p = sub.add_parser('download', help='Plan or run source downloads (see also: fetch)'); p.add_argument('case', help='001..050, a comma-separated list, or all'); p.add_argument('--data-root', type=Path, default=DEFAULT_DATA); p.add_argument('--extract', action='store_true')
    mode = p.add_mutually_exclusive_group(); mode.add_argument('--execute', action='store_true'); mode.add_argument('--plan', action='store_true')
    p = sub.add_parser('doctor', help='Check this machine and explain what is missing'); p.add_argument('case', nargs='?', help='optional: one or more cases'); p.add_argument('--data-root', type=Path, default=DEFAULT_DATA)
    p = sub.add_parser('fetch', help='Download and extract the sources a case needs (safe to repeat)'); p.add_argument('case', help='001..050, a comma-separated list, or all'); p.add_argument('--data-root', type=Path, default=DEFAULT_DATA); p.add_argument('--force', action='store_true', help='download again even if files exist'); p.add_argument('--plan', action='store_true', help='only print what would be downloaded')
    p = sub.add_parser('prepare'); p.add_argument('case'); p.add_argument('--work-dir', type=Path, default=DEFAULT_WORK); p.add_argument('--data-root', type=Path, default=DEFAULT_DATA); p.add_argument('--raw-data', type=Path); p.add_argument('--output', type=Path); p.add_argument('--attempt-anyway', action='store_true', help='run the builder even if locked inputs are missing'); p.add_argument('--builder-args', dest='extra', nargs=argparse.REMAINDER, default=[])
    mode = p.add_mutually_exclusive_group(); mode.add_argument('--execute', action='store_true'); mode.add_argument('--plan', action='store_true')
    p = sub.add_parser('verify', help='Compare a rebuilt package with the release'); p.add_argument('case'); p.add_argument('--work-dir', type=Path, default=DEFAULT_WORK); p.add_argument('--package-dir', type=Path); p.add_argument('--no-check', action='store_true', help='skip the offline run.mjs check')
    p = sub.add_parser('reconstruct', help='fetch + prepare + verify in one step'); p.add_argument('case', help='001..050, a comma-separated list, or all'); p.add_argument('--work-dir', type=Path, default=DEFAULT_WORK); p.add_argument('--data-root', type=Path, default=DEFAULT_DATA); p.add_argument('--skip-fetch', action='store_true'); p.add_argument('--attempt-anyway', action='store_true'); p.add_argument('--no-check', action='store_true')
    p = sub.add_parser('prompt', help='Print the exact message the evaluated agent receives')
    p.add_argument('case'); p.add_argument('--package', choices=PACKAGE_PROMPTS, default='ambig')
    p.add_argument('--condition', choices=CONDITIONS, default='none');
    p = sub.add_parser('run', help='Run one prepared case under one of the paper conditions')
    p.add_argument('case'); p.add_argument('--package', choices=PACKAGE_PROMPTS, default='ambig')
    p.add_argument('--scenario', choices=['A', 'B'], help='Answer card for the simulated user (default: A for Ambiguous)')
    p.add_argument('--condition', choices=CONDITIONS, default='none',
                   help='none = ordinary instructions; generic / evaluation = the two clarification invitations')
    p.add_argument('--mode', choices=['check', 'dry-run', 'run'], default='dry-run')
    p.add_argument('--model');
    p.add_argument('--work-dir', type=Path, default=DEFAULT_WORK); p.add_argument('--package-dir', type=Path)
    p.add_argument('--runs-root', type=Path); p.add_argument('--workspace-root', type=Path)
    mode = p.add_mutually_exclusive_group(); mode.add_argument('--execute', action='store_true'); mode.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.command == 'list':
        for c in read_cases(): print(f"{c['case_number']:03d}\t{c['name']}\t{c['source_id']}")
    elif args.command == 'show': print(json.dumps(get_case(args.case), indent=2, ensure_ascii=False))
    elif args.command == 'download': download(args)
    elif args.command == 'doctor': doctor(args)
    elif args.command == 'fetch': fetch(args)
    elif args.command == 'verify': verify(args)
    elif args.command == 'reconstruct': reconstruct(args)
    elif args.command == 'prepare': prepare(args)
    elif args.command == 'prompt': prompt(args)
    elif args.command == 'run': run(args)


if __name__ == '__main__':
    main()
