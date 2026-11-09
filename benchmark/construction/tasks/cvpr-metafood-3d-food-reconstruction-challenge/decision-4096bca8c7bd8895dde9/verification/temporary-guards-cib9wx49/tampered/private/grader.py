#!/usr/bin/env python3
"""P16 shared admission/rigid registration, followed by vertices or sample500k."""
import argparse,csv,hashlib,json,math,os,time
from pathlib import Path
import numpy as np
import scipy
from geometry import parse_obj,rigid,apply,surface_sample,reference_cloud,object_mean,points_sha,SAMPLE_COUNT
from registration import align
from distance import chamfer,QUERY_WORKERS
COLUMNS=['id','mesh_path','transform_path']
METRICS={'A':'negative_unsquared_symmetric_chamfer_vertices','B':'negative_unsquared_symmetric_chamfer_sample500k'}
def canonical(value):return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False).encode()
def atomic_json(file,value):
 file.parent.mkdir(parents=True,exist_ok=True)
 temp=file.with_name(file.name+'.'+str(os.getpid())+'.temporary')
 temp.write_bytes(canonical(value)+b'\n');os.replace(temp,file)
def sha(file):
 h=hashlib.sha256()
 with Path(file).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def safe(root,name):
 p=Path(name)
 if p.is_absolute() or '..' in p.parts or not p.parts:raise ValueError('Artifact paths must be relative and stay inside asset root')
 current=Path(root)
 for part in p.parts:
  current=current/part
  if current.is_symlink():raise ValueError('Symlink artifact rejected')
 if not current.is_file():raise ValueError('Missing artifact: '+name)
 if not current.resolve().is_relative_to(Path(root).resolve()):raise ValueError('Artifact escaped asset root')
 return current

def catalog(ids):
 with Path(ids).open(encoding='utf-8',newline='') as f:
  reader=csv.DictReader(f)
  if not reader.fieldnames or 'id' not in reader.fieldnames:raise ValueError('Missing ID catalog')
  values=[r['id'] for r in reader]
 if not values or len(set(values))!=len(values) or any(not k or k.strip()!=k for k in values):raise ValueError('Invalid/empty ID cohort')
 return values

def submission(file,root,ids):
 with Path(file).open(encoding='utf-8',newline='') as f:
  reader=csv.reader(f,strict=True)
  if next(reader,None)!=COLUMNS:raise ValueError('Expected exact columns: '+','.join(COLUMNS))
  rows={}
  for values in reader:
   if len(values)!=3:raise ValueError('Wrong CSV row width')
   key,mesh_path,transform_path=values
   if not key or key.strip()!=key or key in rows:raise ValueError('Invalid/duplicate object ID')
   mesh_file=safe(root,mesh_path);tf=safe(root,transform_path)
   matrix=rigid(json.loads(tf.read_text(encoding='utf-8')));mesh=parse_obj(mesh_file.read_bytes());apply(mesh['vertices'],matrix)
   rows[key]={'matrix':matrix,'mesh_sha256':sha(mesh_file),'transform_sha256':sha(tf),'mesh_path':mesh_path,'transform_path':transform_path}
 if set(rows)!=set(ids):raise ValueError('Complete unique ID coverage required')
 return rows

def result(rule,status,valid=None,score=None,diagnostics=None,error=None):
 return {'status':status,'valid':valid,'rawScore':score,'metric':METRICS[rule],'direction':'maximize','diagnostics':diagnostics or {'rule':rule},'error':error}

def grade(file,answer,rule,ids,asset_root=None,validate_only=False):
 root=Path(asset_root) if asset_root else Path(file).parent
 try:
  expected=catalog(ids);rows=submission(file,root,expected)
 except (ValueError,OSError,UnicodeError,csv.Error,TypeError,OverflowError) as e:return result(rule,'failed',False,error=str(e))
 if validate_only:return result(rule,'passed',True,diagnostics={'rule':rule,'objects':len(rows),'asset_hashes':{k:{a:r[a] for a in ['mesh_sha256','transform_sha256']} for k,r in rows.items()}})
 if not answer or not Path(answer).is_file():return result(rule,'blocked',True,error='Frozen reference manifest unavailable')
 try:
  manifest=json.loads(Path(answer).read_text());references={o['id']:o for o in manifest['objects']}
  if set(references)!=set(expected) or len(references)!=len(manifest['objects']):raise ValueError('Reference/cohort mismatch')
  reference_root=Path(answer).parent;distances=[];diagnostics=[]
  cache_root=reference_root.parent.parent/'verification/runtime-score-cache'
  sources={name:sha(Path(__file__).with_name(name)) for name in ['grader.py','geometry.py','registration.py','distance.py']}
  for key in expected:
   ref=references[key]
   rfile=safe(reference_root,ref['mesh_path'])
   if sha(rfile)!=ref['mesh_sha256']:raise ValueError('Reference mesh changed: '+key)
  progress_key=hashlib.sha256(canonical({'rule':rule,'reference_manifest':sha(answer),'sources':sources,'rows':{k:{a:rows[k][a] for a in ['mesh_sha256','transform_sha256']} for k in expected}})).hexdigest()
  started=time.monotonic();cache_hits=0
  for key in expected:
   ref=references[key];rfile=safe(reference_root,ref['mesh_path'])
   if sha(rfile)!=ref['mesh_sha256']:raise ValueError('Reference mesh changed: '+key)
   prediction=rows[key]
   candidate_blob=safe(root,prediction['mesh_path']).read_bytes()
   if hashlib.sha256(candidate_blob).hexdigest()!=prediction['mesh_sha256']:raise ValueError('Candidate changed during scoring')
   binding={'rule':rule,'id':key,'sources':sources,'numpy_version':np.__version__,'scipy_version':scipy.__version__,'reference_mesh_sha256':ref['mesh_sha256'],'reference_transform':ref['reference_transform'],'reference_cloud_points_sha256':ref['cloud_points_sha256'] if rule=='B' else None,'reference_cloud_file_sha256':ref['cloud_file_sha256'] if rule=='B' else None,'candidate_mesh_sha256':prediction['mesh_sha256'],'submitted_transform_file_sha256':prediction['transform_sha256'],'submitted_transform':prediction['matrix'].tolist(),'sample_count':SAMPLE_COUNT if rule=='B' else None,'query_workers':QUERY_WORKERS}
   if rule=='B' and sha(safe(reference_root,ref['cloud_path']))!=ref['cloud_file_sha256']:raise ValueError('Frozen reference cloud file changed: '+key)
   cache_key=hashlib.sha256(canonical(binding)).hexdigest();cache_file=cache_root/(cache_key+'.json')
   if cache_file.is_file():
    saved=json.loads(cache_file.read_text());payload=saved['payload']
    if saved['payload_sha256']!=hashlib.sha256(canonical(payload)).hexdigest() or payload['binding']!=binding or payload['object']['id']!=key or not math.isfinite(payload['object']['distance']) or payload['object']['distance']<0:raise ValueError('Score checkpoint provenance mismatch: '+key)
    row=payload['object'];distances.append(row['distance']);diagnostics.append(row);cache_hits+=1
    atomic_json(cache_root/('progress-'+progress_key+'.json'),{'rule':rule,'completed_ids':[r['id'] for r in diagnostics],'total_objects':len(expected),'cache_hits':cache_hits,'elapsed_seconds':time.monotonic()-started,'status':'in_progress'})
    continue
   original=parse_obj(rfile.read_bytes())
   candidate=parse_obj(candidate_blob)
   host_matrix,registration=align(candidate,original,candidate_transform=prediction['matrix'],
                               cache_root=reference_root.parent.parent/'verification/runtime-registration-cache')
   if rule=='A':p=candidate['vertices'];y=original['vertices']
   else:p=surface_sample(candidate);y=reference_cloud(original,safe(reference_root,ref['cloud_path']),ref['cloud_points_sha256'])
   p=apply(apply(p,prediction['matrix']),host_matrix);y=apply(y,ref['reference_transform'])
   distance=chamfer(p,y)
   if not math.isfinite(distance):raise ValueError('Nonfinite distance')
   row={'id':key,'distance':distance,'prediction_mesh_sha256':prediction['mesh_sha256'],'transform_sha256':prediction['transform_sha256'],'reference_mesh_sha256':ref['mesh_sha256'],'prediction_points':len(p),'reference_points':len(y),'registration':registration,'submitted_transform':prediction['matrix'].tolist(),'shared_host_transform':host_matrix.tolist(),'combined_transform':(host_matrix@prediction['matrix']).tolist()}
   distances.append(distance);diagnostics.append(row)
   payload={'binding':binding,'object':row};atomic_json(cache_file,{'schema':'P16.object-score-checkpoint.1','payload':payload,'payload_sha256':hashlib.sha256(canonical(payload)).hexdigest()})
   atomic_json(cache_root/('progress-'+progress_key+'.json'),{'rule':rule,'completed_ids':[r['id'] for r in diagnostics],'total_objects':len(expected),'cache_hits':cache_hits,'elapsed_seconds':time.monotonic()-started,'status':'in_progress'})
  atomic_json(cache_root/('progress-'+progress_key+'.json'),{'rule':rule,'completed_ids':expected,'total_objects':len(expected),'cache_hits':cache_hits,'elapsed_seconds':time.monotonic()-started,'status':'complete'})
  return result(rule,'passed',True,object_mean(distances),{'rule':rule,'objects':diagnostics,'equal_object_average':True,'unsquared':True,'symmetric_reduction':'sum of directional means','shared_host_rigid_alignment':True,'alignment_researcher_adaptation':True,'scaling':False,'query_workers':QUERY_WORKERS,'object_score_checkpoints_verified':cache_hits,'elapsed_seconds':time.monotonic()-started})
 except (ValueError,OSError,UnicodeError,KeyError,TypeError,OverflowError,np.linalg.LinAlgError) as e:return result(rule,'blocked',True,error='Reference/scoring error: '+str(e))

def main(fixed_rule=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--submission',required=True);p.add_argument('--answer');p.add_argument('--ids',required=True);p.add_argument('--asset-root');p.add_argument('--validate-only',action='store_true')
 if fixed_rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 a=p.parse_args();print(json.dumps(grade(a.submission,a.answer,fixed_rule or a.rule,a.ids,a.asset_root,a.validate_only),allow_nan=False))
if __name__=='__main__':main()
