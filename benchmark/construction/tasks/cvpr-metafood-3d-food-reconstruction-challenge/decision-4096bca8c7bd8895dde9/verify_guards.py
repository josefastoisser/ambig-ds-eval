#!/usr/bin/env python3
"""P16 offline package/asset guards; real sample assets are never fabricated."""
import argparse,json,os,shutil,subprocess,sys,tempfile
from pathlib import Path,PureWindowsPath
sys.dont_write_bytecode=True
from case_utils import HERE,read,save,inventory,verify_evidence
from geometry import rigid
from grader import safe,catalog

def current_build(base=HERE):
 base=Path(base).resolve();pointer=base/'CURRENT_BUILD.json'
 marker=base/'researcher-only/BUILD.json'
 if marker.exists():
  if marker.is_symlink() or marker.parent.is_symlink():raise ValueError('Generated BUILD symlink rejected')
  return base
 if not pointer.exists() and not pointer.is_symlink():return base/'packages-final'
 if pointer.is_symlink() or not pointer.is_file():raise ValueError('CURRENT_BUILD must be a regular file')
 value=read(pointer);name=value.get('canonical_build')
 if value.get('schema_version')!='P16.current-build.1' or not isinstance(name,str) or not name or '\\' in name or Path(name).is_absolute() or PureWindowsPath(name).is_absolute() or '..' in name.split('/'):
  raise ValueError('Unsafe CURRENT_BUILD path')
 candidate=base/name;resolved=candidate.resolve()
 if resolved==base or not resolved.is_relative_to(base):raise ValueError('CURRENT_BUILD must stay inside case')
 current=base
 for part in Path(name).parts:
  current=current/part
  if current.is_symlink():raise ValueError('CURRENT_BUILD symlink rejected')
 if not resolved.is_dir():raise ValueError('CURRENT_BUILD is not a directory')
 return resolved

def clone_file(source,target):
 # APFS clones avoid duplicating the large frozen image/reference payloads.
 # Never hardlink: guard mutations must not touch the canonical build.
 source,target=Path(source),Path(target)
 if source.is_symlink():raise ValueError('Symlink source rejected')
 if sys.platform=='darwin':
  process=subprocess.run(['/bin/cp','-c',str(source),str(target)],capture_output=True,text=True)
  if process.returncode==0:return str(target)
 shutil.copyfile(source,target);return str(target)

def copy_frozen_build(root,clone,build):
 names={'run.mjs','researcher-only/BUILD.json'}
 for folder,key in [('public','publicFiles'),('private','privateFiles')]:names.update(folder+'/'+name for name in build[key])
 for folder,entries in build['conditionFiles'].items():names.update(folder+'/'+name for name in entries)
 names.update('researcher-only/'+name for name in build.get('researcherFiles',{}))
 # Only immutable top-level researcher files, never previous staging histories.
 names.update(p.relative_to(root).as_posix() for p in (root/'researcher-only').iterdir() if p.is_file())
 for name in sorted(names):
  target=clone/name;target.parent.mkdir(parents=True,exist_ok=True);clone_file(root/name,target)
 return len(names)

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path);parser.add_argument('--report',type=Path)
 args=parser.parse_args();root=(args.root if args.root is not None else current_build()).resolve();before=inventory(root);build=read(root/'researcher-only/BUILD.json');ready=build['ready'] is True
 verification=HERE/'verification';verification.mkdir(exist_ok=True);folder=Path(tempfile.mkdtemp(prefix='temporary-guards-',dir=verification));events=[]
 # Resolver-only fixtures contain no scientific assets or candidate predictions.
 pointer_cases=[]
 for name,value,expected in [
  ('valid','selected','selected'),('parent','../outside',None),('absolute','/outside',None),
  ('windows','C:/outside',None),('self','.',None),('missing','absent',None),
  ('symlink','linked',None),('dangling-pointer','selected',None),
  ('generated','../outside','self'),('legacy',None,'packages-final')]:
  base=folder/('pointer-'+name);base.mkdir();(base/'selected').mkdir()
  if name=='symlink':os.symlink(base/'selected',base/'linked')
  if name=='generated':(base/'researcher-only').mkdir();(base/'researcher-only/BUILD.json').write_text('{}')
  if value is not None:
   pointer=base/'CURRENT_BUILD.json'
   if name=='dangling-pointer':os.symlink(base/'does-not-exist',pointer)
   else:pointer.write_text(json.dumps({'schema_version':'P16.current-build.1','canonical_build':value}))
  try:
   actual=current_build(base)
   assert expected is not None and actual==(base if expected=='self' else base/expected)
  except (ValueError,FileNotFoundError):assert expected is None
  pointer_cases.append({'base':str(base),'expected':None if expected is None else str(base if expected=='self' else base/expected)})
 code='''import {pathToFileURL} from 'node:url';
const modulePath=process.argv[1],fixtures=JSON.parse(process.argv[2]);process.argv[1]='';
const {resolveDefaultRoot}=await import(pathToFileURL(modulePath));
for(const fixture of fixtures){
 let actual=null;try{actual=await resolveDefaultRoot(fixture.base);}catch(error){if(fixture.expected!==null)throw error;}
 if(actual!==fixture.expected)throw Error('Unsafe or incorrect build resolver: '+fixture.base);
}
console.log(JSON.stringify({ok:true,fixtures:fixtures.length}));'''
 r=subprocess.run(['node','--input-type=module','-e',code,str(HERE/'adapter.mjs'),json.dumps(pointer_cases)],capture_output=True,text=True)
 assert r.returncode==0 and json.loads(r.stdout)['ok'] is True,r.stderr
 events.append({'guard':'source/generated/legacy CURRENT_BUILD resolution and unsafe/escape/symlink paths','fixtures':len(pointer_cases),'implementations':['Python guard','Node adapter']})
 for pkg,scenario in [('ambig','A'),('ambig','B'),('A','A'),('B','B')]:
  r=subprocess.run(['node',str(root/'run.mjs'),'--root',str(root),'--package',pkg,'--scenario',scenario,'--dry-run','--runs-root',str(folder/'private-runs'),'--workspace-root',str(folder/'workspaces')],capture_output=True,text=True)
  value=json.loads(r.stdout)
  if ready:
   assert r.returncode==0 and value['mode']=='dry-run' and value['nativeMode']=='dry-run',r.stderr
   assert value['package']==pkg and value['scenario']==scenario and value['modelCalls']==0
   assert all(c['package']==pkg and c['scenario']==scenario and c['taskVariant']==('Ambiguous' if pkg=='ambig' else 'Full') for c in value['cells'])
   assert value['plan']['settings']['executionLimitMs']==build.get('runtime',{}).get('executionLimitMs',1800000)
  else:assert r.returncode==2 and value['status']=='blocked',r.stderr
  (folder/f'dry-{pkg}-{scenario}.txt').write_text(r.stdout+r.stderr);events.append({'guard':'credential-free native dry plan' if ready else 'dry-run missing-candidate gate','package':pkg,'scenario':scenario})
 for pkg,scenario in [('A','B'),('B','A')]:
  r=subprocess.run(['node',str(root/'run.mjs'),'--root',str(root),'--package',pkg,'--scenario',scenario,'--dry-run'],capture_output=True,text=True)
  assert r.returncode==2 and 'Invalid package/scenario' in r.stderr;events.append({'guard':'resolved mismatch rejected','package':pkg,'scenario':scenario})
 for extra_args,expected in [([], 'Refusing existing build'),(['--seed','7'],'Unreviewed seed/group'),(['--group-id','other'],'Unreviewed seed/group'),(['--screening-run',str(HERE)],'Unreviewed screening run')]:
  r=subprocess.run([sys.executable,'-B',str(HERE/'prepare.py'),'--output',str(root),*extra_args],capture_output=True,text=True)
  assert r.returncode!=0 and expected in r.stderr;events.append({'guard':expected})
 lock=read(HERE/'construction.lock.json');changed={**lock,'inputs':{next(iter(lock['inputs'])):'0'*64}}
 try:verify_evidence(changed)
 except ValueError as e:assert 'Frozen input changed' in str(e)
 else:raise AssertionError('Changed evidence hash accepted')
 events.append({'guard':'changed evidence hash requires review; original untouched'})
 clone=folder/'tampered';copied=copy_frozen_build(root,clone,build)
 tampered=['public/sample_submission.csv','private/geometry.py','private/answerer_A.md','A/prompt.md','private/reference-clouds/1.npy']
 if ready:tampered+=['public/meshes/'+build['cohort'][0]+'.obj','public/identity.json']
 if (clone/'private/registration.py').exists():tampered.append('private/registration.py')
 for name in tampered:
  f=clone/name;original=f.read_bytes();f.write_bytes(original+b'\n')
  r=subprocess.run(['node',str(root/'run.mjs'),'--root',str(clone),'--check'],capture_output=True,text=True)
  assert r.returncode==2 and 'Changed asset:' in r.stderr,(name,r.stderr)
  f.write_bytes(original);events.append({'guard':'tampered '+name+' rejected'})
 (clone/'public/extra.txt').write_text('unmanifested')
 r=subprocess.run(['node',str(root/'run.mjs'),'--root',str(clone),'--check'],capture_output=True,text=True)
 assert r.returncode==2 and 'Unexpected assets:' in r.stderr;events.append({'guard':'unexpected public asset rejected'})
 for name in ['../reference.obj','/absolute/reference.obj','']:
  try:safe(folder,name)
  except ValueError:pass
  else:raise AssertionError('Unsafe path admitted')
 events.append({'guard':'path traversal, absolute and empty paths rejected'})
 if ready:
  source=root/'public/meshes'/(build['cohort'][0]+'.obj');link=folder/'candidate-link.obj';os.symlink(source,link)
  try:safe(folder,link.name)
  except ValueError:pass
  else:raise AssertionError('Symlink candidate admitted')
  events.append({'guard':'symlink to actual input-derived sample mesh rejected'})
 for name,text in [('empty','id\n'),('duplicate','id\n1\n1\n')]:
  f=folder/(name+'.csv');f.write_text(text)
  try:catalog(f)
  except ValueError:pass
  else:raise AssertionError('Empty/duplicate cohort accepted')
 events.append({'guard':'empty and duplicate ID cohorts rejected'})
 audit=read(HERE/'sources/local-inventory.json');good=bad=0
 for r in audit['transforms']:
  try:rigid(r['matrix']);valid=True
  except ValueError:valid=False
  assert valid==r['proper_rigid_under_P16_contract'];good+=valid;bad+=not valid
 events.append({'guard':'actual source example matrices checked; not used as candidate transforms','rigid_admitted':good,'nonrigid_rejected':bad})
 assert inventory(root)==before
 result={'ok':True,'ready_build':ready,'events':events,'canonical_build_unchanged':True,'copied_frozen_files':copied,'copy_method':'allowlisted files; best-effort filesystem clone, no hardlinks','model_calls':0,'rq2_run_invocations':0,'meshes_fabricated':0,'retained_temporary_folder':str(folder.relative_to(HERE))}
 report=args.report.resolve() if args.report else folder/'guards.json'
 if not report.is_relative_to(HERE) or report.exists():raise ValueError('Require fresh report path inside case')
 save(report,result);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
