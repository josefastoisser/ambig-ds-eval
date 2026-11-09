"""Audit exact fragment containment in real article texts; no guessed parent IDs.

Produces evidence only, never changes a frozen split or declares readiness.
Whitespace folding is used ONLY for searching the parent source, not to alter
task text, source spans or reference offsets. Multiple matches remain explicit.
"""
import argparse
import hashlib
import json
import re
from pathlib import Path
from core import HERE,V3,sha,save
from prepare import canonical


def fold(text):return re.sub(r'\s+',' ',text).strip()


def audit(source,output):
    source=source.resolve();output=output.resolve()
    if output.exists() or not output.is_relative_to(HERE):raise ValueError('Fresh case-local audit output required')
    data=json.loads(source.read_text())
    if not isinstance(data,dict):raise ValueError('Expected original keyed article dictionary')
    articles={key:row for key,row in data.items() if isinstance(row,dict) and isinstance(row.get('TEXT'),str)}
    if not articles:raise ValueError('No authentic article TEXT fields found')
    search={key:fold(row['TEXT']) for key,row in articles.items()}
    rows,bindings,_,_=canonical(V3/'downloads/flares-organizer-20261022T181124Z')
    matches={};unmatched=[];multiple=[]
    for r in rows:
        needle=fold(r['TEXT'])
        parents=[key for key,text in search.items() if needle and needle in text]
        matches[r['ID']]={'candidate_article_source_keys':parents,
                          'fragment_source':bindings[r['ID']],
                          'matching_method':'exact containment after whitespace folding only'}
        if not parents:unmatched.append(r['ID'])
        elif len(parents)>1:multiple.append(r['ID'])
    result={'source_path':str(source),'source_sha256':sha(source),'article_records':len(articles),
            'labeled_fragments':len(rows),'matched_fragments':len(rows)-len(unmatched),
            'unmatched':unmatched,'multiple_parent_matches':multiple,'matches':matches,
            'parent_coverage_complete':not unmatched,'scientific_review_complete':False,
            'warning':'Containment is source evidence, not a chronology/cohort identity or permission claim. Merge all multi-matching article groups. Review short/common fragments and source identities before a NEW article-disjoint split. Preserve current exposed validation study and old package.'}
    save(output,result)
    return {k:v for k,v in result.items() if k!='matches'}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--article-source',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(json.dumps(audit(a.article_source,a.output),indent=2))
