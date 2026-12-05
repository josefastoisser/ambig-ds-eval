"""Public multi-annotator repair shared by cases 008 and 009 (Solar merge/separate and union/majority).

The case builder first makes a package whose public training pool has one annotator per image.
This step replaces that pool with 24 multiply annotated public images, chosen by a metadata-only rule,
and adds validation_split.csv (16 fit / 8 validation). The 12 test images, test labels, graders,
answer cards and prompts are unchanged.

Rule: eligible public images have more than one annotation record and an observing date not used by the
test set; rank them by SHA256('2026:' + filename), take the first image of each new date until 24 dates,
then the first 16 are 'fit' and the next 8 'validation'.
"""
from collections import defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import zipfile


def _load(path): return json.loads(Path(path).read_text())
def _save(path, value): Path(path).write_text(json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + '\n')


def _sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''): h.update(chunk)
    return h.hexdigest()


def _inventory(path):
    return {str(f.relative_to(path)): {'bytes': f.stat().st_size, 'sha256': _sha(f)} for f in sorted(Path(path).rglob('*')) if f.is_file()}


def _csv_write(path, rows, fields):
    with Path(path).open('w', newline='') as stream:
        writer = csv.DictWriter(stream, fields, lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


def derive_split(annotations, heldout):
    images = defaultdict(list)
    for image in annotations['images']: images[image['file_name']].append(image)
    date = {name: records[0]['date_captured'][:10] for name, records in images.items()}
    test_dates = {date[name] for name in heldout}
    eligible = [n for n, records in images.items() if len(records) > 1 and n not in heldout and date[n] not in test_dates]
    ranked = sorted(eligible, key=lambda n: hashlib.sha256(('2026:' + n).encode()).hexdigest())
    public, seen = [], set()
    for name in ranked:
        if date[name] not in seen:
            seen.add(date[name]); public.append(name)
        if len(public) == 24: break
    return {'public': public, 'heldout': heldout, 'fit': public[:16], 'validation': public[16:]}


def repair(case, source, output, raw):
    """case: the case folder; source: the package the case builder made; output: the repaired package; raw: the Kaggle ZIP."""
    import numpy as np
    from PIL import Image
    from mask_codec import polygons_to_rle, foreground_runs
    assert source.is_dir() and not output.exists()
    parent = _load(source / 'researcher-only/BUILD.json')
    annotations = _load(source / 'private/source_annotations.json')
    heldout = sorted({r['file_name'] for r in _load(source / 'private/test_answer.json')})
    split = derive_split(annotations, heldout)
    selected = split['public']
    heldout = [r['file_name'] for r in _load(source / 'private/test_answer.json')]
    output.mkdir(parents=True)
    public, private, research = [output / name for name in ['public', 'private', 'researcher-only']]
    (public / 'images').mkdir(parents=True); research.mkdir()
    shutil.copytree(source / 'private', private)
    for condition in ['ambig', 'A', 'B']: shutil.copytree(source / condition, output / condition)
    for name in ['test.csv', 'sample_submission.csv', 'mask_codec.py', 'COCO-LICENSE.txt', 'source_metadata.json']:
        shutil.copyfile(source / 'public' / name, public / name)
    for name in ['checks.json', 'invalid_submission.csv', 'case-card.json']:
        if (source / 'researcher-only' / name).exists(): shutil.copyfile(source / 'researcher-only' / name, research / name)
    images, anns = defaultdict(list), defaultdict(list)
    for image in annotations['images']: images[image['file_name']].append(image)
    for ann in annotations['annotations']: anns[ann['image_id']].append(ann)
    assert len(selected) == 24 and len(heldout) == 12
    assert len({images[n][0]['date_captured'][:10] for n in selected + heldout}) == 36
    train, training, records = [], [], []
    with zipfile.ZipFile(raw) as archive:
        for filename in selected + heldout:
            source_records = sorted(images[filename], key=lambda r: r['id'])
            assert len(source_records) > 1
            stem = Path(filename).stem
            jpeg = archive.read('MAGFiLO_1.0_Kaggle_2026/train/train_images/' + filename)
            decoded = Image.open(io.BytesIO(jpeg))
            assert decoded.mode == 'L' and decoded.size == (2048, 2048)
            pixels = np.asarray(decoded, dtype=np.uint8)
            (public / 'images' / filename).write_bytes(jpeg)
            np.save(public / 'images' / (stem + '.npy'), pixels, allow_pickle=False)
            row = {'id': stem, 'image_path': 'images/' + stem + '.npy', 'jpeg_path': 'images/' + filename}
            records.append({'id': stem, 'physical_image': filename, 'split': 'train' if filename in selected else 'test',
                            'public_partition': 'fit' if filename in split['fit'] else 'validation' if filename in split['validation'] else None,
                            'date': source_records[0]['date_captured'][:10], 'record_ids': [r['id'] for r in source_records]})
            if filename in heldout:
                continue
            reference = {'id': stem, 'file_name': filename, 'height': 2048, 'width': 2048, 'annotators': []}
            for image in source_records:
                original = sorted(anns[image['id']], key=lambda a: a['id']); instances = []
                for ann in original:
                    rle = polygons_to_rle(ann['segmentation'])
                    assert sum(end - start for start, end in foreground_runs(rle)) == ann['area'] > 0
                    instances.append({'reference_id': ann['id'], 'segmentation_rle': rle})
                reference['annotators'].append({'id': image['id'], 'image': image, 'annotations': original, 'instances': instances})
            training.append(reference)
            train.append({**row, 'annotation_file': 'train_annotations.json'})
    _csv_write(public / 'train.csv', train, ['id', 'image_path', 'jpeg_path', 'annotation_file'])
    _csv_write(public / 'validation_split.csv', [{'id': r['id'], 'partition': r['public_partition']} for r in records if r['split'] == 'train'], ['id', 'partition'])
    _save(public / 'train_annotations.json', training)
    documentation = (source / 'public/DATA.md').read_text()
    old = 'This local subset has 24 training and 12 held-out physical images. All held-out\nimages have multiple annotator records.'
    new = ('This local subset has 24 labeled training and 12 held-out physical images.\n'
           'Every supplied physical image has multiple explicit annotator records.\n'
           'validation_split.csv provides a fixed recommended partition of the labeled\n'
           'images: 16 fit and 8 validation. Their observing dates are disjoint. All\n'
           '24 labels remain public; after validation you may refit on all 24 images.\n'
           'Retain all annotator records of each physical image in the same partition.')
    if old in documentation:
        documentation = documentation.replace(old, new)
    (public / 'DATA.md').write_text(documentation)
    _save(research / 'split-membership.json', {'seed': 2026, 'train_physical_images': selected, 'test_physical_images': heldout,
          'fit_physical_images': split['fit'], 'validation_physical_images': split['validation'], 'records': records,
          'method': __doc__.split('Rule: ')[1].strip(), 'all_annotator_records_kept': True})
    shutil.copyfile(source / 'run.mjs', output / 'run.mjs')
    parent.update(publicFiles=_inventory(public), privateFiles=_inventory(private),
                  conditionFiles={c: _inventory(output / c) for c in ['ambig', 'A', 'B']},
                  researchFiles=_inventory(research), n_public_fit=16, n_public_validation=8,
                  n_train_annotator_records=sum(len(r['annotators']) for r in training),
                  n_train_instances=sum(len(a['instances']) for r in training for a in r['annotators']))
    _save(research / 'BUILD.json', parent)
    return parent
