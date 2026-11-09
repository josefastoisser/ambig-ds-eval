"""Same three-class artifacts and labels; only F1 averaging differs."""
import argparse
import csv
import json
from pathlib import Path

CLASSES=[0,1,2]


def predictions(file):
    with Path(file).open(encoding='utf-8-sig',newline='') as f:
        r=csv.reader(f,strict=True)
        if next(r,None)!=['id','result']:
            raise ValueError('Expected exactly id,result')
        out={}
        for row in r:
            if len(row)!=2:
                raise ValueError('Wrong row width')
            k,v=row
            if not k or k.strip()!=k or k in out:
                raise ValueError('Empty, padded or duplicate ID')
            if v not in ['0','1','2']:
                raise ValueError('Require literal integer class 0, 1 or 2')
            out[k]=int(v)
    if not out:
        raise ValueError('Empty predictions')
    return out


def read_ids(file):
    with Path(file).open(encoding='utf-8-sig',newline='') as f:
        r=csv.reader(f,strict=True);h=next(r,None)
        if not h or len(set(h))!=len(h) or 'id' not in h:
            raise ValueError('Invalid ID schema')
        j=h.index('id');keys=[]
        for row in r:
            if len(row)!=len(h):
                raise ValueError('Wrong ID row width')
            keys.append(row[j])
    if not keys or any(not k or k.strip()!=k for k in keys) or len(set(keys))!=len(keys):
        raise ValueError('Empty or duplicate expected IDs')
    return keys


def metrics(cm):
    support=[sum(row) for row in cm];n=sum(support)
    if not n:
        raise ValueError('Empty evaluation set')
    f1=[]
    for j in CLASSES:
        tp=cm[j][j];fn=support[j]-tp;fp=sum(cm[i][j] for i in CLASSES)-tp
        d=2*tp+fp+fn
        f1.append(2*tp/d if d else 0.)
    return {'weighted_f1':sum(s*f for s,f in zip(support,f1))/n,'macro_f1':sum(f1)/3,
            'class_f1':dict(zip(map(str,CLASSES),f1)),'support':dict(zip(map(str,CLASSES),support))}


def score(submission,ids,answer,rule,validate_only=False):
    result={'status':'failed','valid':False,'rawScore':None,'metric':'weighted_f1' if rule=='A' else 'macro_f1',
            'direction':'maximize','diagnostics':{'rule':rule},'error':None}
    try:
        keys=read_ids(ids);p=predictions(submission)
        if set(p)!=set(keys):
            raise ValueError('Missing or extra IDs')
        result['valid']=True
        if not validate_only:
            y=predictions(answer)
            if set(y)!=set(keys):
                raise ValueError('Reference IDs disagree')
            cm=[[0]*3 for _ in CLASSES]
            for k in keys:
                cm[y[k]][p[k]]+=1
            m=metrics(cm);result['rawScore']=m[result['metric']]
            result['diagnostics'].update(confusion_matrix=cm,class_order=CLASSES,
                                         class_f1=m['class_f1'],support=m['support'],
                                         n_rows=len(keys),zero_denominator=0,equal_row_weights=True)
        result['status']='passed'
    except (ValueError,OSError,csv.Error) as e:
        result.update(status='failed',rawScore=None,error=str(e))
    return result


def main(rule):
    ap=argparse.ArgumentParser()
    for n in ['submission','ids','answer']:
        ap.add_argument('--'+n,required=True)
    ap.add_argument('--validate-only',action='store_true')
    a=ap.parse_args();print(json.dumps(score(a.submission,a.ids,a.answer,rule,a.validate_only),allow_nan=False))
