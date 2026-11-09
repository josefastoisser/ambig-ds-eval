"""Full, bounded-memory raw mobility summaries; NO GPS-to-H3 conversion.

H3 features derive only from supplied H3 indexes using the published bit layout.
Mobility blocks use an explicitly separate fixed0.5-degree latitude/longitude grid.
Neither grid blocks nor prefix distances are claimed H3 neighbours/centres.
"""
import argparse,collections,math,resource,sys,time
from common import *
def run():
 ap=argparse.ArgumentParser();ap.add_argument('--output',type=pathlib.Path,default=HERE/'feature-cache-v2');args=ap.parse_args();out=args.output
 if out.exists():raise FileExistsError(out)
 # Existing, explicitly inventoried local dependency; no environment modification.
 extra=V3/'.venv-ts-preparation/lib/python3.12/site-packages'
 if extra.is_dir():sys.path.append(str(extra))
 import numpy as np
 import pyarrow as pa
 import pyarrow.parquet as pq
 pa.set_cpu_count(2);pa.set_io_thread_count(2)
 assets=read(HERE/'sources/assets.json');out.mkdir(parents=True)
 for a in assets.values():assert pathlib.Path(a['path']).stat().st_size==a['bytes'] and sha(a['path'])==a['sha256']
 cells=sorted({r['hex_id'] for n in ['train.csv','test.csv'] for r in rows(assets[n]['path'])})
 counts={r:collections.Counter(parent(c,r) for c in cells) for r in range(3,8)}
 cols=['hex_id','h3_base_cell']+['h3_digit_'+str(i) for i in range(1,9)]+['input_cell_count_parent'+str(i) for i in range(3,8)]
 csvout(out/'cell_features.csv',cols,[[c]+digits(c)+[counts[r][parent(c,r)] for r in range(3,8)] for c in cells])
 # Split by complete res5 parents, balancing row COUNTS without using targets.
 # Largest blocks first; deterministic SHA ties, fixed60/20/20 quota ratios.
 labeled=rows(assets['train.csv']['path']);g=collections.defaultdict(list)
 for r in labeled:g[parent(r['hex_id'],5)].append(r['hex_id'])
 partitions=['train','validation','heldout'];fractions=[.6,.2,.2];sizes=[0,0,0];mapping={}
 for k,ids in sorted(g.items(),key=lambda x:(-len(x[1]),hashlib.sha256(('2026:'+x[0]).encode()).hexdigest())):
  i=min(range(3),key=lambda i:(sizes[i]/fractions[i],i));sizes[i]+=len(ids);mapping[k]=partitions[i]
 members=[{'hex_id':r['hex_id'],'parent5':parent(r['hex_id'],5),'partition':mapping[parent(r['hex_id'],5)]} for r in sorted(labeled,key=lambda r:r['hex_id'])]
 save(out/'split-membership.json',{'policy':'Res5 parent groups; largest-first counts-only deterministic allocation to smallest occupancy/fraction; seed-string2026 SHA tie;60/20/20; no performance/target value used.','counts':dict(zip(partitions,sizes)),'group_counts':dict(collections.Counter(mapping.values())),'members':members,'limitations':'Parent blocks are not certified independent or buffered. Target smoothing/time provenance unknown. Exploratory cross-sectional source-index task only.'})
 pf=pq.ParquetFile(assets['mobility_data.parquet']['path']);md=pf.metadata
 dmax=max(md.row_group(i).column(0).statistics.max for i in range(md.num_row_groups))
 if dmax>10_000_000:raise ValueError('Review required: unbounded device-index allocation')
 minlat=min(md.row_group(i).column(1).statistics.min for i in range(md.num_row_groups));maxlat=max(md.row_group(i).column(1).statistics.max for i in range(md.num_row_groups))
 minlon=min(md.row_group(i).column(2).statistics.min for i in range(md.num_row_groups));maxlon=max(md.row_group(i).column(2).statistics.max for i in range(md.num_row_groups))
 tlo=min(md.row_group(i).column(3).statistics.min for i in range(md.num_row_groups));thi=max(md.row_group(i).column(3).statistics.max for i in range(md.num_row_groups))
 alo=math.floor(minlat/.5);blo=math.floor(minlon/.5);na=math.floor(maxlat/.5)-alo+1;nb=math.floor(maxlon/.5)-blo+1;ng=na*nb
 mask=np.zeros(((ng+63)//64,dmax+1),dtype=np.uint64);seen=np.zeros(dmax+1,dtype=np.bool_);timemask=np.zeros(dmax+1,dtype=np.uint8)
 n=np.zeros(ng,dtype=np.int64);sums=np.zeros((3,ng));squares=np.zeros((3,ng));tmin=np.full(ng,thi,dtype=np.int64);tmax=np.full(ng,tlo,dtype=np.int64);hist=np.zeros(32,dtype=np.int64)
 start=time.monotonic();total=bad=0
 for batch in pf.iter_batches(batch_size=262144,use_threads=True):
  if any(batch.column(i).null_count for i in range(4)):raise ValueError('Unreported null records')
  dev,lat,lon,ts=[batch.column(i).to_numpy(zero_copy_only=False) for i in range(4)]
  valid=np.isfinite(lat)&np.isfinite(lon)&(lat>=-90)&(lat<=90)&(lon>=-180)&(lon<=180)&(dev>=0)&(dev<=dmax)
  if not valid.all():bad+=int((~valid).sum());raise ValueError('Invalid source rows; no silent deletion')
  bi=(np.floor(lat/.5).astype(np.int64)-alo)*nb+np.floor(lon/.5).astype(np.int64)-blo
  if (bi<0).any() or (bi>=ng).any():raise ValueError('Changed coordinate bounds')
  seen[dev]=True;n+=np.bincount(bi,minlength=ng)
  for j,val in enumerate([lat,lon,(ts-tlo).astype(np.float64)]):sums[j]+=np.bincount(bi,weights=val,minlength=ng);squares[j]+=np.bincount(bi,weights=val*val,minlength=ng)
  np.minimum.at(tmin,bi,ts);np.maximum.at(tmax,bi,ts)
  tb=np.minimum(31,((ts-tlo)*32//(thi-tlo+1)).astype(np.int64));hist+=np.bincount(tb,minlength=32)
  pairs=np.unique(dev.astype(np.int64)*ng+bi);dv=pairs//ng;gr=pairs%ng
  for word in range(mask.shape[0]):
   take=(gr//64)==word;np.bitwise_or.at(mask[word],dv[take],np.left_shift(np.uint64(1),(gr[take]%64).astype(np.uint64)))
  early=dev[ts<=(tlo+thi)//2];late=dev[ts>(tlo+thi)//2];np.bitwise_or.at(timemask,early,np.uint8(1));np.bitwise_or.at(timemask,late,np.uint8(2))
  total+=len(batch)
  if total//20_000_000!=(total-len(batch))//20_000_000:
   print('MOBILITY',total,'elapsed_seconds',round(time.monotonic()-start,2),flush=True)
   save(out/'progress.json',{'rows':total,'elapsed_seconds':time.monotonic()-start,'complete':False})
 assert total==md.num_rows==340411133 and int(n.sum())==total
 records=[]
 for k in range(ng):
  if not n[k]:continue
  means=sums[:,k]/n[k];std=np.sqrt(np.maximum(0,squares[:,k]/n[k]-means**2));u=int(np.count_nonzero(mask[k//64]&np.uint64(1<<(k%64))))
  records.append([str(alo+k//nb)+':'+str(blo+k%nb),int(n[k]),u,*[format(x,'.17g') for x in means],*[format(x,'.17g') for x in std],int(tmin[k]),int(tmax[k])])
 csvout(out/'mobility_grid_context.csv',['lat_bin_half_degree:lon_bin_half_degree','events','distinct_devices','mean_lat','mean_lon','mean_raw_timestamp_offset','std_lat','std_lon','std_raw_timestamp','min_raw_timestamp','max_raw_timestamp'],records)
 pop=np.zeros(dmax+1,dtype=np.uint16)
 for w in mask:pop+=np.bitwise_count(w).astype(np.uint16)
 elapsed=time.monotonic()-start
 audit={'complete':True,'source_sha256':assets['mobility_data.parquet']['sha256'],'rows_all_scanned':total,'invalid_rows':bad,'rows_aggregated':int(n.sum()),'excluded_rows':0,'distinct_devices':int(seen.sum()),'fixed_half_degree_grid_blocks_visited':len(records),'devices_visiting_multiple_raw_grid_blocks':int((pop>1).sum()),'device_grid_count_histogram':{str(k):int(v) for k,v in enumerate(np.bincount(pop[seen])) if v},'devices_in_both_raw_timestamp_halves':int((timemask==3).sum()),'raw_timestamp_range':[int(tlo),int(thi)],'raw_timestamp_32_bin_counts':hist.tolist(),'raw_time_units':'No calendar unit/timezone/label-year assertion; raw-order/offset summaries only.','GPS_to_H3_conversion_performed':False,'H3_cells_with_matched_GPS':'not established: no legitimate converter available','H3_split_group_device_overlap':'not measured; raw grid overlap is not H3 split overlap','unmatched_GPS_policy':'All observations enter global/raw-grid summaries; zero observations are assigned to H3 cells. Complete raw file remains available; GPS-to-H3 coverage is explicitly unresolved.','per_cell_features':'Supplied H3 index base/digits/ancestor input-cell counts only; no GPS matched mobility features or invented cell centres.','context_features':'Mobility-grid rows/global summary are separate usable context, not falsely joined per-cell predictors.','target_values_used_for_features_or_split':False,'label_file_bytes_read':'CSV readers access source rows for IDs/membership; target values are never used for features or partition allocation','H3_feature_input_sources':'hex_id fields only; split uses source train membership and cell-count grouping, no target values.','seconds':elapsed,'peak_rss_bytes':resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,'numpy':np.__version__,'pyarrow':pa.__version__,'threads':2,'scope':'Existing local libraries, all data pages, no sampling or geographic/tail filtering. Full mobility-conditioned model competence is not established.'}
 save(out/'mobility-audit.json',audit)
 save(out/'progress.json',{'rows':total,'elapsed_seconds':elapsed,'complete':True})
 save(out/'CACHE.json',{'source_assets':assets,'features_code_sha256':sha(pathlib.Path(__file__)),'common_code_sha256':sha(HERE/'common.py'),'outputs':inventory(out),'scientific_scope':'exploratory source-record/H3 hierarchy; mobility summaries are not GPS-H3-joined'})
 print('FEATURES_DONE',json.dumps(audit),flush=True)
if __name__=='__main__':run()
