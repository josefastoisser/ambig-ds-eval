"""Source-evidenced parent articles, conservative alias/duplicate components.

No guessed article identities. Unmatched fragments are retained in quarantine,
outside ALL fitting/evaluation partitions, under a source-only eligibility rule.
Whitespace folding is only for source containment, never task/reference edits.
"""
from collections import defaultdict
import hashlib
import re
from core import *

ARTICLE_ROOT=V3/'downloads/run-as-organizer-20261022T183224Z'


def fold(s):return re.sub(r'\s+',' ',s).strip()


def partition_articles(rows):
    receipt=read(ARTICLE_ROOT/'download-receipt.json')
    total=0
    for source in receipt['sources']:
        for entry in source['files']:
            file=ARTICLE_ROOT/entry['path']
            if file.stat().st_size!=entry['bytes'] or sha(file)!=entry['sha256']:
                raise ValueError('Changed article source')
            total+=entry['bytes']
    if total!=receipt['bytes'] or total+5486060>=10_000_000_000:
        raise ValueError('Incomplete/oversized combined acquisition')
    articles={};source_bindings={}
    for name in ('original/data.json','organizer-train-test/training_set.json','organizer-train-test/test_set.json'):
        file=ARTICLE_ROOT/name
        for key,row in read(file).items():
            article=name+':'+key
            articles[article]=(fold(row['TEXT']),fold(row.get('TITLE','')))
            source_bindings[article]={'path':str(file.relative_to(REPO)), 'sha256':sha(file),
                                      'article_record_key':key,'title':row.get('TITLE',''),
                                      'text_sha256':hashlib.sha256(row['TEXT'].encode()).hexdigest()}
    matches={};unassigned=[]
    parent={key:key for key in articles}
    def find(a):
        while parent[a]!=a:parent[a]=parent[parent[a]];a=parent[a]
        return a
    def union(a,b):
        a,b=find(a),find(b);parent[max(a,b)]=min(a,b)
    # Even article aliases with no shared released fragment must stay together.
    by_fulltext={}
    for key,(text,title) in articles.items():
        if text in by_fulltext:union(key,by_fulltext[text])
        by_fulltext[text]=key
    for row in rows:
        needle=fold(row['TEXT'])
        found=[key for key,texts in articles.items() if needle and any(needle in text for text in texts)]
        matches[row['ID']]=found
        if not found:unassigned.append(row)
        for key in found[1:]:union(found[0],key)
    article_components=defaultdict(list)
    for key in articles:article_components[find(key)].append(key)
    group_names={root:'article-component:'+hashlib.sha256('|'.join(sorted(keys)).encode()).hexdigest()[:20]
                 for root,keys in article_components.items()}
    splits={name:[] for name in ('train','validation','heldout')};membership=[]
    observed=defaultdict(list)
    for row in rows:
        keys=matches[row['ID']]
        if not keys:
            membership.append({'ID':row['ID'],'split':'quarantine','group':None,
                                'parent_article_source_keys':[],'reason':'No source-evidenced parent article'})
            continue
        root=find(keys[0]);group=group_names[root]
        bucket=int(hashlib.sha256(('2026:'+group).encode()).hexdigest(),16)%5
        role='heldout' if bucket==0 else 'validation' if bucket==1 else 'train'
        splits[role].append(row);observed[group].append(row['ID'])
        membership.append({'ID':row['ID'],'split':role,'group':group,'parent_article_source_keys':keys,
                            'matching':'Exact full-fragment containment in source TEXT or TITLE after whitespace folding only'})
    if not all(splits.values()):raise ValueError('Empty frozen article split; do not seed-search')
    return splits,membership,{'policy':'Exact source-parent containment; merge all matching parent records and identical full article texts; SHA256 seed2026 60/20/20 buckets',
        'article_disjoint_verified':True,'qualification':'Within source-covered cohort; all unmatched fragments quarantined, never fit or scored.',
        'groups':len(observed),'largest_group_rows':max(map(len,observed.values())),
        'source_article_records':len(articles),'source_article_bindings':source_bindings,
        'source_article_components':{group_names[root]:keys for root,keys in article_components.items()},
        'matches':matches,'selected_fragments':sum(map(len,splits.values())),
        'quarantined_records':unassigned,'quarantined_fragment_count':len(unassigned),
        'all_labeled_fragments_accounted_for':len(rows),
        'limitations':['Public original articles may predate the competition; no release chronology or exact 570/190 cohort identity inferred.',
                       'Exact-containment provenance proves the text occurs in those source articles; multi-parent texts conservatively join all parents.',
                       'Unmatched123 fragments remain available privately; none are silently assigned or converted into negative examples.',
                       'Related but nonidentical news stories may still cross article groups; this is article-disjoint, not event-disjoint.']}
