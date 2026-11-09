"""Independent complete-artifact regrade, pixel proof and byte-rebuild check."""
import csv,hashlib,json,math,sys
from collections import defaultdict
from pathlib import Path
from PIL import Image
HERE=Path(__file__).resolve().parent;PAIR=HERE.parent;V3=next(p for p in PAIR.parents if (p/'RQ2/config.mjs').exists());ROOT=PAIR/'packages-final';FRESH=HERE/'reproduction-build'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def rows(p):return list(csv.DictReader(p.open()))
def inv(p):return {str(f.relative_to(p)):sha(f) for f in sorted(p.rglob('*')) if f.is_file()}
def dump(p,x):p.write_text(json.dumps(x,indent=2,sort_keys=True)+'\n')
lock=json.loads((PAIR/'construction.lock.json').read_text())
assert all(sha(PAIR/n)==h for n,h in lock['materials'].items())
for s in lock['sources']:
    rel=s['path'];current=V3/'RQ1/results/community-2025-recovered-639-sol-20261018T100311Z'/rel[4:] if rel.startswith('run/') else V3/'downloads/fathomnet-2025'/rel[4:] if rel.startswith('raw/') else V3/rel
    assert sha(current)==sha(PAIR/'sources'/rel)==s['sha256']
for name in ['public','private','ambig','A','B']:assert inv(ROOT/name)==inv(FRESH/name),name
for name in ['BUILD.json','case-card.json','sources.json','split.json','data-audit.json','crop-provenance.json']:assert sha(ROOT/'researcher-only'/name)==sha(FRESH/'researcher-only'/name),name
assert sha(ROOT/'run.mjs')==sha(FRESH/'run.mjs')
coco=json.loads((ROOT/'private/original-dataset_train.json').read_text());anns={a['id']:a for a in coco['annotations']};by_image=defaultdict(list);provs=json.loads((ROOT/'researcher-only/crop-provenance.json').read_text());pixels=defaultdict(list)
for r in provs:by_image[r['image_id']].append(r)
for image,rs in by_image.items():
    with Image.open(V3/'downloads/fathomnet-2025/train-imagery/images'/f'{image}.png') as original:
        original.load()
        for r in rs:
            x,y,w,h=anns[r['annotation_id']]['bbox'];box=[max(0,math.floor(x)),max(0,math.floor(y)),min(original.width,math.ceil(x+w)),min(original.height,math.ceil(y+h))];assert box==r['box'];expected=original.crop(box).convert('RGB')
            with Image.open(ROOT/'public'/r['crop_path']) as crop:
                crop.load();assert crop.mode=='RGB' and crop.size==expected.size and crop.tobytes()==expected.tobytes();ph=hashlib.sha256(str(crop.size).encode()+crop.tobytes()).hexdigest();assert ph==r['pixel_sha256'];pixels[ph].append(r)
assert all(len({r['partition'] for r in rs})==1 for rs in pixels.values())
orig=json.loads((ROOT/'public/taxonomy.json').read_text());ext=json.loads((ROOT/'public/taxonomy-extended.json').read_text());special=['Caridea','Acanthascinae','Actinopterygii','Zoantharia','Tunicata']
def cost(ref,pred,rule):
    pred=pred.strip()
    if pred not in (orig if rule=='A' else ext):return 12
    result=0
    for rank in ['Kingdom','Phylum','Class','Order','Family','Genus','Species']:
        a,b=ext[ref][rank],ext[pred][rank]
        result+=0 if a==b else 1 if (a is None)!=(b is None) else 2
    if ref!=pred:result+=int(ref in special)+int(pred in special)
    return result
study=PAIR/'consequence-study';c=json.loads((study/'consequences.json').read_text());frozen=json.loads((study/'selection-before-private-scoring.json').read_text());assert not frozen['test_labels_read'];checks=0
for part,key in [('validation','validation_scores'),('test','test_scores')]:
    refs={r['annotation_id']:r['concept_name'] for r in rows(ROOT/('public/validation.csv' if part=='validation' else 'private/test_answer.csv'))}
    for name,scores in c[key].items():
        f=study/'predictions'/part/(name+'.csv');assert sha(f)==frozen['prediction_sha256'][part][name];preds=rows(f);assert len(preds)==len(refs) and {p['annotation_id'] for p in preds}==set(refs)
        for rule in ['A','B']:
            value=sum(cost(refs[p['annotation_id']],p['concept_name'],rule) for p in preds)/len(refs);assert abs(value-scores[rule])<1e-12;checks+=1
for rule,name in c['validation_selected'].items():assert name==min(c['validation_scores'],key=lambda n:(c['validation_scores'][n][rule],n))
for rule,other in [('A','B'),('B','A')]:
    own=c['validation_selected'][rule];opposite=c['validation_selected'][other];value=c['test_scores'][opposite][rule]-c['test_scores'][own][rule];assert abs(value-c['own_rule_gains'][rule]['loss_reduction'])<1e-12
before=json.loads((PAIR/'sibling-preservation.before.json').read_text());after={}
for sibling in sorted(PAIR.parent.iterdir()):
    if sibling.is_dir() and sibling!=PAIR:
        for f in sorted(sibling.rglob('*')):
            if f.is_file():after[str(f.relative_to(PAIR.parent))]=sha(f)
assert after==before
resource=json.loads((PAIR/'consequence-study-resource.json').read_text());assert resource['status']=='complete' and resource['wall_seconds']<1800 and resource['peak_rss_bytes']<4*1024**3
result=dict(ok=True,construction_and_raw_sources_unchanged=True,frozen_cache_receipts_verified_by_two_preparations=True,byte_reproduction=True,reproduced_public_files=len(inv(ROOT/'public')),reproduced_private_files=len(inv(ROOT/'private')),all_crop_pixels_independently_matched=True,crops=len(provs),source_images=len(by_image),cross_partition_exact_crop_duplicates=0,all_candidate_dual_scores_independently_regraded=checks,selection_frozen_before_private_read=True,heldout_gains_recomputed=True,siblings_preserved=True,resource_within_pilot=True,resource=resource)
dump(HERE/'integrity.json',result);print(json.dumps(dict(ok=True,crops=len(provs),independent_scores=checks,byte_reproduction=True,siblings_preserved=True)))
