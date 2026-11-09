"""MAE/MSE on identical original-scale numeric prices; common admission rules."""
import argparse
import csv
from decimal import Decimal, InvalidOperation, localcontext
import json
import math
from pathlib import Path

COLUMNS=['Id','price']
METRICS={'A':'mae_original_price','B':'mse_original_price'}

def table(path,ids_only=False):
 with Path(path).open(encoding='utf-8-sig',newline='') as f:
  rd=csv.DictReader(f,strict=True);header=rd.fieldnames
  if not header or len(set(header))!=len(header):raise ValueError('Missing/duplicate header')
  if (not ids_only and header!=COLUMNS) or (ids_only and 'Id' not in header):raise ValueError('Expected Id,price or an Id input table')
  result={}
  for row in rd:
   if None in row or None in row.values():raise ValueError('Wrong CSV row width')
   key=row['Id']
   if not key or key.strip()!=key or key in result:raise ValueError('Empty, padded or duplicate Id')
   if ids_only:value=None
   else:
    token=row['price']
    if not token or token.strip()!=token:raise ValueError('Empty or padded price')
    value=Decimal(token)
    if not value.is_finite() or not math.isfinite(float(value)):raise ValueError('Price must be finite and binary64-representable')
   result[key]=value
  if not result:raise ValueError('Empty cohort')
  return result

def evaluate(prediction,reference):
 if prediction.keys()!=reference.keys():raise ValueError('Exact complete unique Id set required')
 with localcontext() as context:
  context.prec=100
  errors=[prediction[k]-reference[k] for k in reference]
  mae=sum((abs(e) for e in errors),Decimal(0))/len(errors)
  mse=sum((e*e for e in errors),Decimal(0))/len(errors)
  scores={'A':float(mae),'B':float(mse)}
 if not all(math.isfinite(x) for x in scores.values()):raise ValueError('Both losses must be finite/representable under the shared numeric contract')
 return scores

def grade(submission,answer,rule,ids=None,validate_only=False):
 result={'status':'failed','valid':False,'rawScore':None,'metric':METRICS[rule],'direction':'minimize','diagnostics':{'rule':rule},'error':None}
 try:
  pred=table(submission)
  if ids is not None and pred.keys()!=table(ids,True).keys():raise ValueError('Wrong inference Id set')
 except (OSError,ValueError,UnicodeError,csv.Error,InvalidOperation,OverflowError) as e:return {**result,'error':str(e),'errorKind':'submission_error'}
 if validate_only:
  return {**result,'status':'passed','valid':True,'diagnostics':{'validationOnly':True,'rule':rule,'privateReferencesRead':False,'numericLossAdmission':'checked only at actual grading'}}
 try:
  ref=table(answer)
  if ids is not None and ref.keys()!=table(ids,True).keys():raise ValueError('Reference/Id mismatch')
 except (OSError,ValueError,UnicodeError,csv.Error,InvalidOperation,OverflowError,TypeError) as e:return {**result,'status':'blocked','error':str(e),'errorKind':'reference_error'}
 try:
  scores=evaluate(pred,ref)
  return {**result,'status':'passed','valid':True,'rawScore':scores[rule],
          'diagnostics':{'rule':rule,'rows':len(ref),'MAE':scores['A'],'MSE':scores['B'],
                         'scale':'original source price scale; no log, rescaling, RMSE, clipping or rounding'}}
 except (ValueError,InvalidOperation,OverflowError) as e:return {**result,'error':str(e),'errorKind':'common_numeric_admission_error'}

def main(rule=None):
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--submission',required=True);p.add_argument('--answer',required=True);p.add_argument('--ids');p.add_argument('--validate-only',action='store_true')
 if rule is None:p.add_argument('--rule',choices=['A','B'],required=True)
 a=p.parse_args();print(json.dumps(grade(a.submission,a.answer,rule or a.rule,a.ids,a.validate_only),allow_nan=False,sort_keys=True))
if __name__=='__main__':main()
