#!/usr/bin/env python3
"""Offline adapter dry plans and changed-file rejection checks on isolated copies."""
import sys
sys.dont_write_bytecode=True
import hashlib,json,os,shutil,subprocess,tempfile
from pathlib import Path
HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
def run(cmd):return subprocess.run(cmd,capture_output=True,text=True,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1'})
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def main():
 work=Path(tempfile.mkdtemp(prefix='temporary-guards-',dir=HERE/'verification'));root=HERE/'packages-final';results=[]
 for pkg,scenario in [('ambig','A'),('ambig','B'),('A','A'),('B','B')]:
  cmd=['node',str(root/'run.mjs'),'--package',pkg,'--scenario',scenario,'--dry-run','--runs-root',str(work/'runs'),'--workspace-root',str(work/'workspaces')];r=run(cmd);assert r.returncode==0,r.stderr
  (work/f'dry-{pkg}-{scenario}.jsonl').write_text(r.stdout);results.append({'package':pkg,'scenario':scenario,'dry_run':True})
 for pkg,scenario in [('A','B'),('B','A')]:
  r=run(['node',str(root/'run.mjs'),'--package',pkg,'--scenario',scenario,'--dry-run']);assert r.returncode!=0 and 'Invalid package/scenario mapping' in r.stderr
 # Keep public immutable bytes hardlinked for read-only audit; mutated files are always separate copies.
 mutations=['public/DATA.md','private/test_answer.csv','private/answerer_B.md','A/prompt.md','researcher-only/checks.json']
 guarded=[]
 for i,dirty in enumerate(mutations):
  copy=work/f'tamper-{i}'
  for p in root.rglob('*'):
   if not p.is_file():continue
   rel=p.relative_to(root);dst=copy/rel;dst.parent.mkdir(parents=True,exist_ok=True)
   if rel.as_posix()==dirty:shutil.copyfile(p,dst)
   else:os.link(p,dst)
  file=copy/dirty;file.write_bytes(file.read_bytes()+b'\nTAMPER\n')
  r=run(['node',str(root/'run.mjs'),'--root',str(copy),'--package','B','--dry-run']);assert r.returncode!=0 and ('Changed asset' in r.stderr or 'Changed researcher asset' in r.stderr),r.stderr
  guarded.append(dirty)
 # Isolated implementation: construction and source hash guards before any data loading.
 lock=json.loads((HERE/'construction.lock.json').read_text());isolated=work/'isolated-case';isolated.mkdir()
 for n in lock['materials']:
  d=isolated/n;d.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(HERE/n,d)
 shutil.copyfile(HERE/'construction.lock.json',isolated/'construction.lock.json')
 (isolated/'grader.py').write_text((isolated/'grader.py').read_text()+'\n# isolated changed implementation\n')
 r=run([sys.executable,str(isolated/'prepare.py'),'--output',str(work/'should-not-build')]);assert r.returncode!=0 and 'Changed construction material' in r.stderr,r.stderr
 # Reject wrong seed and absent data explicitly, with no source changes.
 r=run([sys.executable,str(HERE/'prepare.py'),'--seed','7','--output',str(work/'wrong-seed')]);assert r.returncode!=0 and 'Frozen construction requires seed' in r.stderr
 (work/'bad-raw').mkdir();(work/'bad-raw/event-based-eye-tracking-ais2024.zip').write_bytes(b'invalid archive fixture')
 r=run([sys.executable,str(HERE/'prepare.py'),'--raw-data',str(work/'bad-raw'),'--output',str(work/'bad-data')]);assert r.returncode!=0 and 'Archive hash mismatch' in r.stderr,r.stderr
 result={'ok':True,'dry_plans':results,'resolved_mismatches_rejected':True,'tampered_generated_files_rejected':guarded,'changed_construction_rejected':True,'changed_archive_rejected':True,'wrong_seed_rejected':True,'no_original_or_canonical_file_mutated':True,'no_model_or_container_calls':True,'temporary_directory':str(work.relative_to(HERE)),'script_sha256':sha(Path(__file__))}
 (HERE/'verification/guard-checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
if __name__=='__main__':main()
