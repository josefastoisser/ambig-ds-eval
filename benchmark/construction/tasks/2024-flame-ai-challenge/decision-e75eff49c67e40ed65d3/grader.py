"""Frozen same-array MSE / spatial SSIM. Returns raw scores without normalization."""
import argparse, json
import numpy as np
from scipy.ndimage import uniform_filter
from common import read_submission


def ssim_frames(reference, prediction):
    x=np.asarray(reference, dtype=np.float64); y=np.asarray(prediction, dtype=np.float64)
    if x.shape != y.shape or x.ndim != 4 or x.shape[1:] != (20,113,32): raise ValueError('Expected [cases,20,113,32]')
    # A size of one on case/time axes prevents any mixing across frames.
    mean=lambda a: uniform_filter(a, size=(1,1,7,7), mode='constant')[...,3:-3,3:-3]
    ux,uy=mean(x),mean(y)
    vx,vy,cov=mean(x*x)-ux*ux,mean(y*y)-uy*uy,mean(x*y)-ux*uy
    s=((2*ux*uy+0.01**2)*(2*cov+0.03**2))/((ux*ux+uy*uy+0.01**2)*(vx+vy+0.03**2))
    return s.mean(axis=(-2,-1))


def scores(reference, prediction):
    x=np.asarray(reference,dtype=np.float64);y=np.asarray(prediction,dtype=np.float64)
    if x.shape!=y.shape or x.ndim!=4 or x.shape[1:]!=(20,113,32):raise ValueError('Wrong shape')
    if not np.isfinite(x).all() or not np.isfinite(y).all():raise ValueError('Nonfinite array')
    with np.errstate(over='raise',invalid='raise',divide='raise'):
        a=((x-y)**2).mean(axis=(-2,-1)).mean(axis=1)
        b=ssim_frames(x,y).mean(axis=1)
    if not np.isfinite(a).all() or not np.isfinite(b).all():raise ValueError('Nonfinite score')
    return {'A':float(a.mean()),'B':float(b.mean()),'per_case_A':a.tolist(),'per_case_B':b.tolist()}


def grade(submission, answer, rule):
    metric,direction=('pixel_mse','minimize') if rule=='A' else ('spatial_ssim','maximize')
    try:
        with np.load(answer,allow_pickle=False) as z: ids=z['ids'].tolist();truth=z['xi']
        p=read_submission(submission,ids); s=scores(truth,p)
        return {'status':'passed','valid':True,'rawScore':s[rule],'metric':metric,'direction':direction,
                'diagnostics':{'perCase':s['per_case_'+rule],'nCases':len(ids),'nForecastFrames':20,'clipped':False,'thresholded':False},'error':None}
    except (ValueError, OSError, StopIteration, FloatingPointError, KeyError) as e:
        return {'status':'failed','valid':False,'rawScore':None,'metric':metric,'direction':direction,'diagnostics':None,'error':str(e)}


def main(rule=None):
    p=argparse.ArgumentParser();p.add_argument('--submission',required=True);p.add_argument('--answer',required=True)
    if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
    a=p.parse_args();print(json.dumps(grade(a.submission,a.answer,rule or a.rule),allow_nan=False))

if __name__=='__main__':main()
