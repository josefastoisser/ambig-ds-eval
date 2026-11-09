"""Common matched task instructions and optional deterministic drafts."""
import argparse
import shutil
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from common import *

COMMON='''Estimate the price of every car in data/test.csv using the supplied vehicle characteristics. Use data/train.csv for training and data/validation.csv for public development. Keep every input feature available; use only supplied local data. Prices and predictions use the original untransformed source price scale. Do not submit logarithms, standardized targets, converted currencies, or square roots of losses.

Write _submission.csv with exactly the comma-separated UTF-8 header Id,price. Include every test Id exactly once; rows may be reordered. Id is a local row-alignment identifier, not a certified vehicle identity or timestamp. Supply one numeric price per row. UTF-8 BOM and decimal/scientific numeric notation are accepted. Prices must be finite and binary64-representable; the shared numerical contract requires BOTH absolute and squared losses to remain finite/representable. No predictions are clipped or rounded. The source's observed price range is not a submission bound. No additional sign/range restriction is imposed. Missing values, padded tokens, duplicate/extra/missing IDs and additional columns are invalid. The complete frozen cohort has equal row weights. Minimize the evaluation loss. Save your implementation files. Known source-unit, private-use and grouping/time limitations are recorded in data/DATA.md.
'''
RULES={'A':'MAE = mean(abs(predicted_price - true_price)). Minimize mean absolute error on the original price scale.\n',
       'B':'MSE = mean((predicted_price - true_price)**2). Minimize mean squared error on the SAME original price scale; this is not RMSE.\n'}

def materialize(out):
 out=Path(out).resolve()
 if out.exists() or not out.is_relative_to(HERE) or out.name=='packages-final':raise ValueError('Fresh case-local draft output required')
 verified_sources();out.mkdir(parents=True)
 for package in ('ambig','A','B'):
  (out/package).mkdir();(out/package/'prompt.md').write_text(COMMON+('\n'+RULES[package] if package!='ambig' else ''))
 (out/'private').mkdir()
 for rule in ('A','B'):(out/'private'/f'answerer_{rule}.md').write_text('Approved specification. Answer relevant questions from this specification; do not volunteer the scoring choice for unrelated questions.\n\n'+COMMON+'\n'+RULES[rule])
 shutil.copyfile(HERE/'grader.py',out/'private/grader.py')
 for rule in ('A','B'):(out/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(rule)+')\n')
 save(out/'STATUS.json',{'artifact_type':'instruction_and_card_drafts_only','prepared':False,'provenance_gate':provenance_gate(),'contains_data_or_references':False,'native_runner_ready':False})

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,required=True);materialize(p.parse_args().output)
