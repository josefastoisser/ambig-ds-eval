#!/usr/bin/env python3
"""Exercise preparation guards and actual native adapter tamper rejection."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
sys.dont_write_bytecode=True
from case_utils import HERE,V3,COMP,save,inventory


def call(cmd):
    r=subprocess.run(cmd,capture_output=True,text=True)
    return {'refused':r.returncode!=0,'returncode':r.returncode,'last_error':(r.stderr or r.stdout)[-1000:]}


def main():
    root=HERE/'packages-final';folder=Path(tempfile.mkdtemp(prefix='guards-',dir=HERE/'verification-temporary'));reports={}
    prepare=[sys.executable,str(HERE/'prepare.py')]
    for name,args in [('wrong_seed',['--seed','9']),('wrong_group',['--group-id','wrong']),('existing_output',['--output',str(root)])]:
        reports[name]=call(prepare+args);assert reports[name]['refused'],name
    lock=json.loads((HERE/'construction.lock.json').read_text())
    # Small source copies plus raw-file read-only symlinks; never staged into agent workspaces.
    pair=folder/'source-copy';pair.mkdir()
    for name in [*lock['materials'],'construction.lock.json']:
        dst=pair/name;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(HERE/name,dst)
    for name in ['grader.py','PREPARATION.md','preparation_spec.json','preparation-inputs/split.json','sources/evidence.json']:
        f=pair/name;old=f.read_bytes();f.write_bytes(old+b'\n')
        result=call([sys.executable,str(pair/'prepare.py'),'--output',str(folder/'never-built')]);assert result['refused'];reports['changed_source_'+name]=result;f.write_bytes(old)
    raw=folder/'raw';raw.mkdir()
    for name in ['train.csv','val.csv','laws_de.csv','court_considerations.csv','source-repo']:
        (raw/name).symlink_to(V3/'downloads'/COMP/name,target_is_directory=name=='source-repo')
    (raw/'train.csv').unlink();shutil.copyfile(V3/'downloads'/COMP/'train.csv',raw/'train.csv')
    f=raw/'train.csv';f.write_bytes(f.read_bytes()+b'\n')
    reports['changed_raw']=call(prepare+['--raw-data',str(raw),'--output',str(folder/'never-raw')]);assert reports['changed_raw']['refused']
    f.unlink()
    reports['missing_raw']=call(prepare+['--raw-data',str(raw),'--output',str(folder/'never-missing')]);assert reports['missing_raw']['refused']
    # All ordinary assets are cloned/copied into fresh roots. Giant DB uses APFS CoW.
    def clone(src,dst):
        if sys.platform=='darwin':subprocess.run(['cp','-c',str(src),str(dst)],check=True)
        else:shutil.copyfile(src,dst)
        return str(dst)
    altered=folder/'altered-package';shutil.copytree(root,altered,copy_function=clone,ignore=shutil.ignore_patterns('runner-checks','consequence-study'))
    for name in ['public/test.csv','private/test_answer.csv','private/answerer_B.md','A/prompt.md','B/manifest.json']:
        f=altered/name;old=f.read_bytes();f.write_bytes(old+b'\n')
        result=call(['node',str(root/'run.mjs'),'--root',str(altered),'--dry-run']);assert result['refused'],name;reports['changed_asset_'+name]=result;f.write_bytes(old)
    f=altered/'public/corpus.sqlite';f.chmod(0o644)
    with f.open('r+b') as stream:stream.seek(100);old=stream.read(1);stream.seek(100);stream.write(bytes([old[0]^1]))
    result=call(['node',str(root/'run.mjs'),'--root',str(altered),'--dry-run']);assert result['refused'];reports['changed_disk_index']=result
    for pkg,scenario in [('A','B'),('B','A')]:
        result=call(['node',str(root/'run.mjs'),'--package',pkg,'--scenario',scenario,'--dry-run']);assert result['refused'];reports['scenario_mismatch_'+pkg]=result
    save(root/'researcher-only/guard-checks.json',{'ok':True,'reports':reports,'retained_temporary_directory':str(folder),'paid_calls':0});print(json.dumps({'ok':True,'guards':len(reports),'temporary':str(folder)}))

if __name__=='__main__':main()
