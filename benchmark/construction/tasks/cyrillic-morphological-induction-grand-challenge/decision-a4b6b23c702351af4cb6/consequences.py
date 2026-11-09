#!/usr/bin/env python3
"""Rescore preregistered existing fixed outputs; never select or tune weights."""
import csv, hashlib, itertools, json, shutil, sys
from pathlib import Path
sys.dont_write_bytecode=True
from metric_core import losses, aggregate, read_predictions
from grader import evaluate
from verify import save
PAIR=Path(__file__).resolve().parent
OTHER=PAIR.parent/'decision-6b0aa87e2552acb1f5b8'
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def rows(f):
    with f.open(encoding='utf-8',newline='') as stream:return list(csv.DictReader(stream))
def main():
    root=Path(sys.argv[1]).resolve() if len(sys.argv)>1 else PAIR/'packages-final'
    protocol=json.loads((PAIR/'metric-protocol.json').read_text())
    folder=PAIR/'verification-pilot/consequences'
    if folder.exists():raise FileExistsError('Preserve previous consequences')
    folder.mkdir(parents=True)
    assert protocol['frozen_before_consequences']
    assert {f.name:sha(f) for f in (root/'public').iterdir() if f.suffix=='.csv'}=={f.name:sha(f) for f in (OTHER/'packages-final/public').iterdir() if f.suffix=='.csv'}
    refs_rows=rows(root/'private/test_answer.csv')
    refs={r['id']:r['form_vvz'] for r in refs_rows}
    assert refs=={r['id']:r['form_vvz'] for r in rows(OTHER/'packages-final/private/test_answer.csv')}
    weights={rule:{r['id']:float(r['weight_'+rule]) for r in refs_rows} for rule in ('A','B')}
    scores={}; details={}
    for name,digest in protocol['candidate_sha256'].items():
        source=OTHER/'verification/consequences'/(name+'.csv')
        if sha(source)!=digest:raise ValueError('Fixed candidate changed: '+name)
        shutil.copyfile(source,folder/source.name)
        loss=losses(refs,read_predictions(source,refs),normalization='none')
        details[name]={rule:aggregate(loss,weights[rule],cer_aggregation='row_mean') for rule in ('A','B')}
        scores[name]={rule:value['score'] for rule,value in details[name].items()}
        for rule in ('A','B'):
            actual=evaluate(root/'private/test_answer.csv',source,rule)
            assert actual['status']=='passed' and abs(actual['rawScore']-scores[name][rule])<1e-12
    pairs=[]; tol=protocol['tie_tolerance']
    for p,q in itertools.combinations(scores,2):
        margins={r:scores[p][r]-scores[q][r] for r in ('A','B')}
        signs={r:0 if abs(margins[r])<=tol else (1 if margins[r]>0 else -1) for r in margins}
        pairs.append({'P':p,'Q':q,'P_minus_Q':margins,'strict_reversal':signs['A']*signs['B']<0,'ties':{r:signs[r]==0 for r in signs}})
    split=json.loads((root/'researcher-only/membership.json').read_text())
    masses={g:{r:sum(weights[r][m['id']] for m in split['membership'] if m['regime']==g)/sum(weights[r].values()) for r in ('A','B')} for g in split['counts']}
    report={'ok':True,'scope':'Six existing fixed modest public-data baselines; not model experiments or official Kaggle replay.',
    'protocol_sha256':sha(PAIR/'metric-protocol.json'),'candidate_sha256':protocol['candidate_sha256'],
    'fixed_public_and_reference_match':True,'rows':len(refs),'scores':scores,'components':details,'pairs':pairs,
    'strict_reversals':sum(x['strict_reversal'] for x in pairs),'pair_count':len(pairs),'tie_tolerance':tol,
    'regime_weight_mass':masses,'weight_totals':{r:sum(w.values()) for r,w in weights.items()},
    'grader_crosscheck':True,'paid_model_calls':0,'data_downloads':0,
    'limitations':['Only six fixed local baselines; no reversal would not prove order equivalence.','Researcher-defined frequency proxy, with per-row lemma multiplicity, not token probabilities.','Annotations and metric conventions retained from local reconstruction; no official hidden labels.']}
    save(folder/'consequences.json',report);save(root/'researcher-only/consequences.json',report)
    print(json.dumps({'ok':True,'strict_reversals':report['strict_reversals'],'pairs':len(pairs),'scores':scores}))
if __name__=='__main__':main()
