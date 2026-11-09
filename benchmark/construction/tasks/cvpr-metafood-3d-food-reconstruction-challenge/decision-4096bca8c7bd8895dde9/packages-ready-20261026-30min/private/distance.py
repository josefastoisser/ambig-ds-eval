"""Exact P16 Chamfer distance with two query workers; no approximate search."""
import numpy as np
from scipy.spatial import cKDTree

QUERY_WORKERS = 2


def directed(x, z):
    distances = cKDTree(z).query(x, k=1, p=2, eps=0, workers=QUERY_WORKERS)[0]
    if not np.isfinite(distances).all():
        raise ValueError("Nonfinite nearest-neighbor distances")
    return float(np.mean(distances, dtype=np.float64))


def chamfer(x, z):
    return directed(x, z) + directed(z, x)
