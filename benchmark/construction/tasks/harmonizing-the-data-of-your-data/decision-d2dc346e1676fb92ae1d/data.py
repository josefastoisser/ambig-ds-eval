"""Frozen 102-study age labels and publication identities; no sibling imports."""
import csv
import hashlib
import io
import json
import re
from age_parser import canonical_values


def load_dataset(archive, split=None):
    publications, references, members, columns, row_counts = {}, {}, {}, {}, {}
    for name in archive.namelist():
        match = re.fullmatch(r'Training_PubText/PubText/(PXD\d+)_PubText.json', name)
        if match:
            pxd = match[1]; publications[pxd] = json.loads(archive.read(name)); members[pxd] = name
        match = re.fullmatch(r'Training_SDRFs/HarmonizedFiles/Harmonized_(PXD\d+).csv', name)
        if match:
            pxd=match[1]; reader=csv.DictReader(io.StringIO(archive.read(name).decode('utf-8-sig')))
            fields=reader.fieldnames; assert fields and len(fields)==len(set(fields))
            rows=list(reader);assert rows and all(row['PXD']==pxd and None not in row for row in rows)
            age_cols=[c for c in fields if re.fullmatch(r'Characteristics\[Age\](?:\.\d+)?',c)]
            columns[pxd]=age_cols; row_counts[pxd]=len(rows)
            references[pxd]=sorted({row[c] for row in rows for c in age_cols})
            canonical_values(references[pxd])
    assert set(publications)==set(references) and len(publications)==102
    parent={p:p for p in publications}
    def root(p):
        while parent[p]!=p:parent[p]=parent[parent[p]];p=parent[p]
        return p
    seen={}
    for p,pub in sorted(publications.items()):
        title=' '.join(str(pub.get('TITLE','')).casefold().split())
        body=' '.join(json.dumps({k:v for k,v in pub.items() if k!='Raw Data Files'},sort_keys=True,ensure_ascii=False).casefold().split())
        keys=[('body',hashlib.sha256(body.encode()).hexdigest())]+([('title',title)] if title else [])
        for key in keys:
            if key in seen:parent[root(p)]=root(seen[key])
            else:seen[key]=p
    groups={}
    for p in publications:groups.setdefault(root(p),[]).append(p)
    identity={p:min(v) for v in groups.values() for p in v}
    def part(group):
        bucket=int(hashlib.sha256(('2026:'+group).encode()).hexdigest(),16)%5
        return 'test' if bucket==0 else 'validation' if bucket==1 else 'train'
    computed=[{'PXD':p,'group':identity[p],'partition':part(identity[p])} for p in sorted(publications)]
    if split is not None:
        for row in split['rows']:
            assert row['group']==identity[row['PXD']] and row['partition']==part(row['group']), 'Frozen publication split changed'
    split=dict(algorithm='Linked normalized title/body; SHA256(2026:minimum_PXD) mod 5: 0 test, 1 validation, 2..4 train',rows=computed)
    assert len(groups)==90
    partitions={s:sorted(r['PXD'] for r in split['rows'] if r['partition']==s) for s in ['train','validation','test']}
    assert {s:len(v) for s,v in partitions.items()}=={'train':64,'validation':24,'test':14}
    return dict(split=split,publications=publications,references=references,members=members,columns=columns,row_counts=row_counts,groups=identity,partitions=partitions)
