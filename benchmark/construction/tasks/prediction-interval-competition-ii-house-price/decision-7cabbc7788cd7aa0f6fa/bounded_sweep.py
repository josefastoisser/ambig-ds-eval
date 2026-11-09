"""Run the frozen local candidate study with a wall/RSS watchdog; no network.

The native agent runner supplies Docker CPU/memory limits. This host-only study
uses at most two numerical threads and a sampled process RSS ceiling on macOS.
"""
import os
for variable in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                 'VECLIB_MAXIMUM_THREADS', 'NUMEXPR_NUM_THREADS']:
    os.environ[variable] = '2'
os.environ['PYTHONDONTWRITEBYTECODE'] = '1'
import sys
sys.dont_write_bytecode = True
import argparse
import hashlib
import importlib.metadata
import json
import platform
import resource
import runpy
import threading
import time
from pathlib import Path

PAIR = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--root', type=Path, default=PAIR / 'packages-final')
    parser.add_argument('--output', type=Path, default=PAIR / 'consequence-study')
    args = parser.parse_args()
    args.root = args.root.resolve()
    args.output = args.output.resolve()
    if args.output.exists():
        raise SystemExit('Refusing existing consequence study')
    lock = json.loads((PAIR / 'construction.lock.json').read_text())
    for name, expected in lock['materials'].items():
        assert hashlib.sha256((PAIR / name).read_bytes()).hexdigest() == expected, name
    assert (args.root / 'researcher-only/checks.json').exists(), 'Run verify.py first'
    record_path = args.output.parent / (args.output.name + '-resource.json')
    if record_path.exists():
        raise SystemExit('Refusing existing resource record')
    started = time.monotonic()
    stopped = threading.Event()
    state = {'wall_limit_seconds': 1800, 'memory_limit_bytes': 4 * 1024**3,
             'cpu_budget': 2, 'poll_interval_seconds': 0.1,
             'memory_enforcement': 'sampled process peak RSS watchdog, not a container limit',
             'cpu_enforcement': 'numerical threadpool limits=2; estimators serial except numerical kernels; no host core affinity',
             'python': sys.version, 'platform': platform.platform(),
             'versions': {name: importlib.metadata.version(name) for name in
                          ['numpy', 'pandas', 'scipy', 'scikit-learn', 'threadpoolctl']},
             'construction_lock_sha256': hashlib.sha256((PAIR / 'construction.lock.json').read_bytes()).hexdigest(),
             'agent_launched': False, 'downloads': 0}

    def save(status):
        peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        peak_bytes = peak if platform.system() == 'Darwin' else peak * 1024
        report = dict(state, status=status, wall_seconds=time.monotonic() - started,
                      peak_rss_bytes=peak_bytes)
        record_path.write_text(json.dumps(report, indent=2) + '\n')
        return report

    def watchdog():
        while not stopped.wait(0.1):
            report = save('running')
            if report['wall_seconds'] >= 1800 or report['peak_rss_bytes'] >= 4 * 1024**3:
                save('budget_exceeded')
                os._exit(124)

    monitor = threading.Thread(target=watchdog, daemon=True)
    monitor.start()
    save('starting')
    old_argv = sys.argv
    sys.argv = [str(PAIR / 'candidates.py'), '--root', str(args.root), '--output', str(args.output)]
    status = 'failed'
    try:
        runpy.run_path(str(PAIR / 'candidates.py'), run_name='__main__')
        status = 'complete'
    finally:
        stopped.set()
        monitor.join()
        sys.argv = old_argv
        save(status)


if __name__ == '__main__':
    main()
