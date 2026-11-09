"""Independent audit of staged image bytes, tensors and duplicate leakage."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
from PIL import Image, ImageOps
from scipy.fft import dctn


def audit(root):
    hashes=[];pixels=set();metadata=[]
    membership={r['image_id']:r for r in json.loads((root/'researcher-only/split-membership.json').read_text())}
    sources={r['image_id']:r for r in json.loads((root/'researcher-only/image-source-hashes.json').read_text())}
    for split in ['train','validation','test']:
        rows=pd.read_csv(root/'public'/f'{split}.csv',dtype=str)
        tensor=np.load(root/'public'/f'{split}_pixels.npy',mmap_mode='r')
        for i,r in rows.iterrows():
            assert r.image_id.startswith('img_') and r.path==f'images/{r.image_id}.jpg'
            p=root/'public'/r.path;m=membership[r.image_id]
            assert hashlib.sha256(p.read_bytes()).hexdigest()==sources[m['source_image_id']]['source_sha256']
            with Image.open(p) as im:
                if im.getexif() or 'comment' in im.info: metadata.append(r.image_id)
                rgb=ImageOps.exif_transpose(im).convert('RGB')
                h=hashlib.sha256(str(rgb.size).encode()+rgb.tobytes()).hexdigest()
                assert h==m['pixel_sha256'] and h not in pixels
                pixels.add(h)
                thumb=rgb.resize((96,96),Image.Resampling.LANCZOS)
                assert np.array_equal(np.asarray(thumb),tensor[i])
                pair=[]
                for img in [thumb,ImageOps.mirror(thumb)]:
                    low=dctn(np.asarray(img.convert('L').resize((32,32)),dtype=float),norm='ortho')[:8,:8]
                    ph=int.from_bytes(np.packbits((low>np.median(low.ravel()[1:])).ravel()).tobytes(),'big')
                    small=np.asarray(img.convert('L').resize((9,8)))
                    dh=int.from_bytes(np.packbits((small[:,1:]>small[:,:-1]).ravel()).tobytes(),'big')
                    pair.append((ph,dh))
                hashes.append((r.image_id,split,pair))
    near=[]
    for i,(x,sx,px) in enumerate(hashes):
        for y,sy,py in hashes[i+1:]:
            if any((a^c).bit_count()<=4 and (b^d).bit_count()<=4 for a,b in px for c,d in py):
                near.append([x,sx,y,sy])
    result=dict(ok=not near and not metadata,images=len(hashes),original_bytes_match_source=True,
                decoded_exact_duplicates=0,near_duplicate_pairs=near,image_metadata_or_comments=metadata,
                all_pixel_tensors_match_originals=True,opaque_ids_paths_and_order=True,
                limitation='Conservative perceptual-hash heuristic; no proof of complete undated capture-session independence.')
    (root/'researcher-only/image-leakage-audit.json').write_text(json.dumps(result,indent=2)+'\n')
    assert result['ok'],result
    print(json.dumps(result))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--root',type=Path,required=True);audit(ap.parse_args().root)
