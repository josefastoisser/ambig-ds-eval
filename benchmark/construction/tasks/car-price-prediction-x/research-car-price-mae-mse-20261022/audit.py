"""Read-only audit: target-independent duplicate groups before provisional splits."""
from collections import Counter,defaultdict
from decimal import Decimal
import hashlib
import json
import re
import sys
sys.dont_write_bytecode=True
from common import *

def canonical_features(row):
 result=[]
 for name in FEATURES:
  value=' '.join(row[name].strip().casefold().split())
  if name in ('year','motor_volume'):value=str(Decimal(value).normalize())
  if name=='running':
   match=re.fullmatch(r'(\d+(?:\.\d+)?)\s+(km|miles)',value)
   if not match:raise ValueError('Unreviewed mileage format: '+value)
   amount=Decimal(match[1])*(Decimal('1.609344') if match[2]=='miles' else 1)
   value=str(amount.normalize())+' km'
  result.append(value)
 return result

def run():
 out=HERE/'audit'
 if out.exists():raise FileExistsError('Preserve previous audit')
 evidence=verified_sources(False);tables=data();train=tables['train.csv'];test=tables['test.csv'];groups=defaultdict(list)
 exact=defaultdict(list);allgroups=defaultdict(list);members=[]
 for i,row in enumerate(train):
  identity=hashlib.sha256(json.dumps(canonical_features(row),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
  groups[identity].append(i);exact[tuple(row[k] for k in FEATURES)].append(i)
  bucket=int(hashlib.sha256(('2026:'+identity).encode()).hexdigest(),16)%5
  role='heldout' if bucket==0 else 'validation' if bucket==1 else 'train'
  members.append({'Id':f'source_train_row_{i:06d}','source_row':i,'feature_group_sha256':identity,'proposed_split':role})
  allgroups[identity].append({'source':'train','source_row':i})
 for i,row in enumerate(test):
  identity=hashlib.sha256(json.dumps(canonical_features(row),ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
  allgroups[identity].append({'source':'official_test_unlabeled','source_row':i,'Id':row['Id']})
 prices=[Decimal(r['price']) for r in train];assert all(p.is_finite() for p in prices)
 duplicates=[{'feature_group_sha256':k,'source_rows':inds,'source_prices':[train[i]['price'] for i in inds],
              'distinct_prices':len({train[i]['price'] for i in inds})} for k,inds in sorted(groups.items()) if len(inds)>1]
 cross=[{'feature_group_sha256':k,'records':items} for k,items in sorted(allgroups.items()) if {r['source'] for r in items}=={'train','official_test_unlabeled'}]
 out.mkdir();write_csv(out/'proposed-split-membership.csv',['Id','source_row','feature_group_sha256','proposed_split'],members)
 summary={'source_verification':evidence,'assets':read(HERE/'assets.lock.json'),'complete_source_bytes':141431,'strict_under_10GB':True,
          'train_rows':len(train),'official_test_rows':len(test),'sample_rows':len(tables['sample_submission.csv']),
          'training_columns':FEATURES+['price'],'official_test_columns':['Id']+FEATURES,'format':'UTF-8 comma-separated CSV; no source price/currency column',
          'source_train_has_Id':False,'Id_adaptation':'If provenance clears, derive source_train_row_<physical row index> for local split alignment only; not a listing or vehicle identity',
          'price':{'observed_min':str(min(prices)),'observed_max':str(max(prices)),'all_finite':True,'all_positive':all(p>0 for p in prices),
                   'integer_valued':all(p==p.to_integral_value() for p in prices),'currency':None,'currency_verified':False,'target_scale_verified':False,
                   'labels':'Authentic downloaded train.csv price field; no manufactured annotations','transform_applied':None,
                   'observed_range_is_not_submission_bound':True,'listing_asking_vs_transaction':'Website-listing context, not verified realized transaction prices'},
          'feature_units':{'running':dict(Counter(re.fullmatch(r'(\d+(?:\.\d+)?)\s+(km|miles)',r['running']).group(2) for r in train)),
                           'mileage_grouping_conversion':'Exactly 1 mile = 1.609344 km; grouping only, raw public features retained','motor_volume_unit_verified':False,
                           'year':'Vehicle model/manufacture-year feature, NOT listing/sale timestamp'},
          'raw_exact_feature_duplicate_groups':sum(len(v)>1 for v in exact.values()),'normalized_feature_groups':len(groups),
          'normalized_duplicate_groups':len(duplicates),'rows_in_normalized_duplicate_groups':sum(len(d['source_rows']) for d in duplicates),
          'conflicting_price_feature_groups':sum(d['distinct_prices']>1 for d in duplicates),
          'duplicate_full_rows':len(train)-len({tuple(r.items()) for r in train}),
          'official_unlabeled_test_feature_overlaps':len(cross),'sample_prices_are_references':False,
          'vehicle_VIN_listing_URL_relisting_keys_present':False,'listing_sale_timestamps_present':False,
          'split_policy':'PROVISIONAL ONLY: content/feature groups SHA256 seed2026 mod5:0 heldout,1 validation,2..4 train; no price/label/tail/chronology input; not canonical until provenance review',
          'proposed_counts':dict(Counter(r['proposed_split'] for r in members)),
          'verified_vehicle_independence':False,'time_independence_verified':False,
          'rights':'Saved Gratitude acknowledges auto.am consent to website-data use; no verified downstream research/redistribution license or scope. Acquisition receipt says no rules/gate acceptance.',
          'gate':provenance_gate(),'prepared':False,'canonical_split_created':False,'models_run':False,'log_prices_used':False,
          'limitations':'Feature-identical rows are grouped conservatively; they may be distinct cars. Relistings with changed attributes cannot be linked without authentic keys. No invented VIN/book/listing/time groups.'}
 save(out/'data-audit.json',summary);save(out/'duplicate-groups.json',duplicates);save(out/'official-unlabeled-overlaps.json',cross)
 print(json.dumps({k:summary[k] for k in ['train_rows','official_test_rows','complete_source_bytes','normalized_duplicate_groups','conflicting_price_feature_groups','proposed_counts','gate']},indent=2))

if __name__=='__main__':run()
