import sys,runpy
sys.dont_write_bytecode=True
from pathlib import Path
sys.argv.extend(['--rule', 'A'])
runpy.run_path(str(Path(__file__).with_name('grader.py')),run_name='__main__')
