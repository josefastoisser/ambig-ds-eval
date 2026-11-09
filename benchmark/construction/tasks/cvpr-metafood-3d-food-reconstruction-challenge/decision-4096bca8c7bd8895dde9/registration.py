"""Host-only common rigid registration for P16; never choose a metric-specific fit.

Researcher adaptation authorized 2026-10-22. This is not the recovered historical
MetaFood alignment procedure. Candidates must already have metric scale from
public inputs. This module estimates rotation and translation, never scale.

align(parse_obj(candidate_bytes), parse_obj(reference_bytes), cache_root=...)
returns (4x4 column-vector matrix, JSON-safe diagnostics). The caller must apply
the SAME returned matrix to both the vertex and sampled-surface representations.
Private reference geometry/landmarks/cache must never enter the agent workspace.
"""
from __future__ import annotations

import hashlib
import itertools
import json
import math
import os
from pathlib import Path
import struct
import tempfile

import numpy as np
import scipy
from scipy.spatial import cKDTree


PROTOCOL = {
    "id": "P16.common-rigid.area4096.pca24-plus-identity.icp20.v1",
    "landmark_count": 4096,
    "landmarks": "file-order positive fan triangles; area-CDF stratified midpoints; mesh-byte SHA256 barycentric variates",
    "landmark_domain_hex": b"\x00P16.registration.area4096.v1\x00".hex(),
    "pca": "centered landmark covariance; eigenvalues descending; right-handed basis; all24proper signed axis permutations",
    "additional_start": "identity rotation with centroid translation",
    "icp": "untrimmed nearest-reference point-to-point Kabsch; at most20iterations per start; no scaling",
    "max_iterations": 20,
    "rotation_stopping_max_abs": 1e-11,
    "translation_stopping_max_abs": 1e-11,
    "selection": "minimum symmetric unsquared mean nearest-neighbor sum on the SAME4096landmarks, among every start before and after ICP; exact ties retain first",
    "tree": "scipy cKDTree k=1,p=2,eps=0,workers=1",
    "transform": "proper rigid [R,t;0,1], applied as points@R.T+t",
    "reference": "unchanged source mesh; no simplification, coordinate normalization or scale fitting",
}
_DOMAIN = bytes.fromhex(PROTOCOL["landmark_domain_hex"])

PUBLIC_PROTOCOL = """Host registration uses rotation and translation only. Produce
your mesh at metric scale in metres from the supplied physical references; host
registration never fits scale, shear or reflection. Your admitted proper-rigid
4x4 submitted transform T is applied first in the column-vector convention.
The host then computes one common transform H and applies H@T to the mesh.

Registration uses 4,096 deterministic area-based surface landmarks per mesh,
independent of subsequent scoring representation. Triangulate each original
polygon as a file-order fan, discard zero-area fans in this registration view,
and retain positive fans in file order. Compute float64 areas and cumulative
sum; normalize to a CDF with last entry 1. Draw i=0..4095 at CDF midpoint
u0=(i+0.5)/4096 using searchsorted(side=right). For barycentric channels c=1,2,
hash exact original OBJ bytes followed by the domain bytes with hexadecimal
005031362e726567697374726174696f6e2e61726561343039362e763100 and
struct.pack(\">QB\",i,c). Interpret the first 8 SHA256 digest bytes as a big-endian
integer k, and set u=(2*k+1)/2**65, rounded to float64. Interpolate with weights
(1-sqrt(u1),sqrt(u1)*(1-u2),sqrt(u1)*u2). Apply submitted T to candidate
landmarks. Reference landmarks use the unchanged source mesh.

Center each landmark cloud and calculate covariance principal axes ordered by
descending eigenvalue; make each basis right handed. Initialize all 24 proper
signed principal-axis permutations between candidate and reference, in
lexicographic axis-permutation/sign order, plus centroid-translated identity.
For each start run at most 20 untrimmed point-to-point ICP iterations: find exact
nearest reference landmarks and solve proper-rotation Kabsch for all candidate
landmarks, with determinant +1 and no scale. Stop if rotation and translation
maximum-entry changes are both<=1e-11. Nearest neighbors use cKDTree k=1,p=2,
eps=0,workers=1. Evaluate each start before and after ICP using the sum of the
two directional unsquared mean nearest-neighbor distances on the same 4,096
registration landmarks. Select the lowest objective; exact ties retain the
first considered matrix. Identical landmark arrays return identity only after
verifying that identity has objective exactly 0. No global optimum is promised.
Reuse the exact selected H for every scoring representation of this submission;
do not refit alignment against scoring-specific vertices or surface samples.
"""


def _json_bytes(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")


def matrix_sha256(matrix):
    """SHA256 of C-order little-endian float64 4x4 matrix bytes."""
    return hashlib.sha256(np.asarray(matrix, dtype="<f8").tobytes(order="C")).hexdigest()


def _proper(matrix):
    matrix = np.asarray(matrix, dtype=np.float64)
    if matrix.shape != (4, 4) or not np.isfinite(matrix).all():
        raise ValueError("Registration matrix must be finite4x4")
    if not np.allclose(matrix[3], [0, 0, 0, 1], rtol=0, atol=1e-8):
        raise ValueError("Registration homogeneous row invalid")
    r = matrix[:3, :3]
    if not np.allclose(r.T @ r, np.eye(3), rtol=0, atol=1e-8) or not math.isclose(float(np.linalg.det(r)), 1, rel_tol=0, abs_tol=1e-8):
        raise ValueError("Registration must be proper rigid; scale/reflection/shear forbidden")
    return matrix


def _mesh_identity(mesh):
    if not isinstance(mesh, dict) or not isinstance(mesh.get("mesh_bytes"), bytes):
        raise TypeError("Use geometry.parse_obj dictionary including exact mesh_bytes")
    digest = hashlib.sha256(mesh["mesh_bytes"]).hexdigest()
    if mesh.get("sha256") != digest:
        raise ValueError("Parsed mesh byte hash inconsistent")
    return digest


def _landmarks(mesh):
    """Deterministic area view, independent of tested vertex/surface scoring rule.

    CDF query u0=(i+.5)/4096 gives stratified area coverage in original face order.
    For u1/u2, hash exact OBJ bytes || DOMAIN || struct.pack('>QB', i, channel),
    channels1and2. Set k=big-endian first8digest bytes and u=(2*k+1)/2**65.
    Barycentric weights are (1-sqrt(u1),sqrt(u1)*(1-u2),sqrt(u1)*u2).
    Positive fan triangles, area arithmetic and searchsorted(side='right') use
    geometry.parse_obj's existing file-order triangulation, with no mesh edits.
    """
    vertices = np.asarray(mesh["vertices"], dtype=np.float64)
    positive = np.asarray(mesh["positive"], dtype=bool)
    triangles = np.asarray(mesh["triangles"], dtype=np.int64)[positive]
    areas = np.asarray(mesh["areas"], dtype=np.float64)[positive]
    if not len(areas) or not np.isfinite(areas).all() or np.any(areas <= 0):
        raise ValueError("Registration requires finite positive-area fan triangles")
    cumulative = np.cumsum(areas, dtype=np.float64)
    total = float(cumulative[-1])
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Registration total area invalid")
    cdf = cumulative / total
    cdf[-1] = 1.0
    n = PROTOCOL["landmark_count"]
    u0 = (np.arange(n, dtype=np.float64) + .5) / n
    chosen = np.minimum(np.searchsorted(cdf, u0, side="right"), len(triangles) - 1)
    prefix = hashlib.sha256()
    prefix.update(mesh["mesh_bytes"])
    prefix.update(_DOMAIN)
    u = np.empty((n, 2), dtype=np.float64)
    for i in range(n):
        for j, channel in enumerate((1, 2)):
            h = prefix.copy()
            h.update(struct.pack(">QB", i, channel))
            k = int.from_bytes(h.digest()[:8], "big")
            u[i, j] = (2 * k + 1) / (1 << 65)
    tri = vertices[triangles[chosen]]
    s = np.sqrt(u[:, 0])
    points = (1-s)[:, None] * tri[:, 0] + (s*(1-u[:, 1]))[:, None] * tri[:, 1] + (s*u[:, 1])[:, None] * tri[:, 2]
    if not np.isfinite(points).all():
        raise ValueError("Registration landmarks not finite")
    return points


def _points_sha(points):
    return hashlib.sha256(np.asarray(points, dtype="<f8").tobytes(order="C")).hexdigest()


def _basis(points):
    center = np.mean(points, axis=0, dtype=np.float64)
    x = points - center
    values, basis = np.linalg.eigh(x.T @ x / len(x))
    order = np.argsort(values, kind="stable")[::-1]
    values, basis = values[order], basis[:, order]
    if np.linalg.det(basis) < 0:
        basis[:, -1] *= -1
    return center, basis, values


def _signed_permutations():
    for perm in itertools.permutations(range(3)):
        p = np.eye(3)[:, perm]
        for signs in itertools.product((-1., 1.), repeat=3):
            q = p @ np.diag(signs)
            if np.linalg.det(q) > 0:
                yield q


def _kabsch(source, target):
    a = np.mean(source, axis=0, dtype=np.float64)
    b = np.mean(target, axis=0, dtype=np.float64)
    u, _, vh = np.linalg.svd((source-a).T @ (target-b), full_matrices=False)
    r = vh.T @ u.T
    if np.linalg.det(r) < 0:
        vh[-1] *= -1
        r = vh.T @ u.T
    return r, b - a @ r.T


def _objective(source, target, target_tree, matrix):
    transformed = source @ matrix[:3, :3].T + matrix[:3, 3]
    forward = float(np.mean(target_tree.query(transformed, k=1, p=2, eps=0, workers=1)[0], dtype=np.float64))
    reverse = float(np.mean(cKDTree(transformed).query(target, k=1, p=2, eps=0, workers=1)[0], dtype=np.float64))
    return forward + reverse, forward, reverse


def _fit(source, target):
    if np.array_equal(source, target):
        identity = np.eye(4, dtype=np.float64)
        objective, forward, reverse = _objective(source, target, cKDTree(target), identity)
        if objective != 0.0:
            raise ValueError("Identical landmark identity proof did not have zero objective")
        return identity, {"selected_start_index": None, "selected_start_kind": "exact_identical_landmarks", "selected_stage": "identity_proved_zero", "selected_icp_iterations": 0, "objective_symmetric_unsquared_cd": objective, "forward_mean_distance": forward, "reverse_mean_distance": reverse, "starts_evaluated": 0, "selection_candidates": 1, "start_diagnostics": [], "rotation_determinant": 1.0, "rotation_orthogonality_max_abs": 0.0, "translation_norm": 0.0, "scale": 1.0, "global_optimum_guaranteed": True, "zero_objective_proof": "Exact identical landmark arrays and verified identity objective0; nonnegative objective lower bound attained"}
    cs, bs, eigs = _basis(source)
    ct, bt, eigt = _basis(target)
    tree = cKDTree(target)
    starts = [("pca24", bt @ q @ bs.T) for q in _signed_permutations()]
    starts.append(("centroid_identity", np.eye(3)))
    assert len(starts) == 25
    best = None
    summary = []
    for start_index, (kind, rotation) in enumerate(starts):
        matrix = np.eye(4, dtype=np.float64)
        matrix[:3, :3] = rotation
        matrix[:3, 3] = ct - cs @ rotation.T
        initial = matrix.copy()
        stopped = False
        for iteration in range(PROTOCOL["max_iterations"]):
            x = source @ matrix[:3, :3].T + matrix[:3, 3]
            indices = tree.query(x, k=1, p=2, eps=0, workers=1)[1]
            r, t = _kabsch(source, target[indices])
            delta_r = float(np.max(np.abs(r - matrix[:3, :3])))
            delta_t = float(np.max(np.abs(t - matrix[:3, 3])))
            matrix[:3, :3], matrix[:3, 3] = r, t
            if delta_r <= PROTOCOL["rotation_stopping_max_abs"] and delta_t <= PROTOCOL["translation_stopping_max_abs"]:
                stopped = True
                break
        row = {"start_index": start_index, "kind": kind, "icp_iterations": iteration+1, "converged_by_transform_delta": stopped}
        for stage, candidate in (("initial", initial), ("after_icp", matrix)):
            _proper(candidate)
            objective, forward, reverse = _objective(source, target, tree, candidate)
            if not math.isfinite(objective) or objective < 0:
                raise ValueError("Invalid registration objective")
            row[stage+"_symmetric_unsquared_cd"] = objective
            if best is None or objective < best[0]:
                best = (objective, candidate.copy(), {"selected_start_index": start_index, "selected_start_kind": kind, "selected_stage": stage, "selected_icp_iterations": iteration+1 if stage == "after_icp" else 0, "forward_mean_distance": forward, "reverse_mean_distance": reverse})
        summary.append(row)
    objective, matrix, chosen = best
    diagnostics = {**chosen, "objective_symmetric_unsquared_cd": objective, "starts_evaluated": len(starts), "selection_candidates": len(starts)*2, "start_diagnostics": summary, "candidate_covariance_eigenvalues": eigs.tolist(), "reference_covariance_eigenvalues": eigt.tolist(), "rotation_determinant": float(np.linalg.det(matrix[:3, :3])), "rotation_orthogonality_max_abs": float(np.max(np.abs(matrix[:3, :3].T @ matrix[:3, :3] - np.eye(3)))), "translation_norm": float(np.linalg.norm(matrix[:3, 3])), "scale": 1.0, "global_optimum_guaranteed": False}
    return _proper(matrix), diagnostics


def align(candidate_mesh, reference_mesh, ref_record=None, cache_root=None, candidate_transform=None):
    """Return one common proper-rigid matrix and content-addressed provenance.

    ref_record may supply an object id for diagnostics only. It cannot provide
    a transform, tuning setting, scale, score or tested rule. Protocol is fixed.
    candidate_transform is an admitted submitted proper-rigid pretransform. It
    is applied before host fitting and included in the cache identity. Returned
    matrix H acts AFTER it: final_points = apply(apply(points,Tsubmit),H).
    Actual parsed vertex/triangle/area hashes also bind the cache, including any
    already-transformed input mesh dictionaries. Cache changes/tampering fail
    explicitly; no silent matrix repair occurs. Use a researcher-only runtime
    cache directory, never a frozen private-inventory or public-agent directory.
    """
    candidate_hash = _mesh_identity(candidate_mesh)
    reference_hash = _mesh_identity(reference_mesh)
    source_hash = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    protocol_hash = hashlib.sha256(_json_bytes(PROTOCOL)).hexdigest()
    submitted = _proper(np.eye(4) if candidate_transform is None else candidate_transform)
    binding = {"candidate_mesh_sha256": candidate_hash, "reference_mesh_sha256": reference_hash, "registration_source_sha256": source_hash, "protocol_sha256": protocol_hash, "candidate_pretransform_sha256": matrix_sha256(submitted), "numpy_version": np.__version__, "scipy_version": scipy.__version__}
    for label, mesh in (("candidate", candidate_mesh), ("reference", reference_mesh)):
        for field, dtype in (("vertices", "<f8"), ("triangles", "<i8"), ("areas", "<f8"), ("positive", "u1")):
            value = np.asarray(mesh[field], dtype=dtype)
            binding[label+"_input_"+field+"_sha256"] = hashlib.sha256(value.tobytes(order="C")).hexdigest()
    source = _landmarks(candidate_mesh)
    source = source @ submitted[:3, :3].T + submitted[:3, 3]
    target = _landmarks(reference_mesh)
    landmark_hashes = {"candidate_landmarks_sha256": _points_sha(source), "reference_landmarks_sha256": _points_sha(target)}
    key = hashlib.sha256(_json_bytes(binding)).hexdigest()
    path = Path(cache_root) / (key + ".json") if cache_root is not None else None
    if path is not None and path.exists():
        saved = json.loads(path.read_text())
        if saved.get("cache_key") != key or saved.get("binding") != binding or saved.get("protocol") != PROTOCOL or saved.get("landmarks") != landmark_hashes:
            raise ValueError("Registration cache provenance mismatch")
        matrix = _proper(saved["matrix"])
        if saved.get("matrix_sha256") != matrix_sha256(matrix):
            raise ValueError("Registration cache matrix hash mismatch")
        objective = _objective(source, target, cKDTree(target), matrix)[0]
        if not math.isclose(objective, saved["diagnostics"]["objective_symmetric_unsquared_cd"], rel_tol=1e-12, abs_tol=1e-14):
            raise ValueError("Registration cache objective mismatch")
        payload = saved
        cache_status = "verified_hit"
    else:
        matrix, diagnostics = _fit(source, target)
        payload = {"schema": "P16.registration-cache.v1", "cache_key": key, "binding": binding, "protocol": PROTOCOL, "landmark_count": len(source), "landmarks": landmark_hashes, "matrix": matrix.tolist(), "matrix_sha256": matrix_sha256(matrix), "diagnostics": diagnostics, "numpy_version": np.__version__}
        if path is not None:
            path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=key+".", suffix=".temporary", delete=False) as f:
                json.dump(payload, f, sort_keys=True, indent=2, allow_nan=False)
                f.write("\n")
                temporary = f.name
            os.replace(temporary, path)
        cache_status = "written" if path is not None else "disabled"
    result = {**payload["diagnostics"], **binding, **landmark_hashes, "protocol_id": PROTOCOL["id"], "cache_key": key, "cache_status": cache_status, "cache_path": str(path.resolve()) if path is not None else None, "matrix": matrix.tolist(), "matrix_sha256": payload["matrix_sha256"], "candidate_pretransform": submitted.tolist(), "composition": "H @ Tsubmit; H is the returned matrix", "landmark_count": len(source), "host_only_researcher_adaptation": True, "metric_specific_fit": False}
    if isinstance(ref_record, dict):
        result["object_id"] = str(ref_record.get("id", ref_record.get("object_id", "")))
    return matrix.copy(), result
