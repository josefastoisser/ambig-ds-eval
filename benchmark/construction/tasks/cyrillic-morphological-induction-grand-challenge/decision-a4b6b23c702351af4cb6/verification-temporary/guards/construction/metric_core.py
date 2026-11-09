"""Verified weighting-independent metric primitives, not selected A/B graders.

Normalization and CER aggregation must be explicitly supplied. No frequency
function is selected; caller-provided diagnostic weights are not a proposed B.
"""
import csv
import math
import unicodedata


def normalize(text,mode):
    if not isinstance(text,str):raise ValueError('Forms must be Unicode strings')
    if mode=='none':return text
    if mode in {'NFC','NFD'}:return unicodedata.normalize(mode,text)
    raise ValueError('Explicit normalization must be none, NFC or NFD')


def distance(a,b):
    """Unit-cost Levenshtein distance on Unicode code points, including accents."""
    if len(a)>len(b):a,b=b,a
    previous=list(range(len(a)+1))
    for j,y in enumerate(b,1):
        current=[j]
        for i,x in enumerate(a,1):
            current.append(min(current[-1]+1,previous[i]+1,previous[i-1]+(x!=y)))
        previous=current
    return previous[-1]


def losses(references,predictions,*,normalization):
    if set(references)!=set(predictions) or not references:raise ValueError('IDs must match a nonempty reference set exactly')
    result={}
    for ident,reference in references.items():
        a=normalize(reference,normalization);b=normalize(predictions[ident],normalization)
        if not a:raise ValueError('Empty reference requires an explicitly supported convention; not implemented')
        result[ident]={'exact':int(a==b),'edit_distance':distance(a,b),'reference_length':len(a)}
    return result


def aggregate(row_losses,weights,*,cer_aggregation):
    if not row_losses or set(row_losses)!=set(weights):raise ValueError('Weights must cover exactly the loss IDs')
    w={k:float(v) for k,v in weights.items()}
    if any(not math.isfinite(v) or v<=0 for v in w.values()):raise ValueError('Weights must be finite and strictly positive')
    denominator=sum(w.values());em=sum(w[k]*r['exact'] for k,r in row_losses.items())/denominator
    if cer_aggregation=='row_mean':
        cer=sum(w[k]*r['edit_distance']/r['reference_length'] for k,r in row_losses.items())/denominator
    elif cer_aggregation=='character_ratio':
        cer=sum(w[k]*r['edit_distance'] for k,r in row_losses.items())/sum(w[k]*r['reference_length'] for k,r in row_losses.items())
    else:raise ValueError('Explicit CER aggregation must be row_mean or character_ratio')
    return {'weighted_exact_match':em,'weighted_cer':cer,'score':.9*em+.1*(1.-cer),
            'metric':'0.9 weighted EM + 0.1 (1 - weighted CER)','direction':'maximize',
            'cer_aggregation':cer_aggregation,'cer_clipped':False,'rows':len(row_losses)}


def read_predictions(path,expected_ids):
    with open(path,encoding='utf-8-sig',newline='') as f:
        reader=csv.DictReader(f)
        if reader.fieldnames!=['id','form_vvz']:raise ValueError('Submission columns must be id,form_vvz')
        result={}
        for row in reader:
            if None in row or row['id'] is None or row['form_vvz'] is None:raise ValueError('Malformed submission row')
            ident=row['id']
            if ident in result:raise ValueError('Duplicate prediction ID')
            # Preserve whitespace, case, accents and empty predictions verbatim.
            result[ident]=row['form_vvz']
    if set(result)!=set(expected_ids):raise ValueError('Missing or extra prediction IDs')
    return result

# verification-only changed source
