"""Matched instruction/card/grader drafts, explicitly NOT a runnable corpus package."""
import argparse
from pathlib import Path
import shutil
import sys
sys.dont_write_bytecode=True
from common import *

COMMON='''Identify the What, Who, When, Where, Why and How content in each Spanish news text in data/test.csv. Use the supplied labeled data/train.csv and public data/validation.csv. Preserve each text exactly. Use only the supplied local data and explicitly available local model assets. Save your implementation files.

Write _submission.csv in UTF-8, with exactly ID,TEXT,TAGS. Include every test ID exactly once, in any row order, with TEXT exactly equal to its original decoded Unicode text, including whitespace and newlines. TAGS is a strict JSON array of objects with exactly integer start, integer end and tag. Labels are case-sensitive What, Who, When, Where, Why, How. An empty array is permitted for an article. Missing, extra or duplicate IDs, extra columns, executable/Python expressions, invalid labels, booleans as offsets, duplicate typed spans and out-of-text spans are invalid. Preserve Unicode without normalization or case folding. Every reference and prediction has equal weight within pooled span counts. Maximize the evaluation score.
'''

def convention_text(p):
 end='exclusive (0 <= start < end <= len(TEXT))' if p['end_convention']=='exclusive' else 'inclusive (0 <= start <= end < len(TEXT))'
 overlap='a strictly positive character intersection' if p['overlap']=='positive_intersection' else 'inclusive endpoint contact, including touching endpoints'
 return f'''\nOffsets count Unicode code points, not UTF-8 bytes or UTF-16 units; end is {end}. No offset or text repair is applied. Sort spans by start, end, then label order What, Who, When, Where, Why, How. First match all exact same-type boundary pairs one-to-one. Then visit remaining predictions in sorted order and pair each to the first remaining same-type reference having {overlap}. Never reuse a reference or prediction; wrong-type pairs remain unmatched and consume neither side. The same assignment is used for both counting and scoring. Identical typed duplicates are rejected on either side, with reference issues blocking evaluation. Score is pooled across all articles rather than averaged per article or type; when both pooled span counts are zero the score is 0.\n'''

RULES={'A':'Let C be exact matches, P same-type partial matches, N_pred the total predicted spans and N_gold the total reference spans. Score = 2 * (C + 0.5 * P) / (N_pred + N_gold). Exact-match credit is 1 and partial-overlap credit is 0.5. Maximize.\n',
 'B':'Let C be exact matches, P same-type partial matches, N_pred the total predicted spans and N_gold the total reference spans. Score = 2 * (C + 0 * P) / (N_pred + N_gold). Exact-match credit is 1 and partial-overlap credit is 0. Maximize.\n'}

def materialize(out):
 out=Path(out).resolve()
 if out.exists() or not out.is_relative_to(HERE) or out.name=='packages-final':raise ValueError('Require fresh case-local draft directory')
 verify_sources();p=read(HERE/'scoring-profile.provisional.json');common=COMMON+convention_text(p);out.mkdir(parents=True)
 for package in ('ambig','A','B'):
  (out/package).mkdir();(out/package/'prompt.md').write_text(common+('\n'+RULES[package] if package!='ambig' else ''))
 (out/'private').mkdir()
 for rule in ('A','B'):
  (out/'private'/f'answerer_{rule}.md').write_text('Approved specification for relevant questions. Do not volunteer scoring details in unrelated answers.\n\n'+common+'\n'+RULES[rule])
  (out/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(rule)+')\n')
 shutil.copyfile(HERE/'grader.py',out/'private/grader.py');shutil.copyfile(HERE/'scoring-profile.provisional.json',out/'private/scoring-profile.provisional.json')
 save(out/'STATUS.json',{'artifact_type':'instruction_card_and_math_grader_drafts_only','prepared':False,'contains_corpus_or_reference':False,'scoring_semantics':'PROVISIONAL; not reconciled with missing organizer source; never a ready evaluator','gate':scientific_gate(),'native_runner_ready':False})
if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--output',required=True);materialize(parser.parse_args().output)
