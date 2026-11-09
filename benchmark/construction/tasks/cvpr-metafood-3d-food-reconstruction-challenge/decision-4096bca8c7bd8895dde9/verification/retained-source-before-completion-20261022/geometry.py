"""P16 geometry only: preserve stored vertices; never repair or align geometry."""
from array import array
import hashlib,io,json,math,struct
from pathlib import Path
import numpy as np
from scipy.spatial import cKDTree

SAMPLE_COUNT=500_000
DOMAIN=b'\x00P16.sample500k.v1\x00seed=0\x00'
SAMPLER_VERSION='P16.meshbytes-sha256-fan-barycentric-v1'

def parse_obj(blob):
    """Return original-order vertices and file-order triangle fans. No deduplication."""
    coords=array('d');indices=array('q');faces=0;polygon_sizes={};n=0
    for line_no,line in enumerate(io.BytesIO(blob),1):
        tokens=line.split(b'#',1)[0].split()
        if not tokens:continue
        if tokens[0]==b'v':
            if len(tokens) not in (4,5):raise ValueError(f'OBJ v must have xyz and optional unit w: line {line_no}')
            xyz=[float(v) for v in tokens[1:4]]
            if not all(math.isfinite(x) for x in xyz):raise ValueError('Nonfinite vertex')
            if len(tokens)==5 and float(tokens[4])!=1:raise ValueError('Nonunit homogeneous vertex w is not supported')
            coords.extend(xyz);n+=1
        elif tokens[0]==b'f':
            if len(tokens)<4:raise ValueError('Face needs at least three vertices')
            face=[]
            for token in tokens[1:]:
                part=token.split(b'/')[0]
                try:i=int(part)
                except ValueError:raise ValueError('Invalid face index') from None
                if i==0:raise ValueError('OBJ index zero is invalid')
                k=i-1 if i>0 else n+i
                if k<0:raise ValueError('Negative face index outside stored vertices')
                face.append(k)
            for j in range(1,len(face)-1):indices.extend((face[0],face[j],face[j+1]))
            faces+=1;polygon_sizes[len(face)]=polygon_sizes.get(len(face),0)+1
        elif tokens[0] in (b'vt',b'vn',b'vp',b'o',b'g',b's',b'mtllib',b'usemtl',b'l',b'p'):
            continue # Appearance, groups and non-surface elements do not change geometry.
        else:raise ValueError('Unsupported OBJ directive: '+tokens[0].decode('ascii',errors='replace'))
    vertices=np.frombuffer(coords,dtype=np.float64).reshape(-1,3).copy()
    triangles=np.frombuffer(indices,dtype=np.int64).reshape(-1,3).copy()
    if n==0:raise ValueError('Mesh has no vertices')
    if len(triangles) and triangles.max()>=n:raise ValueError('Face references absent vertex')
    areas=np.empty(len(triangles),dtype=np.float64)
    # Bounded working memory for large corrected source meshes.
    for start in range(0,len(triangles),100_000):
        t=vertices[triangles[start:start+100_000]]
        areas[start:start+len(t)]=np.linalg.norm(np.cross(t[:,1]-t[:,0],t[:,2]-t[:,0]),axis=1)/2
    if not np.isfinite(areas).all():raise ValueError('Nonfinite triangle area')
    positive=areas>0
    if not positive.any():raise ValueError('At least one positive-area fan triangle is required by both rules')
    return {'vertices':vertices,'triangles':triangles,'areas':areas,'positive':positive,
            'faces':faces,'polygon_sizes':polygon_sizes,'sha256':hashlib.sha256(blob).hexdigest(),
            'mesh_bytes':blob}

def rigid(matrix):
    t=np.asarray(matrix,dtype=np.float64)
    if t.shape!=(4,4) or not np.isfinite(t).all():raise ValueError('Transform must be finite 4x4')
    if not np.allclose(t[3],[0,0,0,1],rtol=0,atol=1e-8):raise ValueError('Invalid homogeneous transform row')
    r=t[:3,:3]
    if not np.allclose(r.T@r,np.eye(3),rtol=0,atol=1e-8) or not math.isclose(float(np.linalg.det(r)),1,rel_tol=0,abs_tol=1e-8):
        raise ValueError('Only proper rigid transforms are admitted; scaling/reflection/shear rejected')
    return t

def apply(points,matrix):
    t=rigid(matrix)
    out=points@t[:3,:3].T+t[:3,3]
    if not np.isfinite(out).all():raise ValueError('Nonfinite transformed coordinates')
    return out

def uniform_integer(prefix,index,channel):
    h=prefix.copy();h.update(struct.pack('>QB',index,channel))
    return int.from_bytes(h.digest()[:8],'big')

def centered_uniform(k):
    # Exactly specified rational, rounded once to binary64 by Python integer division.
    return (2*k+1)/(1<<65)

def surface_sample(mesh):
    """Exactly 500k points. Hash exact original file bytes, not parsed/rewritten OBJ."""
    prefix=hashlib.sha256();prefix.update(mesh['mesh_bytes']);prefix.update(DOMAIN)
    raw=np.empty((SAMPLE_COUNT,3),dtype=np.uint64)
    for i in range(SAMPLE_COUNT):
        for channel in range(3):raw[i,channel]=uniform_integer(prefix,i,channel)
    u=np.empty((SAMPLE_COUNT,3),dtype=np.float64)
    for channel in range(3):u[:,channel]=np.fromiter((centered_uniform(int(k)) for k in raw[:,channel]),dtype=np.float64,count=SAMPLE_COUNT)
    triangles=mesh['triangles'][mesh['positive']];areas=mesh['areas'][mesh['positive']]
    cumulative=np.cumsum(areas,dtype=np.float64);total=float(cumulative[-1])
    if not math.isfinite(total) or total<=0:raise ValueError('Invalid total surface area')
    cdf=cumulative/total;cdf[-1]=1.0
    chosen=np.searchsorted(cdf,u[:,0],side='right')
    # The exact midpoint is below 1; a binary64 rounding to 1 selects the final triangle.
    chosen=np.minimum(chosen,len(triangles)-1)
    t=mesh['vertices'][triangles[chosen]];s=np.sqrt(u[:,1]);w=np.column_stack((1-s,s*(1-u[:,2]),s*u[:,2]))
    points=w[:,0,None]*t[:,0]+w[:,1,None]*t[:,1]+w[:,2,None]*t[:,2]
    return points

def points_sha(points):return hashlib.sha256(np.asarray(points,dtype='<f8').tobytes(order='C')).hexdigest()

def reference_cloud(mesh,cache,expected=None):
    """Load a frozen reference cloud; never silently replace a cache or trust an unverified one."""
    file=Path(cache)
    if not file.is_file():raise FileNotFoundError('Frozen reference cloud unavailable: '+str(file))
    cloud=np.load(file,allow_pickle=False)
    if cloud.shape!=(SAMPLE_COUNT,3) or cloud.dtype!=np.dtype('float64') or not np.isfinite(cloud).all():raise ValueError('Invalid frozen reference cloud')
    if expected is None or points_sha(cloud)!=expected:raise ValueError('Frozen reference cloud hash mismatch')
    return cloud

def directed(x,z):
    distances=cKDTree(z).query(x,k=1,p=2,eps=0,workers=1)[0]
    if not np.isfinite(distances).all():raise ValueError('Nonfinite nearest-neighbor distances')
    return float(np.mean(distances,dtype=np.float64))

def chamfer(x,z):return directed(x,z)+directed(z,x)

def object_mean(distances):
    if not distances:raise ValueError('Empty object cohort')
    return -math.fsum(distances)/len(distances)
