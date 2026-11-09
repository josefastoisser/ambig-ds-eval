"""Acquire a separately pinned RUN-AS parent-text source; never alter packages.

Run on a network-enabled machine. Public GitHub metadata and raw files only;
system curl keeps TLS verification enabled. No terms acceptance, model/API calls
or inference. A successful download does NOT prove coverage or text-use rights.
"""
import datetime
import hashlib
import json
import subprocess
import urllib.parse
from pathlib import Path


def fetch(url):
    return subprocess.run(['/usr/bin/curl','--fail','--silent','--show-error',
                           '--location','--retry','3','--max-time','120',
                           '--user-agent','FLARES-parent-source-audit',url],
                          check=True,stdout=subprocess.PIPE).stdout


def main():
    here=Path(__file__).resolve().parent
    v3=next(p for p in here.parents if (p/'RQ2/config.mjs').is_file())
    repo='marionieto51/NewsReliabilityAnnotation'
    api=f'https://api.github.com/repos/{repo}'
    commit=json.loads(fetch(api+'/commits/main'))['sha']
    tree=json.loads(fetch(api+f'/git/trees/{commit}?recursive=1'))
    if tree.get('truncated'):raise ValueError('Incomplete inventory')
    blobs=[x for x in tree['tree'] if x['type']=='blob']
    total=sum(x['size'] for x in blobs)
    if total>=10_000_000_000:raise ValueError('Source exceeds10GB limit')
    selected=[x for x in blobs if x['path'] in ('data.json','README.md','LICENSE','LICENSE.md','LICENSE.txt','COPYING')]
    if not any(x['path']=='data.json' for x in selected):raise ValueError('Expected source absent')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    out=v3/'downloads'/f'flares-parent-source-{stamp}';out.mkdir(parents=True,exist_ok=False)
    receipt={'repository':repo,'commit':commit,'complete_repository_inventory_bytes':total,
             'complete_inventory':blobs,'selected_files':[],'identity_to_flares_not_yet_verified':True}
    for item in selected:
        url=f'https://raw.githubusercontent.com/{repo}/{commit}/'+urllib.parse.quote(item['path'],safe='/')
        data=fetch(url)
        git_blob=b'blob '+str(len(data)).encode()+b'\0'+data
        if len(data)!=item['size'] or hashlib.sha1(git_blob).hexdigest()!=item['sha']:
            raise ValueError('Integrity mismatch')
        (out/item['path']).write_bytes(data)
        receipt['selected_files'].append({'path':item['path'],'bytes':len(data),
                     'sha256':hashlib.sha256(data).hexdigest(),'url':url})
        (out/'download-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
    print(json.dumps({'saved_to':str(out),'commit':commit,
                      'next_step':'Run map_articles.py --article-source '+str(out/'data.json')+' --output FRESH_CASE_LOCAL_AUDIT_PATH; do not promote current package.'},indent=2))


if __name__=='__main__':main()
