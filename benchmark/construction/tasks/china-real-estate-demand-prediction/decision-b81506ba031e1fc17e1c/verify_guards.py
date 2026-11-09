#!/usr/bin/env python3
"""Refusal tests in disposable case-local fixtures; originals are never mutated."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from contextlib import nullcontext

sys.dont_write_bytecode = True
from case_utils import HERE, V3, RUN, save, inventory


def main():
    original = inventory(HERE/'packages-final/public')
    lock = json.loads((HERE/'construction.lock.json').read_text())
    temp = HERE/'verification-temporary'
    temp.mkdir(exist_ok=True)
    reports = []
    # Keep disposable fixtures until the report is persisted. Cleanup is a
    # separate optional action, never a condition for a completed check.
    with nullcontext(tempfile.mkdtemp(prefix='guards-', dir=temp)) as d:
        base = Path(d)
        pair = base/'pair'
        for name in ['construction.lock.json', *lock['materials']]:
            target = pair/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(HERE/name, target)
        screening = base/'screening'
        for name in lock['screening']:
            target = screening/name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(V3/'RQ1/results'/RUN/name, target)
        def refused(name, extra=None, output=None, contains=None):
            command = [sys.executable, '-B', str(pair/'prepare.py'), '--screening-run', str(screening),
                       '--output', str(output or base/'unused-output'), *(extra or [])]
            r = subprocess.run(command, capture_output=True, text=True)
            assert r.returncode != 0, name+' did not refuse'
            if contains:
                assert contains in r.stderr, (name, r.stderr)
            reports.append({'test': name, 'refused': True, 'diagnostic': r.stderr.strip().splitlines()[-1]})
        refused('wrong_seed', ['--seed', '1'], contains='seed are fixed')
        refused('wrong_group', ['--group-id', 'wrong'], contains='seed are fixed')
        existing = base/'existing'
        existing.mkdir()
        refused('existing_output', output=existing, contains='Refusing existing output')
        refused('missing_raw_archive', ['--raw-data', str(base/'missing.zip')], contains='FileNotFoundError')
        corrupt = base/'bad.zip'
        corrupt.write_bytes(b'not a zip')
        refused('changed_raw_archive', ['--raw-data', str(corrupt)], contains='Changed/missing frozen input')
        source = pair/'grader.py'
        data = source.read_bytes()
        source.write_bytes(data+b'\n# unreviewed change\n')
        refused('changed_grading_source', contains='Changed reviewed construction')
        source.write_bytes(data)
        for key in ['PREPARATION.md', 'preparation_spec.json', 'preparation-inputs/split.json']:
            p = pair/key
            data = p.read_bytes(); p.write_bytes(data+b'\n')
            refused('changed_'+key, contains='Changed reviewed construction')
            p.write_bytes(data)
        key = next(k for k in lock['screening'] if '/evidence/' in k)
        p = screening/key
        data = p.read_bytes(); p.write_bytes(data+b'\n')
        refused('changed_screening_evidence', contains='Changed screening evidence')
        p.write_bytes(data)
        # The generated runner checks every approved asset before a dry-run.
        packaged = base/'packages'
        shutil.copytree(HERE/'packages-final', packaged,
                        ignore=shutil.ignore_patterns('runner-checks', 'consequences.json'))
        for key in ['public/test.csv', 'private/test_answer.csv', 'private/answerer_A.md', 'B/prompt.md', 'A/manifest.json']:
            p = packaged/key
            data = p.read_bytes(); p.write_bytes(data+b'\n')
            r = subprocess.run(['node', str(packaged/'run.mjs'), '--package', 'ambig', '--dry-run'], capture_output=True, text=True)
            assert r.returncode != 0 and 'Changed asset' in r.stderr, (key, r.stderr)
            reports.append({'test': 'runner_tamper_'+key, 'refused': True})
            p.write_bytes(data)
    assert inventory(HERE/'packages-final/public') == original
    report = {'ok': True, 'originals_unchanged': True, 'checks': reports}
    save(HERE/'verification/guard-checks.json', report)
    print(json.dumps({'ok': True, 'refusals_verified': len(reports)}))


if __name__ == '__main__':
    main()
