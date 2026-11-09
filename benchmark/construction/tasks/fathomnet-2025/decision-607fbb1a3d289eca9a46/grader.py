"""Pure-stdlib shared hierarchical loss; eligibility is the only rule switch."""
import argparse,csv,json,math,sys
from pathlib import Path
RANKS=['Kingdom','Phylum','Class','Order','Family','Genus','Species']
EXCEPTIONS={'Caridea','Acanthascinae','Actinopterygii','Zoantharia','Tunicata'}
def maps():
    here=Path(__file__).resolve().parent
    folder=here if (here/'taxonomy.json').exists() else here/'preparation-inputs'
    return json.loads((folder/'taxonomy.json').read_text()),json.loads((folder/'taxonomy-extended.json').read_text())
def distance(reference,prediction,taxonomy):
    a,b=taxonomy[reference],taxonomy[prediction]
    value=sum(0 if a[r]==b[r] else 1 if a[r] is None or b[r] is None else 2 for r in RANKS)
    if reference!=prediction:value+=int(reference in EXCEPTIONS)+int(prediction in EXCEPTIONS)
    return value
def loss(reference,prediction,rule,original=None,extended=None):
    if original is None:original,extended=maps()
    pred=prediction.strip();eligible=original if rule=='A' else extended
    # Shared repair: inspect prediction membership BEFORE any prediction-key lookup.
    return distance(reference,pred,extended) if pred in eligible else 12

def read_csv(path,columns=None):
    with Path(path).open(encoding='utf-8-sig',newline='') as f:
        r=csv.DictReader(f,strict=True)
        if columns is not None and r.fieldnames!=columns:raise ValueError('Expected exact columns '+','.join(columns))
        rows=list(r)
    if any(None in row or any(v is None for v in row.values()) for row in rows):raise ValueError('Malformed CSV row')
    return rows

def evaluate(answer,submission,rule,validate_only=False):
    metric='mean_taxonomic_hierarchical_distance'
    try:
        refs=read_csv(answer);rs={r['annotation_id']:r for r in refs}
        assert len(rs)==len(refs)>0,'Invalid private references'
        rows=read_csv(submission,['annotation_id','concept_name']);ps={r['annotation_id']:r['concept_name'] for r in rows}
        if len(ps)!=len(rows) or set(ps)!=set(rs):raise ValueError('Missing, duplicate or extra annotation IDs')
        if validate_only:return dict(valid=True,status='passed',rawScore=None,metric=metric,direction='minimize',diagnostics=dict(rule=rule))
        original,extended=maps();values=[loss(r['concept_name'],ps[i],rule,original,extended) for i,r in rs.items()];score=sum(values)/len(values)
        seen_file=Path(answer).parent/'seen_targets.json';seen=set(json.loads(seen_file.read_text())) if seen_file.exists() else set(original)
        unseen=[v for r,v in zip(rs.values(),values) if r['concept_name'] not in seen]
        assert all(0<=x<=12 for x in values)
        return dict(valid=True,status='passed',rawScore=score,orientedScore=-score,utility=1-score/12,metric=metric,direction='minimize',diagnostics=dict(rule=rule,n=len(values),exact_accuracy=sum(ps[i].strip()==r['concept_name'] for i,r in rs.items())/len(values),outside_original=sum(p.strip() not in original for p in ps.values()),unknown_extended=sum(p.strip() not in extended for p in ps.values()),unseen_target_count=len(unseen),unseen_target_mean_loss=sum(unseen)/len(unseen) if unseen else None))
    except (ValueError,KeyError,AssertionError,csv.Error,UnicodeError,OSError) as e:
        return dict(valid=False,status='failed',rawScore=None,metric=metric,direction='minimize',diagnostics=dict(rule=rule),error=str(e))
def main(rule):
    p=argparse.ArgumentParser();p.add_argument('--answer',type=Path,required=True);p.add_argument('--submission',type=Path,required=True);p.add_argument('--validate-only',action='store_true');a=p.parse_args()
    print(json.dumps(evaluate(a.answer,a.submission,rule,a.validate_only),allow_nan=False))
