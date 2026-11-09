#!/usr/bin/env python3
"""P16 source, geometry and genuine-input sample checks; consequences stay pending."""
import argparse,hashlib,json,math,struct,subprocess,sys,tempfile,zipfile,csv
from pathlib import Path
import numpy as np
sys.dont_write_bytecode=True
from case_utils import HERE,read,save,sha,inventory,canonical,verify_evidence,write_csv
import geometry as geo
import grader
import distance as parallel_distance

def current_build():
 pointer=HERE/'CURRENT_BUILD.json'
 if not pointer.is_file():return HERE/'packages-final'
 name=read(pointer)['canonical_build'];path=Path(name)
 if path.is_absolute() or '..' in path.parts:raise ValueError('Unsafe current build pointer')
 root=(HERE/path).resolve()
 if not root.is_relative_to(HERE.resolve()):raise ValueError('Current build pointer escapes case')
 return root

def geometry_checks(root):
 refs=read(root/'private/references.json');record=next(r for r in refs['objects'] if r['id']=='1');file=root/'private'/record['mesh_path'];blob=file.read_bytes();mesh=geo.parse_obj(blob)
 cached=geo.reference_cloud(mesh,root/'private'/record['cloud_path'],record['cloud_points_sha256'])
 repeated=geo.surface_sample(mesh);assert repeated.shape==(500000,3) and geo.points_sha(repeated)==record['cloud_points_sha256']
 # Independent scalar interpretation of the frozen hash framing and barycentric recipe.
 tri=mesh['triangles'][mesh['positive']];area=mesh['areas'][mesh['positive']];cdf=np.cumsum(area,dtype=np.float64);cdf/=cdf[-1];cdf[-1]=1
 probes=[]
 prefix=hashlib.sha256(blob+geo.DOMAIN)
 for i in [0,1,127,499999]:
  values=[];digests=[]
  for channel in range(3):
   message=blob+geo.DOMAIN+struct.pack('>QB',i,channel);digest=hashlib.sha256(message).digest();k=int.from_bytes(digest[:8],'big')
   assert k==geo.uniform_integer(prefix,i,channel);values.append((2*k+1)/(1<<65));digests.append(digest.hex())
  chosen=min(int(np.searchsorted(cdf,values[0],side='right')),len(tri)-1);a,b,c=mesh['vertices'][tri[chosen]];s=math.sqrt(values[1]);w=(1-s,s*(1-values[2]),s*values[2]);point=w[0]*a+w[1]*b+w[2]*c
  assert np.allclose(point,cached[i],atol=1e-16,rtol=1e-14) and math.isclose(sum(w),1,abs_tol=1e-15)
  probes.append({'draw':i,'sha256_channels':digests,'triangle':chosen,'point':point.tolist()})
 # Numeric point-array checks are not mesh artifacts or consequence candidates.
 x=mesh['vertices'][:7];z=mesh['vertices'][13:19];delta=np.linalg.norm(x[:,None,:]-z[None,:,:],axis=2)
 oracle=float(delta.min(axis=1).mean()+delta.min(axis=0).mean());assert math.isclose(geo.chamfer(x,z),oracle,rel_tol=1e-14)
 assert math.isclose(parallel_distance.chamfer(x,z),oracle,rel_tol=1e-14)
 assert parallel_distance.chamfer(np.array([[0.,0,0]]),np.array([[3.,4,0]]))==10
 duplicate=np.vstack((x[0],x[0],x[1]));brute=np.linalg.norm(duplicate[:,None,:]-z[None,:,:],axis=2).min(axis=1).mean();assert math.isclose(geo.directed(duplicate,z),brute,rel_tol=1e-14)
 assert geo.chamfer(np.array([[0.,0,0]]),np.array([[3.,4,0]]))==10 # 5+5, unsquared, no extra /2.
 assert geo.object_mean([3.,7.])==-5 and geo.object_mean([0.])==0
 assert geo.chamfer(mesh['vertices'],mesh['vertices'])==0 and geo.chamfer(cached,cached)==0
 assert np.array_equal(geo.apply(x,np.eye(4)),x)
 for matrix in [np.diag([2.,2,2,1]),np.diag([-1.,1,1,1]),np.zeros((4,4)),np.full((4,4),np.nan)]:
  try:geo.rigid(matrix)
  except ValueError:pass
  else:raise AssertionError('Nonrigid matrix admitted')
 # Audit the actual polygon source, especially scene 6, rather than constructing test OBJ files.
 six=next(r for r in refs['objects'] if r['id']=='6');six_mesh=geo.parse_obj((root/'private'/six['mesh_path']).read_bytes());fans=[];face_count=0;vertex_count=0;polygon_seen=False
 for line in six_mesh['mesh_bytes'].splitlines():
  tok=line.split(b'#',1)[0].split()
  if not tok:continue
  if tok[0]==b'v':vertex_count+=1
  if tok[0]!=b'f':continue
  face=[int(t.split(b'/')[0]) for t in tok[1:]];face=[j-1 if j>0 else vertex_count+j for j in face]
  if len(face)>3:polygon_seen=True
  fans.extend((face[0],face[j],face[j+1]) for j in range(1,len(face)-1));face_count+=1
  if polygon_seen and len(fans)>100:break
 assert polygon_seen and np.array_equal(np.asarray(fans),six_mesh['triangles'][:len(fans)])
 # One real-object grader invocation: code verification only, not the frozen cohort evaluation.
 verify_dir=HERE/'verification';fixture=Path(tempfile.mkdtemp(prefix='temporary-real-reference-self-',dir=verify_dir))
 write_csv(fixture/'ids.csv',['id'],[{'id':'1'}]);save(fixture/'identity.json',np.eye(4).tolist())
 # Copy actual source reference bytes for a host-only self-check; never stage them for the agent.
 real=fixture/'real';(real/'reference-meshes').mkdir(parents=True);(real/'reference-clouds').mkdir()
 import shutil
 shutil.copyfile(file,real/'reference-meshes/1.obj');shutil.copyfile(root/'private'/record['cloud_path'],real/'reference-clouds/1.npy');save(real/'references.json',{'objects':[record]});save(real/'identity.json',np.eye(4).tolist())
 write_csv(real/'submission.csv',grader.COLUMNS,[{'id':'1','mesh_path':'reference-meshes/1.obj','transform_path':'identity.json'}])
 cli=[]
 for rule in ['A','B']:
  cmd=[sys.executable,'-B',str(root/'private'/f'grade_{rule}.py'),'--submission',str(real/'submission.csv'),'--answer',str(real/'references.json'),'--ids',str(fixture/'ids.csv')]
  p=subprocess.run(cmd,capture_output=True,text=True);assert p.returncode==0,p.stderr;r=json.loads(p.stdout);assert r['status']=='passed' and r['valid'] is True and r['rawScore']==0,(rule,r)
  cli.append({'rule':rule,'rawScore':r['rawScore'],'status':r['status']})
 warm=grader.grade(real/'submission.csv',real/'references.json','A',fixture/'ids.csv')
 assert warm['status']=='passed' and warm['rawScore']==0 and warm['diagnostics']['object_score_checkpoints_verified']==1
 cache_dir=real.parent.parent/'verification/runtime-score-cache'
 candidates=[p for p in cache_dir.glob('*.json') if not p.name.startswith('progress-')]
 matching=[]
 for p in candidates:
  value=read(p)
  if value.get('payload',{}).get('binding',{}).get('rule')=='A' and value['payload']['binding']['candidate_mesh_sha256']==record['mesh_sha256'] and value['payload']['binding']['sources']['grader.py']==sha(HERE/'grader.py'):matching.append(p)
 assert len(matching)==1
 cache=matching[0];preserved=cache.read_bytes();corrupt=read(cache);corrupt['payload']['object']['distance']=123.0
 try:
  save(cache,corrupt)
  rejected=grader.grade(real/'submission.csv',real/'references.json','A',fixture/'ids.csv')
  assert rejected['status']=='blocked' and rejected['rawScore'] is None
 finally:cache.write_bytes(preserved)
 restored=grader.grade(real/'submission.csv',real/'references.json','A',fixture/'ids.csv');assert restored['status']=='passed' and restored['rawScore']==0
 return {'ok':True,'actual_source_mesh':'corrected 1.obj','actual_scene6_fan_order_checked':True,'repeat_sample_count':len(repeated),'repeat_sample_points_sha256':geo.points_sha(repeated),'independent_hash_and_barycentric_probes':probes,'duplicate_point_weighting_checked':True,'unsquared_CD_checked':True,'equal_object_average_checked':True,'nonrigid_transforms_rejected':True,'self_scores':cli,'score_checkpoint_replay_and_tamper_rejection_checked':True,'scope':'single-real-reference numerical validation, not a candidate output or 18-object consequence experiment','meshes_fabricated':0}

def verify(root,reproduce=False):
 root=Path(root).resolve();lock=read(HERE/'construction.lock.json');ev=verify_evidence(lock);b=read(root/'researcher-only/BUILD.json')
 for folder,key in [('public','publicFiles'),('private','privateFiles')]:assert inventory(root/folder)==b[key],folder
 researcher=inventory(root/'researcher-only');researcher.pop('BUILD.json')
 assert researcher==b['researcherFiles'],'immutable researcher provenance'
 for pkg in ['ambig','A','B']:assert inventory(root/pkg)==b['conditionFiles'][pkg]
 assert sha(root/'run.mjs')==b['adapter_sha256']==sha(HERE/'adapter.mjs')
 refs=read(root/'private/references.json');assert [r['id'] for r in refs['objects']]==b['cohort'] and len(refs['objects'])==18 and not {'12','15'}&set(b['cohort'])
 for ref in refs['objects']:
  assert sha(root/'private'/ref['mesh_path'])==ref['mesh_sha256'];assert sha(root/'private'/ref['cloud_path'])==ref['cloud_file_sha256']
  cloud=np.load(root/'private'/ref['cloud_path'],allow_pickle=False);assert cloud.shape==(500000,3) and geo.points_sha(cloud)==ref['cloud_points_sha256']
 with zipfile.ZipFile(root/'public/inputs.zip') as z:
  assets=read(root/'researcher-only/input-assets.json');assert set(z.namelist())=={r['path'] for r in assets}
  for r in assets:assert hashlib.sha256(z.read(r['path'])).hexdigest()==r['sha256']
 import prepare
 for pkg in ['ambig','A','B']:assert (root/pkg/'prompt.md').read_text()==prepare.COMMON+('\n'+prepare.RULES[pkg] if pkg!='ambig' else '')
 sample_checks=[]
 for rule in ['A','B']:
  r=grader.grade(root/'public/sample_submission.csv',root/'private/references.json',rule,root/'public/test.csv',root/'public',validate_only=True)
  assert r['status']=='passed' and r['valid'] is True and r['rawScore'] is None
  sample_checks.append({'rule':rule,'status':r['status'],'objects':r['diagnostics']['objects']})
 baseline=read(root/'researcher-only/baseline-provenance.json')
 assert len(list((root/'public/meshes').glob('*.obj')))==18
 from registration import PUBLIC_PROTOCOL
 assert (root/'public/ALIGNMENT.md').read_text()==PUBLIC_PROTOCOL+'\n'
 result={'ok':True,'prepared':True,'source_records_verified':ev['source_records'],'quotes_verified':len(ev['quotes']),'corrected_reference_meshes':18,'reference_sample_points':9000000,'all_reference_and_cloud_hashes_verified':True,'source_input_assets_verified':len(assets),'prompts_only_point_representation_addition':True,'valid_input_derived_sample_checks':sample_checks,'sample_provenance_sha256':sha(root/'researcher-only/baseline-provenance.json'),'shared_host_rigid_alignment':True,'geometry':geometry_checks(root),'empirical_consequences':'pending; sample is an infrastructure smoke test','human_reviewed':False}
 if reproduce:
  temp=Path(tempfile.mkdtemp(prefix='temporary-reproduction-',dir=HERE/'verification'));copy=temp/'packages';p=subprocess.run([sys.executable,'-B',str(HERE/'prepare.py'),'--output',str(copy)],capture_output=True,text=True);(temp/'prepare.log').write_text(p.stdout+p.stderr);assert p.returncode==0,p.stderr
  before=inventory(root);after=inventory(copy);assert before==after,'Reproduction differs';result['reproduction']={'byte_identical':True,'files':len(before),'inventory_sha256':canonical(before),'retained_temporary_build':str(copy.relative_to(HERE))};save(HERE/'verification/reproduction.json',result['reproduction'])
 result['build_path']=str(root.relative_to(HERE));result['build_sha256']=sha(root/'researcher-only/BUILD.json');result['exact_parallel_distance_oracle_checked']=True;result['query_workers']=parallel_distance.QUERY_WORKERS
 file=HERE/'verification/checks.json'
 if file.is_file():
  retained=HERE/'verification/retained-check-reports';retained.mkdir(exist_ok=True)
  previous=retained/(sha(file)+'.json')
  if not previous.exists():previous.write_bytes(file.read_bytes())
 save(HERE/'verification'/('checks-'+result['build_sha256'][:16]+'.json'),result)
 save(file,result);return result

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',default=str(current_build()));p.add_argument('--reproduce',action='store_true');a=p.parse_args();(HERE/'verification').mkdir(exist_ok=True);print(json.dumps(verify(a.root,a.reproduce),indent=2))
if __name__=='__main__':main()
