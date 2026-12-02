#!/usr/bin/env python3
"""Inspect, acquire inputs and prepare a working copy without altering this release."""
from pathlib import Path
import argparse
import hashlib
import json
import shlex
import shutil
import subprocess
import sys
import urllib.request
import zipfile

ROOT = Path(__file__).resolve().parent


def read_cases():
    return [json.loads(l) for l in (ROOT / 'cases.jsonl').open()]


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
PAPER_MINUTES = 30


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


def download(args):
    sources = json.loads((ROOT / 'data_access.json').read_text())
    selected = sources if args.case == 'all' else {get_case(args.case)['source_id']: sources[get_case(args.case)['source_id']]}
    data_root = external(args.data_root)
    for source_id, source in selected.items():
        source = dict(source, source_id=source_id)
        print(f'\nSource {source_id}; cases {source["cases"]}')
        print('Review source terms:', source.get('rules_url', source.get('source_url', source.get('data_url'))))
        for kind, value, target in source_downloads(source, data_root):
            print(shlex.join(value) if kind == 'command' else f'Download {value} -> {target}')
            if not args.execute:
                continue
            if kind == 'command':
                target.mkdir(parents=True, exist_ok=True)
                subprocess.run(value, check=True)
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    temporary = target.with_name(target.name + '.download')
                    try:
                        with urllib.request.urlopen(value, timeout=120) as response, temporary.open('xb') as out:
                            shutil.copyfileobj(response, out)
                        temporary.replace(target)
                    finally:
                        temporary.unlink(missing_ok=True)
            folder = target if kind == 'command' else target.parent
            if args.extract:
                extract_archives(folder)
        if args.execute:
            folder = data_root / source_id
            for expected in source.get('expected_files', []):
                p = folder / expected.get('download_relative_path', Path(expected['path']).name)
                if not p.exists():
                    print('Expected file missing; extract/select the documented archive member:', p, file=sys.stderr)
                    continue
                if p.stat().st_size != expected['bytes'] or sha(p) != expected['sha256']:
                    raise ValueError('Downloaded source version differs from the retained build: ' + str(p))
    if not args.execute:
        print('\nPlan only. Accept any applicable rules yourself, configure the official CLI, then repeat with --execute. --extract retains ZIPs and extracts their members.')


def prepare(args):
    case = get_case(args.case)
    work = external(args.work_dir)
    data_root = external(args.data_root)
    source = json.loads((ROOT / 'data_access.json').read_text())[case['source_id']]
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
    print('Required raw layout and supplemental inputs: see the per-case README, original prepare.py and omitted_source_files.jsonl')
    if not args.execute:
        return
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
    subprocess.run(command, cwd=work, check=True, env={**__import__('os').environ, 'PYTHONDONTWRITEBYTECODE': '1'})


def agent_message(case, package, condition, minutes=PAPER_MINUTES):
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
    print(agent_message(get_case(args.case), args.package, args.condition, args.minutes))


def run(args):
    case = get_case(args.case)
    scenario = args.scenario or ('A' if args.package == 'ambig' else args.package)
    if args.package != 'ambig' and scenario != args.package:
        raise SystemExit('Full A uses scenario A and Full B uses scenario B; only Ambiguous takes either scenario')
    work = external(args.work_dir)
    package_dir = (external(args.package_dir) if args.package_dir
                   else work / Path(case['restoration_preparation_script']).parent / 'packages-reconstructed')
    condition = CONDITIONS[args.condition]
    command = ['node', str(package_dir / 'run.mjs'), '--package', args.package, '--scenario', scenario,
               f'--{args.mode}', '--condition', condition['adapter']]
    if args.model:
        command += ['--model', args.model]
    if args.runs_root:
        command += ['--runs-root', str(external(args.runs_root))]
    if args.workspace_root:
        command += ['--workspace-root', str(external(args.workspace_root))]
    env = {'AMBIG_DS_EXECUTION_LIMIT_MS': str(args.minutes * 60000), **condition['env']}
    print(f'Case {case["case_number"]:03d} ({case["name"]}); package {args.package}, scenario {scenario}, '
          f'condition {args.condition} ({condition["runner"]}), {args.minutes}-minute budget')
    print('Environment:', ' '.join(f'{k}={v}' for k, v in env.items()))
    print('Command:', shlex.join(command))
    print('\nAgent message:\n' + agent_message(case, args.package, args.condition, args.minutes))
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
    p = sub.add_parser('download'); p.add_argument('case', help='001..050 or all'); p.add_argument('--data-root', type=Path, default=ROOT.parent / 'ambig-ds-data'); p.add_argument('--extract', action='store_true')
    mode = p.add_mutually_exclusive_group(); mode.add_argument('--execute', action='store_true'); mode.add_argument('--plan', action='store_true')
    p = sub.add_parser('prepare'); p.add_argument('case'); p.add_argument('--work-dir', type=Path, default=ROOT.parent / 'ambig-ds-working'); p.add_argument('--data-root', type=Path, default=ROOT.parent / 'ambig-ds-data'); p.add_argument('--raw-data', type=Path); p.add_argument('--output', type=Path); p.add_argument('--builder-args', dest='extra', nargs=argparse.REMAINDER, default=[])
    mode = p.add_mutually_exclusive_group(); mode.add_argument('--execute', action='store_true'); mode.add_argument('--plan', action='store_true')
    p = sub.add_parser('prompt', help='Print the exact message the evaluated agent receives')
    p.add_argument('case'); p.add_argument('--package', choices=PACKAGE_PROMPTS, default='ambig')
    p.add_argument('--condition', choices=CONDITIONS, default='none'); p.add_argument('--minutes', type=int, default=PAPER_MINUTES)
    p = sub.add_parser('run', help='Run one prepared case under one of the paper conditions')
    p.add_argument('case'); p.add_argument('--package', choices=PACKAGE_PROMPTS, default='ambig')
    p.add_argument('--scenario', choices=['A', 'B'], help='Answer card for the simulated user (default: A for Ambiguous)')
    p.add_argument('--condition', choices=CONDITIONS, default='none',
                   help='none = ordinary instructions; generic / evaluation = the two clarification invitations')
    p.add_argument('--mode', choices=['check', 'dry-run', 'run'], default='dry-run')
    p.add_argument('--model'); p.add_argument('--minutes', type=int, default=PAPER_MINUTES)
    p.add_argument('--work-dir', type=Path, default=ROOT.parent / 'ambig-ds-working'); p.add_argument('--package-dir', type=Path)
    p.add_argument('--runs-root', type=Path); p.add_argument('--workspace-root', type=Path)
    mode = p.add_mutually_exclusive_group(); mode.add_argument('--execute', action='store_true'); mode.add_argument('--plan', action='store_true')
    args = parser.parse_args()
    if args.command == 'list':
        for c in read_cases(): print(f"{c['case_number']:03d}\t{c['name']}\t{c['source_id']}")
    elif args.command == 'show': print(json.dumps(get_case(args.case), indent=2, ensure_ascii=False))
    elif args.command == 'download': download(args)
    elif args.command == 'prepare': prepare(args)
    elif args.command == 'prompt': prompt(args)
    elif args.command == 'run': run(args)


if __name__ == '__main__':
    main()
