#!/usr/bin/env python3
"""Read existing Metafood assets, verify corrected geometry, freeze reference clouds."""
import collections,hashlib,json,zipfile
from pathlib import Path
import numpy as np
from geometry import parse_obj,surface_sample,points_sha,rigid,SAMPLER_VERSION
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
ARCHIVE=V3/'downloads/cvpr-metafood-3d-food-reconstruction-challenge/cvpr-metafood-3d-food-reconstruction-challenge.zip'
def sha(file):
 h=hashlib.sha256()
 with Path(file).open('rb') as f:
  for b in iter(lambda:f.read(1048576),b''):h.update(b)
 return h.hexdigest()
def save(file,obj):file.write_text(json.dumps(obj,sort_keys=True,indent=2)+'\n')
def main():
 dest=HERE/'sources';dest.mkdir(exist_ok=True);(dest/'archive-files').mkdir(exist_ok=True);(dest/'generated-reference-clouds').mkdir(exist_ok=True)
 with zipfile.ZipFile(ARCHIVE) as z:
  info=z.infolist();records=[];cohort=[];extract=[]
  for e in info:
   n=e.filename
   if n.lower().endswith(('.py','.json','.mlp','.csv','.yml')):
    b=z.read(n);f=dest/'archive-files'/n;f.parent.mkdir(parents=True,exist_ok=True);f.write_bytes(b);extract.append({'member':n,'sha256':hashlib.sha256(b).hexdigest(),'bytes':len(b)})
  for e in info:
   n=e.filename
   if not n.lower().endswith('.obj'):continue
   b=z.read(n);corrected=n.startswith('ground_truth_scaled/ground_truth_object_v2/');obj=Path(n).stem
   entry={'member':n,'id':obj,'bytes':len(b),'sha256':hashlib.sha256(b).hexdigest(),'role':'corrected_reference' if corrected else 'superseded_reference','excluded_by_saved_correction':obj in ['12','15']}
   if corrected:
    m=parse_obj(b);v=m['vertices'];entry.update({'vertices':len(v),'faces':m['faces'],'fan_triangles':len(m['triangles']),'positive_area_triangles':int(m['positive'].sum()),'zero_area_triangles':int((~m['positive']).sum()),'polygon_sizes':m['polygon_sizes'],'finite_coordinates':True,'bounds':[v.min(axis=0).tolist(),v.max(axis=0).tolist()],
     'duplicate_vertex_entries':len(v)-len(np.unique(v,axis=0)),'total_positive_area':float(m['areas'][m['positive']].sum())})
    if obj not in ['12','15']:
     cloud=surface_sample(m);path=dest/'generated-reference-clouds'/(obj+'.npy')
     if path.exists():assert points_sha(np.load(path,allow_pickle=False))==points_sha(cloud),'Conflicting frozen cloud'
     else:np.save(path,cloud,allow_pickle=False)
     entry['reference_cloud']={'path':str(path.relative_to(HERE)),'count':len(cloud),'points_sha256':points_sha(cloud),'file_sha256':sha(path),'sampler':SAMPLER_VERSION,'geometry_source_sha256':sha(HERE/'geometry.py')}
     cohort.append(obj)
    del m
   records.append(entry);print('inventoried',n,'corrected' if corrected else 'old',flush=True)
  example=json.loads(z.read('phase_2_data_and_scripts/example_transform/transform.json'))
  transforms=[]
  for name,t in example.items():
   try:rigid(t);admissible=True
   except ValueError:admissible=False
   transforms.append({'id':name,'source_role':'example only; no matched submitted mesh','proper_rigid_under_P16_contract':admissible,'matrix':t})
  corrected_images=[{'member':x.filename,'bytes':x.file_size} for x in info if x.filename.startswith('MTF_Challenge-20240418T205428Z-001/MTF_Challenge/') and x.filename.lower().endswith('.jpg')]
  report={'archive_sha256':sha(ARCHIVE),'archive_bytes':ARCHIVE.stat().st_size,'members':len(info),'extensions':dict(collections.Counter(Path(x.filename).suffix.lower() for x in info)),
   'mesh_records':records,'actual_reference_OBJ_count':len(records),'actual_candidate_OBJ_count':0,'candidate_meshes_found':[],
   'corrected_reference_cohort':sorted(cohort,key=int),'excluded_reference_ids':['12','15'],'correction_source_id':'cvpr-metafood-3d-food-reconstruction-challenge:thread:508768:opening',
   'transforms':transforms,'matched_candidate_transforms_found':False,'example_MLP':'ground_truth_scaled/test.mlp (references missing candidate 5.obj; not a submitted system)',
   'corrected_input_images':corrected_images,'recovered_source_files':extract,'downloads':0,
   'limitations':['No candidate mesh set with matching submitted transforms found in this archive or competition-specific local paths.','Example transforms contain scaling and approximate/nonrigid matrices; they are preserved only as evidence.','Source units retained; no rescaling, geometry repair, face rewriting, ICP or simplification.','Old reference meshes are not candidates; unrelated other-competition mesh artifacts are not substituted.']}
  save(dest/'local-inventory.json',report);print('cohort',report['corrected_reference_cohort'],'candidates',0,flush=True)
if __name__=='__main__':main()
