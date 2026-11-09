#!/usr/bin/env python3
"""Deterministic offline assessment and fail-closed scientific preparation gate."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

sys.dont_write_bytecode=True
from data import read_archive,summarize,diagnostic_holdout

PAIR=Path(__file__).resolve().parent
V3=next(p for p in PAIR.parents if (p/'RQ2/config.mjs').is_file())
COMP='cyrillic-morphological-induction-grand-challenge'
GROUP='decision-a4b6b23c702351af4cb6'


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def canonical(obj):return hashlib.sha256(json.dumps(obj,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def save(path,obj):Path(path).write_text(json.dumps(obj,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


def validate_evidence(run,group):
    if group!=GROUP:raise ValueError('Wrong decision group')
    lock=json.loads((PAIR/'screening.lock.json').read_text())
    for rel,digest in lock['files'].items():
        if sha(run/rel)!=digest:raise ValueError('Changed screening evidence: '+rel)
    index=next(r for r in json.loads((run/'decision_groups.json').read_text()) if r['group_id']==group)
    queue=next(r for r in json.loads((run/'preparation_queues/specify.json').read_text()) if r['group_id']==group)
    if canonical(index)!=lock['group_row_canonical_sha256'] or canonical(queue)!=lock['queue_row_canonical_sha256']:
        raise ValueError('Changed active index/queue row')
    # Stale queue absolute paths are not used; active index relative paths govern.
    for name in ['assessment','evidence']:
        if canonical(json.loads((run/index[name+'_path']).read_text()))!=lock[name+'_canonical_sha256']:
            raise ValueError('Changed active '+name)


def inspect(raw,output,seed):
    archive=raw/(COMP+'.zip') if raw.is_dir() else raw
    before=json.loads((PAIR/'archive-before.json').read_text())
    if not archive.is_file():raise FileNotFoundError('Local ZIP missing; no download attempted')
    if archive.stat().st_size!=before['bytes'] or sha(archive)!=before['sha256']:
        raise ValueError('Changed/incomplete ZIP; review new snapshot')
    data,hashes=read_archive(archive)
    audit=summarize(data);split=diagnostic_holdout(data,seed)
    if output.exists():raise FileExistsError('Refusing existing assessment output')
    output.mkdir(parents=True)
    save(output/'data-audit.json',{'archive':before,'member_sha256':hashes,'audit':audit,
        'missing_advertised_public_files':[],'dataset_downloads':0,'task_packages_prepared':False})
    save(output/'diagnostic-split.json',split)
    return audit,split


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--screening-run',type=Path,default=V3/'RQ1/results/community-2026-batch-01')
    p.add_argument('--group-id',default=GROUP)
    p.add_argument('--raw-data',type=Path,default=V3/'downloads'/COMP)
    p.add_argument('--output',type=Path,default=PAIR/'packages-final')
    p.add_argument('--seed',type=int,default=2026)
    p.add_argument('--assess',action='store_true',help='Create researcher-only data audit and diagnostic split proposal')
    a=p.parse_args()
    if a.seed!=2026:raise ValueError('Frozen seed must be 2026')
    if a.output.exists():raise FileExistsError('Refusing existing output')
    validate_evidence(a.screening_run.resolve(),a.group_id)
    lock=json.loads((PAIR/'construction.lock.json').read_text())
    for rel,digest in lock['materials'].items():
        if sha(PAIR/rel)!=digest:raise ValueError('Changed construction source: '+rel)
    card=json.loads((PAIR/'case-card.json').read_text())
    if a.assess:
        audit,split=inspect(a.raw_data.resolve(),a.output.resolve(),a.seed)
        print(json.dumps({'inspection_prepared':True,'task_packages_prepared':False,
              'test_regimes':audit['test_regimes_under_proposed_classifier'],'diagnostic_holdout_rows':split['target_rows'],
              'diagnostic_holdout_regimes':split['counts'],'output':str(a.output.resolve())}))
        return
    print(json.dumps({'status':'blocked_scientific_specification','prepared':False,'packages_created':False,
        'blockers':card['blockers'],'missing_advertised_public_files':[],
        'next_action':'Establish the scientific objective and supported operational B before choosing any frequency function. Resolve shared metric choices and review the diagnostic split. Use --assess for independent preparation.',
        'dataset_downloads':0},indent=2))
    sys.exit(2)


if __name__=='__main__':main()
