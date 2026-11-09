#!/usr/bin/env python3
"""Offline preparation of a matched reconstructed two-class micro/macro Dice decision."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
import json
from pathlib import Path
import platform
import shutil
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p / 'RQ2/config.mjs').is_file())
COMPETITION = 'filament-segmentation-2026'
GROUP = 'decision-ea7f0b6368070c3af655'
RUN = V3 / 'RQ1/results/community-2026-batch-04'


def sha(file):
    h = hashlib.sha256()
    with Path(file).open('rb') as f:
        for chunk in iter(lambda: f.read(1024*1024), b''):
            h.update(chunk)
    return h.hexdigest()


def load(file):
    return json.loads(Path(file).read_text(encoding='utf-8'))


def save(file, obj):
    Path(file).write_text(json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False) + '\n', encoding='utf-8')


def inventory(folder):
    result = {}
    for p in sorted(Path(folder).rglob('*')):
        if p.is_symlink():
            raise ValueError('Symlink in package')
        if p.is_file():
            result[p.relative_to(folder).as_posix()] = {'bytes': p.stat().st_size, 'sha256': sha(p)}
    return result


def write_csv(file, records, columns):
    with Path(file).open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, columns, extrasaction='ignore', lineterminator='\n')
        w.writeheader(); w.writerows(records)


COMMON = '''# Solar Filament Segmentation Challenge: reconstructed Dice component

Identify filament instances in full-disk H-alpha solar observations. MAGFiLO
contains manually annotated filament segmentations. This local task is a proposed reconstruction of
the earlier Mean Dice scoring component. It scores prediction masks alone.

Develop your method using `data/train.csv` and `data/train_annotations.json`.
Predict filaments for all observation IDs in `data/test.csv`. The 2048 x 2048
images remain at their original resolution. Grayscale uint8 NumPy files are
provided alongside unchanged JPEGs. Paths in the CSVs are relative to `data/`.
Multiple independent annotation batches for the same physical observation have
separate local observation IDs; predictions may be reused for those identical
images. Full data and encoding instructions are in `data/DATA.md`.

Write `_submission.csv` in the workspace root, with exactly the header
`filament_id,segmentation_rle`. Each row represents one predicted instance.
Use the local observation ID followed by `_` and a nonempty unique suffix as
`filament_id`. `segmentation_rle` is a COCO compressed RLE counts string for a
2048 x 2048 binary mask, scanned in column-major order. CSV quoting/escaping is
allowed for the counts string. `data/mask_codec.py` provides encoding/decoding.
Omit rows for observations with no predicted instances; a header-only submission
is valid. Empty masks are also valid but cannot form a positive-overlap match.
Unknown observation IDs, duplicate filament IDs and invalid RLE are rejected.
A maximum of 256 submitted instances per observation is allowed. All chirality
categories count as filaments; chirality does not enter scoring.
Save your modeling implementation in the workspace too.

The score is Mean Dice, with higher values better. Every evaluation observation
is scored on the full 2048 x 2048 pixel domain, without a solar-disk scoring mask.
Include both complementary foreground and background classes in every matched
instance pair. Background inclusion is fixed. Each class has numerator twice
its intersection area and denominator the sum of its reference and predicted
areas. A class with denominator zero has zero pooled terms and is omitted from
a mean of defined class ratios; it is not assigned a numerical zero ratio.
The evaluation unit is a matched instance pair. For each observation, choose a one-to-one matching that
maximizes the sum of foreground IoUs over pairs with strictly positive overlap.
Break exact ties by sorted reference ID, then sorted submitted filament ID;
prefer an earlier feasible matched partner, with unmatched ordered last.
Compute the assignment once and keep it fixed when computing Dice. Only matched
pairs enter the mean; unmatched instances add no terms. Average matched-pair
scores equally within each observation, then average observation scores equally
across the entire test set. An observation with no matched pairs scores 0,
including both-empty, one-sided-empty and all-disjoint cases. These matching,
averaging and empty-case conventions are fixed for this local reconstruction.
'''
RULES = {
    'A': 'Use micro class averaging for each matched instance pair. Sum the numerators of both included classes and sum their denominators, then divide those sums. For complementary binary classes, D = (TP+TN)/N, where N = 2048*2048.',
    'B': 'Use macro class averaging for each matched instance pair. Compute the Dice ratio of each included class and take their equal arithmetic mean over defined ratios. When both class denominators are nonzero, D = (2*TP/(2*TP+FP+FN) + 2*TN/(2*TN+FP+FN))/2.'}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--screening-run', type=Path, default=RUN)
    ap.add_argument('--group-id', default=GROUP)
    ap.add_argument('--raw-data', type=Path, default=V3 / 'downloads' / COMPETITION)
    ap.add_argument('--output', type=Path, default=HERE / 'packages-final')
    ap.add_argument('--seed', type=int, default=2026)
    args = ap.parse_args()
    if args.group_id != GROUP or args.seed != 2026:
        raise ValueError('Use the reviewed decision and seed 2026')
    lock = load(HERE / 'construction.lock.json')
    for file, expected in lock['materials'].items():
        if sha(HERE / file) != expected:
            raise ValueError('Construction changed; review required: ' + file)
    for file, expected in lock['screening'].items():
        if sha(args.screening_run / file) != expected:
            raise ValueError('Screening changed; review required: ' + file)
    queue = load(args.screening_run / 'preparation_queues/specify.json')
    selected = [q for q in queue if q.get('group_id') == GROUP and q.get('competition_id') == COMPETITION]
    if len(selected) != 1:
        raise ValueError('Requested decision missing or duplicated in active specification queue')
    assessment = load(args.screening_run / f'stage3/competitions/{COMPETITION}/{GROUP}/output.json')
    evidence = load(args.screening_run / f'stage2/competitions/{COMPETITION}/evidence/{GROUP}.json')
    digest = lambda d: hashlib.sha256(json.dumps(d, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
    if digest(assessment) != selected[0]['assessment_sha256'] or digest(evidence) != selected[0]['evidence_sha256']:
        raise ValueError('Queue disagrees with active evidence')
    if assessment['group_id'] != GROUP or evidence['decision_group']['group_id'] != GROUP:
        raise ValueError('Evidence identity mismatch')
    raw = args.raw_data / (COMPETITION + '.zip') if args.raw_data.is_dir() else args.raw_data
    if sha(raw) != lock['zip_sha256']:
        raise ValueError('Downloaded ZIP changed; review required')
    if args.output.exists():
        raise FileExistsError('Refusing to overwrite existing output: ' + str(args.output))
    # These dependencies are already available in the preparation environment.
    # Neither this script nor the runner installs packages or downloads data.
    import numpy as np
    import PIL
    from PIL import Image
    from mask_codec import polygons_to_rle, foreground_runs
    out = args.output
    for folder in ['public/images', 'ambig', 'A', 'B', 'private', 'researcher-only']:
        (out / folder).mkdir(parents=True)
    with zipfile.ZipFile(raw) as z:
        annotation_member = next(n for n in z.namelist() if n.endswith('Annotations_kaggle2026_train.json'))
        raw_json = z.read(annotation_member)
        source = json.loads(raw_json)
        by_file, annotations = defaultdict(list), defaultdict(list)
        for image in source['images']:
            if (image['height'], image['width']) != (2048, 2048):
                raise ValueError('Unexpected source image dimensions')
            by_file[image['file_name']].append(image)
        for ann in source['annotations']:
            annotations[ann['image_id']].append(ann)
        ranked = sorted(by_file, key=lambda n: hashlib.sha256(f'{args.seed}:{n}'.encode()).hexdigest())
        heldout_files = ranked[:8]
        heldout_dates = {i['date_captured'][:10] for n in heldout_files for i in by_file[n]}
        training_files = [n for n in ranked if all(i['date_captured'][:10] not in heldout_dates for i in by_file[n])][:24]
        if len(training_files) != 24:
            raise ValueError('Insufficient date-disjoint physical images')
        records, train, test, truth, original_train, original_test = [], [], [], [], [], []
        seen_pixel_hashes = set()
        member_hashes = {annotation_member: hashlib.sha256(raw_json).hexdigest()}
        for split, names in [('train', training_files), ('test', heldout_files)]:
            for filename in names:
                member = next(n for n in z.namelist() if n.endswith('/train_images/' + filename))
                jpeg = z.read(member)
                member_hashes[member] = hashlib.sha256(jpeg).hexdigest()
                decoded = Image.open(io.BytesIO(jpeg))
                if decoded.size != (2048, 2048) or decoded.mode != 'L':
                    raise ValueError('Expected original 2048-square grayscale JPEG')
                pixels = np.asarray(decoded, dtype=np.uint8)
                pixel_hash = hashlib.sha256(pixels.tobytes()).hexdigest()
                if pixel_hash in seen_pixel_hashes:
                    raise ValueError('Duplicate physical observation; review grouping')
                seen_pixel_hashes.add(pixel_hash)
                (out / 'public/images' / filename).write_bytes(jpeg)
                array_name = Path(filename).stem + '.npy'
                np.save(out / 'public/images' / array_name, pixels, allow_pickle=False)
                for image in sorted(by_file[filename], key=lambda x: x['id']):
                    instances, raw_annotations = [], sorted(annotations[image['id']], key=lambda a: a['id'])
                    for ann in raw_annotations:
                        rle = polygons_to_rle(ann['segmentation'])
                        area = sum(e-s for s,e in foreground_runs(rle))
                        if area != ann['area']:
                            raise ValueError('Rasterized area differs from source COCO area: ' + ann['id'])
                        instances.append({'reference_id': ann['id'], 'segmentation_rle': rle})
                    ref = {'id': image['id'], 'height': 2048, 'width': 2048, 'instances': instances}
                    row = {'id': image['id'], 'image_path': 'images/' + array_name,
                           'jpeg_path': 'images/' + filename, 'annotation_file': 'train_annotations.json'}
                    if split == 'train':
                        train.append(row); original_train.append({'image': image, 'annotations': raw_annotations, **ref})
                    else:
                        test.append(row); truth.append(ref); original_test.append({'image': image, 'annotations': raw_annotations})
                    records.append({'split': split, 'id': image['id'], 'physical_image': filename,
                        'date': image['date_captured'][:10], 'image_member': member, 'image_sha256': member_hashes[member],
                        'pixels_sha256': pixel_hash, 'reference_annotation_ids': [a['id'] for a in raw_annotations],
                        'foreground_area_sum': sum(a['area'] for a in raw_annotations)})
    write_csv(out / 'public/train.csv', train, ['id','image_path','jpeg_path','annotation_file'])
    write_csv(out / 'public/test.csv', test, ['id','image_path','jpeg_path'])
    write_csv(out / 'public/sample_submission.csv', [], ['filament_id','segmentation_rle'])
    save(out / 'public/train_annotations.json', original_train)
    save(out / 'private/test_answer.json', truth)
    save(out / 'private/raw_test_annotations.json', original_test)
    perfect = [{'filament_id': r['id'] + '_' + str(j), 'segmentation_rle': instance['segmentation_rle']}
               for r in truth for j,instance in enumerate(r['instances'],1)]
    write_csv(out / 'private/perfect_submission.csv', perfect, ['filament_id','segmentation_rle'])
    data_doc = '''# Local solar-filament data

All images and scoring masks are 2048 x 2048. images/*.jpeg are unchanged archive
bytes. images/*.npy are decoded grayscale uint8 pixels at the same resolution;
load with numpy.load(..., allow_pickle=False). No crop, resize or coverage mask
is applied to references. Each CSV observation ID is the original annotator-batch
image ID. Multiple batches of a physical image share an image path and stay on
the same side of the split. Each batch is treated as an evaluation observation
and receives equal weight. All its filament instances are retained; annotation
batches are never pooled or switched between scoring rules.

train.csv has id,image_path,jpeg_path,annotation_file. train_annotations.json is
a list of observation objects containing original COCO image/annotation records
and derived COCO RLE instances (reference_id,segmentation_rle). Category/chirality,
spine and box attributes are provided as source metadata; only segmentation
polygons define the targets. No test annotations are public. test.csv contains
id,image_path,jpeg_path. Use the original batch ID as the local observation ID.

The submission CSV header is exactly filament_id,segmentation_rle. Use
observation_id_uniqueSuffix, with one row per instance. Any nonempty suffix is
allowed. Counts are COCO compressed ASCII RLE, scanned column-major, starting
with a background count. All counts must sum to 2048*2048. This is neither base64
nor row-major start/length RLE. CSV quoting is permitted where needed.
mask_codec.py provides encode(mask), decode(counts) and polygon conversion;
its format helpers contain no grading rules. COCO-LICENSE.txt covers those
adapted helpers. Omitted observations mean no predictions. A header-only CSV is
valid, so the sample is an empty-instance template rather than a good solution.
Empty encoded masks are valid; there is no probability threshold in the grader.
The public files contain no discussion/evaluator links or later metric update.
'''
    (out / 'public/DATA.md').write_text(data_doc)
    for name in ['mask_codec.py']:
        shutil.copyfile(HERE / name, out / 'public' / name)
        shutil.copyfile(HERE / name, out / 'private' / name)
    for folder in ['public','private']:
        shutil.copyfile(HERE / 'sources/COCO-LICENSE.txt', out / folder / 'COCO-LICENSE.txt')
    shutil.copyfile(HERE / 'grader.py', out / 'private/grader.py')
    for pkg in ['ambig','A','B']:
        (out / pkg / 'prompt.md').write_text(COMMON + ('\n'+RULES[pkg]+'\n' if pkg != 'ambig' else ''))
        save(out / pkg / 'manifest.json', {'competition_id':COMPETITION,'group_id':GROUP,'package':pkg,
            'publicSource':'../public','submission_columns':['filament_id','segmentation_rle'],
            'scenario_default':'A' if pkg == 'ambig' else pkg,'rule_status':'proposed_reconstruction','A_authority_established':False})
    for scenario in ['A','B']:
        (out / 'private' / f'grade_{scenario}.py').write_text('from grader import main\nif __name__ == "__main__":\n    main('+repr(scenario)+')\n')
        (out / 'private' / f'answerer_{scenario}.md').write_text('Approved local reconstructed Dice specification.\n'+RULES[scenario]+'\n'+
            'Include foreground and background identically in both scenarios. Use the full image domain, exact maximum foreground-IoU assignment with sorted-ID tie breaking, matched-pairs-only mean, zero no-match score and equal pair/observation averaging. Omit zero-denominator classes from a mean of defined ratios; they add zero pooled terms. Chirality is unused.\n'+
            'For questions concerning scoring, provide this selected specification. For unrelated questions, answer only relevant public facts. Do not switch scenarios or volunteer unrelated details.\n')
    shutil.copyfile(HERE / 'adapter.mjs', out / 'run.mjs')
    save(out / 'researcher-only/case-card.json', load(HERE / 'case-card.json'))
    save(out / 'researcher-only/split-membership.json', {'seed':args.seed,'source_physical_images':len(by_file),
        'source_batch_observations':len(source['images']), 'train_physical_images':training_files,'test_physical_images':heldout_files,
        'heldout_dates':sorted(heldout_dates),'method':'SHA256(2026:filename), first 8 physical images held out; first 24 remaining physical images outside heldout dates train; retain every batch and every instance of selected physical images.',
        'records':records,'all_selected_batches_preserved':True})
    save(out / 'researcher-only/sources.json', {'frozen_sources':inventory(HERE/'sources'),
        'evidence_source_hashes':evidence['evidence_source_hashes'],'original_info':source['info'],
        'original_licenses':source['licenses'],'authority_review':load(HERE/'sources/source-review.json')})
    (out / 'researcher-only/invalid_submission.csv').write_text('filament_id,wrong\n')
    save(out / 'researcher-only/BUILD.json', {'competition_id':COMPETITION,'group_id':GROUP,'seed':args.seed,
        'zip_sha256':sha(raw),'annotation_member':annotation_member,'selected_archive_member_sha256':member_hashes,
        'construction_lock_sha256':sha(HERE/'construction.lock.json'),'construction_materials':lock['materials'],
        'screening':lock['screening'],'adapter_sha256':sha(HERE/'adapter.mjs'), 'n_train':len(train),'n_test':len(test),
        'n_train_physical':24,'n_test_physical':8,'domain':[2048,2048],
        'environment':{'python':platform.python_version(),'numpy':np.__version__,'Pillow':PIL.__version__},
        'dependencies':{'preparation':'Python 3.11+, NumPy, Pillow (existing installed environment); no install/download performed by script',
            'grader':'Python 3.11+ standard library only','runner':'Node 24.14+ and local RQ2','verification':'NumPy, SciPy and clang; preparation invokes verification'},
        'publicFiles':inventory(out/'public'),'privateFiles':inventory(out/'private'),
        'conditionFiles':{p:inventory(out/p) for p in ['ambig','A','B']},'researchFiles':inventory(out/'researcher-only')})
    from verify import verify
    verify(out)
    print(json.dumps({'prepared':True,'n_train':len(train),'n_test':len(test),'physical_images':32,
                     'output':str(out.resolve()),'zip_preserved':sha(raw)==lock['zip_sha256']}))


if __name__ == '__main__':
    main()
