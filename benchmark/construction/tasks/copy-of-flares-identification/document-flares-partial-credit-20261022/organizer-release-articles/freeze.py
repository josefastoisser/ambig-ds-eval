"""Explicitly freeze a new source-bound diagnostic revision; preserve v1 gates."""
import argparse
import importlib.util
import platform
from core import *


def freeze():
    target=HERE/'construction.lock.json'
    if target.exists():raise ValueError('Already frozen: create a new revision to change scientific inputs')
    old=HERE.parent
    spec=importlib.util.spec_from_file_location('flares_v1_source_checks',old/'common.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    old_audit=module.verify_sources()
    receipt=V3/'downloads/flares-organizer-20261022T181124Z/download-receipt.json'
    inputs={k:v['sha256'] for k,v in read(old/'sources.lock.json').items()}
    inputs[str(receipt.relative_to(REPO))]=sha(receipt)
    for item in read(receipt)['files']:
        file=receipt.parent/item['path']
        if sha(file)!=item['sha256']:raise ValueError('Changed download')
        inputs[str(file.relative_to(REPO))]=sha(file)
    article_receipt=V3/'downloads/run-as-organizer-20261022T183224Z/download-receipt.json'
    inputs[str(article_receipt.relative_to(REPO))]=sha(article_receipt)
    for source in read(article_receipt)['sources']:
        for item in source['files']:
            file=article_receipt.parent/item['path']
            if sha(file)!=item['sha256']:raise ValueError('Changed article download')
            inputs[str(file.relative_to(REPO))]=sha(file)
    for file in [V3/'RQ2/config.mjs',V3/'RQ2/TASK_PACKAGE_CONTRACT.md',
                 *sorted((V3/'RQ2/interactive_runner').glob('*.mjs'))]:
        inputs[str(file.relative_to(REPO))]=sha(file)
    materials={p.name:sha(p) for p in sorted(HERE.iterdir()) if p.suffix in ('.py','.mjs')}
    for name in ('case-card.json','study-protocol.json','scoring-profile.json','reviewed-inputs.lock.json',
                 'verification/source-oracle.json','verification/runtime.json','verification/article-source-audit.json'):
        materials[name]=sha(HERE/name)
    import numpy,scipy,sklearn,pandas
    save(target,{'revision':'organizer-release-v3-articles','materials':materials,'inputs':inputs,
                 'source_verification':old_audit,'python':platform.python_version(),
                 'reviewed_inputs_sha256':sha(HERE/'reviewed-inputs.lock.json'),
                 'dependencies':{m.__name__:m.__version__ for m in (numpy,scipy,sklearn,pandas)}})
    return {'frozen':True,'materials':len(materials),'inputs':len(inputs)}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--freeze',action='store_true',required=True)
    p.parse_args();print(freeze())
