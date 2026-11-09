"""Frozen-cache validation, acquisition split and source taxonomy recovery."""
import ast, hashlib, json, math
from collections import Counter, defaultdict
from pathlib import Path
from PIL import Image
PAIR=Path(__file__).resolve().parent
V3=next(p for p in PAIR.parents if (p/'RQ2/TASK_PACKAGE_CONTRACT.md').exists())
RANKS=['Kingdom','Phylum','Class','Order','Family','Genus','Species']
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def load(raw,check_images=True):
    coco=json.loads((raw/'raw/dataset_train.json').read_text());images={i['id']:i for i in coco['images']};cats={c['id']:c['name'] for c in coco['categories']}
    receipts=json.loads((PAIR/'preparation-inputs/images.json').read_text());split=json.loads((PAIR/'preparation-inputs/split.json').read_text());ids={int(Path(r['path']).stem) for r in receipts}
    assert len(ids)==len(receipts)==498
    parent={i:i for i in ids};seen={}
    def find(i):
        while parent[i]!=i:parent[i]=parent[parent[i]];i=parent[i]
        return i
    for receipt in receipts:
        i=int(Path(receipt['path']).stem);p=raw/'train-imagery/images'/f'{i}.png';im=images[i]
        if check_images:
            assert p.stat().st_size==receipt['bytes'] and sha(p)==receipt['sha256'],f'Changed cached image {i}'
            with Image.open(p) as img:img.load();assert img.size==(im['width'],im['height'])
        url=im.get('coco_url','');date=(im.get('date_captured') or '').split(' ')[0]
        keys=[('bytes',receipt['sha256'])]+([('url',url),('acquisition',url.rsplit('/',1)[0])] if url else [])+([('date',date)] if date else [])
        for k in keys:
            if k in seen:parent[find(i)]=find(seen[k])
            else:seen[k]=i
    groups=defaultdict(list)
    for i in ids:groups[find(i)].append(i)
    group={i:min(v) for v in groups.values() for i in v};rows=[]
    for ann in sorted(coco['annotations'],key=lambda a:a['id']):
        i=ann['image_id']
        if i not in ids:continue
        g=group[i];part=['test','validation','train','train','train'][int(hashlib.sha256(f'2026:{g}'.encode()).hexdigest(),16)%5]
        x,y,w,h=ann['bbox'];im=images[i];box=[max(0,math.floor(x)),max(0,math.floor(y)),min(im['width'],math.ceil(x+w)),min(im['height'],math.ceil(y+h))]
        assert box[2]>box[0] and box[3]>box[1],f'Empty crop {ann["id"]}'
        rows.append(dict(annotation_id=ann['id'],image_id=i,group=g,partition=part,concept_name=cats[ann['category_id']],box=box,crop_path=f'crops/{ann["id"]}.png'))
    assert [{k:r[k] for k in ['annotation_id','image_id','group','partition']} for r in rows]==split['rows']
    parts={part:[r for r in rows if r['partition']==part] for part in ['train','validation','test']}
    counts={p:dict(images=len({r['image_id'] for r in rs}),acquisitions=len({r['group'] for r in rs}),annotations=len(rs),classes=len({r['concept_name'] for r in rs})) for p,rs in parts.items()};assert counts==split['counts']
    orig=json.loads((PAIR/'preparation-inputs/taxonomy.json').read_text());ext=json.loads((PAIR/'preparation-inputs/taxonomy-extended.json').read_text())
    nb=json.loads((raw/'evaluator-source/taxonomic-hierarchical-distance.ipynb').read_text());code='\n'.join(''.join(c['source']) for c in nb['cells'] if c['cell_type']=='code');tree=ast.parse(code)
    source_dict=[ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='taxonomic_concept_dict' for t in n.targets)][0]
    assert source_dict==orig and set(cats.values())==set(orig) and len(orig)==79
    derived=dict(orig)
    for name,lineage in orig.items():
        assert list(lineage)==RANKS
        for j,rank in enumerate(RANKS):
            ancestor=lineage[rank]
            if ancestor is None or ancestor in orig:continue
            value={r:lineage[r] if k<=j else None for k,r in enumerate(RANKS)}
            if ancestor in derived:assert derived[ancestor]==value,'Ambiguous ancestor '+ancestor
            derived[ancestor]=value
    assert derived==ext and len(ext)==192
    train={r['concept_name'] for r in parts['train']};unseen={p:dict(sorted(Counter(r['concept_name'] for r in rs if r['concept_name'] not in train).items())) for p,rs in parts.items()}
    audit=dict(counts=counts,cached_images=498,roi_count=len(rows),cached_bytes=sum(r['bytes'] for r in receipts),observed_classes=len({r['concept_name'] for r in rows}),unseen_from_train=unseen,all_79_targets_retained=True,empty_crops=0,group_reconstruction_matches=True,taxonomy_recovered_from_notebook=True,original_names=79,additional_ancestors=113,full_dataset=dict(images=len(images),annotations=len(coco['annotations']),categories=len(cats)),licenses=coco['licenses'],info=coco['info'])
    return dict(rows=rows,parts=parts,images=images,coco=coco,original=orig,extended=ext,audit=audit,source_tree=tree)
