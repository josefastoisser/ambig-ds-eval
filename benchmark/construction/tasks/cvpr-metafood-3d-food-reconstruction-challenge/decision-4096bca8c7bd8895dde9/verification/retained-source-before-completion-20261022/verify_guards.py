#!/usr/bin/env python3
"""P16 offline hash, cache, path and admission guards. No fabricated OBJ artifacts."""
import json,shutil,subprocess,sys,tempfile
from pathlib import Path
sys.dont_write_bytecode=True
from case_utils import HERE,read,save,inventory,verify_evidence
from geometry import rigid
from grader import safe,catalog

def main():
 root=HERE/'packages-final';before=inventory(root);folder=Path(tempfile.mkdtemp(prefix='temporary-guards-',dir=HERE/'verification'));events=[]
 for pkg,scenario in [('ambig','A'),('ambig','B'),('A','A'),('B','B')]:
  r=subprocess.run(['node',str(root/'run.mjs'),'--package',pkg,'--scenario',scenario,'--dry-run'],capture_output=True,text=True)
  assert r.returncode==2 and json.loads(r.stdout)['status']=='blocked',r.stderr
  (folder/f'dry-{pkg}-{scenario}.txt').write_text(r.stdout+r.stderr);events.append({'guard':'dry-run missing-candidate gate','package':pkg,'scenario':scenario})
 for pkg,scenario in [('A','B'),('B','A')]:
  r=subprocess.run(['node',str(root/'run.mjs'),'--package',pkg,'--scenario',scenario,'--dry-run'],capture_output=True,text=True)
  assert r.returncode==2 and 'Invalid package/scenario' in r.stderr;events.append({'guard':'resolved mismatch rejected','package':pkg,'scenario':scenario})
 for args,expected in [([], 'Refusing existing build'),(['--seed','7'],'Unreviewed seed/group'),(['--group-id','other'],'Unreviewed seed/group'),(['--screening-run',str(HERE)],'Unreviewed screening run')]:
  r=subprocess.run([sys.executable,'-B',str(HERE/'prepare.py'),'--output',str(root),*args],capture_output=True,text=True)
  assert r.returncode!=0 and expected in r.stderr;events.append({'guard':expected})
 lock=read(HERE/'construction.lock.json');changed={**lock,'inputs':{next(iter(lock['inputs'])):'0'*64}}
 try:verify_evidence(changed)
 except ValueError as e:assert 'Frozen input changed' in str(e)
 else:raise AssertionError('Changed evidence hash accepted')
 events.append({'guard':'changed evidence hash requires review; original untouched'})
 clone=folder/'tampered';shutil.copytree(root,clone)
 for name in ['public/sample_submission.csv','private/geometry.py','private/answerer_A.md','A/prompt.md','private/reference-clouds/1.npy']:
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
 result={'ok':True,'events':events,'canonical_build_unchanged':True,'model_calls':0,'rq2_run_invocations':0,'meshes_fabricated':0,'retained_temporary_folder':str(folder.relative_to(HERE))}
 save(HERE/'verification/guards.json',result);print(json.dumps(result,indent=2))
if __name__=='__main__':main()
