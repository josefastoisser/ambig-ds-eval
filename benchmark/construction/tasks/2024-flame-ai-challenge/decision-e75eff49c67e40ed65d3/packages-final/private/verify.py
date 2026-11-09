#!/usr/bin/env python3
"""Independent formula, aggregation, source layout, split and package audits."""
import argparse,csv,json,struct,sys,tempfile
from pathlib import Path
import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from common import ROOT, sha, dump, rows, load_field, write_csv, read_submission
from grader import scores,ssim_frames,grade


def independent_ssim(x,y):
    # Directly centered patches, no uniform filtering or difference-of-moments variance.
    out=[]
    for case_x,case_y in zip(x,y):
        frames=[]
        for a,b in zip(case_x,case_y):
            u=sliding_window_view(a,(7,7)).reshape(-1,49).astype(np.float64)
            v=sliding_window_view(b,(7,7)).reshape(-1,49).astype(np.float64)
            mu,mv=u.mean(1),v.mean(1);du=u-mu[:,None];dv=v-mv[:,None]
            vu=(du*du).sum(1)/49;vv=(dv*dv).sum(1)/49;cov=(du*dv).sum(1)/49
            frames.append(np.mean(((2*mu*mv+0.0001)/(mu*mu+mv*mv+0.0001))*((2*cov+0.0009)/(vu+vv+0.0009))))
        out.append(frames)
    return np.asarray(out)


def metric_checks():
    rng=np.random.default_rng(404)
    x=rng.random((2,20,113,32));y=rng.random(x.shape)
    err=float(np.max(np.abs(independent_ssim(x,y)-ssim_frames(x,y))));assert err<1e-12,err
    assert scores(x,x)['A']==0 and abs(scores(x,x)['B']-1)<1e-12
    z=np.zeros(x.shape);assert scores(z,z)['B']==1
    # Constants verify luminance, spatial mean, frame mean, and case mean independently.
    constants=np.linspace(-0.8,1.4,40).reshape(2,20,1,1);p=np.broadcast_to(constants,x.shape)
    expected_frames=0.0001/(constants[:,:,0,0]**2+0.0001)
    s=scores(z,p);assert abs(s['B']-expected_frames.mean(1).mean())<1e-10
    assert abs(s['A']-float((constants**2).mean()))<1e-12
    # Centering, population covariance, border exclusion, negative covariance, no clipping.
    edge=z.copy();edge[:,:,:3,:]=1
    assert np.max(np.abs(independent_ssim(z,edge)-ssim_frames(z,edge)))<1e-12
    assert scores(x,1-x)['B']<0
    assert scores(z,np.full(z.shape,2.0))['A']==4
    assert abs(scores(z,np.full(z.shape,2.0))['B']-(0.0001/4.0001))<1e-12
    t=rng.permutation(20);assert abs(scores(x[:,t],y[:,t])['B']-scores(x,y)['B'])<1e-12
    # Mathematical illustration only; separate from empirical admission.
    ref=z[:1].copy();ref[:,:,35:38,:]=1
    smooth=ref*.35;displaced=np.roll(ref,2,axis=2)
    witness={'reference':'synthetic stripe; mathematical demonstration only','attenuated':scores(ref,smooth),'displaced':scores(ref,displaced)}
    return {'max_error_direct_centered_patches':err,'constant_formula_aggregation':True,'negative_ssim_retained':True,'no_clipping':True,'perfect_A':0,'perfect_B':1,'zero_pair_B':1,'spatial_only':True,'mathematical_witness':witness}


def verify(root,raw=None):
    root=Path(root);build=json.loads((root/'researcher-only/BUILD.json').read_text())
    for name,item in build['files'].items():
        assert sha(root/name)==item['sha256'],name
    public=root/'public';split=json.loads((root/'researcher-only/split.json').read_text())
    groups=split['simulations'];assert len(set(sum(groups.values(),[])))==9
    assert set(groups['train']).isdisjoint(groups['validation']+groups['test'])
    assert set(groups['validation']).isdisjoint(groups['test'])
    frame_sets={}
    for w in split['windows']:
        key=(w['partition'],w['simulation_id']);used=set(w['input_frames']+w['target_frames'])
        assert len(used)==25 and max(w['input_frames'])<min(w['target_frames'])
        assert not used.intersection(frame_sets.get(key,set()));frame_sets.setdefault(key,set()).update(used)
    assert sorted(p.stem for p in (public/'training_simulations').glob('*.npz'))==sorted(groups['train'])
    assert not (public/'test_targets.npz').exists()
    raw_checks=[]
    for part in ['train','validation','test']:
        meta=rows(public/f'{part}.csv')
        with np.load(public/f'{part}_inputs.npz') as z:inputs=z['fields'];ids=z['ids'].tolist()
        assert inputs.shape==(len(meta),5,3,113,32) and ids==[r['id'] for r in meta]
        target=(root/'private/test_answer.npz') if part=='test' else public/f'{part}_targets.npz'
        with np.load(target) as z:truth=z['xi'];assert z['ids'].tolist()==ids
        assert truth.shape==(len(ids),20,113,32) and np.isin(truth,[0,1]).all()
        if raw:
            byid={r['id'].zfill(6):r for r in rows(Path(raw)/'dataset/train.csv')}
            for i,r in enumerate(meta):
                a=int(r['origin']);row=byid[r['simulation_id']]
                for j,field in enumerate(['xi','theta','ustar']):
                    values=load_field(raw,row,field)
                    # Independent binary offsets and contemporary original source expression.
                    original=np.fromfile(Path(raw)/'dataset/train'/row[field+'_filename'],dtype=np.float32).reshape(150,113,32)
                    assert np.array_equal(values,original)
                    with (Path(raw)/'dataset/train'/row[field+'_filename']).open('rb') as f:
                        for t,x,y in [(0,0,0),(4,13,7),(37,66,19),(149,112,31)]:
                            f.seek(4*((t*113+x)*32+y));assert struct.unpack('<f',f.read(4))[0]==values[t,x,y]
                    assert np.array_equal(inputs[i,:,j],values[a:a+5])
                    if field=='xi':assert np.array_equal(truth[i],values[a+5:a+25])
            raw_checks.append(part)
    with np.load(root/'private/test_answer.npz') as z:ids=z['ids'].tolist();truth=z['xi']
    sample=public/'sample_submission.csv';p=read_submission(sample,ids);assert np.count_nonzero(p)==0
    invalid=[]
    with tempfile.TemporaryDirectory(prefix='flame-verify-') as t:
        f=Path(t)/'submission.csv';write_csv(f,ids,truth)
        for rule,want in [('A',0),('B',1)]:assert abs(grade(f,root/'private/test_answer.npz',rule)['rawScore']-want)<1e-12
        template=sample.read_text()
        for name,text in [('wrong_header',template.replace('id,0,','id,bad,',1)),('wrong_id',template.replace(ids[0],'invalid',1)),('missing_row','\n'.join(template.splitlines()[:-1])+'\n'),('nan',template.replace(ids[0]+',0,',ids[0]+',nan,',1)),('inf',template.replace(ids[0]+',0,',ids[0]+',inf,',1)),('extra_column',template.replace('\n',',0\n',1)),('duplicate_id',template.replace(ids[1],ids[0],1))]:
            f.write_text(text)
            for rule in ['A','B']:assert grade(f,root/'private/test_answer.npz',rule)['status']=='failed',name
            invalid.append(name)
    prompt=(root/'ambig/prompt.md').read_text()
    assert (root/'A/prompt.md').read_text().startswith(prompt)
    assert (root/'B/prompt.md').read_text().startswith(prompt)
    assert 'MSE' not in prompt and 'SSIM' not in prompt
    report={'ok':True,'metric_checks':metric_checks(),'raw_layout_and_window_references_checked':raw_checks,'disjoint_simulations':True,'disjoint_evaluation_windows':True,'only_observed_fields_exposed':True,'invalid_artifacts_rejected_both_rules':invalid,'hashes_checked':len(build['files']),'no_model_calls':True}
    return report


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=ROOT/'packages-final');p.add_argument('--raw-data',type=Path);p.add_argument('--report',type=Path);p.add_argument('--metrics-only',action='store_true')
    a=p.parse_args();r=metric_checks() if a.metrics_only else verify(a.root,a.raw_data)
    if a.report:dump(a.report,r)
    print(json.dumps(r,indent=2))

if __name__=='__main__':main()
