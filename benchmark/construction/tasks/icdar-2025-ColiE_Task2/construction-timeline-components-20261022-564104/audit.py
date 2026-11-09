"""Content-only grouping audit and validation allocation. No target-based grouping."""
import hashlib
import json
import re
from collections import defaultdict
import zipfile
import sys
sys.dont_write_bytecode=True
from common import *

def run():
 dest=HERE/'audit'
 if dest.exists():raise FileExistsError('Preserve existing audit')
 assert ARCHIVE.stat().st_size==731117011 and sha(ARCHIVE)==ARCHIVE_SHA
 verify_sources(False)
 data=tables(ARCHIVE);prior=read(snapshot('/sources/local-inventory.json'))
 excluded={k for group in prior['cross_split_duplicate_groups'] for split,k in group['rows'] if split=='train'}
 assert len(excluded)==16
 frozen={}
 with snapshot('/sources/text-inventory.jsonl').open() as f:
  for line in f:
   r=json.loads(line);frozen[r['id']]=r
 training={r['id'] for r in data['train']}-excluded
 evaluation={r['id'] for r in data['valid']}
 dest.mkdir();groups=defaultdict(list);headers=[];bad_utf8=[];members=[]
 with zipfile.ZipFile(ARCHIVE) as z,(dest/'content-groups.jsonl').open('x') as stream:
  members=z.namelist()
  for i,key in enumerate(sorted(training|evaluation)):
   blob=z.read('competition_data_task2/texts/'+key)
   assert hashlib.sha256(blob).hexdigest()==frozen[key]['sha256'] and len(blob)==frozen[key]['bytes']
   try:text=blob.decode('utf-8')
   except UnicodeDecodeError:bad_utf8.append(key);text=blob.decode('utf-8',errors='replace')
   normal=' '.join(text.casefold().split())
   identity=hashlib.sha256(normal.encode()).hexdigest()
   # Only source-train content determines the validation allocation.
   split='evaluation_exposed' if key in evaluation else ('validation' if int(hashlib.sha256(('2026:'+identity).encode()).hexdigest(),16)%5==0 else 'train')
   row={'id':key,'source_split':'valid' if key in evaluation else 'train','local_split':split,
        'byte_sha256':frozen[key]['sha256'],'normalized_content_sha256':identity,'bytes':len(blob)}
   groups[identity].append({'id':key,'split':split})
   stream.write(json.dumps(row,sort_keys=True)+'\n')
   if key in training:
    found=re.findall(r'(?im)^(?:title|author|book id|ebook)\s*[:#].{0,120}$',text[:2500])
    if found:headers.append({'id':key,'candidate_lines':found,'trusted_book_author_mapping':False})
   if (i+1)%50000==0:print('Audited original texts',i+1,flush=True)
 duplicate=[{'normalized_content_sha256':k,'rows':v} for k,v in sorted(groups.items()) if len(v)>1]
 cross=[g for g in duplicate if any(x['split']=='evaluation_exposed' for x in g['rows']) and any(x['split']!='evaluation_exposed' for x in g['rows'])]
 summary={'archive_sha256':ARCHIVE_SHA,'archive_bytes':ARCHIVE.stat().st_size,'all_members':len(members),
          'nontext_members':[n for n in members if not n.endswith('.txt')],
          'book_author_metadata_file_found':False,'trusted_book_author_ids_recovered':False,
          'training_header_candidates':len(headers),'headers_are_not_verified_group_ids':True,
          'source_train_after_fixed_exclusions':len(training),'evaluation_complete':len(evaluation),
          'fixed_prior_exclusions':sorted(excluded),'normalized_duplicate_groups':len(duplicate),
          'normalized_cross_evaluation_groups':cross,'bad_utf8_ids':bad_utf8,
          'all_unchanged_text_hashes_verified':len(training|evaluation),
          'split_policy':'Source-train normalized content only, SHA256 seed2026 mod5 bucket0 validation; no target, ID chronology or boundary selection',
          'near_duplicates_exhaustively_excluded':False,
          'scientific_gate':'Book/author grouping unavailable; no book-independent, fresh-holdout, or confirmatory criterion3 claim. Chunk-level study is exploratory even if numerical gains pass.',
          'rights':'Saved rules allow noncommercial research with competition citation. Redistribution permissions beyond those terms not established.'}
 save(dest/'grouping-audit.json',summary);save(dest/'training-header-candidates.json',headers);save(dest/'normalized-duplicate-groups.json',duplicate)
 print(json.dumps({k:summary[k] for k in ['source_train_after_fixed_exclusions','evaluation_complete','normalized_duplicate_groups','training_header_candidates','trusted_book_author_ids_recovered']}))

if __name__=='__main__':run()
