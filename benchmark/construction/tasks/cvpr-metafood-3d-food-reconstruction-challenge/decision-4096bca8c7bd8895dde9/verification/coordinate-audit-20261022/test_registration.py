"""Numerical registration checks; synthetic unit fixtures, NOT consequences."""
from pathlib import Path
import hashlib,importlib.util,json,sys,time
import numpy as np
HERE=Path(__file__).resolve().parent
CASE=HERE.parent.parent
sys.path.insert(0,str(CASE))
import registration as reg
from geometry import parse_obj

blob=b'v 0 0 0\nv .11 0 0\nv 0 .071 0\nv .018 .023 .052\nf 1 3 2\nf 1 2 4\nf 2 3 4\nf 3 1 4\n'
mesh=parse_obj(blob)
rows=[]
cache=HERE/'unit-registration-cache'
start=time.monotonic()
h,d=reg.align(mesh,mesh,cache_root=cache)
assert np.array_equal(h,np.eye(4))
assert d['objective_symmetric_unsquared_cd']==0
assert d['selected_start_kind']=='exact_identical_landmarks'
rows.append({'test':'identical mesh identity attained exact0','passed':True,'matrix_sha256':d['matrix_sha256'],'objective':0})
h2,d2=reg.align(mesh,mesh,cache_root=cache)
assert np.array_equal(h,h2) and d2['cache_status']=='verified_hit'
rows.append({'test':'cache warm hit exact matrix and independent objective verification','passed':True})
t=np.eye(4);t[:3,:3]=[[0,-1,0],[1,0,0],[0,0,1]];t[:3,3]=[.23,-.09,.19]
h3,d3=reg.align(mesh,mesh,candidate_transform=t,cache_root=cache)
assert np.allclose(h3@t,np.eye(4),rtol=0,atol=1e-9),(h3@t)
assert d3['cache_key']!=d['cache_key']
assert np.isclose(np.linalg.det(h3[:3,:3]),1,atol=1e-12)
rows.append({'test':'submitted rigid pretransform fitted after T; combined H@T recovers identity','passed':True,'matrix_sha256':d3['matrix_sha256'],'objective':d3['objective_symmetric_unsquared_cd'],'composition_max_error':float(np.max(np.abs(h3@t-np.eye(4))))})
changed=dict(mesh);changed['vertices']=mesh['vertices'].copy();changed['vertices'][:,0]+=.034
h4,d4=reg.align(changed,mesh,cache_root=cache)
assert d4['cache_key']!=d['cache_key']
assert d4['candidate_input_vertices_sha256']!=d['candidate_input_vertices_sha256']
assert np.allclose(h4[:3,3],[-.034,0,0],rtol=0,atol=1e-9)
rows.append({'test':'actual mutated input vertices bound to different cache key','passed':True,'matrix_sha256':d4['matrix_sha256'],'objective':d4['objective_symmetric_unsquared_cd']})
scaled=dict(mesh);scaled['vertices']=mesh['vertices']*2
hs,ds=reg.align(scaled,mesh,cache_root=cache)
assert np.allclose(hs[:3,:3].T@hs[:3,:3],np.eye(3),rtol=0,atol=1e-8)
assert np.isclose(np.linalg.det(hs[:3,:3]),1,atol=1e-12)
assert ds['objective_symmetric_unsquared_cd']>.005
rows.append({'test':'scale mismatch remains residual; fit remains proper rigid','passed':True,'determinant':float(np.linalg.det(hs[:3,:3])),'objective':ds['objective_symmetric_unsquared_cd']})
bad=np.eye(4);bad[0,0]=2
try: reg.align(mesh,mesh,candidate_transform=bad)
except ValueError: pass
else: raise AssertionError('scaled submitted transform accepted')
rows.append({'test':'scaling pretransform rejected','passed':True})
bad=np.eye(4);bad[0,0]=-1
try: reg.align(mesh,mesh,candidate_transform=bad)
except ValueError: pass
else: raise AssertionError('reflection accepted')
rows.append({'test':'reflection pretransform rejected','passed':True})
assert bytes.fromhex(reg.PROTOCOL['landmark_domain_hex']) in reg._DOMAIN
assert reg.PROTOCOL['landmark_domain_hex'] in reg.PUBLIC_PROTOCOL
report={'fixture_status':'Synthetic numerical unit fixtures only; no real-output score or ranking claim','source_sha256':hashlib.sha256((CASE/'registration.py').read_bytes()).hexdigest(),'protocol':reg.PROTOCOL,'tests':rows,'wall_seconds':time.monotonic()-start}
(HERE/'registration-unit-checks.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps({'passed':len(rows),'wall_seconds':report['wall_seconds'],'source_sha256':report['source_sha256']},indent=2))
