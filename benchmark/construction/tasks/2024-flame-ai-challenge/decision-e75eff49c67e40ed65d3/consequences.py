#!/usr/bin/env python3
"""Freeze bank -> select on public validation -> evaluate frozen choices on held-out simulations."""
import argparse,itertools,json,platform,time
from pathlib import Path
import numpy as np
from scipy.stats import t as student_t
from baselines import candidate_specs,fit,bases,predict
from common import ROOT,sha,dump,rows,write_csv
from prepare import npz
from grader import scores

CODE=['baselines.py','consequences.py','common.py','grader.py','prepare.py']

def checks(freeze,root):
    assert freeze['code']=={name:sha(ROOT/name) for name in CODE},'Candidate code changed after freeze'
    assert freeze['spec_sha256']==sha(root/'researcher-only/frozen-spec.json')
    assert freeze['build_sha256']==sha(root/'researcher-only/BUILD.json')
    assert freeze['bank']==candidate_specs()


def freeze(root,out):
    out.mkdir(parents=True,exist_ok=False)
    dump(out/'bank-freeze.json',{'group_id':'decision-e75eff49c67e40ed65d3','bank':candidate_specs(),
        'code':{n:sha(ROOT/n) for n in CODE},'spec_sha256':sha(root/'researcher-only/frozen-spec.json'),'build_sha256':sha(root/'researcher-only/BUILD.json'),
        'selection':'Same bank for A and B. Argmin mean validation MSE / argmax mean validation SSIM; lexical ID breaks ties. Shared compromise minimizes summed validation ranks. No retraining.',
        'heldout_eligibility':'Validation-selected A, B and shared compromise plus all-background diagnostic only',
        'adaptation_thresholds':{'MSE_absolute_gain':.0001,'SSIM_absolute_gain':.001},
        'limitations':'Modest CPU candidates; no neural competition winner retraining/weights. Four training and two validation simulations; only three independent held-out simulations. No external model calls.'})
    return {'phase':'frozen','n_candidates':len(candidate_specs()),'freeze_sha256':sha(out/'bank-freeze.json')}


def validation(root,out):
    start=time.monotonic();f=json.loads((out/'bank-freeze.json').read_text());checks(f,root)
    if (out/'selection.json').exists():raise FileExistsError('Preserve existing selection and evidence')
    public=root/'public';train={}
    meta={r['id']:(float(r['u']),float(r['alpha'])) for r in rows(public/'simulations.csv')}
    for file in sorted((public/'training_simulations').glob('*.npz')):
        with np.load(file) as z:train[file.stem]=z['fields']
    model=fit(train,meta);npz(out/'trained-model.npz',speed=model['speed'],ridge=model['ridge'])
    with np.load(public/'validation_inputs.npz') as z:x=z['fields'];ids=z['ids']
    m=[(float(r['u']),float(r['alpha'])) for r in rows(public/'validation.csv')]
    with np.load(public/'validation_targets.npz') as z:y=z['xi'];assert np.array_equal(ids,z['ids'])
    base_bank=bases(x,m,model);results={};predictions=[]
    for spec in f['bank']:
        p=predict(spec,base_bank).astype(np.float32);s=scores(y,p)
        results[spec['id']]=s;predictions.append(p)
    # Preserve the complete fixed validation bank; candidates are never chosen on held-out scores.
    npz(out/'validation-predictions.npz',ids=ids,candidate_ids=np.array([s['id'] for s in f['bank']]),predictions=np.stack(predictions))
    a=sorted(results,key=lambda n:(results[n]['A'],n));b=sorted(results,key=lambda n:(-results[n]['B'],n))
    shared=min(results,key=lambda n:(a.index(n)+b.index(n),n))
    dump(out/'validation-scores.json',{'scores':results,'rank_A':a,'rank_B':b,'training_simulations':model['training_simulations'],'validation_simulations':sorted(set(r['simulation_id'] for r in rows(public/'validation.csv'))),'runtime_seconds':time.monotonic()-start})
    selected={'A':a[0],'B':b[0],'shared':shared,'background_control':'zero'}
    selection={'selected':selected,'bank_freeze_sha256':sha(out/'bank-freeze.json'),'model_sha256':sha(out/'trained-model.npz'),
        'validation_scores_sha256':sha(out/'validation-scores.json'),'validation_predictions_sha256':sha(out/'validation-predictions.npz'),
        'heldout_labels_read':False,'validation_inputs_sha256':sha(public/'validation_inputs.npz'),'validation_targets_sha256':sha(public/'validation_targets.npz'),
        'runtime_seconds':time.monotonic()-start,'python':platform.python_version(),'numpy':np.__version__}
    dump(out/'selection.json',selection)
    return {'phase':'validation_selected','selected':selected,'selection_sha256':sha(out/'selection.json'),'runtime_seconds':selection['runtime_seconds']}


def uncertainty(values):
    d=np.array(values,float);n=len(d);assert n==3
    means=np.array([np.mean(d[list(indices)]) for indices in itertools.product(range(n),repeat=n)])
    se=np.std(d,ddof=1)/np.sqrt(n);margin=float(student_t.ppf(.975,n-1)*se)
    signmeans=[np.mean(d*np.array(s)) for s in itertools.product([-1,1],repeat=n)]
    return {'n_simulations':n,'mean':float(d.mean()),'per_simulation':d.tolist(),
            'bootstrap_95_percentile':np.quantile(means,[.025,.975]).tolist(),'student_t_95':[float(d.mean()-margin),float(d.mean()+margin)],
            'exact_signflip_one_sided_p':float(np.mean(np.array(signmeans)>=d.mean()-1e-15)),
            'warning':'Three clusters: bootstrap coverage and t assumptions are weak; neither can establish broad generalization. Frames/windows/pixels are not independent replicates.'}


def heldout(root,out):
    start=time.monotonic();f=json.loads((out/'bank-freeze.json').read_text());checks(f,root)
    if (out/'heldout-scores.json').exists():raise FileExistsError('Preserve existing held-out evidence')
    selection=json.loads((out/'selection.json').read_text())
    for name,key in [('bank-freeze.json','bank_freeze_sha256'),('trained-model.npz','model_sha256'),('validation-scores.json','validation_scores_sha256'),('validation-predictions.npz','validation_predictions_sha256')]:assert sha(out/name)==selection[key]
    selection_hash=sha(out/'selection.json');selected=selection['selected'];spec_byid={s['id']:s for s in f['bank']}
    with np.load(out/'trained-model.npz') as z:model={k:z[k] for k in ['speed','ridge']}
    with np.load(root/'public/test_inputs.npz') as z:x=z['fields'];ids=z['ids']
    testmeta=rows(root/'public/test.csv');m=[(float(r['u']),float(r['alpha'])) for r in testmeta]
    base_bank=bases(x,m,model)
    names=sorted(set(selected.values()));preds={name:predict(spec_byid[name],base_bank).astype(np.float32) for name in names}
    # Save forecasts before accessing the test reference.
    npz(out/'heldout-predictions.npz',ids=ids,candidate_ids=np.array(names),predictions=np.stack([preds[n] for n in names]))
    forecast_hash=sha(out/'heldout-predictions.npz')
    dump(out/'heldout-prediction-lock.json',{'selection_sha256':selection_hash,'predictions_sha256':forecast_hash,'candidate_ids':names,'true_future_fields_accessed_for_prediction':False})
    with np.load(root/'private/test_answer.npz') as z:y=z['xi'];assert np.array_equal(ids,z['ids'])
    result={name:scores(y,p) for name,p in preds.items()};simulations=sorted(set(r['simulation_id'] for r in testmeta))
    differences={}
    for rule in ['A','B']:
        # Higher-oriented positive gain means each objective's validation selection wins under itself.
        a=np.array(result[selected['A']]['per_case_'+rule]);b=np.array(result[selected['B']]['per_case_'+rule])
        delta=b-a
        clusters=[float(delta[[i for i,r in enumerate(testmeta) if r['simulation_id']==sid]].mean()) for sid in simulations]
        differences[rule]=uncertainty(clusters)
    thresholds={'A':.0001,'B':.001}
    point_gains=all(differences[r]['mean']>=thresholds[r] for r in ['A','B'])
    intervals_positive=all(differences[r]['student_t_95'][0]>0 for r in ['A','B'])
    # Report the zero baseline explicitly to expose background dominance in sparse fronts.
    occupancy=float(y.mean());background=result[selected['background_control']]
    report={'phase':'heldout_evaluated','group_id':'decision-e75eff49c67e40ed65d3','selection_sha256':selection_hash,'forecast_sha256':forecast_hash,
        'selected':selected,'scores':result,'heldout_simulations':simulations,'n_independent_simulations':3,'n_forecast_cases':18,
        'gains_higher_is_better':differences,'thresholds':thresholds,'two_way_point_threshold_pass':point_gains,'two_way_t_interval_positive':intervals_positive,
        'criterion_3_admitted':False,'criterion_3_reason':'Exploratory nine-simulation study; require meaningful two-way gains and stronger independent evidence/human review. Report observed gains and uncertainty without admission.',
        'background_diagnostic':{'reference_fire_pixel_fraction':occupancy,'MSE':background['A'],'SSIM':background['B'],'interpretation':'An all-zero forecast misses every fire pixel. High SSIM can reflect the many empty spatial windows, not useful fire-front prediction.'},
        'common_validation_winner':selected['A']==selected['B'],'official_test_evidence':False,
        'limitations':['Only nine source simulations: 4 training / 2 validation / 3 held-out; 18 held-out windows are clustered, not 18 independent simulations.',
          'CPU ridge, learned-speed transport, history transport, ensembles and calibration form a modest credible bank; no claim of reproducing neural prize winners.',
          'No selection, parameter retuning or candidate expansion on held-out scores. Shared compromise and zero control were specified before held-out access.',
          'Metrics concern instantaneous xi fire-line occupancy; proposed downstream meanings have not been validated with operational decisions.',
          'Original organizer notebook version remains unavailable; layout corroborated with contemporary first-place code and independent competitor code.'],
        'runtime_seconds':time.monotonic()-start,'model_calls':0}
    dump(out/'heldout-scores.json',report)
    dump(root/'researcher-only/consequences.json',report)
    for scenario in ['A','B','shared','background_control']:
        write_csv(out/f'selected-{scenario}.csv',ids,preds[selected[scenario]])
    return {k:report[k] for k in ['phase','selected','gains_higher_is_better','two_way_point_threshold_pass','criterion_3_admitted','runtime_seconds']}


def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=ROOT/'packages-final');p.add_argument('--output',type=Path,default=ROOT/'consequence-study');p.add_argument('--phase',choices=['freeze','validation','heldout'],required=True)
    a=p.parse_args();r={'freeze':freeze,'validation':validation,'heldout':heldout}[a.phase](a.root.resolve(),a.output.resolve());print(json.dumps(r,indent=2))

if __name__=='__main__':main()
