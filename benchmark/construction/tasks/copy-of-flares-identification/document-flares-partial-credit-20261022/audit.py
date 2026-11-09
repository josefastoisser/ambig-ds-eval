"""Read-only verified examples and release-description audit; no corpus invented."""
import ast
from collections import Counter,defaultdict
import csv
import json
from pathlib import Path
import sys
sys.dont_write_bytecode=True
from common import *


def compute():
 verify_assets();files=[];all_rows=[]
 for name,item in read(HERE/'assets.lock.json').items():
  with (REPO/item['path']).open(encoding='utf-8-sig',newline='') as f:
   reader=csv.DictReader(f,strict=True);rows=list(reader);assert reader.fieldnames==['ID','TEXT','TAGS']
  annotated=[]
  for r in rows:
   # Tiny, hash-authenticated source EXAMPLES only. Never eval submissions.
   assert len(r['TAGS'])<1000
   tags=ast.literal_eval(r['TAGS']);assert isinstance(tags,list)
   annotated.append({'ID':r['ID'],'TEXT':r['TEXT'],'tags':tags,'raw_tag_text':r['TAGS']})
   all_rows.append({'asset':name,**annotated[-1]})
  assert all(r['TEXT'].startswith('Input text ') for r in annotated)
  files.append({'source_name':name,**item,'header':['ID','TEXT','TAGS'],'rows':len(rows),'unique_texts':len({r['TEXT'] for r in rows}),
   'span_entries':sum(len(r['tags']) for r in annotated),'illustrative':True,'authentic_news_training':False,
   'content_and_annotations':annotated,'duplicate_text_rows':len(rows)-len({r['TEXT'] for r in rows}),
   'exclusive_offset_range_violations':sum(not 0<=t['start']<t['end']<=len(r['TEXT']) for r in annotated for t in r['tags']),
   'inclusive_offset_range_violations':sum(not 0<=t['start']<=t['end']<len(r['TEXT']) for r in annotated for t in r['tags'])})
 main=next(r for r in files if r['source_name']=='5w1h_subtask_1_train.csv');arch=next(r for r in files if r['source_name'].startswith('archive/'))
 assert main['content_and_annotations'][:5]==arch['content_and_annotations'] and main['rows']==6 and arch['rows']==5
 duplicate=defaultdict(list)
 for row in all_rows:duplicate[row['TEXT']].append({'source_name':row['asset'],'ID':row['ID']})
 task=read(source('/normalized/'+COMP+'/task.json'));small=read(source('/normalized/flares-subtask-1-5w1hs-identification/task.json'))
 oldtext=task['task_documents'][0];smalltext=small['task_documents'][0]
 return {'verified_assets':verify_assets(),'files':files,'duplicate_example_text_groups':dict(duplicate),
  'main_contains_archive_plus_repeated_example':True,'merge_for_training':False,'authentic_article_count':None,'authentic_training_labels_available':False,
  'release_reconciliation':{'saved_copy':{'article_count_claim':570,'annotation_count_approx_claim':19322,'split_claim':'70/10/20','source_id':oldtext['source_id'],'retrieved_at':oldtext['retrieved_at'],'text_sha256':__import__('hashlib').sha256(oldtext['text'].encode()).hexdigest()},
   'saved_sibling':{'article_count_claim':190,'annotation_count_approx_claim':9034,'split_claim':'70/30','source_id':smalltext['source_id'],'retrieved_at':smalltext['retrieved_at'],'text_sha256':__import__('hashlib').sha256(smalltext['text'].encode()).hexdigest()},
   'source_counts_not_actual_corpus_counts':True,'commit_known':False,'article_identity_overlap_measured':False,'current_organizer_page':'Prior review report only, not newly fetched','relation':'Different documented descriptions; no verified inclusion mapping, release date/order, or identical article identities. Neither downloaded CSV is either corpus. No substitution performed.'},
  'organizer_scorer':{'url':'https://github.com/rsepulveda911112/Flares-dataset/blob/main/evaluation_metric_template_kaggle_subtask_1.py','actual_source_available':False,'hash':None,'commit':None,'prior_report_only':'Exact then greedy same-type overlap; half-credit and pooled micro; inclusive endpoint contact, eval parser and undefined-empty risks reported, not independently checked here'},
  'article_grouping':{'parent_article_ids_available':False,'example_row_ID_is_article_identity':False,'canonical_split_created':False,'required':'Authentic parent-article/fragment mapping and duplicate audit before fixed article-disjoint split'},
  'rights':{'repository_Apache_2_reported_in_prior_review':True,'license_bytes_locally_verified':False,'newspaper_text_scope_verified':False},
  'search_scope':{'filename_inventory':'Repository-wide filenames and selected V3 payload/source families; no scorer/train JSON located','content_search':'Scoped reports searched; broad content scan stopped without claiming exhaustive content coverage','outside_workspace_search':'Automatic approval review rejected listing /Users/ofsr/Downloads; not searched'},
  'downloaded_here':False,'gate':scientific_gate(),'prepared':False,'models_fit':0,'cohort_substitution':False,'synthetic_training_created':False}


def main():
 out=HERE/'audit'
 if out.exists():raise FileExistsError('Preserve existing audit')
 verify_sources(False);result=compute();out.mkdir();save(out/'data-and-release-audit.json',result)
 print(json.dumps({'verified_assets':result['verified_assets'],'example_rows':[r['rows'] for r in result['files']],'authentic_training_labels_available':False,'gate':result['gate']},indent=2))
if __name__=='__main__':main()
