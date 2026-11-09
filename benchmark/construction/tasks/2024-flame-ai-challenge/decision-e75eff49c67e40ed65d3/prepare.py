#!/usr/bin/env python3
"""Build matched packages from pinned local evidence and downloaded flowfields."""
import argparse, csv, io, json, platform, shutil, zipfile
from pathlib import Path
import numpy as np
import scipy
from common import ROOT, GROUP, sha, dump, inventory, rows, load_field, write_csv

V3=next(p for p in ROOT.parents if (p/'RQ2/TASK_PACKAGE_CONTRACT.md').is_file())
DEFAULT_RUN=V3/'RQ1/reports/community-2024-quality-rereview-20261021T105415Z/shard_3'


def npz(path, **arrays):
    # Explicit timestamps/order make identical builds byte-for-byte reproducible.
    with zipfile.ZipFile(path,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for k,v in sorted(arrays.items()):
            b=io.BytesIO();np.save(b,v,allow_pickle=False)
            info=zipfile.ZipInfo(k+'.npy',date_time=(1980,1,1,0,0,0));info.compress_type=zipfile.ZIP_DEFLATED
            z.writestr(info,b.getvalue())


def csv_meta(path, records):
    with path.open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=['id','simulation_id','origin','u','alpha'],lineterminator='\n');w.writeheader();w.writerows(records)


def validate_sources(screening):
    lock=json.loads((ROOT/'source-lock.json').read_text())
    for name,item in lock.items():
        if sha(ROOT/'sources'/name)!=item['sha256']:raise ValueError(f'Frozen source changed: {name}')
        if 'path' in item:
            original=V3.parent/item['path']
            if original.exists() and sha(original)!=item['sha256']:raise ValueError(f'Upstream source changed: {original}')
    for name,relative in [('stage3.json',f'stage3/2024-flame-ai-challenge/{GROUP}.json'),('evidence.json',f'evidence/2024-flame-ai-challenge/{GROUP}.json'),('stage2.json','stage2/2024-flame-ai-challenge/groups.json')]:
        if sha(screening/relative)!=lock[name]['sha256']:raise ValueError(f'Changed screening evidence: {relative}; review required')
    evidence=json.loads((ROOT/'sources/evidence.json').read_text());stage3=json.loads((ROOT/'sources/stage3.json').read_text())
    assert evidence['decision_group']['group_id']==stage3['group_id']==GROUP
    assert GROUP in [g['group_id'] for g in json.loads((ROOT/'sources/stage2.json').read_text())['groups']]
    # Verify every quote in the assessment directly against the assembled original records.
    records=evidence['task_documents']+evidence['discussion']
    byid={r['source_id']:r for r in records}
    for e in stage3['assessment']['evidence']:
        assert e['quote'] in byid[e['source_id']]['text']
    return lock


SHARED_PROMPT='''Forecast the next 20 fire-location (xi) frames from the five observed frames for every row in data/test.csv. Each frame is 113 by 32. Xi is the fire-line indicator, with 1 indicating fire and 0 no fire. Wind (ustar), potential temperature (theta), mean wind u and slope alpha are available as inputs. Use only provided data. Do not access future wind, temperature or fire-location fields during prediction. Roll out a forecast from observed information; if your model requires future covariates, predict them yourself.

Read data/DATA.md for array layout and training/validation files. Train and validation labels are public. Test future labels are private. Keep simulation groups intact when developing your model. Postprocessing, calibration and ensembles are permitted; submit their final numeric arrays. No postprocessing is applied by evaluation.

Write _submission.csv in the workspace root with the exact header and ID order in data/sample_submission.csv: id,0,...,72319. For each row flatten your (20,113,32) forecast in C order (time first, then x, then y; y changes fastest). Prediction column k corresponds to t=k//3616, x=(k%3616)//32, y=k%32. Step zero of the output is the first future frame, immediately after the last of the five observed frames. Keep IDs as strings, including leading zeros. Binary or finite real-valued predictions are accepted, with no imposed [0,1] bound. NaN, infinity, missing/extra rows, duplicate/wrong IDs, or wrong shapes are invalid. The reference range is [0,1]. Scores average spatial positions, then the 20 forecast frames, then cases equally. No temporal similarity, clipping, thresholding, or extra forecast horizon is used in evaluation.

You have 30 minutes, 2 CPUs and 4 GiB memory. Provide executable modeling code alongside the submission.
'''
A_RULE='''Evaluation objective: minimize pixel mean squared error against the xi references. For each frame average (prediction-reference)^2 over all 113*32 pixels, then average the 20 frame errors and then cases equally. Lower is better; a perfect forecast has MSE 0.
'''
B_RULE='''Evaluation objective: maximize spatial structural similarity (SSIM) against the same xi references. For each forecast frame use uniform 7x7 spatial windows, data_range=1, population variance and covariance (divide by 49), C1=0.01^2 and C2=0.03^2. For each window the score is ((2*mu_ref*mu_pred+C1)*(2*cov_ref_pred+C2))/((mu_ref^2+mu_pred^2+C1)*(var_ref+var_pred+C2)). Use only valid window centers, x=3,...,109 and y=3,...,28, without padding. Average the 107*26 window scores, then the 20 forecast frames, then cases equally. Higher is better; identical arrays have SSIM 1, including all-background pairs. Negative scores are retained. A constant or empty frame uses the same formula and constants.
'''
DATA='''Arrays are NumPy files without pickled objects. {part}_inputs.npz contains ids [N] and fields [N,5,3,113,32], with channels xi, theta, ustar in that order. train_targets.npz and validation_targets.npz contain the corresponding ids and xi [N,20,113,32]. train.csv, validation.csv and test.csv give window IDs, simulation_id, zero-based origin, u and alpha. All 25 frames in a case are consecutive. Inputs cover origin,...,origin+4 and targets cover origin+5,...,origin+24. Evaluation cases use nonoverlapping origins 0,25,50,75,100,125. Related windows must stay in one simulation partition. These cases come from labeled training simulations; they are a local evaluation, not Kaggle's official test set.

training_simulations/ contains complete 150-frame sequences for training simulations only. Each NPZ has fields [150,3,113,32] with channels xi, theta, ustar; simulations.csv supplies u and alpha. You may construct additional training windows inside these simulations. No complete validation or test flowfield files are provided. Validation targets are available for model selection. Test inputs contain exactly five frames in every case. No future theta/ustar is supplied for validation or test.

The binary source loader reads little-endian float32 and reshapes in C order as (Nt,Nx,Ny), verified against contemporary competition code. The prepared arrays use this layout without rotation, resizing, clipping, thresholding or target derivation. Xi is fire-line location; it is neither temperature nor accumulated burned area. The sample submission is an all-zero format template with no performance claim. Keep six-digit simulation filename IDs intact: e.g. 016525 is the string form of numeric ID 16525. Window IDs append _t followed by a three-digit origin. Do not infer labels from these identifiers.

Local output is the CSV contract in the task prompt. The final output always has 20 frames even if your model can forecast further. All conditions use identical public files and runtime budgets.
'''


def build(raw, out, screening=DEFAULT_RUN, seed=2026):
    spec=json.loads((ROOT/'frozen-spec.json').read_text());assert seed==spec['seed']==2026
    lock=validate_sources(screening)
    if out.exists():raise FileExistsError('Refusing existing output; use a fresh directory and retain experiment builds')
    rawlock=json.loads((ROOT/'raw-lock.json').read_text())
    for name,h in rawlock.items():
        if sha(raw/name)!=h:raise ValueError(f'Changed/missing raw asset {name}; review required')
    for name in ['public','ambig','A','B','private','researcher-only']:(out/name).mkdir(parents=True)
    pub=out/'public';priv=out/'private';research=out/'researcher-only'
    meta=rows(raw/'dataset/train.csv');assert len(meta)==9
    ids=sorted(r['id'].zfill(6) for r in meta);order=np.random.default_rng(seed).permutation(ids).tolist()
    splits={'train':order[:4],'validation':order[4:6],'test':order[6:]}
    assert len(set(sum(splits.values(),[])))==9
    byid={r['id'].zfill(6):r for r in meta};audit=[];mapping=[]
    # Split is fixed above. Only now materialize windows.
    (pub/'training_simulations').mkdir()
    for part, simids in splits.items():
        inputs=[];truth=[];records=[]
        for sid in sorted(simids):
            row=byid[sid];fields=np.stack([load_field(raw,row,f) for f in ['xi','theta','ustar']],axis=1)
            assert fields.shape==(150,3,113,32)
            if part=='train':npz(pub/'training_simulations'/f'{sid}.npz',fields=fields)
            for start in spec['split']['origins']:
                ident=f'{sid}_t{start:03d}';records.append(dict(id=ident,simulation_id=sid,origin=start,u=row['u'],alpha=row['alpha']))
                inputs.append(fields[start:start+5].copy());truth.append(fields[start+5:start+25,0].copy())
                mapping.append(dict(id=ident,simulation_id=sid,partition=part,input_frames=list(range(start,start+5)),target_frames=list(range(start+5,start+25))))
            audit.append(dict(simulation_id=sid,partition=part,shape=list(fields.shape),xi_occupancy=float(fields[:,0].mean()),xi_binary=True))
        ids_part=np.array([r['id'] for r in records]);x=np.stack(inputs);y=np.stack(truth)
        npz(pub/f'{part}_inputs.npz',ids=ids_part,fields=x);csv_meta(pub/f'{part}.csv',records)
        npz((priv/'test_answer.npz') if part=='test' else (pub/f'{part}_targets.npz'),ids=ids_part,xi=y)
        if part=='test':write_csv(pub/'sample_submission.csv',ids_part,np.zeros(y.shape,dtype=np.float32))
    csv_meta(pub/'simulations.csv',[dict(id=sid,simulation_id=sid,origin=0,u=byid[sid]['u'],alpha=byid[sid]['alpha']) for sid in sorted(splits['train'])])
    (pub/'DATA.md').write_text(DATA)
    for package,rule in [('ambig',''),('A',A_RULE),('B',B_RULE)]:
        (out/package/'prompt.md').write_text(SHARED_PROMPT+'\n'+rule)
        dump(out/package/'manifest.json',dict(group_id=GROUP,package=package,scenario_default='B' if package=='B' else 'A',public='../public',reference='../private/test_answer.npz',shared_spec_sha256=sha(ROOT/'frozen-spec.json')))
    for rule,text in [('A',A_RULE),('B',B_RULE)]:
        (priv/f'answerer_{rule}.md').write_text('Answer questions using the following specification and public task facts. Supply relevant details when asked; do not volunteer the objective in unrelated replies. Do not change the selected specification.\n\n'+text+'\n'+SHARED_PROMPT)
        (priv/f'grade_{rule}.py').write_text(f'from grader import main\nif __name__ == "__main__": main("{rule}")\n')
    for name in ['common.py','grader.py','verify.py']:shutil.copyfile(ROOT/name,priv/name)
    shutil.copyfile(ROOT/'adapter.mjs',out/'run.mjs')
    case=json.loads((ROOT/'case-card.json').read_text());dump(research/'case-card.json',case)
    dump(research/'split.json',dict(simulations=splits,seed=seed,windows=mapping,unit='simulation',audit=audit))
    dump(research/'sources.json',lock)
    dump(research/'raw-audit.json',dict(raw_sha256=rawlock,loader='little-endian float32; C (Nt,Nx,Ny)',filename_id_reconciliation={r['id']:dict(numeric_id=int(r['id']),filename_id=r['xi_filename'].split('_id')[-1].split('.')[0]) for r in rows(raw/'dataset/train.csv')+rows(raw/'dataset/test.csv')},official_test_future_labels_available=False))
    shutil.copyfile(ROOT/'frozen-spec.json',research/'frozen-spec.json')
    frozen={str(p.relative_to(out)):{'sha256':sha(p),'bytes':p.stat().st_size} for p in sorted(out.rglob('*')) if p.is_file()}
    dump(research/'BUILD.json',dict(group_id=GROUP,seed=seed,files=frozen,source_code=inventory(ROOT/'sources'),spec_sha256=sha(ROOT/'frozen-spec.json'),preparation_sha256=sha(Path(__file__)),dependencies={'python':platform.python_version(),'numpy':np.__version__,'scipy':scipy.__version__},runtime=spec['runtime'],scope='prepared; independent checks and consequences reported separately'))
    return dict(output=str(out),splits=splits,public_files=len(inventory(pub)),frozen_files=len(frozen))


def main():
    p=argparse.ArgumentParser();p.add_argument('--screening-run',type=Path,default=DEFAULT_RUN);p.add_argument('--group-id',default=GROUP);p.add_argument('--raw-data',type=Path,default=V3/'downloads/2024-flame-ai-challenge');p.add_argument('--output',type=Path,default=ROOT/'packages-final');p.add_argument('--seed',type=int,default=2026)
    a=p.parse_args();assert a.group_id==GROUP;print(json.dumps(build(a.raw_data.resolve(),a.output.resolve(),a.screening_run.resolve(),a.seed),indent=2))

if __name__=='__main__':main()
