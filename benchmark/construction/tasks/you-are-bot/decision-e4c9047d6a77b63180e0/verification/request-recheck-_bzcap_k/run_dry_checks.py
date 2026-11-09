#!/usr/bin/env python3
"""Exercise four native dry-run plans from an unrelated working directory."""
import json
from pathlib import Path
import subprocess
ROOT = Path(__file__).resolve().parent
reports = []
for package, scenario in [('ambig','A'),('ambig','B'),('A','A'),('B','B')]:
    command = ['node', str(ROOT/'fresh-build/run.mjs'), '--package', package, '--scenario', scenario,
               '--dry-run', '--runs-root', str(ROOT/'dry-runs'/f'{package}-{scenario}'),
               '--workspace-root', str(ROOT/'dry-workspaces')]
    completed = subprocess.run(command, cwd='/private/tmp', capture_output=True, text=True, timeout=120)
    (ROOT/f'dry-run-{package}-{scenario}.jsonl').write_text(completed.stdout)
    (ROOT/f'dry-run-{package}-{scenario}.stderr.txt').write_text(completed.stderr)
    assert completed.returncode == 0, completed.stderr
    decoder = json.JSONDecoder()
    plan, end = decoder.raw_decode(completed.stdout)
    result = json.loads(completed.stdout[end:])
    assert plan['mode'] == result['nativeMode'] == 'dry-run'
    assert result['package'] == package and result['scenario'] == scenario
    assert result['modelCalls'] == 0
    assert plan['plan']['settings']['executionLimitMs'] == 1800000
    assert plan['plan']['settings']['cpus'] == '2' and plan['plan']['settings']['memory'] == '4g'
    assert plan['cells'][0]['taskVariant'] == ('Ambiguous' if package == 'ambig' else 'Full')
    reports.append({'package':package,'scenario':scenario,'command':command,'arbitrary_cwd':'/private/tmp',
                    'native_variant':plan['cells'][0]['taskVariant'],'budget_matched':True,'model_calls':0})
(ROOT/'dry-run-checks.json').write_text(json.dumps({'ok':True,'reports':reports},indent=2)+'\n')
print(json.dumps({'ok':True,'dry_run_cells':len(reports),'model_calls':0}))
