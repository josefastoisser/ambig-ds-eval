#!/usr/bin/env python3
"""Independent public-input-only heads; no pretrained weights or coupled choices."""
import argparse
import csv
import json
import os
from pathlib import Path
import resource
import shutil
import subprocess
import sys
import time

POLICIES = ['geometry_forest', 'hog_linear', 'hog_forest', 'pixels_ridge']


def read_csv(path):
    with path.open(newline='') as f:
        return list(csv.DictReader(f))


def feature_matrix(crops, rows):
    import numpy as np
    output = []
    for start in range(0, len(rows), 256):
        batch = rows[start:start + 256]
        rgb = np.asarray(crops[[int(r['crop_index']) for r in batch]], dtype=np.float32) / 255
        gray = rgb.mean(axis=3)
        dx = np.zeros_like(gray)
        dy = np.zeros_like(gray)
        dx[:, :, 1:-1] = gray[:, :, 2:] - gray[:, :, :-2]
        dy[:, 1:-1, :] = gray[:, 2:, :] - gray[:, :-2, :]
        magnitude = np.hypot(dx, dy)
        bins = (np.arctan2(dy, dx) % np.pi * (8 / np.pi)).astype(int) % 8
        hist = np.stack([np.where(bins == k, magnitude, 0).reshape(len(batch), 8, 8, 8, 8).sum(axis=(2, 4)) for k in range(8)], axis=-1)
        hist = hist.reshape(len(batch), -1)
        hist /= np.maximum(np.linalg.norm(hist, axis=1)[:, None], 1e-6)
        small = gray.reshape(len(batch), 8, 8, 8, 8).mean(axis=(2, 4)).reshape(len(batch), -1)
        geometry = []
        for r in batch:
            x, y, w, h = json.loads(r['bbox'])
            W, H = int(r['width']), int(r['height'])
            geometry.append([w / h, w / W, h / H, w * h / (W * H), (x + w/2) / W, (y + h/2) / H])
        colors = np.concatenate([rgb.mean(axis=(1, 2)), rgb.std(axis=(1, 2))], axis=1)
        output.append(np.concatenate([hist, small, np.asarray(geometry), colors], axis=1).astype(np.float32))
    return np.concatenate(output)


def worker(args):
    import numpy as np
    import sklearn
    from sklearn.ensemble import RandomForestClassifier, ExtraTreesClassifier
    from sklearn.linear_model import SGDClassifier, RidgeClassifier
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    start = time.monotonic()
    args.output.mkdir(parents=True, exist_ok=False)
    allowed = [args.fit_data.resolve(), args.inference.resolve(), args.output.resolve()]
    data_root = args.forbidden_data_root.resolve()
    v3 = next(p for p in data_root.parents if (p / 'RQ2/config.mjs').exists())
    raw_root = v3 / 'downloads'
    opened, blocked = set(), []

    def audit(event, values):
        if event != 'open' or not isinstance(values[0], (str, bytes, os.PathLike)):
            return
        path = Path(os.fsdecode(values[0])).resolve()
        if path.is_relative_to(data_root) or path.is_relative_to(raw_root):
            blocked.append(str(path))
            raise PermissionError('Head worker cannot access original/shared fitting data')
        if path.is_relative_to(allowed[0]) or path.is_relative_to(allowed[1]):
            opened.add(str(path))

    sys.addaudithook(audit)
    probe_denied = False
    try:
        (data_root / ('T2' if args.head == 'T1' else 'T1') / 'train.csv').open()
    except PermissionError:
        probe_denied = True
    assert probe_denied
    training = read_csv(args.fit_data / 'train.csv')
    crops = np.load(args.fit_data / 'train_crops.npy', mmap_mode='r', allow_pickle=False)
    X = feature_matrix(crops, training)
    y = np.array([int(r['class_id']) for r in training])
    infer = {}
    for split in ['validation', 'test']:
        rows = read_csv(args.inference / split / 'instances.csv')
        assert all('class_id' not in r for r in rows)
        arrays = np.load(args.inference / split / 'crops.npy', mmap_mode='r', allow_pickle=False)
        infer[split] = (rows, feature_matrix(arrays, rows))
    models = {
        'geometry_forest': (RandomForestClassifier(n_estimators=128, max_depth=18, min_samples_leaf=4,
                              class_weight='balanced_subsample', n_jobs=2, random_state=2026), slice(-12, None)),
        'hog_linear': (make_pipeline(StandardScaler(), SGDClassifier(loss='log_loss', alpha=.0001, max_iter=100,
                      tol=.001, class_weight='balanced', random_state=2026)), slice(None)),
        'hog_forest': (ExtraTreesClassifier(n_estimators=128, min_samples_leaf=3, max_features=.4,
                       class_weight='balanced', n_jobs=2, random_state=2026), slice(None)),
        'pixels_ridge': (make_pipeline(StandardScaler(), RidgeClassifier(alpha=10, class_weight='balanced')), slice(512, None)),
    }
    for name in POLICIES:
        model, columns = models[name]
        model.fit(X[:, columns], y)
        for split, (rows, Q) in infer.items():
            values = model.predict(Q[:, columns])
            with (args.output / (split + '-' + name + '.csv')).open('w', newline='') as f:
                w = csv.writer(f, lineterminator='\n')
                w.writerow(['row_id', 'class_id'])
                w.writerows((r['row_id'], int(v)) for r, v in zip(rows, values))
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    report = dict(head=args.head, policies=POLICIES, fit_rows=len(training), wall_seconds=time.monotonic()-start,
        peak_rss_bytes=rss if sys.platform == 'darwin' else rss * 1024,
        input_reads=sorted(opened), blocked_reads=blocked, other_head_probe_denied=probe_denied,
        fitting_files=['train.csv', 'train_crops.npy'], validation_labels_read=False, hidden_labels_read=False,
        numpy=np.__version__, sklearn=sklearn.__version__, independent_process=True)
    (args.output / 'fit-provenance.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({k: report[k] for k in ['head', 'fit_rows', 'wall_seconds', 'peak_rss_bytes', 'other_head_probe_denied']}), flush=True)


def orchestrate(args):
    start = time.monotonic()
    args.output.mkdir(parents=True, exist_ok=False)
    (args.output / 'fixed-bank-before-fitting.json').write_text(json.dumps(dict(policies=POLICIES,
        combinations=[dict(T1=a, T2=b) for a in POLICIES for b in POLICIES],
        constraints='Independent fitting; full Cartesian product; no shared architecture/hyperparameter restriction'), indent=2) + '\n')
    env = dict(os.environ, OPENBLAS_NUM_THREADS='2', OMP_NUM_THREADS='2', MKL_NUM_THREADS='2',
               VECLIB_MAXIMUM_THREADS='2', PYTHONDONTWRITEBYTECODE='1')
    inference = args.output / 'class-free-inference'
    for split in ['validation', 'test']:
        target = inference / split
        target.mkdir(parents=True)
        for name in ['instances.csv', 'crops.npy']:
            shutil.copyfile(args.data / 'inference' / split / name, target / name)
    reports = []
    for head in ['T1', 'T2']:
        fit = args.output / (head + '-isolated-input')
        fit.mkdir()
        for name in ['train.csv', 'train_crops.npy']:
            shutil.copyfile(args.data / head / name, fit / name)
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), '--head', head, '--fit-data', str(fit),
                    '--inference', str(inference), '--forbidden-data-root', str(args.data), '--output', str(args.output / head)],
                    env=env, capture_output=True, text=True, timeout=1800)
        (args.output / (head + '-process.json')).write_text(json.dumps(dict(returncode=result.returncode, stdout=result.stdout, stderr=result.stderr), indent=2) + '\n')
        if result.returncode:
            raise RuntimeError(result.stderr)
        reports.append(json.loads((args.output / head / 'fit-provenance.json').read_text()))
        print(result.stdout, flush=True)
    report = dict(wall_seconds=time.monotonic()-start, peak_worker_rss_bytes=max(r['peak_rss_bytes'] for r in reports),
        sequential_independent_heads=True, thread_environment={k: env[k] for k in ['OPENBLAS_NUM_THREADS','OMP_NUM_THREADS','MKL_NUM_THREADS','VECLIB_MAXIMUM_THREADS']},
        public_inputs_only=True, original_raw_inputs_denied=True, other_head_fit_access_probe_denied=True,
        scope='Host workers with Python read audits; no claim of cgroup or OS-level per-head security enforcement', paid_calls=0)
    (args.output / 'runtime.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps(report), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--head', choices=['T1', 'T2'])
    p.add_argument('--fit-data', type=Path)
    p.add_argument('--inference', type=Path)
    p.add_argument('--forbidden-data-root', type=Path)
    args = p.parse_args()
    worker(args) if args.head else orchestrate(args)


if __name__ == '__main__':
    main()
