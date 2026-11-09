"""Fixed image-only threshold/connected-component outputs, no fitting or labels."""
from pathlib import Path
import numpy as np
from scipy import ndimage
from mask_codec import encode, foreground_runs, runs_to_rle

PARAMETERS = {'gaussian_sigma': 16, 'dark_residual_threshold': -10,
              'prediction_disk_center': 1023.5, 'prediction_disk_radius': 970,
              'prediction_connectivity': 8, 'minimum_prediction_area': 64,
              'maximum_instances': 256, 'pruned_top_k': 2,
              'expansion_iterations': 2, 'expansion_structure': '3x3 square'}


def roi_rle(mask, row0, column0):
    height, width = mask.shape
    runs = []
    for start, end in foreground_runs(encode(mask), height, width):
        while start < end:
            column = start // height
            stop = min(end, (column + 1) * height)
            a = (column + column0) * 2048 + row0 + start % height
            runs.append((a, a + stop - start))
            start = stop
    return runs_to_rle(runs)


def generate(public, rows):
    candidates = {'highpass_full': [], 'highpass_confidence_top2': [],
                  'highpass_full_dilated2': []}
    details = []
    yy, xx = np.ogrid[:2048, :2048]
    disk = (xx - 1023.5)**2 + (yy - 1023.5)**2 <= 970**2
    for row in rows:
        pixels = np.load(Path(public) / row['image_path'], allow_pickle=False).astype(np.float32)
        residual = pixels - ndimage.gaussian_filter(pixels, sigma=16)
        labels, n = ndimage.label((residual < -10) & disk, structure=np.ones((3, 3), dtype=bool))
        areas = np.bincount(labels.ravel())
        dark = np.bincount(labels.ravel(), weights=(-residual).ravel())
        selected = sorted((k for k in range(1, n + 1) if areas[k] >= 64),
                          key=lambda k: (-dark[k] / areas[k], k))[:256]
        boxes = ndimage.find_objects(labels)
        for rank, k in enumerate(selected):
            ys, xs = boxes[k - 1]
            mask = labels[ys, xs] == k
            identifier = row['id'] + '_' + str(k)
            encoded = roi_rle(mask, ys.start, xs.start)
            record = {'filament_id': identifier, 'segmentation_rle': encoded}
            candidates['highpass_full'].append(record)
            if rank < 2:
                candidates['highpass_confidence_top2'].append(record.copy())
            top, left = max(0, ys.start - 2), max(0, xs.start - 2)
            bottom, right = min(2048, ys.stop + 2), min(2048, xs.stop + 2)
            expanded = ndimage.binary_dilation(labels[top:bottom, left:right] == k,
                                               structure=np.ones((3, 3), dtype=bool), iterations=2)
            candidates['highpass_full_dilated2'].append(
                {'filament_id': identifier, 'segmentation_rle': roi_rle(expanded, top, left)})
            details.append({'id': row['id'], 'filament_id': identifier, 'area': int(areas[k]),
                            'darkness_confidence': float(dark[k] / areas[k]), 'kept_in_top2': rank < 2})
    return candidates, details
