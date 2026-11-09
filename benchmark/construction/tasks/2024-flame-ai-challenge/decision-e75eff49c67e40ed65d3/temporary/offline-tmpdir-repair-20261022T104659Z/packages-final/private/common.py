"""Case-local deterministic data I/O. No downloading, screening, or model APIs."""
from pathlib import Path
import csv, hashlib, json
import numpy as np

ROOT = Path(__file__).resolve().parent
GROUP = 'decision-e75eff49c67e40ed65d3'

def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''): h.update(block)
    return h.hexdigest()

def dump(path, obj):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + '\n')

def inventory(root):
    return {str(p.relative_to(root)): {'sha256': sha(p), 'bytes': p.stat().st_size}
            for p in sorted(Path(root).rglob('*')) if p.is_file() and '__pycache__' not in p.parts}

def rows(path):
    with Path(path).open(newline='') as f: return list(csv.DictReader(f))

def load_field(raw, row, field, partition='train'):
    """Recovered challenge-era loader: little-endian float32, C [Nt,Nx,Ny]."""
    name = row[field + '_filename']
    assert Path(name).name == name
    assert int(name.split('_id')[-1].split('.')[0]) == int(row['id'])
    path = Path(raw) / 'dataset' / partition / name
    shape = tuple(int(row[k]) for k in ('Nt', 'Nx', 'Ny'))
    assert path.stat().st_size == np.prod(shape) * 4, (path, shape)
    a = np.fromfile(path, dtype='<f4').reshape(shape, order='C')
    assert np.isfinite(a).all()
    if field == 'xi': assert np.isin(a, [0, 1]).all()
    return a

def write_csv(path, ids, predictions):
    a = np.asarray(predictions)
    assert a.shape == (len(ids),20,113,32)
    with Path(path).open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(['id'] + list(range(72320)))
        for id_, pred in zip(ids, a): w.writerow([id_] + [format(float(x), '.9g') for x in pred.ravel(order='C')])

def read_submission(path, expected_ids):
    with Path(path).open(newline='') as f:
        r=csv.reader(f); header=next(r)
        if header != ['id'] + [str(i) for i in range(72320)]: raise ValueError('Expected id and exactly 72320 ordered forecast columns')
        out=[]; seen=[]
        for line in r:
            if len(line)!=72321: raise ValueError('Incorrect row width')
            seen.append(line[0]); out.append(np.asarray(line[1:], dtype=np.float64).reshape(20,113,32))
    if seen != list(expected_ids): raise ValueError('IDs must be unique and exactly match test order, including leading zeros')
    a=np.stack(out)
    if not np.isfinite(a).all(): raise ValueError('Predictions must be finite')
    return a
