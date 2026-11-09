"""Reconstruct the frozen, price-independent property-group/date populations."""
import hashlib
import json
import numpy as np
import pandas as pd

EXCLUDED=['land_val','imp_val','join_status','join_year','sale_nbr','sale_warning']
FALLBACK=['city','subdivision','sqft','sqft_lot','year_built']

def bucket(key,n=5):return int(hashlib.sha256(('2026:'+key).encode()).hexdigest(),16)%n

def property_groups(d):
    g=pd.Series([f'geo:{a:.4f},{b:.4f}' for a,b in zip(d.latitude,d.longitude)],index=d.index)
    missing=d.latitude.isna()|d.longitude.isna()
    for i,r in d[missing].iterrows():g.loc[i]='physical:'+'|'.join(str(r[k]) for k in FALLBACK)
    return g

def load_dataset(z,split):
    d=pd.read_csv(z.open('dataset.csv'));source_test=pd.read_csv(z.open('test.csv'))
    assert len(d)==len(source_test)==200000 and d.id.is_unique and source_test.id.is_unique
    assert 'sale_price' not in source_test and np.isfinite(d.sale_price).all() and (d.sale_price>0).all()
    dates=pd.to_datetime(d.sale_date,errors='raise');td=pd.to_datetime(source_test.sale_date,errors='raise')
    assert not dates.isna().any() and not td.isna().any()
    assert int((td>dates.max()).sum())==split['source_newer_count']==2833
    assert split['source_total']==200000 and split['newer_per_10000']==142
    groups=property_groups(d);parts=groups.map(lambda g:['validation','test','train','train','train'][bucket(g)])
    assert d.id.tolist()==list(range(200000))
    train=d.loc[(parts=='train')&(dates<'2023-01-01'),'id'].tolist()
    assert train==split['ids']['train'] and len(train)==113587
    masks={};selected={}
    for part,start,end in [('validation','2023-01-01','2024-01-01'),('test','2024-01-01','2026-01-01')]:
        expected={}
        for stratum,mask,n in [('historical_ids',(dates<'2023-01-01'),9858),('newer_ids',(dates>=start)&(dates<end),142)]:
            ids=d.loc[(parts==part)&mask,'id'].tolist()
            ids=sorted(ids,key=lambda i:hashlib.sha256(f'2026:{part}:{i}'.encode()).hexdigest())[:n]
            assert ids==split['coverage_strata'][part][stratum] and len(ids)==n
            expected[stratum]=ids
        assert sorted(expected['historical_ids']+expected['newer_ids'])==split['ids'][part]
        masks[part]=set(expected['historical_ids'])
    all_groups=set();all_ids=set()
    for part,ids in split['ids'].items():
        f=d.loc[d.id.isin(ids)].sort_values('id').copy()
        assert f.id.tolist()==ids and len(f)==split['counts'][part]
        gs=set(groups.loc[f.index]);assert not gs&all_groups and not set(ids)&all_ids
        all_groups|=gs;all_ids|=set(ids)
        f['_group']=groups.loc[f.index];selected[part]=f
    assert dates.loc[selected['train'].index].max()<pd.Timestamp('2023-01-01')
    features=d.drop(columns=['id','sale_price',*EXCLUDED])
    # Direct price copies or exact common target transforms are never staged.
    target=d.sale_price.to_numpy(float);copies=[]
    for c in features.select_dtypes(include='number'):
        x=features[c].to_numpy(float)
        if any(np.array_equal(x,t) for t in [target,np.log(target),np.log1p(target)]):copies.append(c)
        if np.isfinite(x).all() and np.ptp(x)>0:
            a=(target[1]-target[0])/(x[1]-x[0]) if x[1]!=x[0] else None
            if a is not None and np.allclose(a*x+(target[0]-a*x[0]),target,atol=1e-8,rtol=1e-12):copies.append(c)
    assert not copies,'Direct target derivative found'
    hashes=pd.util.hash_pandas_object(features,index=False)
    seen=set();dup_cross=0
    for part,f in selected.items():
        h=set(hashes.loc[f.index].tolist());dup_cross+=len(h&seen);seen|=h
    assert dup_cross==0,'Identical allowed feature records cross partitions'
    audit=dict(raw_rows=len(d),raw_groups=groups.nunique(),missing_coordinate_rows=int((d.latitude.isna()|d.longitude.isna()).sum()),
        raw_train_date_min=str(dates.min().date()),raw_train_date_max=str(dates.max().date()),raw_test_date_max=str(td.max().date()),
        source_newer_rows=2833,source_test_rows=200000,source_newer_share=2833/200000,pilot_newer_share=142/10000,
        excluded_features=EXCLUDED,direct_target_copies=copies,duplicate_allowed_feature_hashes_cross_partitions=dup_cross,
        physical_fallback=FALLBACK,group_algorithm='geo:{latitude:.4f},{longitude:.4f}; missing only: physical:city|subdivision|sqft|sqft_lot|year_built',
        population_selection_uses_prices=False,partitions={p:dict(rows=len(f),groups=f['_group'].nunique(),date_min=f.sale_date.min(),date_max=f.sale_date.max(),historical=int((pd.to_datetime(f.sale_date)<'2023-01-01').sum()),newer=int((pd.to_datetime(f.sale_date)>='2023-01-01').sum())) for p,f in selected.items()},
        unlabeled_original_test_used_for_prices=False,unused_later_rows_not_fitted=True,retrospective_not_asof=True)
    return selected,audit
