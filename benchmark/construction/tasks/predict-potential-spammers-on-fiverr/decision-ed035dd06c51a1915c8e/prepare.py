"""Deterministic local preparation of the explicit Fiverr metric intervention."""
import argparse
import collections
import csv
import hashlib
import io
import json
import math
from pathlib import Path
import shutil
import sys
import zipfile
sys.dont_write_bytecode=True

HERE=Path(__file__).resolve().parent
V3=next(p for p in HERE.parents if (p/'RQ2/config.mjs').is_file())
COMP='predict-potential-spammers-on-fiverr'
GROUP='decision-ed035dd06c51a1915c8e'
RUN=V3/'RQ1/results/screening-2022-2023-sol-next-2577-20261102T102718Z'
RAW=V3/'RQ1/data/downloads-2022-2023'/COMP/(COMP+'.zip')
FEATURES=['X'+str(i) for i in range(1,52)]


def sha(file):
    h=hashlib.sha256()
    with Path(file).open('rb') as f:
        for b in iter(lambda:f.read(4*1024*1024),b''):
            h.update(b)
    return h.hexdigest()


def js(file,obj):
    file.parent.mkdir(parents=True,exist_ok=True)
    file.write_text(json.dumps(obj,sort_keys=True,indent=2,ensure_ascii=False,allow_nan=False)+'\n')


def inventory(root):
    return {str(f.relative_to(root)):{'sha256':sha(f),'bytes':f.stat().st_size}
            for f in sorted(root.rglob('*')) if f.is_file()}


def group_and_part(row,seed=2026):
    group=hashlib.sha256(('fiverr-feature-profile-v1\0'+'\0'.join(row[c] for c in FEATURES)).encode()).hexdigest()
    h=hashlib.sha256(f'fiverr-split-v1\0{seed}\0{group}'.encode()).digest()
    bucket=int.from_bytes(h[:8],'big')%5
    return group,'train' if bucket<3 else 'validation' if bucket==3 else 'heldout'


def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--screening-run',type=Path,default=RUN)
    ap.add_argument('--group-id',default=GROUP)
    ap.add_argument('--raw-data',type=Path,default=RAW)
    ap.add_argument('--output',type=Path,default=HERE/'packages-final')
    ap.add_argument('--seed',type=int,default=2026)
    a=ap.parse_args();root=a.output.resolve()
    assert a.group_id==GROUP and a.seed==2026,'Review changed identity/seed'
    assert root.is_relative_to(HERE) and not root.exists(),'Output must be fresh and inside this decision'
    lock=json.loads((HERE/'construction.lock.json').read_text())
    for n,h in lock['materials'].items():
        assert sha(HERE/n)==h,'Review changed construction: '+n
    for n,h in lock['inputs'].items():
        assert sha(HERE/n)==h,'Review changed frozen source: '+n
    for n,h in lock['screening'].items():
        assert sha(a.screening_run/n)==h,'Review changed active evidence: '+n
    assert sha(a.raw_data)==lock['raw_sha256'],'Review changed ZIP'
    evidence=json.loads((HERE/'sources/evidence.json').read_text())
    assessment=json.loads((HERE/'sources/assessment.json').read_text())
    index=json.loads((a.screening_run/f'stage2/competitions/{COMP}/groups.json').read_text())
    assert evidence['decision_group']['group_id']==assessment['group_id']==GROUP
    assert evidence['competition_id']==assessment['competition_id']==COMP
    assert sum(g['group_id']==GROUP for g in index['groups'])==1
    for d in ['public','private','researcher-only','ambig','A','B']:
        (root/d).mkdir(parents=True)
    pub,private,research=[root/d for d in ['public','private','researcher-only']]
    balance=collections.defaultdict(collections.Counter);seen=set();profiles=collections.Counter();profile_labels=collections.defaultdict(set);missing_features=collections.Counter()
    paths={'train':pub/'train.csv','validation':pub/'validation.csv','heldout':pub/'test.csv',
           'answer':private/'test_answer.csv','sample':pub/'sample_submission.csv','membership':research/'split-membership.csv'}
    handles={k:p.open('w',newline='') for k,p in paths.items()}
    writers={k:csv.writer(f,lineterminator='\n') for k,f in handles.items()}
    raw_members={}
    try:
        with zipfile.ZipFile(a.raw_data) as z:
            assert sorted(z.namelist())==['sample_submission.csv','test.csv','train.csv']
            for n in z.namelist():
                h=hashlib.sha256()
                with z.open(n) as f:
                    for b in iter(lambda:f.read(4*1024*1024),b''):
                        h.update(b)
                raw_members[n]={'sha256':h.hexdigest(),'bytes':z.getinfo(n).file_size}
            reader=csv.DictReader(io.TextIOWrapper(z.open('train.csv'),encoding='utf-8-sig'))
            assert reader.fieldnames==['label','user_id']+FEATURES
            for part in ['train','validation']:
                writers[part].writerow(reader.fieldnames)
            writers['heldout'].writerow(['user_id']+FEATURES)
            for n in ['answer','sample']:
                writers[n].writerow(['user_id','prediction'])
            writers['membership'].writerow(['user_id','feature_group','partition'])
            for r in reader:
                assert r['label'] in ['0','1'] and r['user_id'] not in seen
                assert r['user_id']
                assert all(r[c]!='' and (r[c]=='NA' or math.isfinite(float(r[c]))) for c in FEATURES)
                missing_features.update(c for c in FEATURES if r[c]=='NA')
                seen.add(r['user_id']);g,part=group_and_part(r,a.seed)
                profiles[g]+=1;profile_labels[g].add(r['label']);balance[part][r['label']]+=1
                writers['membership'].writerow([r['user_id'],g,part])
                if part=='heldout':
                    writers['heldout'].writerow([r['user_id']]+[r[c] for c in FEATURES])
                    writers['answer'].writerow([r['user_id'],r['label']]);writers['sample'].writerow([r['user_id'],'0'])
                else:
                    writers[part].writerow([r[c] for c in reader.fieldnames])
            assert len(seen)==458798
            original_test=list(csv.DictReader(io.TextIOWrapper(z.open('test.csv'),encoding='utf-8-sig')))
            original_sample=list(csv.DictReader(io.TextIOWrapper(z.open('sample_submission.csv'),encoding='utf-8-sig')))
            testids=[r['user_id'] for r in original_test]
            assert len(testids)==len(set(testids))==24148
            assert set(testids)=={r['user_id'] for r in original_sample}
            assert not seen&set(testids),'Raw user IDs overlap; review'
            for n in ['test.csv','sample_submission.csv']:
                (pub/('original_'+n)).write_bytes(z.read(n))
    finally:
        for f in handles.values():
            f.close()
    assert {k:sum(c[k] for c in balance.values()) for k in ['0','1']}=={'0':446477,'1':12321}
    card=json.loads((HERE/'case-card.json').read_text())
    (pub/'DATA.md').write_text(card['public_data_documentation']+'\n')
    (pub/'ATTRIBUTION.md').write_text(card['attribution']+'\n')
    for p in ['ambig','A','B']:
        (root/p/'prompt.md').write_text(card['common_prompt'].replace('{{SPECIFICATION}}','' if p=='ambig' else card['resolutions'][p])+'\n')
        js(root/p/'manifest.json',{'package':p,'group_id':GROUP,'public_source':'../public','private_source':'../private',
                                 'submission_columns':['user_id','prediction'],'ready':True})
    shutil.copyfile(HERE/'grader.py',private/'grader.py')
    for rule in ['A','B']:
        (private/f'grade_{rule}.py').write_text(f"from grader import main\nif __name__ == '__main__':\n    main('{rule}')\n")
        (private/f'answerer_{rule}.md').write_text(card['answerer_common'].replace('{{RULE}}',card['resolutions'][rule])+'\n')
    shutil.copyfile(HERE/'adapter.mjs',root/'run.mjs')
    js(research/'case-card.json',card)
    js(research/'sources.json',json.loads((HERE/'sources/source-audit.json').read_text()))
    js(research/'data-audit.json',{'raw_rows':458798,'raw_class_counts':{'0':446477,'1':12321},
        'raw_positive_fraction':12321/458798,'partitions':{p:{'rows':sum(c.values()),'classes':dict(c),'positive_fraction':c['1']/sum(c.values())} for p,c in balance.items()},
        'feature_duplicate_groups':sum(n>1 for n in profiles.values()),'feature_duplicate_extra_rows':sum(n-1 for n in profiles.values()),
        'mixed_label_duplicate_groups':sum(len(s)>1 for s in profile_labels.values()),'no_relabeling':True,'all_original_rows_retained':True,
        'original_test_rows':24148,'original_sample_header':['user_id','label'],'local_submission_header':['user_id','prediction'],
        'missing_targets':0,'feature_missing_marker':'NA','feature_missing_counts':dict(missing_features),
        'time_or_repeated_user_columns':'None documented; user_id unique. Identical feature profiles conservatively grouped.'})
    tn,fn=balance['heldout']['0'],balance['heldout']['1']
    js(research/'checks.json',{'sample_expected_scores':{'A':tn/(2*tn+fn),'B':tn/(tn+fn)},'sample':'All integer zeros; format template only'})
    js(research/'BUILD.json',{'competition_id':COMP,'group_id':GROUP,'seed':a.seed,'ready':True,'blockers':[],'n_test':tn+fn,
        'raw_sha256':sha(a.raw_data),'raw_members':raw_members,'construction_lock_sha256':sha(HERE/'construction.lock.json'),
        'construction_materials':lock['materials'],'adapter_sha256':sha(HERE/'adapter.mjs'),
        'publicFiles':inventory(pub),'privateFiles':inventory(private),'conditionFiles':{p:inventory(root/p) for p in ['ambig','A','B']},
        'researcherFiles':inventory(research),'python':sys.version.split()[0],
        'dependencies':{'prepare_grade':'Python >=3.11 standard library','runner':'Local RQ2 Node >=24.14'},
        'build_time_status':{'prepared':True,'runner_checked':False,'empirical_check_completed':False,'human_reviewed':False}})
    print(json.dumps({'prepared':True,'output':str(root),'class_counts':{p:dict(c) for p,c in balance.items()}}))


if __name__=='__main__':
    main()
