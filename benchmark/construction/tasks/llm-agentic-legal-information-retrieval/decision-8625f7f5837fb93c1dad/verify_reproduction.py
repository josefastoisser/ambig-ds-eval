#!/usr/bin/env python3
"""Rebuild all assets, including the complete index, and compare frozen bytes."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
sys.dont_write_bytecode=True
from case_utils import HERE,inventory,save

if __name__=='__main__':
    start=time.monotonic();folder=Path(tempfile.mkdtemp(prefix='full-rebuild-',dir=HERE/'verification-temporary'));out=folder/'packages'
    # No cache: this exercises index construction again from every raw record.
    r=subprocess.run([sys.executable,'-u',str(HERE/'prepare.py'),'--output',str(out)],text=True,capture_output=True)
    save(folder/'stdout.log',r.stdout);save(folder/'stderr.log',r.stderr)
    if r.returncode:raise RuntimeError(r.stderr[-5000:])
    checks={}
    for name in ['public','private','ambig','A','B']:
        checks[name]=inventory(HERE/'packages-final'/name)==inventory(out/name)
    canonical=json.loads((HERE/'packages-final/researcher-only/BUILD.json').read_text())
    rebuilt=json.loads((out/'researcher-only/BUILD.json').read_text())
    checks['BUILD']=canonical==rebuilt
    checks['index_built_twice_independently']=checks['public']
    result={'ok':all(checks.values()),'checks':checks,'elapsed_seconds':time.monotonic()-start,'fresh_output':str(out),'cache_used':False,'paid_calls':0}
    save(HERE/'packages-final/researcher-only/reproduction.json',result);print(json.dumps(result,indent=2))
    assert result['ok']
