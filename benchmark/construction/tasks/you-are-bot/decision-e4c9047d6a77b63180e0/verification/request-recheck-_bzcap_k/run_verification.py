#!/usr/bin/env python3
"""Rerun frozen verification scripts, preserving their earlier reports."""
import json
from pathlib import Path
import runpy
import sys
from unittest.mock import patch

sys.dont_write_bytecode = True
OUT = Path(__file__).resolve().parent
CASE = OUT.parent.parent
sys.path.insert(0, str(CASE))
import case_utils

original_save = case_utils.save
redirects = {
    CASE / 'verification/package-verification.json': OUT / 'package-verification.json',
    CASE / 'verification/guard-checks.json': OUT / 'guard-checks.json',
}

def report_save(path, value):
    return original_save(redirects.get(Path(path), Path(path)), value)

mode = sys.argv[1]
assert mode in ('packages', 'guards')
script = 'verify.py' if mode == 'packages' else 'verify_guards.py'
sys.argv = [str(CASE / script)]
if mode == 'packages':
    sys.argv += ['--root', str(OUT / 'fresh-build'), '--reproduce']
with patch.object(case_utils, 'save', report_save):
    runpy.run_path(str(CASE / script), run_name='__main__')
