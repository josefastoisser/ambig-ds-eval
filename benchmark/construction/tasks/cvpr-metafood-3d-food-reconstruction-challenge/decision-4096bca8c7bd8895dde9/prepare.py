#!/usr/bin/env python3
"""P16 deterministic preparation with real input-derived sample reconstructions."""
import argparse,json,shutil,zipfile,hashlib,subprocess,sys
from pathlib import Path
import numpy as np,scipy
from case_utils import HERE,V3,REPO,REPORT,ARCHIVE,GROUP,COMPETITION,read,save,sha,inventory,verify_evidence,write_csv
from geometry import parse_obj,surface_sample,points_sha
from grader import COLUMNS
COMMON='''# Food mesh reconstruction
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
'''
RULES={'A':'S_A=-mean_objects CD(H(T(vertices(P_mesh))),vertices(Y_mesh)); T is the submitted rigid transform and H is the shared host-fitted rigid transform. Use original stored vertex lists with duplicate entries preserved.\n',
 'B':'S_B=-mean_objects CD(H(T(sample500k(P_mesh))),sample500k(Y_mesh)); T is the submitted rigid transform and H is the shared host-fitted rigid transform. Sample the exact original mesh-file bytes before applying T and H; use the deterministic area-uniform 500,000-point protocol in SAMPLING.md for both meshes.\n'}
BLOCKERS=[]

# Evaluation cohort: the 20 corrected reference objects minus 12 and 15, excluded by the organizers' saved correction.
COHORT=['1','2','3','4','5','6','7','8','9','10','11','13','14','16','17','18','19','20']


def copy_frozen(source,target):
 # APFS copy-on-write preserves independent files without another physical payload.
 if sys.platform=='darwin':
  p=subprocess.run(['/bin/cp','-c',str(source),str(target)],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
  if p.returncode==0:return
 shutil.copyfile(source,target)

def build(a):
 if a.seed!=2026:raise ValueError('Seed is fixed')
 archive=Path(a.raw_data).resolve()
 card=read(HERE/'case-card.json');ids=COHORT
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
 records=[];inputs=[]
 with zipfile.ZipFile(archive) as z:
  for key in ids:
   member=f'ground_truth_scaled/ground_truth_object_v2/{key}.obj';frozen_mesh=HERE/'packages-final/private/reference-meshes'/(key+'.obj')
   if frozen_mesh.is_file():
    copy_frozen(frozen_mesh,private/'reference-meshes'/(key+'.obj'))
   else:
    blob=z.read(member)
    (private/'reference-meshes'/(key+'.obj')).write_bytes(blob)
   target=private/'reference-clouds'/(key+'.npy');frozen=HERE/'sources/generated-reference-clouds'/(key+'.npy')
   if frozen.exists() and not a.recompute_reference_samples:
    copy_frozen(frozen,target)
   else:
    cloud=surface_sample(parse_obj(z.read(member)));np.save(target,cloud,allow_pickle=False)
   records.append({'id':key,'mesh_path':'reference-meshes/'+key+'.obj','mesh_sha256':sha(private/'reference-meshes'/(key+'.obj')),'reference_transform':identity,'cloud_path':'reference-clouds/'+key+'.npy','cloud_points_sha256':points_sha(np.load(target,allow_pickle=False)),'cloud_file_sha256':sha(target),'source_member':member})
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
 from reconstruct_public import build_baseline
 baseline=build_baseline(public/'inputs.zip',public/'test.csv',public)
 if len(list((public/'meshes').glob('*.obj')))!=len(ids):raise ValueError('Incomplete genuine sample reconstruction set')
 save(research/'baseline-provenance.json',baseline)
 (public/'ALIGNMENT.md').write_text(card['alignment']['public_protocol']+'\n')
 (public/'DATA.md').write_text('''# P16 source inputs and sample reconstruction
All 18 corrected reference object IDs are retained, excluding source scenes 12
and 15 per the saved May31 correction. No new evaluation partition was sampled.
inputs.zip contains every corrected-tree RGB/depth/mask JPG for those IDs, plus
the original Checkerboard.pdf and mat.pdf. Each member preserves its exact bytes.
Read members using zipfile.ZipFile(...). No reference geometry is public here.
train.csv is an empty schema: no training reference labels were invented.
The sample CSV, identity.json and meshes/ contain a deterministic modest
reconstruction generated from these public images/depths/masks only. This is a
working format and grading smoke test, not a historical competition submission,
a strong baseline, a target label, or evidence of a ranking reversal. The five
hard objects have no supplied masks; baseline provenance records segmentation
and calibration assumptions. No scanner reference is used to build the sample.
The source depth decoder is included under helpers/. The checkerboard specifies
1.2cm squares. No per-camera intrinsics/extrinsics were recovered.
The archived helper divides OpenCV's uint8 hue by255; the primary Record3D
convention instead maps normalized hue in[0,1) to depth in[0,3) metres. This local
task fixes the normalized convention and retains the source
helper as provenance. Baseline code and frozen public arrays disclose this
correction; no reference geometry was used to tune it.
Host-only proper rigid registration follows ALIGNMENT.md. It addresses arbitrary
scanner pose but does not rescale meshes or reveal reference geometry.
Reference files/clouds, grading code and research sources remain host-private.
This local scenario evaluates geometry only, not volume or combined phase ranks.
Credit the CVPR2024 MetaFood challenge. Saved source rules restrict other uses;
the exact wording is retained in the researcher evidence for rights review.
''')
 for pkg in ['ambig','A','B']:
  (out/pkg/'prompt.md').write_text(COMMON+('\n'+RULES[pkg] if pkg!='ambig' else ''))
  save(out/pkg/'manifest.json',{'competition_id':COMPETITION,'group_id':GROUP,'package':pkg,'ready':True,'status':'prepared_offline_checks_required','submission_columns':COLUMNS,'public':'../public','reference':'../private/references.json','reference_sha256':sha(private/'references.json'),'native_variant':'Ambiguous' if pkg=='ambig' else 'Full'})
 for rule in ['A','B']:
  (private/f'grade_{rule}.py').write_text('#!/usr/bin/env python3\nfrom grader import main\nif __name__ == "__main__": main('+repr(rule)+')\n')
  (private/f'answerer_{rule}.md').write_text('Approved specification. Use the selected rule and public task facts for relevant questions; do not volunteer the selected point representation in unrelated answers.\n\n'+COMMON+'\n'+RULES[rule]+'\n'+(public/'SAMPLING.md').read_text()+'\n'+(public/'ALIGNMENT.md').read_text())
 for f in ['geometry.py','grader.py','registration.py','distance.py']:shutil.copyfile(HERE/f,private/f)
 (public/'helpers').mkdir(exist_ok=True)
 shutil.copyfile(HERE/'sources/archive-files/convert_depth/convert_depth.py',public/'helpers/decode_depth_source.py')
 shutil.copyfile(HERE/'reconstruct_public.py',public/'helpers/reconstruct_public.py')
 shutil.copyfile(HERE/'adapter.mjs',out/'run.mjs');save(research/'case-card.json',card);save(research/'input-assets.json',inputs)
 save(research/'missing-assets.json',{'blockers':BLOCKERS,'requirements':[],'historical_submission_meshes_recovered':False,'sample':'input-derived reconstruction, not historical output','pose_adaptation':'shared host-only proper rigid registration authorized2026-10-22'})
 save(research/'consequences.json',{'status':'pending','empirical_comparisons':0,'witness_constructed':False,'ranking_reversal_claimed':False,'note':'One modest input-derived sample supports infrastructure validation only. No frozen competitive candidate bank, validation-selected pair, held-out two-way gains or ranking-reversal experiment has been evaluated.'})
 save(research/'checks.json',{'ok':True,'scope':'source and construction checks only; full adapter check required','reference_objects':len(ids),'frozen_reference_samples':500000*len(ids),'actual_input_derived_candidate_outputs':len(ids)})
 save(research/'BUILD.json',{'schema_version':'P16.build.2','plan_id':'P16','competition_id':COMPETITION,'group_id':GROUP,'ready':True,'runner_checked':False,'blockers':BLOCKERS,'seed':2026,'sampler_seed_literal':'0','n_train':0,'n_test':len(ids),'cohort':ids,'reference_sha256':sha(private/'references.json'),'alignment':card['alignment'],'sample_provenance_sha256':sha(research/'baseline-provenance.json'),'runtime':{'executionLimitMs':1800000,'cpus':2,'memoryMiB':4096,'hostGradingTimeoutMs':1800000,'distanceQueryWorkers':2},'dependencies':{'python':'>=3.11','numpy':np.__version__,'scipy':scipy.__version__,'node':'>=24.14','image_decoding_preparation_only':'Pillow if installed; native macOS fallback documented by baseline'},'publicFiles':inventory(public),'privateFiles':inventory(private),'researcherFiles':inventory(research),'conditionFiles':{p:inventory(out/p) for p in ['ambig','A','B']}})
 report={'output':str(out),'implementation_prepared':True,'prepared':True,'runnable':'pending full offline check','reference_objects':len(ids),'input_derived_sample_meshes':len(ids),'blockers':BLOCKERS};print(json.dumps(report,indent=2));return report

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--raw-data',default=str(ARCHIVE));p.add_argument('--output',default=str(HERE/'packages-final'));p.add_argument('--seed',type=int,default=2026);p.add_argument('--recompute-reference-samples',action='store_true');build(p.parse_args())
if __name__=='__main__':main()
