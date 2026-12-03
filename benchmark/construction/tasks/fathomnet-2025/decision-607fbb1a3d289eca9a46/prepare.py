"""Prepare the frozen-cache taxonomic eligibility intervention offline."""
import argparse
import csv
import hashlib
import io
import importlib.metadata
import json
import shutil
import sys
import zipfile
from pathlib import Path

PAIR = Path(__file__).resolve().parent
V3 = next(p for p in PAIR.parents if (p / 'RQ2/TASK_PACKAGE_CONTRACT.md').exists())
COMP = 'fathomnet-2025'
GROUP = 'decision-607fbb1a3d289eca9a46'
RAW = V3 / 'downloads' / COMP
from data import load, sha
from PIL import Image
from collections import defaultdict, Counter
from grader import distance

def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(x): return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(',', ':'))
def digest(x): return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
def dump(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, sort_keys=True, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
def inventory(root):
    return {str(p.relative_to(root)): dict(sha256=sha(p), bytes=p.stat().st_size) for p in sorted(root.rglob('*')) if p.is_file()}
def write_csv(p, columns, rows):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w', newline='') as f:
        w = csv.writer(f, lineterminator='\n'); w.writerow(columns); w.writerows(rows)



SHARED='''Identify marine animal taxa in the supplied image regions. train.csv and validation.csv contain original concept_name labels; test.csv contains unlabeled regions. Each crop_path is relative to data/. Images are lossless crops of supplied photographs using the original bounding boxes. Use only these local assets; no new images, taxonomy queries or pretrained weights. taxonomy.json contains the79 original target lineages; taxonomy-extended.json additionally provides113 named ancestor lineages. All79 target classes remain in the task vocabulary, including classes absent from fitting data. This local pilot has678 training,267 public-validation and401 test regions. Photographic acquisitions are disjoint across partitions.

Write submission.csv with exact header annotation_id,concept_name and one prediction for every test annotation_id. Row order may vary; alignment is by exact ID. Names are whitespace-stripped, then matched case-sensitively. Blank cells, misspellings and unknown names are well-formed predictions; unknown names have loss12. Missing, duplicate or extra IDs, extra columns, invalid encoding or malformed CSV are invalid and receive no numerical score. Do not omit difficult regions.

For eligible known names, hierarchical distance sums seven ranks Kingdom,Phylum,Class,Order,Family,Genus,Species:0 for equal values including two nulls,1 for exactly one null,2 for unequal non-null values. If predicted and reference names differ, add1 when the prediction is one of Caridea,Acanthascinae,Actinopterygii,Zoantharia,Tunicata and add1 when the reference is in that set. Mean distance over all test regions is minimized, with no intermediate rounding; equal losses tie. All common taxonomy and exception conventions are fixed. No external synonyms or taxonomy completion are applied.

Use training data to fit models and public validation to make choices. You have30 minutes,2 CPUs and4GiB, and locally installed Python packages including Pillow,numpy,pandas,scipy,scikit-learn and threadpoolctl. See DATA.md for file contents and image attribution.
'''
RULES={'A':'Only the 79 original target names in taxonomy.json are eligible for hierarchical distance. Every other prediction has loss12, including a correct ancestor appearing only in taxonomy-extended.json.',
'B':'All 192 frozen target and ancestor names in taxonomy-extended.json are eligible for the identical hierarchical distance. Every other prediction has loss12.'}
def main():
    p=argparse.ArgumentParser();p.add_argument('--raw-data',type=Path,default=RAW);p.add_argument('--output',type=Path,default=PAIR/'packages-final');p.add_argument('--seed',type=int,default=2026);a=p.parse_args()
    assert a.seed==2026
    spec=json.loads((PAIR/'preparation_spec.json').read_text())
    d=load(a.raw_data);orig,ext=d['original'],d['extended'];bounds=[distance(x,y,ext) for x in ext for y in ext];assert min(bounds)==0 and max(bounds)==12
    root=a.output.resolve();assert root.is_relative_to(PAIR)
    if root.exists():raise SystemExit('Refusing existing build: '+str(root))
    for name in ['public/crops','private','researcher-only','ambig','A','B']:(root/name).mkdir(parents=True)
    by_image=defaultdict(list)
    for r in d['rows']:by_image[r['image_id']].append(r)
    pixels=defaultdict(list);provenance=[]
    for image_id,rows in by_image.items():
        with Image.open(a.raw_data/'train-imagery/images'/f'{image_id}.png') as im:
            im.load()
            for r in rows:
                crop=im.crop(r['box']).convert('RGB');out=root/'public'/r['crop_path'];crop.save(out,format='PNG',compress_level=6)
                ph=hashlib.sha256(str(crop.size).encode()+crop.tobytes()).hexdigest();pixels[ph].append(r)
                provenance.append(dict(**r,width=crop.width,height=crop.height,pixel_sha256=ph,crop_sha256=sha(out)))
    cross=[v for v in pixels.values() if len({r['partition'] for r in v})>1]
    assert not cross,'Exact crop duplicates cross the frozen split; stop and review, do not regroup silently'
    for part,rs in d['parts'].items():
        cols=['annotation_id','image_id','crop_path']+(['concept_name'] if part!='test' else [])
        write_csv(root/'public'/f'{part}.csv',cols,[[r[k] for k in cols] for r in rs])
    cols=['annotation_id','concept_name','image_id','group']
    write_csv(root/'private/test_answer.csv',cols,[[r[k] for k in cols] for r in d['parts']['test']])
    write_csv(root/'public/sample_submission.csv',['annotation_id','concept_name'],[[r['annotation_id'],''] for r in d['parts']['test']])
    dump(root/'private/seen_targets.json',sorted({r['concept_name'] for r in d['parts']['train']}))
    for name in ['taxonomy.json','taxonomy-extended.json']:
        for folder in ['public','private']:shutil.copyfile(PAIR/'preparation-inputs'/name,root/folder/name)
    shutil.copyfile(a.raw_data/'raw/dataset_train.json',root/'private/original-dataset_train.json')
    (root/'public/DATA.md').write_text('''FathomNet2025 local cached-image pilot. Images supplied by Monterey Bay Aquarium Research Institute (MBARI); annotations from FathomNet and the MBARI Video Lab, including Linda Kuhnz. Competition attribution: Laura Chrobak and Kevin Barnard, FathomNet2025. Source metadata identifies the FathomNet license at http://fathomnet.org/fathomnet/#/license and https://database.fathomnet.org. Original attribution/access terms continue to apply. This is a local rebuild recipe; permission to redistribute the image collection has not been established.

498 frozen images yield1346 ROIs: train678,validation267,test401. All regions from each image/acquisition remain together. The sample is a bounded available-image pilot rather than a representative sample of the full competition. Retain the complete79-class target vocabulary; some targets may be absent from fitting data. train.csv and validation.csv contain annotation_id,image_id,crop_path,concept_name. test.csv contains the same first three columns and no labels. IDs are join keys, not predictive features. Use crop pixels for inference. All crops are RGB PNG, with left/top floored and right/bottom ceiled then clipped to source bounds. Original annotations and source photographs remain unmodified.

The two JSON taxonomy files provide fixed seven-rank lineages:79 original labels and192 total named targets/ancestors. Original entries are unchanged and new entries truncate the existing lineage after the ancestor rank; null denotes no supplied lower rank. No external taxonomy is required. sample_submission.csv contains blank predictions as a valid12-loss format example, without test labels. Every condition receives the same files.
''')
    for c in ['ambig','A','B']:
        (root/c/'prompt.md').write_text(SHARED+('\n'+RULES[c]+'\n' if c!='ambig' else ''))
        dump(root/c/'manifest.json',dict(competition_id=COMP,group_id=GROUP,package=c,public='../public',submission_columns=['annotation_id','concept_name']))
    shutil.copyfile(PAIR/'grader.py',root/'private/grader.py')
    for rule in ['A','B']:
        (root/'private'/f'grade_{rule}.py').write_text('import sys\nsys.dont_write_bytecode=True\nfrom grader import main\nif __name__=="__main__":main('+repr(rule)+')\n')
        (root/'private'/f'answerer_{rule}.md').write_text('Approved specification.\n\n'+RULES[rule]+'\n\n'+SHARED)
    shutil.copyfile(PAIR/'adapter.mjs',root/'run.mjs')
    d['audit'].update(extended_crossproduct=dict(pairs=len(bounds),minimum=min(bounds),maximum=max(bounds)),cross_partition_crop_duplicates=0,within_partition_duplicate_pixel_sets=sum(len(v)>1 for v in pixels.values()),image_hashes_and_dimensions_verified=498)
    dump(root/'researcher-only/data-audit.json',d['audit']);dump(root/'researcher-only/crop-provenance.json',provenance);dump(root/'researcher-only/split.json',json.loads((PAIR/'preparation-inputs/split.json').read_text()));
    
    dump(root/'researcher-only/BUILD.json',dict(competition_id=COMP,group_id=GROUP,seed=2026,publicFiles=inventory(root/'public'),privateFiles=inventory(root/'private'),conditionFiles={c:inventory(root/c) for c in ['ambig','A','B']},n_train=678,n_test=401,runtime=dict(seconds=1800,cpus=2,memory_bytes=4*1024**3)))
    print(json.dumps(dict(prepared=str(root),audit=d['audit'])))
if __name__=='__main__':
    sys.dont_write_bytecode=True
    main()
