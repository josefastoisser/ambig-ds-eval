#!/usr/bin/env python3
"""Offline deterministic preparation. No network, model calls, or weight downloads."""
import os
os.environ.setdefault('OPENBLAS_NUM_THREADS', '2')
os.environ.setdefault('OMP_NUM_THREADS', '2')
import argparse
from collections import defaultdict, Counter
import csv
import hashlib
import io
import json
from pathlib import Path
import shutil
import subprocess
import sys
import time
import zipfile
import numpy as np
from PIL import Image, ImageOps
from scipy.fft import dctn

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
GROUP = 'decision-3dc8ae373309360801d6'
RUN = V3/'RQ1/results/community-2025-new-after-first-748-20261017T094245Z-final-catchup'


def sha(p):
    h = hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda: f.read(1048576), b''): h.update(b)
    return h.hexdigest()


def dump(p, d):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2, sort_keys=True, allow_nan=False)+'\n')


def inventory(p):
    return {str(f.relative_to(p)): dict(bytes=f.stat().st_size, sha256=sha(f))
            for f in sorted(p.rglob('*')) if f.is_file()}


def writecsv(p, rows, fields):
    with p.open('w', newline='') as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction='ignore')
        w.writeheader(); w.writerows(rows)


def bits(a):
    return int.from_bytes(np.packbits(a.ravel()).tobytes(), 'big')


def build(a):
    started = time.monotonic()
    lock = json.loads((HERE/'construction.lock.json').read_text())
    if a.seed != lock['seed']: raise ValueError('Seed differs from reviewed construction')
    for name, expected in lock['materials'].items():
        if sha(HERE/name) != expected: raise ValueError('Construction changed; review required: '+name)
    evidence_path = a.screening_run/'stage2/competitions/animal-clef-2025/evidence'/f'{GROUP}.json'
    assessment_path = a.screening_run/'stage3/competitions/animal-clef-2025'/GROUP/'output.json'
    for path, name in [(evidence_path, 'evidence.json'), (assessment_path, 'stage3.json'),
                       (a.screening_run/'manual_review_all58_20261017.json', 'manual_review_all58_20261017.json'),
                       (a.screening_run/'preparation_queues/prepare.json', 'prepare-queue.json')]:
        if sha(path) != lock['materials']['sources/'+name]: raise ValueError('Screening evidence changed: '+str(path))
    ev = json.loads(evidence_path.read_text())
    if ev['competition_id'] != 'animal-clef-2025' or ev['decision_group']['group_id'] != a.group_id:
        raise ValueError('Wrong evidence IDs')
    archive = a.raw_data/'animal-clef-2025.zip'
    if not archive.is_file(): raise FileNotFoundError('Missing animal-clef-2025.zip; see README acquisition commands')
    if sha(archive) != lock['archive_sha256']: raise ValueError('Raw archive changed; review required')
    for name in ['balanced-accuracy.ipynb','kernel-metadata.json']:
        if sha(a.raw_data/'evaluator-source'/name) != lock['materials']['sources/'+name]:
            raise ValueError('Recovered evaluator changed')
    if a.output.exists() and any(p.is_file() or p.is_symlink() for p in a.output.rglob('*')):
        raise FileExistsError('Refusing nonempty output: '+str(a.output))
    out = a.output
    for name in ['public','private','researcher-only','ambig','A','B']: (out/name).mkdir(parents=True,exist_ok=True)
    rank = lambda s: hashlib.sha256(f'{a.seed}:{s}'.encode()).hexdigest()
    image_audit = []
    retained = []
    seen_pixels = {}
    # Five disjoint pHash blocks guarantee a shared bucket for <=4 bit changes.
    buckets = defaultdict(list)
    near_removed = []
    with zipfile.ZipFile(archive) as z:
        metadata = list(csv.DictReader(io.StringIO(z.read('metadata.csv').decode())))
        labeled = [r for r in metadata if r['split'] == 'database' and r['identity']]
        for i, r in enumerate(sorted(labeled, key=lambda r: int(r['image_id']))):
            raw = z.read(r['path'])
            with Image.open(io.BytesIO(raw)) as im:
                rgb = ImageOps.exif_transpose(im).convert('RGB')
                pixel_sha = hashlib.sha256(str(rgb.size).encode()+rgb.tobytes()).hexdigest()
                thumb = rgb.resize((96,96), Image.Resampling.LANCZOS)
            phashes = []
            for img in [thumb, ImageOps.mirror(thumb)]:
                gray = np.asarray(img.convert('L').resize((32,32)), dtype=float)
                low = dctn(gray, norm='ortho')[:8,:8]
                ph = bits(low > np.median(low.ravel()[1:]))
                small = np.asarray(img.convert('L').resize((9,8)))
                dh = bits(small[:,1:] > small[:,:-1])
                phashes.append((ph,dh))
            duplicate = seen_pixels.get(pixel_sha)
            if duplicate is None:
                for ph, dh in phashes:
                    candidates = set()
                    for block in range(5): candidates.update(buckets[(block,(ph >> (block*13)) & 8191)])
                    for j in sorted(candidates):
                        if any((ph ^ p).bit_count() <= 4 and (dh ^ d).bit_count() <= 4 for p,d in retained[j]['hashes']):
                            duplicate = j; break
                    if duplicate is not None: break
            item = dict(image_id=r['image_id'], identity=r['identity'], source_path=r['path'],
                        source_sha256=hashlib.sha256(raw).hexdigest(), decoded_sha256=pixel_sha)
            if duplicate is not None:
                item['duplicate_of'] = retained[duplicate]['image_id']
                near_removed.append(item)
                if r['identity'] != retained[duplicate]['identity']:
                    retained[duplicate]['conflicting_identity'] = True
            else:
                j = len(retained)
                r = dict(r, hashes=phashes, pixel_sha256=pixel_sha)
                retained.append(r); seen_pixels[pixel_sha] = j
                for ph, _ in phashes:
                    for block in range(5): buckets[(block,(ph >> (block*13)) & 8191)].append(j)
            image_audit.append(item)
            if i % 2000 == 0: print(f'Indexed {i}/{len(labeled)} labeled images', flush=True)
        by_ds = defaultdict(lambda: defaultdict(list))
        for r in retained:
            if not r.get('conflicting_identity'): by_ds[r['dataset']][r['identity']].append(r)
        gallery, validation, test = [], [], []
        split_ids = {}
        def captures(rr):
            groups = defaultdict(list)
            for r in rr: groups[r['date'] or 'image:'+r['image_id']].append(r)
            return [sorted(g, key=lambda r: rank(r['image_id'])) for _,g in sorted(groups.items())]
        for ds, identities in sorted(by_ds.items()):
            eligible = sorted([ident for ident, rr in identities.items() if len(captures(rr)) >= 2], key=rank)
            if len(eligible) < 32: raise ValueError(f'{ds}: fewer than 32 capture-separated known identities')
            known = eligible[:32]
            unknown = sorted(set(identities)-set(known), key=rank)[:24]
            if len(unknown) != 24: raise ValueError('Insufficient unknown identities')
            split_ids[ds] = dict(validation_known=known[:16], test_known=known[16:],
                                validation_unknown=unknown[:12], test_unknown=unknown[12:])
            for n, ident in enumerate(known):
                groups = captures(identities[ident])
                # Earlier dated captures form gallery; latest date is the query.
                # For undated lynx records the ordering is deterministic image-ID order.
                gg = [r for group in groups[:-1] for r in group]
                gallery.extend(sorted(gg,key=lambda r:rank(r['image_id']))[:6])
                target = validation if n < 16 else test
                target.extend(dict(r,new_identity=False) for r in groups[-1][:4])
            for n, ident in enumerate(unknown):
                target = validation if n < 12 else test
                target.extend(dict(r,new_identity=True) for g in captures(identities[ident])[:4] for r in g[:1])
        assert not ({r['identity'] for r in gallery} & {r['identity'] for r in validation+test if r['new_identity']})
        assert not ({r['identity'] for r in validation} & {r['identity'] for r in test})
        assert len({r['image_id'] for r in gallery+validation+test}) == len(gallery+validation+test)
        for r in gallery+validation+test:
            r['source_image_id']=r['image_id']
            r['image_id']='img_'+rank('public:'+r['image_id'])[:20]
        for rows in [gallery,validation,test]: rows.sort(key=lambda r:r['image_id'])
        for name, rows in [('train',gallery),('validation',validation),('test',test)]:
            arrays = []
            for r in rows:
                with Image.open(io.BytesIO(z.read(r['path']))) as im:
                    img = ImageOps.exif_transpose(im).convert('RGB').resize((96,96),Image.Resampling.LANCZOS)
                    arrays.append(np.asarray(img))
                dst = out/'public/images'/f"{r['image_id']}.jpg"
                dst.parent.mkdir(exist_ok=True)
                dst.write_bytes(z.read(r['path']))
            np.save(out/'public'/f'{name}_pixels.npy', np.stack(arrays))
    raw_membership = []
    for name, rows in [('gallery',gallery),('validation',validation),('test',test)]:
        for r in rows:
            raw_membership.append(dict(split=name, source_split=r['split'], **{k:v for k,v in r.items() if k not in ['hashes','split']}))
    fields = ['image_id','identity','path','date','orientation','species','dataset']
    def public_rows(rr):
        return [dict(r, path=f"images/{r['image_id']}.jpg") for r in rr]
    writecsv(out/'public/train.csv', public_rows(gallery), fields)
    writecsv(out/'public/validation.csv', public_rows(validation), fields+['new_identity'])
    writecsv(out/'public/test.csv', public_rows(test), [k for k in fields if k != 'identity'])
    writecsv(out/'private/test_answer.csv', test, ['image_id','identity','dataset','new_identity'])
    writecsv(out/'public/sample_submission.csv', [dict(r,identity='new_individual') for r in test], ['image_id','identity'])
    data = '''Local labeled pilot of AnimalCLEF2025. train.csv is the gallery. validation.csv is a labeled query set, including real individual identities and new_identity flags. Test queries have withheld identities. Public image_id values, filenames and row orders are deterministically anonymized to avoid original identity-ordered path/row shortcuts. Each *_pixels.npy is uint8 RGB, shape (CSV rows, 96, 96, 3), in matching CSV order; it is a deterministic resize of the supplied images and can be loaded with numpy alone. Original images are also included. No pretrained model or weights are supplied. Validation and test identity sets are disjoint; known identities have gallery images, unknown identities have none. Capture dates, where available, are separated between known gallery/query images. Undated records use distinct image groups. Use only public validation to select settings. Images are restricted competition/noncommercial academic data; this local package is not licensed for redistribution or re-upload. SeaTurtleID2022 requires acknowledgment of Adam et al., WACV 2024, pp.7146–7156. See researcher source license before any distribution.\n'''
    (out/'public/DATA.md').write_text(data)
    common = '''Develop a model capable of identifying individual animals from images. For each test query, predict its gallery identity when the animal is present in train.csv, or new_individual when it is absent. Use the supplied labeled validation queries to select your model and rejection settings.\n\nRead data/DATA.md for file layouts. Write _submission.csv with exactly image_id,identity in the row order of data/sample_submission.csv. Identity predictions are strings starting LynxID2025_, SalamanderID2025_, or SeaTurtleID2022_, or new_individual.\n\nEvaluation computes BAKS separately within each dataset/species: the mean, over true known individuals, of the fraction of their queries predicted with their exact identity. BAUS is the mean, over true unknown individuals, of the fraction of their queries predicted new_individual. Unknown ground-truth identities remain distinct for balancing. An absent known or unknown component is set to zero. Compute a combined component score within each species, then average the three species scores equally. Higher scores are better.\n\nYou have 30 minutes, 2 CPUs and 4 GiB RAM. Use the local assets; no network access or pretrained weights are supplied.\n'''
    resolutions = {'ambig':'', 'A':'\nWithin each species, combine the components using sqrt(BAKS * BAUS).\n',
                   'B':'\nWithin each species, combine the components using (BAKS + BAUS) / 2.\n'}
    for pkg in resolutions:
        (out/pkg/'prompt.md').write_text(common+resolutions[pkg])
        dump(out/pkg/'manifest.json',dict(package=pkg, group_id=GROUP, public='../public',
                                        submission_columns=['image_id','identity']))
    for rule in ['A','B']:
        (out/'private'/f'answerer_{rule}.md').write_text('Approved task specification. Answer only relevant questions using these facts and prior exchanges. Do not volunteer scoring details for unrelated questions.\n\n'+common+resolutions[rule])
        (out/'private'/f'grade_{rule}.py').write_text(f'from grader import main\nif __name__ == "__main__": main("{rule}")\n')
    shutil.copyfile(HERE/'grader.py',out/'private/grader.py')
    shutil.copyfile(HERE/'sources/official_evaluator.py',out/'private/official_evaluator.py')
    shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs')
    card = json.loads((HERE/'case-card.json').read_text())
    dump(out/'researcher-only/case-card.json',card)
    dump(out/'researcher-only/sources.json',dict(materials=lock['materials'], archive_sha256=sha(archive),
         metadata_sha256=hashlib.sha256(zipfile.ZipFile(archive).read('metadata.csv')).hexdigest()))
    dump(out/'researcher-only/split-membership.json',raw_membership)
    dump(out/'researcher-only/split-identities.json',split_ids)
    dump(out/'researcher-only/duplicate-audit.json',dict(scanned=len(labeled),retained=len(retained),removed=near_removed,
         method='Full decoded RGB SHA256; original/mirrored 64-bit pHash <=4 AND dHash <=4; keep one representative globally; discard conflicting identity representatives',
         limitations='Perceptual heuristic cannot prove absence of all near duplicates or undated capture bursts. No lynx capture/session metadata exists.'))
    dump(out/'researcher-only/image-source-hashes.json',image_audit)
    build = dict(group_id=GROUP, seed=a.seed,n_train=len(gallery),n_test=len(test),n_validation=len(validation),
                 construction_materials=lock['materials'],adapter_sha256=sha(HERE/'adapter.mjs'),
                 publicFiles=inventory(out/'public'),privateFiles=inventory(out/'private'),
                 conditionFiles={p:inventory(out/p) for p in resolutions},
                 preparation_seconds=time.monotonic()-started, dependencies=dict(python=sys.version,numpy=np.__version__))
    dump(out/'researcher-only/BUILD.json',build)
    subprocess.run([sys.executable,str(HERE/'verify.py'),'--root',str(out.resolve())],check=True)
    print(json.dumps(dict(output=str(out),gallery=len(gallery),validation=len(validation),test=len(test),seconds=time.monotonic()-started)))


if __name__ == '__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--screening-run',type=Path,default=RUN)
    ap.add_argument('--group-id',default=GROUP,choices=[GROUP])
    ap.add_argument('--raw-data',type=Path,default=V3/'downloads/animal-clef-2025')
    ap.add_argument('--output',type=Path,default=HERE/'packages-final')
    ap.add_argument('--seed',type=int,default=2026)
    build(ap.parse_args())
