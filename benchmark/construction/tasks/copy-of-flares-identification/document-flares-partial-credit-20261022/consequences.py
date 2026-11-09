"""Gated genuine-extractor study. No fake extractor/witness substitutes for assets.
The candidate-bank protocol is retained independently of missing data/scorer.
A later scientifically reviewed version must freeze executable strong models and
all local checkpoint/decoder hashes before any model evaluation is admitted.
"""
import argparse
import json
import sys
sys.dont_write_bytecode=True
from common import *


def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('phase',choices=['select','evaluate']);parser.add_argument('--output',required=True);a=parser.parse_args()
 out=Path(a.output).resolve()
 if out.exists() or not out.is_relative_to(HERE):raise ValueError('Fresh case-local output required')
 verify_sources();gate=scientific_gate()
 if not gate['ready']:
  print(json.dumps({'status':gate['status'],'models_fit':0,'real_predictions_created':False,'validation_selection_executed':False,'heldout_labels_evaluated':False,'output_created':False,'criterion3_established':False,'blockers':gate['missing']}));return 2
 # Never silently replace the required strong offline bank with a trivial extractor.
 print(json.dumps({'status':'BLOCKED_EXECUTABLE_STRONG_BANK_NOT_FROZEN','models_fit':0,'output_created':False,'criterion3_established':False,
  'blockers':['Freeze exact permitted local Spanish model assets, executable extractor/decoder bank and measured competent runtime','Independently validate token/character/raw-offset mapping without reference repair, then preserve this blocked revision and implement a reviewed study version'],
  'protocol':'candidate-bank.json','phase_requested':a.phase}));return 2
if __name__=='__main__':sys.exit(main())
