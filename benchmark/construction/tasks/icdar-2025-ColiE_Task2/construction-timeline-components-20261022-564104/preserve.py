"""Read-only proof that every prior ICDAR source/build/result file is unchanged."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from common import HERE,inventory,read,save

if __name__=='__main__':
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',type=Path,default=HERE/'preservation-after.json');a=p.parse_args()
 if a.output.exists() or not a.output.resolve().is_relative_to(HERE):raise ValueError('Fresh new-construction report required')
 old=HERE.parent/'decision-b18f6528b32217acd6aa'
 expected=read(HERE/'preservation-before.json');actual=inventory(old)
 if actual!=expected:raise ValueError('Original folder changed; do not claim preservation')
 report={'ok':True,'original_folder':str(old),'files':len(actual),'bytes':sum(r['bytes'] for r in actual.values()),
         'all_prior_source_build_and_result_bytes_unchanged':True,'same_file_inventory':True,
         'inventory_sha256':hashlib.sha256(json.dumps(actual,sort_keys=True,separators=(',',':')).encode()).hexdigest()}
 save(a.output,report);print(json.dumps(report,indent=2))
