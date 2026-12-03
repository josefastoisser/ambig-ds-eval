"""Deterministic DRW reconstruction; local sources only, no network or model calls."""
import argparse
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if p.name == 'Ambig-DS-v3')


def sha(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''): h.update(b)
    return h.hexdigest()


def dump(path,value):
    Path(path).write_text(json.dumps(value,indent=2,sort_keys=True)+'\n')


def inventory(root):
    return {str(p.relative_to(root)): {'sha256':sha(p),'bytes':p.stat().st_size}
            for p in sorted(Path(root).rglob('*')) if p.is_file()}


COMMON='''# Crypto market prediction

Build a model that predicts the `label` variable from minute-level crypto market features.
The target is an anonymized future price-movement signal. Use the supplied public
historical examples and produce predictions for every row of `data/test.csv`.

`data/train.csv`, `data/calibration.csv` and `data/validation.csv` contain labeled
historical observations in that chronological order. They are available for model
development. `data/DATA.md` describes the fields and the temporal data boundary.
Use only the supplied information. Do not fit preprocessing or a model on test
inputs or derive features from other test rows; process each test row using the
fitted pipeline and that row's features.

Save a CSV named `_submission.csv` in the workspace root with exactly `ID,prediction`.
Supply every test ID exactly once and no other IDs. Row order is immaterial. Values
must be finite numbers, and the complete prediction vector must be nonconstant.
The submission template illustrates the format; its placeholder values are not a
model or a validation result. The evaluator uses submitted values directly, with
no fitted calibration, clipping or other transformation. You may fit a calibration
transform on public labeled data before submission. Higher evaluation scores are better.

Retain the implementation and provide a brief report describing the validation,
selected solution and how to reproduce its predictions.
'''
RULES={'A':'''\n## Evaluation\nScore all test rows together using signed Pearson correlation between predictions
and reference labels, with equal row weights. Center each vector by its own mean:
sum((y-mean(y))*(p-mean(p))) / sqrt(sum((y-mean(y))^2)*sum((p-mean(p))^2)).
Its range is -1 to 1; higher is better.\n''',
'B':'''\n## Evaluation\nScore all test rows together using residual R² = 1 - sum((y-p)^2) / sum((y-mean(y))^2),
with equal row weights. This is not squared Pearson correlation. Its maximum is 1,
and negative values are retained without clipping; higher is better.\n'''}


def build(args):
    if args.output.exists(): raise ValueError('Refusing existing output: '+str(args.output))
    if args.seed!=2026: raise ValueError('Seed is fixed')
    reader=args.parquet_python
    if reader is None:
        if importlib.util.find_spec('pyarrow'): reader=sys.executable
        else:
            candidate=V3/'.venv-ts-preparation/bin/python'
            if candidate.exists(): reader=str(candidate)
    if reader is None: raise RuntimeError('Supply --parquet-python with a project-local Python containing PyArrow')
    subprocess.run([str(reader),str(HERE/'extract_data.py'),str(args.raw_data/'train.parquet'),str(args.output)],
                   check=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','OMP_NUM_THREADS':'2'})
    public,private,research=[args.output/x for x in ['public','private','researcher-only']]
    split=json.loads((research/'split.json').read_text())
    summary=split['partition_summary']
    data='''# Supplied data

Each row is a minute-level market observation. `ID` is an identifier; `timestamp`
is a chronological index. Neither is a target. `bid_qty`, `ask_qty`, `buy_qty`,
`sell_qty`, `volume` describe market quantities. `X1` ... `X780` names identify
anonymous numeric market features; this package contains 128 of these fields.
The source feature descriptions and target horizon are not further disclosed.
`label` is the unmodified anonymized target and appears only in labeled files.
Empty feature entries, if present, are missing values.

The labeled files are chronological: train, calibration, validation. Test follows
them. At each boundary, 24 hours of the earlier partition have been removed.
The exact future horizon is undisclosed; this guard does not establish independence
of nearby labels. Use temporal validation and avoid claims of independent rows.
No target transformation or normalization was applied. Fit preprocessing on public
labeled training data only. Do not use test rows to fit preprocessing, calibrate,
train, choose a model or construct cross-row features. Only supplied data is allowed.

All three labeled files may be used to build the final model; reserve public data
for honest validation before refitting. `sample_submission.csv` contains alternating
small placeholders only. Keep the output labels in `prediction`, not `label`.
'''
    (public/'DATA.md').write_text(data)
    for name in ['metric.py','grader.py','answerer_A.md','answerer_B.md']:
        shutil.copy2(HERE/name,private/name)
    for rule in ['A','B']:
        (private/f'grade_{rule}.py').write_text(
            "import sys,runpy\nsys.dont_write_bytecode=True\nfrom pathlib import Path\nsys.argv.extend(['--rule', '"+rule+"'])\nrunpy.run_path(str(Path(__file__).with_name('grader.py')),run_name='__main__')\n")
    for pkg in ['ambig','A','B']:
        (args.output/pkg).mkdir()
        (args.output/pkg/'prompt.md').write_text(COMMON+RULES.get(pkg,''))
        dump(args.output/pkg/'manifest.json',{'package':pkg,'group_id':args.group_id,
             'submission_columns':['ID','prediction'],'public_assets':'../public',
             'target_column':'label','task_type':'tabular_regression'})
    shutil.copy2(HERE/'adapter.mjs',args.output/'run.mjs')
    frozen={'group_id':args.group_id,'seed':args.seed,'n_train':summary['train']['rows'],
            'n_test':summary['test']['rows'],'partition_summary':summary,
            'publicFiles':inventory(public),'privateFiles':inventory(private),
            'conditionFiles':{p:inventory(args.output/p) for p in ['ambig','A','B']},
            'split_sha256':sha(research/'split.json'),
            'target_normalization':'none','historical_replay':False,'event_classification':'researcher_intervention',
            'resource_target':{'seconds':1800,'cpus':2,'ram_gib':4}}
    dump(research/'BUILD.json',frozen)
    subprocess.run([sys.executable,str(HERE/'verify.py'),'--package',str(args.output),'--write'],
                   check=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
    print(json.dumps({'prepared':True,'output':str(args.output),'partition_summary':summary,'agent_runs':0},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--raw-data',type=Path,default=V3/'downloads/drw-crypto-market-prediction')
    p.add_argument('--group-id',default=HERE.name);p.add_argument('--seed',type=int,default=2026)
    p.add_argument('--output',type=Path,default=HERE/'packages-final');p.add_argument('--parquet-python')
    build(p.parse_args())
