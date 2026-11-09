"""Independent fixed-output audit; never fit, select on test, or change packages."""
import hashlib,json
from pathlib import Path
import numpy as np
import pandas as pd
P=Path(__file__).resolve().parents[2]
root=P/'packages-final';study=P/'verification/candidate-bank'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
freeze=json.loads((study/'pre-heldout-freeze.json').read_text())
for name,value in freeze.items():assert sha(study/name)==value,name
selection=json.loads((study/'selection.json').read_text())
reported=json.loads((study/'consequences.json').read_text())
def score_all(truth,predictions):
    components=[]
    for species in sorted(truth.dataset.unique()):
        species_rows=truth.dataset.to_numpy()==species
        pair=[]
        for unknown in [False,True]:
            eligible=species_rows & (truth.new_identity.eq('True').to_numpy()==unknown)
            values=[]
            for identity in sorted(truth.loc[eligible,'identity'].unique()):
                rows=eligible & truth.identity.eq(identity).to_numpy()
                values.append((predictions[:,rows]==('new_individual' if unknown else identity)).mean(axis=1))
            pair.append(np.stack(values).mean(axis=0) if values else np.zeros(len(predictions)))
        components.append(np.stack(pair,axis=1))
    values=np.stack(components,axis=1)
    return np.stack([np.sqrt(values[:,:,0]*values[:,:,1]).mean(axis=1),values.mean(axis=(1,2))],axis=1)
results={};matrices={};ids=None
for split in ['validation','test']:
    truth=pd.read_csv(root/('public/validation.csv' if split=='validation' else 'private/test_answer.csv'),dtype=str,keep_default_na=False)
    bank=np.load(study/split/'candidate_predictions.npz',allow_pickle=False)
    assert bank['image_id'].tolist()==truth.image_id.tolist()
    if ids is None:ids=bank['candidate_ids'].tolist()
    else:assert ids==bank['candidate_ids'].tolist()
    matrices[split]=bank['predictions'];results[split]=score_all(truth,bank['predictions'])
    expected=selection['validation_scores'] if split=='validation' else reported['all_heldout_scores']
    assert np.allclose(results[split],[[expected[i]['A'],expected[i]['B']] for i in ids],atol=1e-12,rtol=0)
selected={r:ids[int(np.argmax(results['validation'][:,k]))] for k,r in enumerate(['A','B'])}
assert selected==selection['selected']==reported['selected']
indices=[ids.index(selected[r]) for r in ['A','B']]
for split in ['validation','test']:
    for rule,i in zip(['A','B'],indices):
        file=pd.read_csv(study/split/f'selected_{rule}.csv',dtype=str,keep_default_na=False)
        assert np.array_equal(file.identity.to_numpy(),matrices[split][i])
a,b=results['test'][indices]
report={'ok':True,'preheldout_hashes_verified':len(freeze),'all_candidate_scores_independently_verified':len(ids),'public_validation_selection_recomputed':True,'selected_csvs_match_frozen_prediction_matrices':True,'distinct_test_prediction_outputs':len({x.tobytes() for x in matrices['test']}),'selected':selected,'selected_scores_under_A_B':{'A':a.tolist(),'B':b.tolist()},'heldout_own_rule_gains':{'A':float(a[0]-b[0]),'B':float(b[1]-a[1])},'two_sided_heldout_gain':bool(a[0]>b[0] and b[1]>a[1]),'scientific_status':'limited diagnostic: genuine rule preference changes but failed selected A gain and weak identity recognition; competitive shared-model gate remains pending','no_refit_or_new_selection':True}
(Path(__file__).parent/'candidate-audit.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report,indent=2))
