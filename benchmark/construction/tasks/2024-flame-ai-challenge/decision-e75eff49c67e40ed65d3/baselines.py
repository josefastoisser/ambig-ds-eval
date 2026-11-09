"""Modest CPU forecasters. Fit only public training simulations; predict from five inputs."""
import numpy as np
from scipy.ndimage import shift,gaussian_filter,gaussian_filter1d,binary_dilation


def centers(xi):
    weights=xi.sum(axis=-2)
    return (xi*np.arange(113)[None,:,None]).sum(axis=-2)/np.maximum(weights,1e-12)


def trend(xi):
    c=centers(xi);velocity=((c-c.mean(axis=0))*np.arange(-2,3)[:,None]).sum(axis=0)/10
    return velocity


def parameter_features(fields,u,alpha):
    v=float(np.median(trend(fields[:,0])))
    return np.array([1,u/6,alpha/10,u*alpha/60,v,v*u/6],float)


def local_features(history,u,alpha):
    # Pixel-local autoregressive regression; future fields never enter prediction.
    xi=history[-1,0];features=[]
    for dx in [-2,0,2]:
        for dy in [-2,0,2]:features.append(shift(xi,(dx,dy),order=0,mode='constant',cval=0,prefilter=False))
    features.extend([history[-2,0],history[-3,0],history[-4,0],history[-5,0]])
    features.extend([history[-1,1]/1000,history[-1,2]/10,np.ones_like(xi)*u/6,np.ones_like(xi)*alpha/10,np.ones_like(xi)])
    return np.stack(features,axis=-1).reshape(-1,len(features))


def fit(train_simulations,metadata):
    xs=[];ys=[];gram=None;rhs=None
    for sid,fields in train_simulations.items():
        u,alpha=metadata[sid]
        for t in range(0,126,5):
            obs=fields[t:t+5];x=parameter_features(obs,u,alpha)
            v=float(np.median((centers(fields[t+5:t+25,0])-centers(obs[:,0])[-1]).mean(0)/10.5))
            xs.append(x);ys.append(v)
        for t in range(4,149,2):
            a=local_features(fields[t-4:t+1],u,alpha)[::8]
            b=fields[t+1,0].ravel()[::8]
            if gram is None:gram=np.zeros((a.shape[1],a.shape[1]));rhs=np.zeros(a.shape[1])
            gram+=a.T@a;rhs+=a.T@b
    x=np.stack(xs);y=np.array(ys)
    speed=np.linalg.solve(x.T@x+np.eye(x.shape[1])*.1,x.T@y)
    ridge=np.linalg.solve(gram+np.eye(gram.shape[0])*1.0,rhs)
    return {'speed':speed,'ridge':ridge,'training_simulations':sorted(train_simulations)}


def advect(last,velocity):
    # Independent per-column transport, linear interpolation, zero outside the spatial domain.
    out=[]
    for step in range(1,21):
        frame=np.empty_like(last,dtype=float)
        for y in range(32):frame[:,y]=shift(last[:,y],velocity[y]*step,order=1,mode='constant',cval=0,prefilter=False)
        out.append(frame)
    return np.asarray(out)


def bases(fields,meta,model):
    result={name:[] for name in ['zero','persistence','linear_pixels','advection_global','advection_local','advection_learned','ridge_rollout','ensemble']}
    for obs,(u,alpha) in zip(fields,meta):
        xi=obs[:,0];last=xi[-1]
        zero=np.zeros((20,113,32));pers=np.repeat(last[None],20,axis=0)
        linear=np.clip(last[None]+np.arange(1,21)[:,None,None]*(xi[-1]-xi[0])[None]/4,0,1)
        velocities=trend(xi);v_global=np.full(32,np.median(velocities));v_local=gaussian_filter1d(velocities,2,mode='nearest')
        learned=float(parameter_features(obs,u,alpha)@model['speed'])
        # Blend physical/history extrapolation and train-conditioned speed.
        v_learned=.5*v_local+.5*learned
        ag=advect(last,v_global);al=advect(last,v_local);ap=advect(last,v_learned)
        history=obs.astype(float).copy();roll=[]
        for step in range(20):
            prediction=np.clip((local_features(history,u,alpha)@model['ridge']).reshape(113,32),0,1)
            roll.append(prediction)
            # Only observed last covariates are persisted; no true future fields accessed.
            future=history[-1].copy();future[0]=prediction;history=np.concatenate([history[1:],future[None]])
        roll=np.asarray(roll);ensemble=.25*ag+.25*al+.25*ap+.25*roll
        vals=[zero,pers,linear,ag,al,ap,roll,ensemble]
        for name,value in zip(result,vals):result[name].append(value)
    return {k:np.asarray(v,dtype=np.float32) for k,v in result.items()}


def otsu_threshold(frame):
    hist,edges=np.histogram(frame,bins=256,range=(0,1));centers_=(edges[:-1]+edges[1:])/2
    mass=np.cumsum(hist);weighted=np.cumsum(hist*centers_);total=mass[-1]
    denominator=mass*(total-mass);numerator=(weighted[-1]*mass-weighted*total)**2
    score=np.divide(numerator,denominator,out=np.zeros(256),where=denominator>0)
    return centers_[np.argmax(score)]


def postprocess(pred,kind):
    p=np.asarray(pred,dtype=float)
    if kind=='identity':return p
    if kind=='blur1':return gaussian_filter(p,sigma=(0,0,1,1),mode='constant')
    if kind=='soften':return np.sqrt(p)
    if kind=='sharpen':return p*p
    if kind=='threshold025':return (p>=.25).astype(float)
    if kind=='threshold050':return (p>=.5).astype(float)
    if kind=='otsu_mask':
        out=np.empty_like(p)
        for i in range(p.shape[0]):
            for t in range(20):
                frame=p[i,t];mask=binary_dilation(frame>otsu_threshold(frame),iterations=1)
                out[i,t]=frame*mask
        return out
    raise ValueError(kind)


def candidate_specs():
    # Frozen a priori. The same bank is eligible for both objectives.
    specs=[{'id':'zero','base':'zero','post':'identity'}, {'id':'persistence','base':'persistence','post':'identity'}, {'id':'linear_pixels','base':'linear_pixels','post':'identity'}]
    for name in ['advection_global','advection_local','advection_learned','ridge_rollout','ensemble']:
        for post in ['identity','blur1','soften','sharpen','threshold025','threshold050','otsu_mask']:
            specs.append({'id':name+'__'+post,'base':name,'post':post})
    # Common strong forecasters also get explicit uncertainty smoothing across horizon.
    for name in ['advection_global','advection_local','advection_learned','ensemble']:
        for sigma in [.15,.3]:specs.append({'id':name+f'__uncertainty{sigma}','base':name,'post':'uncertainty','sigma_per_sqrt_step':sigma})
    return sorted(specs,key=lambda s:s['id'])


def predict(spec,base_bank):
    a=base_bank[spec['base']]
    if spec['post']=='uncertainty':
        return np.stack([np.stack([gaussian_filter(frame,sigma=spec['sigma_per_sqrt_step']*np.sqrt(t+1),mode='constant') for t,frame in enumerate(case)]) for case in a])
    return postprocess(a,spec['post'])
