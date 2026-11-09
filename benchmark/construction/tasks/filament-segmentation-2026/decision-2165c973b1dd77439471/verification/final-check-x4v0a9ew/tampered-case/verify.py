"""Offline whole-image voting, original masks, COCO/CC, real outputs and reproduction."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.dont_write_bytecode = True
import prepare
from grader import grade, components_4, merged_reference, intersection
from mask_codec import polygons_to_rle, compress_counts, polygon_counts, foreground_runs, decode


def rows(path):
    with Path(path).open(newline='') as f: return list(csv.DictReader(f))


def verify(root, report):
    h = prepare.HERE; temp = h / 'temporary-builds'; temp.mkdir(exist_ok=True)
    require = prepare.require
    require(not report.exists(), 'Use a fresh verification report')
    raw = prepare.V3 / f'downloads/{prepare.COMPETITION}/{prepare.COMPETITION}.zip'
    screen = prepare.V3 / 'RQ1/results/solar-screening'
    _, before, quote_count = prepare.validate(screen, raw, prepare.GROUP, 2026)
    build = prepare.load(root / 'researcher-only/BUILD.json')
    for folder, key in [('public', 'publicFiles'), ('private', 'privateFiles')]: assert prepare.inventory(root / folder) == build[key]
    for package, expected in build['conditionFiles'].items():
        assert prepare.inventory(root / package) == expected
        prompt = (h / 'prompt-common.md').read_text() + ('\n' + (h / f'resolution_{package}.md').read_text() if package != 'ambig' else '')
        assert (root / package / 'prompt.md').read_text() == prompt
    assert (root / 'run.mjs').read_bytes() == (h / 'adapter.mjs').read_bytes()
    for name, item in build['researchFiles'].items(): assert prepare.sha(root / 'researcher-only' / name) == item['sha256']
    original_bytes = (root / 'private/source_annotations.json').read_bytes()
    assert prepare.sha(root / 'private/source_annotations.json') == before['annotation_sha256']
    source = json.loads(original_bytes)
    original_images = {i['id']: i for i in source['images']}; original_anns = {a['id']: a for a in source['annotations']}
    truth = prepare.load(root / 'private/test_answer.json'); training = prepare.load(root / 'public/train_annotations.json')
    split = prepare.load(root / 'researcher-only/split-membership.json')
    assert len(truth) == 12 and len(training) == 24
    assert [r['id'] for r in rows(root / 'public/test.csv')] == [r['id'] for r in truth]
    assert all(len(r['annotators']) > 1 for r in truth) and sum(len(r['annotators']) for r in truth) == 29
    assert sum(len(a['instances']) for r in truth for a in r['annotators']) == 223
    dates = {s: {r['date'] for r in split['records'] if r['split'] == s} for s in ['train', 'test']}
    assert dates['train'].isdisjoint(dates['test'])
    import numpy as np
    from scipy import ndimage
    from PIL import Image
    polygons = []
    for r in training + truth:
        expected_ids = sorted(i['id'] for i in source['images'] if i['file_name'] == r['file_name'])
        assert [a['id'] for a in r['annotators']] == expected_ids
        for a in r['annotators']:
            assert a['image'] == original_images[a['id']]
            expected_anns = sorted(x['id'] for x in source['annotations'] if x['image_id'] == a['id'])
            assert [ann['id'] for ann in a['annotations']] == expected_anns
            for ann, instance in zip(a['annotations'], a['instances']):
                assert ann == original_anns[ann['id']] and instance['reference_id'] == ann['id']
                assert instance['segmentation_rle'] == polygons_to_rle(ann['segmentation'])
                polygons.extend(ann['segmentation'])
        filename = r['file_name']; record = next(x for x in split['records'] if x['physical_image'] == filename)
        assert prepare.sha(root / 'public/images' / filename) == record['jpeg_sha256']
        with Image.open(root / 'public/images' / filename) as image: pixels = np.asarray(image, dtype=np.uint8)
        array = np.load(root / 'public/images' / (r['id'] + '.npy'), allow_pickle=False)
        assert np.array_equal(array, pixels) and array.shape == (2048, 2048)
    scratch = Path(tempfile.mkdtemp(prefix='final-check-', dir=h / 'verification'))
    binary = scratch / 'verify_codec'
    compilation = subprocess.run(['cc', '-O2', str(h / 'verify_codec.c'), str(h / 'sources/maskApi.c'), '-lm', '-o', str(binary)], capture_output=True, text=True)
    assert compilation.returncode == 0, compilation.stderr
    (scratch / 'compiler.stdout.txt').write_text(compilation.stdout + compilation.stderr)
    inputs = ''.join(f'{len(p)//2} 2048 2048 ' + ' '.join(format(v, '.17g') for v in p) + '\n' for p in polygons)
    (scratch / 'polygon-inputs.txt').write_text(inputs)
    c_result = subprocess.run([str(binary)], input=inputs, text=True, capture_output=True, check=True)
    (scratch / 'coco-output.txt').write_text(c_result.stdout)
    assert c_result.stdout.splitlines() == [compress_counts(polygon_counts(p)) for p in polygons]
    cc_counts = []
    for r in truth:
        votes = np.zeros((2048, 2048), dtype=np.uint16)
        for annotator in r['annotators']:
            foreground = np.zeros((2048, 2048), dtype=bool)
            for inst in annotator['instances']:
                foreground |= decode(inst['segmentation_rle'])
            votes += foreground
        item = {'id': r['id'], 'explicit_annotators': len(r['annotators']),
                'explicit_empty_records': sum(not a['instances'] for a in r['annotators']),
                'annotator_instance_counts': [len(a['instances']) for a in r['annotators']]}
        for rule in ['A', 'B']:
            expected_mask = votes > 0 if rule == 'A' else 2 * votes > len(r['annotators'])
            labels, count = ndimage.label(expected_mask, structure=np.array([[0,1,0],[1,1,1],[0,1,0]]))
            flat = labels.reshape(-1, order='F'); areas = np.bincount(labels.ravel()); seen = set()
            components = [foreground_runs(inst['segmentation_rle']) for inst in merged_reference(r, rule)]
            assert len(components) == count
            for component in components:
                label = int(flat[component[0][0]]); assert label > 0 and label not in seen; seen.add(label)
                assert all(np.all(flat[a:b] == label) for a,b in component)
                assert sum(b-a for a,b in component) == areas[label]
            assert sum(sum(b-a for a,b in component) for component in components) == int(expected_mask.sum())
            item[rule] = {'components': count, 'foreground_pixels': int(expected_mask.sum()), 'empty': count == 0}
        cc_counts.append(item)
    # Independent dense-frame verification of ROI encoding used by image-only outputs.
    from baseline import roi_rle
    rng = np.random.default_rng(2026)
    for _ in range(20):
        mask = rng.random((13, 17)) < .3; row0, col0 = int(rng.integers(0, 2035)), int(rng.integers(0, 2031))
        frame = np.zeros((2048, 2048), dtype=bool); frame[row0:row0+13, col0:col0+17] = mask
        assert np.array_equal(decode(roi_rle(mask, row0, col0)), frame)
    con = prepare.load(root / 'researcher-only/consequences.json')
    for name, candidate in con['candidates'].items():
        artifact = root / 'researcher-only' / candidate['artifact']
        assert prepare.sha(artifact) == candidate['artifact_sha256']
        for rule in ['A', 'B']: assert grade(artifact, root / 'private/test_answer.json', rule) == candidate['scores'][rule]
    # Coverage/order/suffix invariance on actual image-only predictions and raw refs.
    full = root / 'researcher-only' / con['candidates']['highpass_full']['artifact']
    content = rows(full); changed = scratch / 'reordered-suffixed.csv'
    prepare.write_csv(changed, [{**r, 'filament_id': r['filament_id'] + '_suffix'} for r in reversed(content)], ['filament_id', 'segmentation_rle'])
    changed_truth = scratch / 'reordered-references.json'
    modified = json.loads(json.dumps(truth))
    for r in modified:
        r['annotators'].reverse()
        for a in r['annotators']: a['instances'].reverse()
    prepare.save(changed_truth, list(reversed(modified)))
    for rule in ['A', 'B']:
        score = grade(changed, changed_truth, rule)
        assert score['status'] == 'passed' and abs(score['rawScore'] - con['candidates']['highpass_full']['scores'][rule]['rawScore']) < 1e-12
    # The shared row limit rejects257 nonempty masks without assigning scores.
    too_many = scratch / '257-instances.csv'; one = next(iter(content))
    prepare.write_csv(too_many, [{**one, 'filament_id': truth[0]['id'] + '_' + str(i)} for i in range(257)], ['filament_id','segmentation_rle'])
    assert all(grade(too_many, root / 'private/test_answer.json', rule)['status'] == 'failed' for rule in ['A', 'B'])
    reproduction = Path(tempfile.mkdtemp(prefix='reproduction-', dir=temp)) / 'packages'
    cwd = Path(tempfile.mkdtemp(prefix='fresh-cwd-', dir=temp))
    result = subprocess.run([sys.executable, str(h / 'prepare.py'), '--output', str(reproduction)], cwd=cwd, capture_output=True, text=True)
    (scratch / 'reproduction.stdout.txt').write_text(result.stdout + result.stderr); assert result.returncode == 0, result.stderr
    expected = {f'{folder}/{name}': item for folder,key in [('public','publicFiles'),('private','privateFiles'),('researcher-only','researchFiles')] for name,item in build[key].items()}
    expected.update({f'{pkg}/{name}': item for pkg, items in build['conditionFiles'].items() for name,item in items.items()})
    for name in ['run.mjs', 'researcher-only/BUILD.json']: expected[name] = {'bytes': (root / name).stat().st_size, 'sha256': prepare.sha(root / name)}
    assert prepare.inventory(reproduction) == expected
    guards = {}
    for name, flags, reason in [('seed',['--seed','2027'],'Unreviewed group or seed'),('group',['--group-id','wrong'],'Unreviewed group or seed'),
                              ('missing',['--raw-data',str(scratch/'missing.zip')],'Missing archive'),('changed',['--raw-data',str(scratch/'changed.zip')],'Changed raw archive')]:
        if name == 'changed': (scratch / 'changed.zip').write_bytes(b'changed')
        result = subprocess.run([sys.executable,str(h/'prepare.py'),'--output',str(temp/('guard-'+name)),*flags],capture_output=True,text=True)
        assert result.returncode == 2 and reason in result.stderr, result.stderr
        (scratch / (name + '.stderr.txt')).write_text(result.stderr); guards[name] = True
    result = subprocess.run([sys.executable,str(h/'prepare.py'),'--output',str(root)],capture_output=True,text=True)
    assert result.returncode == 2 and 'Refusing to overwrite' in result.stderr; guards['overwrite'] = True
    fixture = scratch / 'tampered-case'; fixture.mkdir()
    names = list(prepare.load(h/'construction.lock.json')['materials']) + ['construction.lock.json']
    for name in names:
        destination = fixture/name; destination.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(h/name,destination)
    for item in prepare.load(h/'screening.lock.json')['files']:
        destination = fixture/item['snapshot']; destination.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(h/item['snapshot'],destination)
    path = fixture/prepare.load(h/'screening.lock.json')['files'][0]['snapshot']; path.write_bytes(path.read_bytes()+b'\n')
    prepare.HERE = fixture
    try:
        try: prepare.validate(screen,raw,prepare.GROUP,2026)
        except ValueError as error: assert 'Frozen evidence changed' in str(error); guards['changed_evidence'] = True
        else: raise AssertionError('Changed evidence accepted')
    finally: prepare.HERE = h
    prepare.validate(screen,raw,prepare.GROUP,2026)
    assert raw.stat().st_size == before['bytes'] and raw.stat().st_mtime_ns == before['mtime_ns']
    output = {'ok': True, 'frozen_screening_files_verified': len(prepare.load(h/'screening.lock.json')['files']), 'original_embedded_records_verified': prepare.load(h/'screening.lock.json')['selected_original_records'], 'quotes_verified': quote_count,
              'original_annotation_JSON_bytes_unchanged': True, 'all_selected_annotation_objects_and_records_kept': True,
              'heldout_all_multiply_annotated': True, 'date_groups_disjoint': True, 'COCO_C_polygon_examples': len(polygons),
              'SciPy_4_connected_physical_images': len(truth), 'independent_dense_vote_and_CC_cases': 2*len(truth), 'component_counts': cc_counts, 'explicit_empty_records_in_raw_corpus': 0, 'empty_reference_images': {s:sum(r[s]['empty'] for r in cc_counts) for s in ['A','B']}, 'independent_ROI_RLE_examples': 20,
              'real_baselines_regraded': list(con['candidates']), 'ordering_and_suffix_invariance': True,
              'guards': guards, 'byte_identical_reproduction_files': len(expected), 'reproduction_path': str(reproduction.relative_to(h)),
              'audit_artifacts': str(scratch.relative_to(h)), 'related_case_and_sources_not_written': True, 'ZIP_and_screening_preserved': True,
              'models_launched': 0}
    report.parent.mkdir(parents=True,exist_ok=True); prepare.save(report,output)
    return output


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument('--root',type=Path,default=prepare.HERE/'packages-final')
    parser.add_argument('--output',type=Path,default=prepare.HERE/'verification/checks-final.json'); args = parser.parse_args()
    result = verify(args.root.resolve(),args.output.resolve()); print(json.dumps({'ok':result['ok'],'reproduced_files':result['byte_identical_reproduction_files'],'report':str(args.output)}))
