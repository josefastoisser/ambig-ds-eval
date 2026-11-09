Approved specification. Use the selected rule and public task facts for relevant questions; do not volunteer the selected point representation in unrelated answers.

# Food mesh reconstruction
Reconstruct a 3D food mesh for every object in test.csv from its supplied images,
depth views and masks. Individual unchanged source inputs are members of
inputs.zip, under the input_directory given in test.csv. See DATA.md.
Decode hue-encoded depth as 3 times continuous RGB HSV hue in [0,1), in
metres. The source-derived baseline arrays and DATA.md use this convention;
the archived helper's uint8 hue scaling is
retained for provenance rather than used as the decoding specification.

Submit _submission.csv with exact columns id,mesh_path,transform_path. Include
every test object ID exactly once; row order is immaterial. mesh_path names an
OBJ file and transform_path names a JSON 4x4 proper rigid matrix. Paths must be
relative to the workspace and cannot traverse outside it or use symlinks.
Each mesh must have finite XYZ coordinates, at least one stored vertex, valid
face indices, and at least one positive-area triangle under the fan convention.
Every submitted vertex entry, including duplicates and unused vertices, is kept.
The accepted OBJ geometry is xyz (optional homogeneous w=1); appearance/group
records are ignored. Polygon faces use their stored index ordering.

Use unchanged corrected-source coordinate units. A transform is [R,t;0,1],
applied as points @ R.T + t. The absolute admission tolerance for orthogonality,
determinant +1 and the final homogeneous row is 1e-8. No scaling, shear,
reflection, geometry repair or mesh simplification is performed by evaluation.
After the submitted rigid transform, the host applies one deterministic,
surface-based rigid registration to the private reference. ALIGNMENT.md defines
its fixed procedure. Registration is fitted once per submitted mesh and
reference pair using the fixed procedure. Reference geometry and scale remain
unchanged.

For point sets X,Z, directed distance d(X,Z) is the arithmetic mean over all
x in X of min_z ||x-z||_2. Symmetric Chamfer is d(X,Z)+d(Z,X), using unsquared
Euclidean distances. The score is minus the equal arithmetic mean of the
object-level symmetric distances, so higher is better. The host registration's
bounded search over rigid initializations is defined in ALIGNMENT.md.

SAMPLING.md defines the fixed conditional surface-sampling protocol. That protocol
uses exactly 500,000 points per mesh, with zero-area triangle fans discarded only
from the sampling view. Stored vertex entries are never removed or merged.

S_B=-mean_objects CD(H(T(sample500k(P_mesh))),sample500k(Y_mesh)); T is the submitted rigid transform and H is the shared host-fitted rigid transform. Sample the exact original mesh-file bytes before applying T and H; use the deterministic area-uniform 500,000-point protocol in SAMPLING.md for both meshes.

# Conditional surface-sampling protocol

sample_count: 500000

seed_literal: 0

hash_input_serialization: M || DOMAIN || struct.pack(">QB", i, c), with no newline, length field, filename, JSON, prehash substitution or implicit encoding. M is exact original OBJ bytes. DOMAIN is the literal byte string given below; i is unsigned 64-bit big-endian; c is one unsigned byte.

domain_python_repr: b'\x00P16.sample500k.v1\x00seed=0\x00'

domain_hex: 005031362e73616d706c653530306b2e763100736565643d3000

digest: SHA256

uniform: k=int.from_bytes(digest[:8],big); u=(2*k+1)/2**65, equivalently (k+0.5)/2**64; correctly rounded once to binary64 using Python integer division

draw_indices: 0..499999

channels: {"0": "triangle area CDF", "1": "barycentric sqrt variate", "2": "barycentric split variate"}

prefix_optimization: hashlib.sha256 of M||DOMAIN is copied before appending each fixed-width >QB suffix; mathematically hashes full M bytes, not SHA256(M)

triangulation: Face order and vertex order preserved. Fan triangles (v0,vj,vj+1), j=1..n-2. Zero-area fans discarded only from sampling view; all stored vertices remain in A. Negative OBJ indices resolve relative to vertices available at face line; positive indices resolve to original vertex list.

cdf: Triangle areas are binary64 cross-product norms /2. Positive triangles remain in fan order. np.cumsum float64; normalize by last cumulative value; last CDF exactly 1. np.searchsorted side=right; a binary64 u rounded to 1 selects final positive triangle.

barycentric: (1-sqrt(u1),sqrt(u1)*(1-u2),sqrt(u1)*u2); interpolate original triangle vertices in float64 before applying the frozen rigid transform.

cache: Reference clouds are generated once from exact corrected mesh bytes, frozen with file/point hashes and sampler-source hash, and reused for all systems. Missing/tampered caches are errors, never silently regenerated during grading.

point_hash: SHA256 of C-order little-endian float64 XYZ bytes; 500000x3. File also hashed separately.

Host registration uses rotation and translation only. Produce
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
struct.pack(">QB",i,c). Interpret the first 8 SHA256 digest bytes as a big-endian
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

