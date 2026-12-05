#!/usr/bin/env python3
"""Timeline decade-bin distance versus normalized component dating loss."""
import argparse,csv,json,math
from pathlib import Path
COLUMNS=['id','century_label','decade_label']
DOMAINS={'century_label':{str(i) for i in range(1,6)},'decade_label':{str(i) for i in range(1,11)}}
METRICS={'A':'negative_decade_bin_mae','B':'negative_arithmetic_normalized_mae'}

def table(file,ids_only=False):
 with Path(file).open(encoding='utf-8',newline='') as stream:
  reader=csv.reader(stream,strict=True);header=next(reader,None)
  if not header or len(set(header))!=len(header):raise ValueError('Missing or duplicate columns')
  if ids_only:
   if 'id' not in header:raise ValueError('Missing id')
  elif header!=COLUMNS:raise ValueError('Expected exact columns: '+','.join(COLUMNS))
  out={}
  for values in reader:
   if len(values)!=len(header):raise ValueError('Wrong CSV row width')
   row=dict(zip(header,values));key=row['id']
   if not key or key.strip()!=key or key in out:raise ValueError('Empty, padded or duplicate ID')
   if not ids_only:
    for col,domain in DOMAINS.items():
     if row[col] not in domain:raise ValueError(col+' must use the original integer class encoding')
    row=(int(row['century_label']),int(row['decade_label']))
   out[key]=row
  if not out:raise ValueError('Empty cohort; N must be positive')
  return out

def align(prediction,reference):
 if prediction.keys()!=reference.keys():raise ValueError('Complete unique ID coverage required')

def components(prediction,reference):
 align(prediction,reference);n=len(reference)
 if n==0:raise ValueError('N must be positive')
 c=sum(abs(prediction[k][0]-reference[k][0]) for k in reference)
 d=sum(abs(prediction[k][1]-reference[k][1]) for k in reference)
 return c/n/4,d/n/9,{'N':n,'century_absolute_error_sum':c,'decade_absolute_error_sum':d,'century_MAE':c/n,'decade_MAE':d/n}

def evaluate(prediction,reference,rule):
 x,z,diag=components(prediction,reference)
 timeline=sum(abs(10*prediction[k][0]+prediction[k][1]-10*reference[k][0]-reference[k][1]) for k in reference)
 if rule=='A':score=-timeline/len(reference)
 elif rule=='B':score=-(x+z)/2
 else:raise ValueError('Unknown rule')
 return score,{**diag,'timeline_absolute_bin_error_sum':timeline,'timeline_bin_MAE':timeline/len(reference),'century_MAE_over_4':x,'decade_MAE_over_9':z,'rule':rule,'A_units':'decade bins, not exact years'}

def result(rule,status,valid=None,score=None,diagnostics=None,error=None):
 return {'status':status,'valid':valid,'rawScore':score,'metric':METRICS[rule],'direction':'maximize','diagnostics':diagnostics or {'rule':rule},'error':error}

def grade(submission,answer,rule,ids=None,validate_only=False):
 try:
  p=table(submission)
  if ids is not None:align(p,table(ids,True))
 except (OSError,ValueError,UnicodeError,csv.Error) as e:return result(rule,'failed',False,error=str(e))
 if validate_only:
  try:
   if ids is None:align(p,table(answer,True))
  except (OSError,ValueError,UnicodeError,csv.Error,TypeError) as e:return result(rule,'failed',False,error=str(e))
  return result(rule,'passed',True)
 if answer is None or not Path(answer).is_file():return result(rule,'blocked',True,error='Fixed joint reference labels unavailable')
 try:
  y=table(answer)
  if ids is not None:align(y,table(ids,True))
 except (OSError,ValueError,UnicodeError,csv.Error) as e:return result(rule,'blocked',True,error='Invalid reference: '+str(e))
 try:
  score,diag=evaluate(p,y,rule)
  if not math.isfinite(score):raise ValueError('Nonfinite score')
  return result(rule,'passed',True,score,diag)
 except ValueError as e:return result(rule,'failed',False,error=str(e))

def main(fixed_rule=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--submission',required=True);p.add_argument('--answer');p.add_argument('--ids');p.add_argument('--validate-only',action='store_true')
 if fixed_rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 a=p.parse_args();print(json.dumps(grade(a.submission,a.answer,fixed_rule or a.rule,a.ids,a.validate_only),allow_nan=False))
if __name__=='__main__':main()
