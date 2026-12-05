"""Matched strict integer-binary contract; only the scoring formula changes."""
import argparse
import csv
import json
from pathlib import Path


def predictions(file):
    with Path(file).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f,strict=True)
        if next(reader,None)!=['user_id','prediction']:
            raise ValueError('Expected exactly user_id,prediction columns')
        result={}
        for r in reader:
            if len(r)!=2:
                raise ValueError('Wrong row width')
            key,value=r
            if not key or key.strip()!=key or key in result:
                raise ValueError('Empty, padded or duplicate ID')
            if value not in ['0','1']:
                raise ValueError('Prediction must be literal integer 0 or 1; probabilities/floats are invalid')
            result[key]=int(value)
    if not result:
        raise ValueError('Empty predictions')
    return result


def read_ids(file):
    with Path(file).open(encoding='utf-8-sig',newline='') as f:
        reader=csv.reader(f,strict=True);header=next(reader,None)
        if not header or len(set(header))!=len(header) or 'user_id' not in header:
            raise ValueError('Invalid expected-ID schema')
        j=header.index('user_id');keys=[]
        for r in reader:
            if len(r)!=len(header):
                raise ValueError('Invalid expected-ID row width')
            keys.append(r[j])
    if not keys or any(not k or k.strip()!=k for k in keys) or len(set(keys))!=len(keys):
        raise ValueError('Empty or duplicate expected IDs')
    return keys


def from_confusion(tn,fp,fn,tp):
    if tn+fp+fn+tp<=0:
        raise ValueError('Empty evaluation set')
    f0=2*tn/(2*tn+fp+fn) if 2*tn+fp+fn else 0.
    f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else 0.
    return {'macro_f1':(f0+f1)/2,'accuracy':(tn+tp)/(tn+fp+fn+tp),
            'class_f1':{'0':f0,'1':f1}}


def score(submission,ids,answer,rule,validate_only=False):
    result={'status':'failed','valid':False,'rawScore':None,
            'metric':'macro_f1' if rule=='A' else 'accuracy','direction':'maximize',
            'diagnostics':{'rule':rule},'error':None}
    try:
        keys=read_ids(ids);pred=predictions(submission)
        if set(pred)!=set(keys):
            raise ValueError('Missing or extra IDs')
        result['valid']=True
        if not validate_only:
            ref=predictions(answer)
            if set(ref)!=set(keys):
                raise ValueError('Reference IDs disagree')
            tn=fp=fn=tp=0
            for k in keys:
                y,p=ref[k],pred[k]
                tn+=int(y==0 and p==0);fp+=int(y==0 and p==1)
                fn+=int(y==1 and p==0);tp+=int(y==1 and p==1)
            m=from_confusion(tn,fp,fn,tp)
            result['rawScore']=m[result['metric']]
            result['diagnostics'].update(confusion_matrix={'tn':tn,'fp':fp,'fn':fn,'tp':tp},
                                         class_f1=m['class_f1'],n_rows=len(keys),
                                         classes=[0,1],zero_denominator=0,equal_row_weights=True)
        result['status']='passed'
    except (ValueError,OSError,csv.Error) as e:
        result.update(status='failed',rawScore=None,error=str(e))
    return result


def main(rule):
    ap=argparse.ArgumentParser()
    for n in ['submission','ids','answer']:
        ap.add_argument('--'+n,required=True)
    ap.add_argument('--validate-only',action='store_true')
    a=ap.parse_args()
    print(json.dumps(score(a.submission,a.ids,a.answer,rule,a.validate_only),allow_nan=False))
