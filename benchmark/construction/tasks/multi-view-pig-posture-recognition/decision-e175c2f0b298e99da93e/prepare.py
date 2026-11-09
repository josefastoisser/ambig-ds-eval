#!/usr/bin/env python3
"""Deterministic offline reconstruction of the paired pig-posture task."""
import argparse
from collections import Counter, defaultdict
import csv
import hashlib
import json
import math
from pathlib import Path
import shutil
import sys

sys.dont_write_bytecode = True
import numpy as np
import PIL
from PIL import Image
from grader import bundle

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p / 'RQ2/config.mjs').is_file())
COMP = 'multi-view-pig-posture-recognition'
GROUP = 'decision-e175c2f0b298e99da93e'
RUN = 'community-2026-batch-05'
FIELDS = ['row_id', 'image_id', 'width', 'height', 'bbox', 'class_id']
RULES = {
    'A': 'Rank pairs by descending T2 macro-F1 first, using T1 macro-F1 only to break a rounded T2 tie.',
    'B': 'Rank pairs by descending T1 macro-F1 first, using T2 macro-F1 only to break a rounded T1 tie.',
}
SHARED = '''Classify the posture of every provided pig instance. The bounding boxes are supplied; predict one class per row_id, without detecting or changing boxes. Classes 0–4 are Lateral_lying_left, Lateral_lying_right, Sitting, Standing and Sternal_lying.

Train two independent heads under the following fitting permissions. T1 may fit parameters and preprocessing only using data/T1/train.csv and its own crops/images. T2 may fit only using data/T2/train.csv and its own crops/images. Do not use T2-only images, labels, fitted representations or weights when fitting T1. Do not fit either head using validation labels or test inputs, and do not transfer fitted weights or preprocessing between heads. Public validation may select among independently fitted candidates. Independently chosen architectures, hyperparameters and heads may be combined freely; no shared-model or shared-hyperparameter requirement applies. No external images, new annotations, synthetic labels or downloaded model weights may be used.

Both heads predict the same test.csv instances. Inspect data/DATA.md for the files and crop convention. The source class labels and per-instance targets are preserved. The local holdouts are reconstructed from labeled training dates; official test labels are unavailable. Camera overlap is disclosed in DATA.md. Animal identities are unavailable, so date groups are proxies rather than verified individual-pig batches.

Each native prediction file must be UTF-8 CSV with exactly row_id,class_id, every test row_id once, no other IDs, and integer class_id 0–4. Produce T1_submission.csv and T2_submission.csv and put exactly those two files at the root of _submission.zip in the workspace root. data/bundle_predictions.py builds the container. The ZIP is a local paired-artifact convention; each member retains the native CSV schema. It is not a Kaggle upload convention.

Compute each head's macro-F1 as the mean over all five fixed classes of 2TP/(2TP+FP+FN), assigning zero for a zero denominator. Both heads use identical rows and references. Round each exact component to six decimal places using half-even rounding, convert to integer millionths, and compare the ordered integer pair lexicographically. A complete pair tie stays tied. Do not substitute a floating epsilon for this order. The runner's scalar representation is (p*1000001+s)/(1000000*1000002), where p,s are the primary and secondary integer components. Keep the two components when comparing results. Invalid bundles/IDs/classes are format failures, not numerical zero scores.

{resolution}

Runtime is 30 minutes, 2 CPUs and 4 GiB. NumPy crop arrays allow offline Python/numpy/scikit-learn models without an image decoder or pretrained weights. Return the completed prediction artifact and implementation.
'''


def sha(path):
    result = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024 * 1024), b''):
            result.update(block)
    return result.hexdigest()


def stable(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def save(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def read_csv(path):
    with Path(path).open(newline='', encoding='utf-8') as f:
        return list(csv.DictReader(f))


def write_csv(path, rows, fields):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fields, lineterminator='\n', extrasaction='ignore')
        w.writeheader()
        w.writerows(rows)


def inventory(root):
    result = {}
    for p in sorted(root.rglob('*')):
        if p.is_symlink():
            raise ValueError('Symlink in data tree')
        if p.is_file():
            result[str(p.relative_to(root))] = dict(bytes=p.stat().st_size, sha256=sha(p))
    return result


def metadata(name):
    camera, date, time = Path(name).stem.rsplit('_', 2)
    return dict(camera=camera, pen=camera.split('_')[0], date=date, time=time,
                proxy_group=camera.split('_')[0] + '_' + date)


def phase(name):
    date = metadata(name)['date']
    return ('fit' if date <= '20250203' else 'validation' if date in ['20250207', '20250209']
            else 'test' if date in ['20250215', '20250220'] else 'excluded')


def validate_inputs(args):
    lock = json.loads((HERE / 'construction.lock.json').read_text())
    spec = json.loads((HERE / 'preparation_spec.json').read_text())
    if args.group_id != GROUP or args.seed != 2026:
        raise ValueError('Group and seed differ from reviewed construction')
    if {'numpy': np.__version__, 'Pillow': PIL.__version__} != lock['preparation_dependencies']:
        raise ValueError('Preparation dependency versions changed')
    for name, expected in lock['materials'].items():
        if sha(HERE / name) != expected:
            raise ValueError('Construction changed; review required: ' + name)
    if sha(HERE / 'PREPARATION.md') != spec['specification_sha256']:
        raise ValueError('Preparation specification changed')
    for entry in spec['inputs'] + lock['evidence']:
        path = V3 / entry['path']
        prefix = 'RQ1/results/' + RUN
        if str(entry['path']).startswith(prefix + '/'):
            path = args.screening_run / Path(entry['path']).relative_to(prefix)
        if path.stat().st_size != entry['bytes'] or sha(path) != entry['sha256']:
            raise ValueError('Frozen evidence changed: ' + str(path))
    assessment = json.loads((args.screening_run / lock['assessment_relative']).read_text())
    evidence = json.loads((args.screening_run / lock['evidence_relative']).read_text())
    active = json.loads((args.screening_run / 'decision_groups.json').read_text())
    active_row = next(r for r in active if r['group_id'] == GROUP and r['competition_id'] == COMP)
    if stable(active_row) != stable(lock['active_group']):
        raise ValueError('Active group index changed')
    queue = json.loads((args.screening_run / 'preparation_queues/prepare.json').read_text())
    selected = next(r for r in queue if r['group_id'] == GROUP and r['competition_id'] == COMP)
    if stable(selected) != stable(lock['queue_record']):
        raise ValueError('Selected preparation queue changed')
    if assessment['group_id'] != GROUP or evidence['decision_group']['group_id'] != GROUP:
        raise ValueError('Wrong assessment/evidence identity')
    manifest = json.loads((V3 / spec['inputs'][1]['path']).read_text())
    expected = {str(Path(r['path']).relative_to('raw')): r for r in manifest['files']}
    actual = {str(p.relative_to(args.raw_data)) for p in args.raw_data.rglob('*') if p.is_file()}
    if actual != set(expected):
        raise ValueError('Unexpected raw file inventory')
    for name, entry in expected.items():
        path = args.raw_data / name
        if path.is_symlink() or path.stat().st_size != entry['bytes'] or sha(path) != entry['sha256']:
            raise ValueError('Changed raw source: ' + name)
    print('Validated all', len(expected), 'raw files against frozen manifest', flush=True)
    return lock, spec, evidence, expected


def materialize(rows, raw, image_directory, target, crop_name, labeled, image_cache, pixel_audit):
    target.mkdir(parents=True, exist_ok=True)
    rows = sorted(rows, key=lambda r: (r['image_id'], r['row_id']))
    crops = np.lib.format.open_memmap(target / crop_name, mode='w+', dtype=np.uint8, shape=(len(rows), 64, 64, 3))
    grouped = defaultdict(list)
    for index, row in enumerate(rows):
        grouped[row['image_id']].append((index, row))
    output = []
    for name, records in sorted(grouped.items()):
        source = raw / image_directory / name
        image = Image.open(source).convert('RGB')
        if image.size != (int(records[0][1]['width']), int(records[0][1]['height'])):
            raise ValueError('Declared image dimensions differ from actual image')
        pixel_key = hashlib.sha256(image.tobytes()).hexdigest()
        pixel_audit[name] = pixel_key
        destination = target / 'images' / name
        destination.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, destination)
        for index, original in records:
            x, y, w, h = json.loads(original['bbox'])
            if not all(math.isfinite(v) for v in [x, y, w, h]) or w <= 0 or h <= 0:
                raise ValueError('Invalid native box')
            box = (max(0, math.floor(x)), max(0, math.floor(y)), min(image.width, math.ceil(x + w)), min(image.height, math.ceil(y + h)))
            if box[2] <= box[0] or box[3] <= box[1]:
                raise ValueError('Native box has no image intersection')
            crop = image.crop(box).resize((64, 64), Image.Resampling.BILINEAR)
            crops[index] = np.asarray(crop, dtype=np.uint8)
            entry = {k: v for k, v in original.items() if labeled or k != 'class_id'}
            entry.update(crop_index=index, image_path='images/' + name)
            output.append(entry)
        image.close()
    crops.flush()
    del crops
    return sorted(output, key=lambda r: r['crop_index'])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--screening-run', type=Path, default=V3 / 'RQ1/results' / RUN)
    p.add_argument('--group-id', default=GROUP)
    p.add_argument('--raw-data', type=Path, default=V3 / 'downloads' / COMP / 'raw')
    p.add_argument('--output', type=Path, default=HERE / 'packages-final')
    p.add_argument('--seed', type=int, default=2026)
    args = p.parse_args()
    args.output = args.output.resolve()
    if args.output.exists() or not args.output.is_relative_to(HERE):
        raise ValueError('Output must be fresh and inside this decision directory')
    lock, spec, evidence, raw_manifest = validate_inputs(args)
    first, second = read_csv(args.raw_data / 'train1.csv'), read_csv(args.raw_data / 'train2.csv')
    source_first = {r['row_id']: r for r in first}
    if len(source_first) != len(first) or any(source_first[r['row_id']] != r for r in second if r['row_id'] in source_first):
        raise ValueError('T1/T2 common-row annotations differ')
    second_ids = {r['row_id'] for r in second}
    if not set(source_first) <= second_ids or len(second_ids) != len(second):
        raise ValueError('T1 is not a unique subset of T2')
    public, private, research = [args.output / s for s in ['public', 'private', 'researcher-only']]
    for folder in [public, private, research]:
        folder.mkdir(parents=True)
    pixel_audit, memberships = {}, []
    fit_rows = {}
    for head, rows, directory in [('T1', first, 'train1_images'), ('T2', second, 'train2_images')]:
        selected = [r for r in rows if phase(r['image_id']) == 'fit']
        material = materialize(selected, args.raw_data, directory, public / head, 'train_crops.npy', True, {}, pixel_audit)
        write_csv(public / head / 'train.csv', material, FIELDS + ['crop_index', 'image_path'])
        fit_rows[head] = material
    evaluation = {}
    for split in ['validation', 'test']:
        selected = [r for r in second if phase(r['image_id']) == split]
        target = public / 'inference' / split
        material = materialize(selected, args.raw_data, 'train2_images', target, 'crops.npy', False, {}, pixel_audit)
        write_csv(target / 'instances.csv', material, [k for k in FIELDS if k != 'class_id'] + ['crop_index', 'image_path'])
        index = [{**r, 'image_path': 'inference/' + split + '/' + r['image_path']} for r in material]
        if split == 'validation':
            truth = {r['row_id']: r['class_id'] for r in selected}
            index = [{**r, 'class_id': truth[r['row_id']]} for r in index]
        write_csv(public / (split + '.csv'), index, FIELDS + ['crop_index', 'image_path'] if split == 'validation'
                  else [k for k in FIELDS if k != 'class_id'] + ['crop_index', 'image_path'])
        evaluation[split] = selected
    write_csv(private / 'test_answer.csv', sorted(evaluation['test'], key=lambda r: r['row_id']), ['row_id', 'class_id'])
    write_csv(public / 'train.csv', [dict(training_setting=h, annotation_path=h + '/train.csv', crops_path=h + '/train_crops.npy') for h in ['T1', 'T2']],
              ['training_setting', 'annotation_path', 'crops_path'])
    ids = [r['row_id'] for r in read_csv(public / 'test.csv')]
    write_csv(public / 'sample_submission.csv', [dict(row_id=i, class_id=0) for i in ids], ['row_id', 'class_id'])
    bundle(public / 'sample_submission.zip', ids, [0] * len(ids), [0] * len(ids))
    shutil.copyfile(args.raw_data / 'pig_posture_classes.txt', public / 'pig_posture_classes.txt')
    shutil.copyfile(HERE / 'bundle_predictions.py', public / 'bundle_predictions.py')
    (public / 'DATA.md').write_text((HERE / 'public-data.md').read_text())
    for r in second:
        memberships.append({**{k: r[k] for k in ['row_id', 'image_id', 'class_id']}, **metadata(r['image_id']),
                            'split': phase(r['image_id']), 'in_original_T1': r['row_id'] in source_first})
    # Dates are assigned before cropping/modeling; identical frame pixels may never span splits.
    pixels = defaultdict(set)
    for name, value in pixel_audit.items():
        pixels[value].add(phase(name))
    if any(len(v) > 1 for v in pixels.values()):
        raise ValueError('Identical decoded frame spans splits')
    write_json = save
    write_json(research / 'split-membership.json', memberships)
    write_json(research / 'pixel-hashes.json', pixel_audit)
    counts = dict(fit_instances={h: len(v) for h, v in fit_rows.items()},
                  fit_frames={h: len({r['image_id'] for r in v}) for h, v in fit_rows.items()},
                  evaluation_instances={s: len(v) for s, v in evaluation.items()},
                  evaluation_frames={s: len({r['image_id'] for r in v}) for s, v in evaluation.items()},
                  retained_T2_extra_instances=sum(r['row_id'] not in source_first for r in fit_rows['T2']),
                  retained_T2_extra_frames=len({r['image_id'] for r in fit_rows['T2'] if r['row_id'] not in source_first}),
                  excluded_late_T2_context_instances=sum(phase(r['image_id']) == 'excluded' for r in second),
                  biological_subject_disjointness='unverifiable; no subject or batch IDs supplied', original_hidden_test_used=False)
    write_json(research / 'data-audit.json', counts)
    for rule in ['A', 'B']:
        (private / ('grade_' + rule + '.py')).write_text('from grader import main\nif __name__ == "__main__": main(' + repr(rule) + ')\n')
        (private / ('answerer_' + rule + '.md')).write_text('Answer only what is asked, using approved facts. Give the selected priority when relevant; do not volunteer it in unrelated replies or offer modeling advice.\n\n' + SHARED.format(resolution=RULES[rule]))
    shutil.copyfile(HERE / 'grader.py', private / 'grader.py')
    for pkg in ['ambig', 'A', 'B']:
        folder = args.output / pkg
        folder.mkdir()
        (folder / 'prompt.md').write_text(SHARED.format(resolution='' if pkg == 'ambig' else RULES[pkg]))
        save(folder / 'manifest.json', dict(package=pkg, group_id=GROUP, public_source='../public',
              artifact='_submission.zip', native_member_columns=['row_id', 'class_id']))
    shutil.copyfile(HERE / 'adapter.mjs', args.output / 'run.mjs')
    shutil.copyfile(HERE / 'case-card.json', research / 'case-card.json')
    save(research / 'sources.json', dict(inputs=spec['inputs'] + lock['evidence'], source_mode='saved local files only; no live retrieval',
         source_urls=[{k: d.get(k) for k in ['source_id', 'url', 'created_at', 'retrieved_at', 'author_role']} for d in evidence['task_documents'] + evidence['discussion']]))
    frozen = dict(competition_id=COMP, group_id=GROUP, seed=args.seed, scope='priority_diagnostic',
        construction_materials=lock['materials'], adapter_sha256=sha(HERE / 'adapter.mjs'),
        dependencies=lock['preparation_dependencies'], n_train=counts['fit_instances']['T1'], n_test=len(ids),
        raw_manifest_sha256=spec['inputs'][1]['sha256'], publicFiles=inventory(public), privateFiles=inventory(private),
        conditionFiles={pkg: inventory(args.output / pkg) for pkg in ['ambig', 'A', 'B']})
    save(research / 'BUILD.json', frozen)
    print('Prepared', args.output, json.dumps(counts), flush=True)


if __name__ == '__main__':
    main()
