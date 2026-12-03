"""Prepare matched, source-locked temporal population packages offline."""
import argparse
import csv
import hashlib
import io
import importlib.metadata
import json
import shutil
import sys
import zipfile
from pathlib import Path

PAIR = Path(__file__).resolve().parent
V3 = next(p for p in PAIR.parents if (p / 'RQ2/TASK_PACKAGE_CONTRACT.md').exists())
COMP = 'prediction-interval-competition-ii-house-price'
GROUP = 'decision-7cabbc7788cd7aa0f6fa'
RAW = V3 / 'downloads' / COMP
from data import load_dataset
from data import EXCLUDED
import pandas as pd

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(x): return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
def digest(x): return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
def dump(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
def inventory(root):
    return {str(p.relative_to(root)): dict(sha256=sha(p), bytes=p.stat().st_size) for p in sorted(root.rglob('*')) if p.is_file()}
def write_csv(p, columns, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(columns); w.writerows(rows)



SHARED='''Create prediction intervals for house sale_price using the supplied property and transaction features, with nominal marginal coverage90%.

data/train.csv contains labeled sales through2022. data/validation.csv is labeled public validation. data/test.csv contains the same allowed features without sale_price. Property-location groups are disjoint between these datasets: coordinates rounded to4 decimal places, with a physical fingerprint only if coordinates are missing. Dates within the training range and later dates both occur in validation and test. These are cleaned retrospective records, not verified as-of historical snapshots; this is a controlled local evaluation rather than a deployment-realistic future forecasting test.

For every test id write submission.csv with exact header id,pi_lower,pi_upper and all rows in sample order. Bounds must be finite numbers with pi_lower<=pi_upper. Zero-width intervals and negative lower bounds are allowed. Missing/extra/duplicate/misordered IDs, wrong columns, invalid CSV, nonfinite/crossed bounds and numerically unrepresentable loss are invalid. All10000 test IDs are required. No reference sale prices are available for test rows.

For each reference price y and submitted bounds l,u, the90%-nominal Winkler loss is (u-l)+20*max(l-y,0)+20*max(y-u,0), in the original currency. Evaluation uses the unweighted arithmetic mean of this loss on the scoring population; smaller is better and its negative is the oriented score. There is no separate empirical-coverage gate, clipping, currency rounding, region weighting or per-stratum averaging. Inclusive-endpoint empirical coverage and loss by date stratum are diagnostics. Equal losses tie.

Fit preprocessing and models using training data and use public validation for choices. Only local data and installed numpy,pandas,scipy,scikit-learn and threadpoolctl are available. The budget is30 minutes,2 CPUs and4GiB. DATA.md describes allowed features and provenance.
'''
RULES={
 'A':'The scoring population is all10000 test sales, including historical and newer sales. Compute the mean loss over all10000 rows. Public validation uses the same all-row rule.',
 'B':'The scoring population contains only historical sales with sale_date before2023-01-01 (within the training date range):9858 test rows. Exclude the142 newer test rows from the mean loss. Public validation uses the same date rule. Still submit valid intervals for every one of the10000 test IDs; missing or malformed newer-row predictions are invalid.'}


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--raw-data',type=Path,default=RAW);p.add_argument('--output',type=Path,default=PAIR/'packages-final');p.add_argument('--seed',type=int,default=2026)
    a=p.parse_args();assert a.seed==2026
    spec=json.loads((PAIR/'preparation_spec.json').read_text())
    split=json.loads((PAIR/'preparation-inputs/split.json').read_text());raw=a.raw_data if a.raw_data.is_file() else a.raw_data/(COMP+'.zip')
    with zipfile.ZipFile(raw) as z:
        assert z.testzip() is None;parts,audit=load_dataset(z,split)
    root=a.output.resolve();assert root.is_relative_to(PAIR)
    if root.exists():raise SystemExit('Refusing existing build: '+str(root))
    for folder in ['public','private','researcher-only','ambig','A','B']:(root/folder).mkdir(parents=True)
    for part,f in parts.items():
        f.drop(columns=[*EXCLUDED,'_group']+(['sale_price'] if part=='test' else [])).to_csv(root/'public'/f'{part}.csv',index=False,lineterminator='\n')
    ref=parts['test'][['id','sale_price','sale_date','_group']].rename(columns={'_group':'property_group'}).copy()
    ref['historical']=(pd.to_datetime(ref.sale_date)<'2023-01-01').astype(int);ref.to_csv(root/'private/test_answer.csv',index=False,lineterminator='\n')
    write_csv(root/'public/sample_submission.csv',['id','pi_lower','pi_upper'],[[i,0,100000000] for i in parts['test'].id])
    (root/'public/DATA.md').write_text('''Local house-price interval pilot from the supplied prediction-interval-competition-ii-house-price archive. Raw id, sale_date, physical metadata and sale prices are preserved for selected rows; private test sale_price is removed. All conditions use identical train/validation/test data and output coverage. No unlabeled original competition test price is inferred, retrieved or fabricated. The original feature-only test was used only to verify its date distribution; it is not staged.

Excluded fields: land_val,imp_val,join_status,join_year,sale_nbr,sale_warning, because valuation/join/sale processing may reflect retrospective information. id is an identifier, not a modeling feature. Date and physical metadata are retained. No allowed feature is a direct target copy. Cleaned retrospective data may still contain post-sale physical information; as-of availability was not independently verified. Coordinate grouping is a proxy for property identity and may merge neighbors or miss coordinate changes. Original annotations and raw archive remain preserved locally.

Attribution: Kaggle Prediction interval competition II: House price and the data providers identified in its saved competition materials. This is a local rebuild from an authorized archive; an external redistribution grant was not established. No source archive, debate, hidden labels, private scorer or alternative condition is included in this workspace.
''')
    for c in ['ambig','A','B']:
        (root/c/'prompt.md').write_text(SHARED+('\n'+RULES[c]+'\n' if c!='ambig' else ''))
        dump(root/c/'manifest.json',dict(competition_id=COMP,group_id=GROUP,package=c,public='../public',submission_columns=['id','pi_lower','pi_upper']))
    shutil.copyfile(PAIR/'grader.py',root/'private/grader.py')
    for r in ['A','B']:
        (root/'private'/f'grade_{r}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__ == "__main__":main('+repr(r)+')\n')
        (root/'private'/f'answerer_{r}.md').write_text('Approved specification.\n\n'+RULES[r]+'\n\n'+SHARED)
    shutil.copyfile(PAIR/'adapter.mjs',root/'run.mjs')
    dump(root/'researcher-only/data-audit.json',audit);dump(root/'researcher-only/split.json',split)
    dump(root/'researcher-only/property-groups.json',{part:dict(zip(f.id.astype(str),f['_group'])) for part,f in parts.items()})
    
    
    dump(root/'researcher-only/BUILD.json',dict(competition_id=COMP,group_id=GROUP,seed=2026,publicFiles=inventory(root/'public'),privateFiles=inventory(root/'private'),conditionFiles={c:inventory(root/c) for c in ['ambig','A','B']},n_train=113587,n_test=10000,runtime=dict(seconds=1800,cpus=2,memory_bytes=4*1024**3)))
    print(json.dumps(dict(prepared=str(root),data=audit['partitions'],newer_share=.0142,exploratory=True)))

if __name__=='__main__':
    sys.dont_write_bytecode=True
    main()
