"""Matched reconstructed PQ whole-image voting packages; no downloads or model calls."""
import argparse
from collections import defaultdict
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path
import shutil
import sys
import zipfile

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p / 'RQ2/config.mjs').is_file())
GROUP = 'decision-2165c973b1dd77439471'
COMPETITION = 'filament-segmentation-2026'


def sha(path):
    digest = hashlib.sha256()
    with Path(path).open('rb') as file:
        for chunk in iter(lambda: file.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def load(path): return json.loads(Path(path).read_text(encoding='utf8'))
def save(path, value): Path(path).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + '\n')
def canonical(value): return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True).encode()).hexdigest()
def require(condition, message):
    if not condition: raise ValueError(message)


def inventory(folder):
    result = {}
    for path in sorted(Path(folder).rglob('*')):
        require(not path.is_symlink(), 'Links are not allowed in packages')
        if path.is_file(): result[str(path.relative_to(folder))] = {'bytes': path.stat().st_size, 'sha256': sha(path)}
    return result


def write_csv(path, rows, fields):
    with Path(path).open('w', encoding='utf8', newline='') as f:
        writer = csv.DictWriter(f, fields, lineterminator='\n'); writer.writeheader(); writer.writerows(rows)


def quotes(value):
    if isinstance(value, dict):
        if 'source_id' in value and 'quote' in value: yield value
        for x in value.values(): yield from quotes(x)
    elif isinstance(value, list):
        for x in value: yield from quotes(x)


def validate(screening, raw, group, seed):
    require(group == GROUP and seed == 2026, 'Unreviewed group or seed')
    lock = load(HERE / 'construction.lock.json')
    for name, expected in lock['materials'].items(): require(sha(HERE / name) == expected, 'Reviewed material changed: ' + name)
    source_lock = load(HERE / 'screening.lock.json')
    for item in source_lock['files']:
        require(sha(screening / item['path']) == item['sha256'], 'Active screening changed: ' + item['path'])
        require(sha(HERE / item['snapshot']) == item['sha256'], 'Frozen evidence changed: ' + item['snapshot'])
    require(load(screening / 'manifest.json')['status'] == 'complete', 'Incomplete screening')
    active = [g for g in load(screening / 'decision_groups.json') if g['group_id'] == GROUP]
    require(len(active) == 1 and active[0]['status'] == 'complete', 'Group is not active and complete')
    queue = [q for q in load(screening / 'preparation_queues/specify.json') if q['group_id'] == GROUP]
    require(len(queue) == 1 and queue[0]['competition_id'] == COMPETITION, 'Queue identity mismatch')
    assessment, evidence = (load(screening / active[0][k]) for k in ['assessment_path', 'evidence_path'])
    state = load(screening / Path(active[0]['assessment_path']).parent / 'state.json')
    require(assessment['group_id'] == evidence['decision_group']['group_id'] == GROUP, 'Evidence identity mismatch')
    require(canonical(assessment) == queue[0]['assessment_sha256'] == state['output_sha256'], 'Assessment identity changed')
    require(canonical(evidence) == queue[0]['evidence_sha256'] == state['input_sha256'], 'Evidence identity changed')
    require(state['status'] == 'complete' and state['identity'] == source_lock['stage3_identity'], 'Assessment state changed')
    group_record = next(g for g in load(screening / f'stage2/competitions/{COMPETITION}/groups.json')['groups'] if g['group_id'] == GROUP)
    require(group_record == evidence['decision_group'], 'Active group changed')
    records = {s['source_id']: s for key in ['task_documents', 'discussion', 'additional_evidence'] for s in evidence[key]}
    require({k: canonical(v) for k, v in records.items()} == evidence['evidence_source_hashes'], 'Source hashes changed')
    original = {s['source_id']: s for s in load(HERE / source_lock['original_bundle'])['original_sources']}
    require(all(original.get(k) == v for k, v in records.items()), 'Original retained record mismatch')
    quoted = list(quotes(assessment)) + list(quotes(evidence['candidate_questions']))
    for q in quoted: require(' '.join(q['quote'].split()) in ' '.join(records[q['source_id']]['text'].split()), 'Quote mismatch')
    before = load(HERE / 'archive-before.json')
    require(raw.is_file(), 'Missing archive; acquire separately using README instructions')
    require(raw.stat().st_size == before['bytes'] and sha(raw) == before['sha256'], 'Changed raw archive requires review')
    with zipfile.ZipFile(raw) as archive:
        require({i.filename: {'bytes': i.file_size, 'crc': i.CRC} for i in archive.infolist()} == before['members'], 'ZIP member inventory changed')
    return lock, before, len(quoted)


def consequences(public, test, answer, researcher):
    from baseline import generate, PARAMETERS
    from grader import COLUMNS, grade
    candidates, confidence = generate(public, test)
    folder = researcher / 'consequence-predictions'; folder.mkdir()
    reports = {}
    for name, rows in candidates.items():
        artifact = folder / (name + '.csv'); write_csv(artifact, rows, COLUMNS)
        scores = {s: grade(artifact, answer, s) for s in ['A', 'B']}
        require(all(r['status'] == 'passed' for r in scores.values()), 'Invalid baseline artifact')
        reports[name] = {'artifact': str(artifact.relative_to(researcher)), 'artifact_sha256': sha(artifact), 'submitted_instances': len(rows), 'scores': scores}
    full = {(r['filament_id'], r['segmentation_rle']) for r in candidates['highpass_full']}
    require(all((r['filament_id'], r['segmentation_rle']) in full for r in candidates['highpass_confidence_top2']), 'Pruned artifact not an exact subset')
    comparisons = []; sign = lambda x: 0 if abs(x) < 1e-12 else 1 if x > 0 else -1
    for left, right in itertools.combinations(reports, 2):
        margins = {s: reports[left]['scores'][s]['rawScore'] - reports[right]['scores'][s]['rawScore'] for s in ['A', 'B']}
        per_image = [{'id': test[i]['id'], **{s: reports[left]['scores'][s]['diagnostics']['images'][i]['score'] - reports[right]['scores'][s]['diagnostics']['images'][i]['score'] for s in ['A', 'B']}} for i in range(len(test))]
        for row in per_image: row['strict_reversal'] = sign(row['A']) * sign(row['B']) < 0
        comparisons.append({'left': left, 'right': right, 'PQ_margins': margins, 'strict_reversal': sign(margins['A']) * sign(margins['B']) < 0,
                            'preference_changed': sign(margins['A']) != sign(margins['B']), 'per_image': per_image})
    return {'kind': 'Real image-only heuristic outputs on unchanged held-out annotations; not toy/reference-derived predictions',
            'parameters': PARAMETERS, 'parameters_frozen_before_scores': True, 'gold_labels_read_by_generator': False,
            'method': 'Gaussian highpass dark pixels inside a prediction-only disk;8-connected components;area>=64;rank darkness then label;full/top2/full dilated2.',
            'parameter_source': 'Inspected prior image-only highpass heuristic, plus a fixed dilation2 variant; no test-label fitting or tuning',
            'prediction_disk_is_not_a_scoring_crop': True, 'models_fitted_or_launched': 0, 'candidates': reports, 'comparisons': comparisons,
            'confidence_records': confidence, 'reference_sha256': sha(answer), 'pruned_is_exact_subset': True,
            'split_changed_to_force_effect': False, 'official_leaderboard_or_trained_model_consequences_validated': False,
            'limits': 'Fixed12-image multiply annotated holdout and weak deterministic heuristic. Do not generalize rankings to trained systems or historical Kaggle outputs.'}


def build(screening, raw, output, group=GROUP, seed=2026):
    require(not output.exists(), 'Refusing to overwrite an existing build')
    require(output.resolve().is_relative_to(HERE), 'Output must remain inside decision folder')
    lock, before, quote_count = validate(screening, raw, group, seed)
    import numpy as np
    import PIL
    import scipy
    from PIL import Image
    from grader import COLUMNS, grade, merged_reference
    from mask_codec import polygons_to_rle, foreground_runs
    from metric_checks import run_checks
    versions = {'numpy': np.__version__, 'Pillow': PIL.__version__, 'scipy': scipy.__version__}
    require(versions == load(HERE / 'environment.lock.json'), 'Preparation library versions changed')
    data = load(HERE / 'sources/data-inspection.json')
    for folder in ['public/images', 'private', 'researcher-only', 'ambig', 'A', 'B']: (output / folder).mkdir(parents=True)
    public, private, researcher = (output / name for name in ['public', 'private', 'researcher-only'])
    train, test, training, truth, records = [], [], [], [], []; pixel_hashes = set()
    with zipfile.ZipFile(raw) as archive:
        raw_json = archive.read(before['annotation_member'])
        require(hashlib.sha256(raw_json).hexdigest() == before['annotation_sha256'], 'Original annotation JSON changed')
        (private / 'source_annotations.json').write_bytes(raw_json); source = json.loads(raw_json)
        by_image, anns = defaultdict(list), defaultdict(list)
        for image in source['images']: by_image[image['file_name']].append(image)
        for ann in source['annotations']: anns[ann['image_id']].append(ann)
        require(len(by_image) == 707 and len(source['images']) == 1154 and len(source['annotations']) == 8199, 'Population changed')
        rank = lambda values: sorted(values, key=lambda n: hashlib.sha256(f'{seed}:{n}'.encode()).hexdigest())
        heldout = rank([n for n, images in by_image.items() if len(images) > 1])[:12]
        dates = {by_image[n][0]['date_captured'][:10] for n in heldout}
        selected_train = rank([n for n, images in by_image.items() if images[0]['date_captured'][:10] not in dates])[:24]
        require(heldout == data['heldout'] and selected_train == data['training'], 'Frozen split changed')
        for split, names in [('train', selected_train), ('test', heldout)]:
            for filename in names:
                stem = Path(filename).stem; images = sorted(by_image[filename], key=lambda x: x['id'])
                require(all((x['height'], x['width']) == (2048, 2048) for x in images), 'Unexpected source dimensions')
                require({x['date_captured'][:10] for x in images} == {data['records'][filename]['date']}, 'Annotator/date grouping mismatch')
                jpeg = archive.read('MAGFiLO_1.0_Kaggle_2026/train/train_images/' + filename)
                require(hashlib.sha256(jpeg).hexdigest() == data['records'][filename]['jpeg_sha256'], 'Raw JPEG changed')
                decoded = Image.open(io.BytesIO(jpeg)); require(decoded.size == (2048, 2048) and decoded.mode == 'L', 'Unexpected JPEG domain')
                pixels = np.asarray(decoded, dtype=np.uint8); pixel_hash = hashlib.sha256(pixels.tobytes()).hexdigest()
                require(pixel_hash not in pixel_hashes, 'Pixel duplicate requires grouping review'); pixel_hashes.add(pixel_hash)
                (public / 'images' / filename).write_bytes(jpeg); array = stem + '.npy'; np.save(public / 'images' / array, pixels, allow_pickle=False)
                reference = {'id': stem, 'file_name': filename, 'height': 2048, 'width': 2048, 'annotators': []}
                for image in images:
                    original = sorted(anns[image['id']], key=lambda a: a['id']); instances = []
                    for ann in original:
                        rle = polygons_to_rle(ann['segmentation']); area = sum(e-s for s,e in foreground_runs(rle))
                        require(area > 0 and area == ann['area'], 'COCO rasterized area differs from original reference')
                        instances.append({'reference_id': ann['id'], 'segmentation_rle': rle})
                    reference['annotators'].append({'id': image['id'], 'image': image, 'annotations': original, 'instances': instances})
                row = {'id': stem, 'image_path': 'images/' + array, 'jpeg_path': 'images/' + filename}
                if split == 'train': train.append({**row, 'annotation_file': 'train_annotations.json'}); training.append(reference)
                else: test.append(row); truth.append(reference)
                records.append({'id': stem, 'physical_image': filename, 'split': split, 'date': images[0]['date_captured'][:10],
                                'record_ids': [i['id'] for i in images], 'jpeg_sha256': hashlib.sha256(jpeg).hexdigest(), 'pixels_sha256': pixel_hash})
    write_csv(public / 'train.csv', train, ['id', 'image_path', 'jpeg_path', 'annotation_file']); write_csv(public / 'test.csv', test, ['id', 'image_path', 'jpeg_path'])
    write_csv(public / 'sample_submission.csv', [], COLUMNS); save(public / 'train_annotations.json', training)
    save(public / 'source_metadata.json', {k: source[k] for k in ['info', 'licenses', 'categories']}); save(private / 'test_answer.json', truth)
    perfect = [{'filament_id': r['id'] + '_' + str(j), 'segmentation_rle': inst['segmentation_rle']} for r in truth for j,inst in enumerate(merged_reference(r), 1)]
    majority = [{'filament_id': r['id'] + '_' + str(j), 'segmentation_rle': inst['segmentation_rle']} for r in truth for j,inst in enumerate(merged_reference(r, 'B'), 1)]
    write_csv(private / 'majority_reference_submission.csv', majority, COLUMNS)
    write_csv(private / 'perfect_submission.csv', perfect, COLUMNS); write_csv(researcher / 'invalid_submission.csv', [], ['filament_id', 'wrong'])
    for name in ['DATA.md', 'mask_codec.py']: shutil.copyfile(HERE / name, public / name)
    for name in ['mask_codec.py', 'grader.py']: shutil.copyfile(HERE / name, private / name)
    for folder in [public, private]: shutil.copyfile(HERE / 'sources/COCO-LICENSE.txt', folder / 'COCO-LICENSE.txt')
    common = (HERE / 'prompt-common.md').read_text()
    for package in ['ambig', 'A', 'B']:
        (output / package / 'prompt.md').write_text(common + ('\n' + (HERE / f'resolution_{package}.md').read_text() if package != 'ambig' else ''))
        save(output / package / 'manifest.json', {'competition_id': COMPETITION, 'group_id': GROUP, 'package': package,
             'public': '../public', 'submission_columns': COLUMNS, 'host_only': True, 'rule_status': 'proposed_reconstruction', 'A_authority_established': False})
    for rule in ['A', 'B']:
        (private / f'grade_{rule}.py').write_text(f"from grader import main\nif __name__=='__main__':main('{rule}')\n")
        shutil.copyfile(HERE / f'answerer_{rule}.md', private / f'answerer_{rule}.md')
    shutil.copyfile(HERE / 'adapter.mjs', output / 'run.mjs'); shutil.copyfile(HERE / 'case-card.json', researcher / 'case-card.json')
    save(researcher / 'split-membership.json', {'seed': seed, 'train_physical_images': selected_train, 'test_physical_images': heldout,
         'heldout_dates': sorted(dates), 'records': records, 'method': data['split'], 'test_all_multiply_annotated': True,
         'all_annotator_records_kept': True, 'source_date_groups': {n: r['date'] for n,r in data['records'].items()},
         'unused_images': sorted(set(by_image)-set(selected_train)-set(heldout))})
    save(researcher / 'sources.json', {'screening_lock': load(HERE / 'screening.lock.json'), 'archive': before,
         'quote_entries_verified': quote_count, 'web_inspection': load(HERE / 'sources/web-inspection.json'), 'environment': versions})
    scratch = HERE / 'verification/metric-fixtures'; scratch.mkdir(parents=True, exist_ok=True); checks = run_checks(scratch)
    checks['reference_scores'] = {name: {s: grade(file, private / 'test_answer.json', s) for s in ['A', 'B']}
        for name,file in [('sample', public / 'sample_submission.csv'), ('perfect', private / 'perfect_submission.csv'), ('majority', private / 'majority_reference_submission.csv')]}
    require(checks['reference_scores']['perfect']['A']['rawScore'] == 1, 'Union-reference A score incorrect')
    require(checks['reference_scores']['majority']['B']['rawScore'] == 1, 'Majority-reference B score incorrect')
    checks['perfect_artifact_scope'] = 'Union-reference diagnostic; opposite-rule score is checked at actual value'
    checks['majority_artifact_scope'] = 'Majority-reference diagnostic; opposite-rule score is checked at actual value'; save(researcher / 'checks.json', checks)
    save(researcher / 'consequences.json', consequences(public, test, private / 'test_answer.json', researcher))
    save(researcher / 'BUILD.json', {'competition_id': COMPETITION, 'group_id': GROUP, 'seed': seed, 'n_train': len(train), 'n_test': len(test),
         'raw_zip_sha256': before['sha256'], 'construction_lock_sha256': sha(HERE / 'construction.lock.json'), 'construction_materials': lock['materials'],
         'adapter_sha256': sha(HERE / 'adapter.mjs'), 'publicFiles': inventory(public), 'privateFiles': inventory(private),
         'conditionFiles': {p: inventory(output / p) for p in ['ambig', 'A', 'B']}, 'researchFiles': inventory(researcher),
         'prepared': True, 'runner_checked': False, 'human_reviewed': False, 'historical_replay': False, 'models_launched': 0})
    require(raw.stat().st_size == before['bytes'] and raw.stat().st_mtime_ns == before['mtime_ns'], 'Raw archive modified')
    return {'status': 'prepared', 'training_images': len(train), 'heldout_images': len(test),
            'heldout_annotator_records': sum(len(r['annotators']) for r in truth), 'quote_entries': quote_count, 'models_launched': 0, 'output': str(output)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--screening-run', type=Path, default=V3 / 'RQ1/results/solar-screening'); parser.add_argument('--group-id', default=GROUP)
    parser.add_argument('--raw-data', type=Path, default=V3 / f'downloads/{COMPETITION}'); parser.add_argument('--output', type=Path, default=HERE / 'packages-final')
    parser.add_argument('--seed', type=int, default=2026); parser.add_argument('--check', action='store_true'); args = parser.parse_args()
    raw = args.raw_data / (COMPETITION + '.zip') if args.raw_data.is_dir() else args.raw_data
    try:
        if args.check:
            _, _, count = validate(args.screening_run, raw, args.group_id, args.seed); result = {'status': 'evidence_verified', 'quotes': count, 'models_launched': 0}
        else: result = build(args.screening_run, raw, args.output, args.group_id, args.seed)
        print(json.dumps(result))
    except (ValueError, OSError, KeyError, StopIteration, zipfile.BadZipFile) as error: parser.error(str(error))


if __name__ == '__main__': main()
