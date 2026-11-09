#!/usr/bin/env python3
"""P16 deterministic, network-free preparation; no candidate meshes are manufactured."""
import argparse,json,shutil,zipfile,hashlib
from pathlib import Path
import numpy as np,scipy
from case_utils import HERE,V3,REPO,REPORT,ARCHIVE,GROUP,COMPETITION,read,save,sha,inventory,verify_evidence,write_csv
from geometry import parse_obj,surface_sample,points_sha
from grader import COLUMNS
COMMON='''# Food mesh reconstruction
Reconstruct a 3D food mesh for every object in test.csv from its supplied images,
depth views and masks. Individual unchanged source inputs are members of
inputs.zip, under the input_directory given in test.csv. See DATA.md.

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
reflection, ICP, fitted alignment, geometry repair or mesh simplification is
performed by evaluation. Reference pose is identity on the frozen corrected
meshes. The identical submitted mesh and matrix are used throughout scoring.

For point sets X,Z, directed distance d(X,Z) is the arithmetic mean over all
x in X of min_z ||x-z||_2. Symmetric Chamfer is d(X,Z)+d(Z,X), using unsquared
Euclidean distances. The score is minus the equal arithmetic mean of the
object-level symmetric distances, so higher is better. No Phase1 volume metric,
phase-rank combination, upload-time tie-break or best-of-transform rule applies.

SAMPLING.md defines the fixed conditional surface-sampling protocol. That protocol
uses exactly 500,000 points per mesh, with zero-area triangle fans discarded only
from the sampling view. Stored vertex entries are never removed or merged.
'''
RULES={'A':'S_A=-mean_objects CD(vertices(P_mesh),vertices(Y_mesh)); use the original stored vertex lists with duplicate entries preserved.\n',
 'B':'S_B=-mean_objects CD(sample500k(P_mesh),sample500k(Y_mesh)); use the deterministic area-uniform 500,000-point surface clouds specified in SAMPLING.md for both meshes.\n'}
BLOCKERS=['No actual candidate OBJ set with matching submission-specific rigid transform files was found. The example transform file is not a candidate submission and includes scaling/nonrigid matrices.',
 'The public sample provides paths and an explicit identity matrix only; candidate OBJ files remain absent. Full valid agent-artifact grading preflight and empirical P/Q consequences are pending real candidate outputs.']

def build(a):
 lock=read(HERE/'construction.lock.json')
 if a.seed!=2026 or a.group_id!=GROUP:raise ValueError('Unreviewed seed/group')
 if Path(a.screening_run).resolve()!=REPORT.resolve():raise ValueError('Unreviewed screening run')
 archive=Path(a.raw_data).resolve()
 if sha(archive)!=lock['archive_sha256']:raise ValueError('Changed archive; researcher review required')
 evidence=verify_evidence(lock);audit=read(HERE/'sources/local-inventory.json');card=read(HERE/'case-card.json');ids=audit['corrected_reference_cohort']
 out=Path(a.output).resolve()
 if out.exists():raise FileExistsError('Refusing existing build: '+str(out))
 for n in ['public','private','researcher-only','ambig','A','B']:(out/n).mkdir(parents=True,exist_ok=True)
 public=out/'public';private=out/'private';research=out/'researcher-only'
 for n in ['reference-meshes','reference-clouds']:(private/n).mkdir()
 write_csv(public/'train.csv',['id','input_directory','mesh_path'],[])
 write_csv(public/'test.csv',['id','input_directory'],[{'id':k,'input_directory':'images/'+k} for k in ids])
 write_csv(public/'sample_submission.csv',COLUMNS,[{'id':k,'mesh_path':'meshes/'+k+'.obj','transform_path':'identity.json'} for k in ids])
 identity=np.eye(4).tolist();save(public/'identity.json',identity)
 protocol=card['sampler'];(public/'SAMPLING.md').write_text('# Conditional surface-sampling protocol\n\n'+'\n\n'.join(k+': '+(v if isinstance(v,str) else json.dumps(v,sort_keys=True)) for k,v in protocol.items() if k not in ['implementation_status','dependencies'])+'\n')
 records=[];inputs=[];sources={r['id']:r for r in audit['mesh_records'] if r['role']=='corrected_reference'}
 with zipfile.ZipFile(archive) as z:
  for key in ids:
   r=sources[key];blob=z.read(r['member']);assert hashlib.sha256(blob).hexdigest()==r['sha256']
   (private/'reference-meshes'/(key+'.obj')).write_bytes(blob)
   cloud_record=r['reference_cloud'];assert cloud_record['geometry_source_sha256']==sha(HERE/'geometry.py')
   target=private/'reference-clouds'/(key+'.npy');frozen=HERE/cloud_record['path']
   if frozen.exists() and not a.recompute_reference_samples:
    if sha(frozen)!=cloud_record['file_sha256']:raise ValueError('Changed frozen reference sample')
    shutil.copyfile(frozen,target)
   else:
    cloud=surface_sample(parse_obj(blob));assert points_sha(cloud)==cloud_record['points_sha256'];np.save(target,cloud,allow_pickle=False)
   assert sha(target)==cloud_record['file_sha256']
   records.append({'id':key,'mesh_path':'reference-meshes/'+key+'.obj','mesh_sha256':r['sha256'],'reference_transform':identity,'cloud_path':'reference-clouds/'+key+'.npy','cloud_points_sha256':cloud_record['points_sha256'],'cloud_file_sha256':cloud_record['file_sha256'],'source_member':r['member']})
  prefix='MTF_Challenge-20240418T205428Z-001/MTF_Challenge/'
  with zipfile.ZipFile(public/'inputs.zip','w',compression=zipfile.ZIP_STORED) as dest:
   for n in sorted(z.namelist()):
    if not n.startswith(prefix):continue
    rel=n[len(prefix):];parts=Path(rel).parts
    if (len(parts)>=3 and parts[0] in ids and n.lower().endswith('.jpg')):name='images/'+rel
    elif rel in ['source-files/Checkerboard.pdf','source-files/mat.pdf']:name='calibration/'+Path(rel).name
    else:continue
    b=z.read(n);info=zipfile.ZipInfo(name,(1980,1,1,0,0,0));info.create_system=3;info.external_attr=0o100644<<16;dest.writestr(info,b)
    inputs.append({'path':name,'source_member':n,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest()})
 save(private/'references.json',{'objects':records,'units':'unchanged corrected source coordinates','cohort':ids,'excluded_source_ids':['12','15']})
 (public/'DATA.md').write_text('''# P16 source inputs and blocked sample
All 18 corrected reference object IDs are retained, excluding source scenes 12
and 15 per the saved May31 correction. No new evaluation partition was sampled.
inputs.zip contains every corrected-tree RGB/depth/mask JPG for those IDs, plus
the original Checkerboard.pdf and mat.pdf. Each member preserves its exact bytes.
Read members using zipfile.ZipFile(...). No reference geometry is public here.
train.csv is an empty schema: no training reference labels were invented.
The sample CSV and identity.json show the common artifact format only. Its OBJ
paths are intentionally missing: no candidate meshes were available or fabricated.
Reference files/clouds, grading code and research sources remain host-private.
This local scenario evaluates geometry only, not volume or combined phase ranks.
Credit the CVPR2024 MetaFood challenge. Saved source rules restrict other uses;
the exact wording is retained in the researcher evidence for rights review.
''')
 for pkg in ['ambig','A','B']:
  (out/pkg/'prompt.md').write_text(COMMON+('\n'+RULES[pkg] if pkg!='ambig' else ''))
  save(out/pkg/'manifest.json',{'competition_id':COMPETITION,'group_id':GROUP,'package':pkg,'ready':False,'status':'blocked_missing_candidate_meshes_and_transforms','submission_columns':COLUMNS,'public':'../public','reference':'../private/references.json','reference_sha256':sha(private/'references.json'),'native_variant':'Ambiguous' if pkg=='ambig' else 'Full'})
 for rule in ['A','B']:
  (private/f'grade_{rule}.py').write_text('#!/usr/bin/env python3\nfrom grader import main\nif __name__ == "__main__": main('+repr(rule)+')\n')
  (private/f'answerer_{rule}.md').write_text('Approved specification. Use the selected rule and public task facts for relevant questions; do not volunteer the selected point representation in unrelated answers.\n\n'+COMMON+'\n'+RULES[rule]+'\n'+(public/'SAMPLING.md').read_text())
 for f in ['geometry.py','grader.py']:shutil.copyfile(HERE/f,private/f)
 shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs');save(research/'case-card.json',card);save(research/'input-assets.json',inputs)
 save(research/'sources.json',{'frozen_source_inputs':lock['inputs'],'evidence_verification':evidence,'archive_sha256':lock['archive_sha256'],'reference_source_records':{k:sources[k] for k in ids},'newly_inspected_material':'actual evaluator scripts, original/corrected OBJ files, example JSON/MLP and corrected source inputs from existing local archive','network_acquisition':False})
 save(research/'missing-assets.json',{'blockers':BLOCKERS,'requirements':['Actual OBJ candidate files for exactly the 18 frozen IDs, their original bytes/face lists, and exact matched proper-rigid 4x4 transform files. Provide object-ID mapping and unit provenance; do not substitute a volume CSV or images.']})
 save(research/'consequences.json',{'status':'pending','empirical_comparisons':0,'witness_constructed':False,'ranking_reversal_claimed':False,'note':'Only source/reference and numeric code validation; no candidate meshes or invented systems.'})
 save(research/'checks.json',{'ok':True,'scope':'source and construction checks only','reference_objects':len(ids),'frozen_reference_samples':500000*len(ids),'source_records':evidence['source_records'],'quotes':len(evidence['quotes']),'actual_candidate_outputs':0})
 save(research/'BUILD.json',{'schema_version':'P16.build.1','plan_id':'P16','competition_id':COMPETITION,'group_id':GROUP,'ready':False,'blockers':BLOCKERS,'seed':2026,'sampler_seed_literal':'0','n_train':0,'n_test':len(ids),'cohort':ids,'reference_sha256':sha(private/'references.json'),'archive_sha256':lock['archive_sha256'],'source_inputs':lock['inputs'],'construction_materials':lock['materials'],'construction_lock_sha256':sha(HERE/'construction.lock.json'),'adapter_sha256':sha(HERE/'adapter.mjs'),'dependencies':{'python':'>=3.11','numpy':np.__version__,'scipy':scipy.__version__,'node':'>=24.14'},'publicFiles':inventory(public),'privateFiles':inventory(private),'conditionFiles':{p:inventory(out/p) for p in ['ambig','A','B']}})
 report={'output':str(out),'implementation_prepared':True,'runnable':False,'reference_objects':len(ids),'source_records_verified':evidence['source_records'],'quotes_verified':len(evidence['quotes']),'blockers':BLOCKERS};print(json.dumps(report,indent=2));return report

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--screening-run',default=str(REPORT));p.add_argument('--group-id',default=GROUP);p.add_argument('--raw-data',default=str(ARCHIVE));p.add_argument('--output',default=str(HERE/'packages-final'));p.add_argument('--seed',type=int,default=2026);p.add_argument('--recompute-reference-samples',action='store_true');build(p.parse_args())
if __name__=='__main__':main()
