"""Fetch the extra inputs case 020 needs beyond the Kaggle archive.

1. The 498 FathomNet images listed in preparation-inputs/images.json, from the public
   URLs given in the competition's dataset_train.json, into train-imagery/images/<id>.png.
2. The competition's public evaluator notebook (Kaggle: lauravchrobak/taxonomic-hierarchical-distance)
   into evaluator-source/, using the Kaggle CLI.

Usage: python3 fetch_images.py <data folder of fathomnet-2025>. Existing files are kept; safe to repeat.
"""
import json
from concurrent.futures import ThreadPoolExecutor
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTEBOOK = 'lauravchrobak/taxonomic-hierarchical-distance'


def fetch(url, target, size):
    temporary = target.with_name(target.name + '.download')
    request = urllib.request.Request(url, headers={'User-Agent': 'ambig-ds-release/1.0'})
    for attempt in range(5):
        try:
            with urllib.request.urlopen(request, timeout=300) as response, temporary.open('wb') as out:
                shutil.copyfileobj(response, out)
            if temporary.stat().st_size != size:  # a dropped connection can end a transfer early without an error
                raise OSError(f'incomplete download ({temporary.stat().st_size} of {size} bytes)')
            temporary.replace(target)
            return
        except OSError as error:
            temporary.unlink(missing_ok=True)
            if attempt == 4:
                raise SystemExit(f'Could not download {url}: {error}')
            time.sleep(10)


def main():
    data = Path(sys.argv[1]).resolve()
    coco = json.loads((data / 'dataset_train.json').read_text())
    images = {i['id']: i for i in coco['images']}
    wanted = json.loads((HERE / 'preparation-inputs/images.json').read_text())
    folder = data / 'train-imagery/images'
    folder.mkdir(parents=True, exist_ok=True)
    missing = [r for r in wanted if not (folder / Path(r['path']).name).is_file()
               or (folder / Path(r['path']).name).stat().st_size != r['bytes']]
    print(f'FathomNet images: {len(wanted) - len(missing)} of {len(wanted)} present, downloading {len(missing)}', flush=True)
    def one(record):
        name = Path(record['path']).name
        image = images[int(Path(name).stem)]
        fetch(image.get('coco_url') or image['flickr_url'], folder / name, record['bytes'])
    with ThreadPoolExecutor(max_workers=6) as pool:  # per-request latency, not bandwidth, limits this host
        for k, _ in enumerate(pool.map(one, missing), 1):
            if k % 50 == 0:
                print(f'  {k} of {len(missing)}', flush=True)
    notebook = data / 'evaluator-source/taxonomic-hierarchical-distance.ipynb'
    if not notebook.is_file():
        notebook.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(['kaggle', 'kernels', 'pull', NOTEBOOK, '-p', str(notebook.parent)], check=True)
    print('FathomNet extras complete', flush=True)


if __name__ == '__main__':
    main()
