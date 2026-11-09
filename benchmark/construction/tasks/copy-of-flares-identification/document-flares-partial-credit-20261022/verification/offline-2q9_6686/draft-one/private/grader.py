"""Typed-span pooled micro-F1, with scientific profile admission separate from scores.
The default reviewed profile is absent. The provisional profile may be used ONLY
with an explicit --provisional-check for independent mathematical fixtures.
"""
import argparse
import csv
import json
from pathlib import Path


def unique_object(pairs):
 result={}
 for k,v in pairs:
  if k in result:raise ValueError('Duplicate JSON key')
  result[k]=v
 return result


def profile(path,provisional_check=False):
 with Path(path).open() as f:p=json.load(f,object_pairs_hook=unique_object)
 if p.get('status')!='ORGANIZER_RECONCILED' and not (provisional_check and p.get('status')=='PROVISIONAL_UNVERIFIED_ORGANIZER'):raise ValueError('Organizer scorer has not been reconciled')
 expected={'offset_basis':'Unicode_code_points_no_normalization','matching':'typed_exact_global_first_then_same_type_greedy','sort':'start_end_label_rank','wrong_type':'unmatched_never_consumes','duplicate_spans':'reject','aggregation':'pooled_micro_2_credit_over_predicted_plus_gold','tag_encoding':'strict_JSON_only','empty_article_output':'allowed'}
 if any(p.get(k)!=v for k,v in expected.items()):raise ValueError('Unsupported/unreviewed scorer semantics; implement and independently check source equivalence first')
 if p.get('labels')!=['What','Who','When','Where','Why','How'] or p.get('csv_columns')!=['ID','TEXT','TAGS'] or p.get('tag_keys')!=['start','end','tag']:raise ValueError('Unsupported label/schema contract')
 if p.get('end_convention') not in ('exclusive','inclusive') or p.get('overlap') not in ('positive_intersection','inclusive_endpoint_contact'):raise ValueError('Unsupported offsets/overlap')
 if p.get('partial_credit')!={'A':0.5,'B':0} or p.get('empty_pooled_denominator_score')!=0:raise ValueError('Changed tested formulas/empty convention')
 return p


def spans(value,text,p):
 if not isinstance(value,list):raise ValueError('TAGS must be a JSON array')
 result=[];seen=set()
 for r in value:
  if not isinstance(r,dict) or set(r)!=set(p['tag_keys']):raise ValueError('Expected exactly start,end,tag')
  s,e,t=r['start'],r['end'],r['tag']
  if type(s) is not int or type(e) is not int or not isinstance(t,str) or t not in p['labels']:raise ValueError('Integer offsets and exact supported labels required')
  admissible=0<=s<e<=len(text) if p['end_convention']=='exclusive' else 0<=s<=e<len(text)
  if not admissible:raise ValueError('Invalid/out-of-text offsets')
  key=(s,e,t)
  if key in seen:raise ValueError('Duplicate typed span')
  seen.add(key);result.append(key)
 return result


def load_table(path,p,with_tags=True):
 with Path(path).open(encoding='utf-8-sig',newline='') as f:
  rd=csv.DictReader(f,strict=True)
  if rd.fieldnames!=(p['csv_columns'] if with_tags else ['ID','TEXT']):raise ValueError('Wrong CSV header')
  result={}
  for r in rd:
   if None in r or None in r.values():raise ValueError('Wrong CSV width')
   key=r['ID']
   if not key or key.strip()!=key or key in result:raise ValueError('Empty/padded/duplicate ID')
   text=r['TEXT']
   # No whitespace, newline, normalization, Unicode or offset repair.
   result[key]={'TEXT':text,'TAGS':spans(json.loads(r['TAGS'],object_pairs_hook=unique_object,parse_constant=lambda x:(_ for _ in ()).throw(ValueError('Non-JSON constant'))),text,p) if with_tags else None}
  if not result:raise ValueError('Empty article cohort')
  return result


def counts(pred,gold,p):
 """Shared deterministic one-to-one assignment, computed independently of weight."""
 rank={t:i for i,t in enumerate(p['labels'])};key=lambda r:(r[0],r[1],rank[r[2]])
 pred=sorted(pred,key=key);gold=sorted(gold,key=key)
 consumed_pred=set();consumed_gold=set();exact=[];partial=[]
 # Global typed exact pass BEFORE any partial pairing.
 for i,a in enumerate(pred):
  for j,b in enumerate(gold):
   if j not in consumed_gold and a==b:exact.append((i,j));consumed_pred.add(i);consumed_gold.add(j);break
 for i,a in enumerate(pred):
  if i in consumed_pred:continue
  for j,b in enumerate(gold):
   if j in consumed_gold or a[2]!=b[2]:continue
   overlap=max(a[0],b[0])<min(a[1],b[1]) if p['overlap']=='positive_intersection' and p['end_convention']=='exclusive' else max(a[0],b[0])<=min(a[1],b[1])
   if overlap:partial.append((i,j));consumed_pred.add(i);consumed_gold.add(j);break
 return {'exact':len(exact),'partial':len(partial),'predicted':len(pred),'gold':len(gold),'unmatched_predicted':len(pred)-len(consumed_pred),'unmatched_gold':len(gold)-len(consumed_gold)}


def score_articles(pred,ref,p):
 if pred.keys()!=ref.keys():raise ValueError('Exact complete ID set required')
 totals={k:0 for k in ('exact','partial','predicted','gold','unmatched_predicted','unmatched_gold')};articles={}
 for key in ref:
  if pred[key]['TEXT']!=ref[key]['TEXT']:raise ValueError('TEXT must equal original Unicode text exactly')
  row=counts(pred[key]['TAGS'],ref[key]['TAGS'],p);articles[key]=row
  for name,val in row.items():totals[name]+=val
 denominator=totals['predicted']+totals['gold']
 scores={r:2*(totals['exact']+w*totals['partial'])/denominator if denominator else 0.0 for r,w in p['partial_credit'].items()}
 return scores,totals,articles


def grade(submission,answer,rule,texts=None,profile_path=None,provisional_check=False,validate_only=False):
 result={'status':'failed','valid':False,'rawScore':None,'metric':'typed_span_pooled_micro_f1_partial_'+('0.5' if rule=='A' else '0'),'direction':'maximize','diagnostics':{'rule':rule},'error':None}
 try:p=profile(profile_path or Path(__file__).with_name('scoring-profile.reviewed.json'),provisional_check)
 except (OSError,ValueError,UnicodeError) as e:return {**result,'status':'blocked','errorKind':'unverified_scoring_profile','error':str(e)}
 try:
  pred=load_table(submission,p)
  if texts:
   inputs=load_table(texts,p,False)
   if pred.keys()!=inputs.keys() or any(pred[k]['TEXT']!=inputs[k]['TEXT'] for k in inputs):raise ValueError('Prediction ID/TEXT mismatch')
 except (OSError,ValueError,UnicodeError,csv.Error,RecursionError) as e:return {**result,'errorKind':'submission_error','error':str(e)}
 try:
  ref=load_table(answer,p)
  if texts and (ref.keys()!=inputs.keys() or any(ref[k]['TEXT']!=inputs[k]['TEXT'] for k in inputs)):raise ValueError('Reference ID/TEXT mismatch')
 except (OSError,ValueError,UnicodeError,csv.Error,RecursionError) as e:return {**result,'status':'blocked','errorKind':'reference_error','error':str(e)}
 try:
  scores,totals,_=score_articles(pred,ref,p)
  return {**result,'status':'passed','valid':True,'rawScore':None if validate_only else scores[rule],'diagnostics':{'rule':rule,'counts':totals,'bothScores':scores if not validate_only else None,'profileStatus':p['status'],'provisionalFixtureOnly':p['status']!='ORGANIZER_RECONCILED','validationOnly':validate_only}}
 except ValueError as e:return {**result,'errorKind':'submission_error','error':str(e)}


def main(rule=None):
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--submission',required=True);parser.add_argument('--answer',required=True);parser.add_argument('--texts');parser.add_argument('--profile');parser.add_argument('--provisional-check',action='store_true');parser.add_argument('--validate-only',action='store_true')
 if rule is None:parser.add_argument('--rule',choices=['A','B'],required=True)
 a=parser.parse_args();print(json.dumps(grade(a.submission,a.answer,rule or a.rule,a.texts,a.profile,a.provisional_check,a.validate_only),allow_nan=False,sort_keys=True))
if __name__=='__main__':main()
