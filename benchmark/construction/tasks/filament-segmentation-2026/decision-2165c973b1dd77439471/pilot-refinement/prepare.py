"""Neutral prompt revision of a completed creator build; original files untouched."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
CASE = HERE.parent


def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p): return json.loads(p.read_text())
def save(p, value): p.write_text(json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + '\n')
def inventory(p):
    return {str(f.relative_to(p)): {'sha256': sha(f), 'bytes': f.stat().st_size}
            for f in sorted(p.rglob('*')) if f.is_file()}
def copy(source, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    if source.is_symlink(): raise ValueError('Unexpected symlink')
    if sys.platform == 'darwin':
        lib = ctypes.CDLL('libc.dylib')
        if lib.clonefile(os.fsencode(source), os.fsencode(dest), 0) == 0: return
    shutil.copyfile(source, dest)


def main():
    source = CASE / 'packages-final'; output = HERE / 'packages-final'
    if output.exists(): raise ValueError('Existing pilot revision is preserved; use a fresh revision')
    ready = read(CASE / 'READINESS.json')
    if not ready['status']['prepared'] or not ready['status']['runner_checked']:
        raise ValueError('Creator has not completed package checks yet')
    original_build = source / 'researcher-only/BUILD.json'
    digest = sha(original_build); build = read(original_build)
    for folder, key in [('public', 'publicFiles'), ('private', 'privateFiles'), ('researcher-only', 'researchFiles')]:
        for name, expected in build[key].items():
            f = source / folder / name
            if sha(f) != expected['sha256'] or f.stat().st_size != expected['bytes']:
                raise ValueError('Creator assets changed during snapshot: ' + name)
            copy(f, output / folder / name)
    original_common = (CASE / 'prompt-common.md').read_text()
    common = original_common.replace('This is\na discussion-grounded researcher reconstruction of a common PQ task, with pixel\nvoting and component construction selected by researchers. It is not a historical\nDice replay or an official reference-construction answer.', '')
    common = common.replace('Both scenarios construct', 'The evaluation constructs')
    common = common.replace('under both scenarios', 'during evaluation')
    if 'researcher' in common or 'historical' in common: raise ValueError('Researcher cue remains')
    for condition in ['ambig', 'A', 'B']:
        folder = output / condition; folder.mkdir()
        original_prompt = (source / condition / 'prompt.md').read_text()
        if not original_prompt.startswith(original_common): raise ValueError('Creator prompt changed')
        (folder / 'prompt.md').write_text(common + original_prompt[len(original_common):])
        copy(source / condition / 'manifest.json', folder / 'manifest.json')
    copy(source / 'run.mjs', output / 'run.mjs')
    lock = {'materials': {'adapter.mjs': sha(output / 'run.mjs')},
            'parent_build_sha256': digest, 'revision': 'neutral-prompt-pilot-20261014',
            'prepare_sha256': sha(Path(__file__)), 'scientific_rules_and_assets_changed': False}
    save(output / 'construction.lock.json', lock)
    save(output / 'researcher-only/prompt-refinement.json', {
        'parent_build_sha256': digest, 'removed': 'Researcher provenance and two-scenario experiment wording',
        'scientific_rules_and_assets_changed': False,
        'creator_build_preserved': str(source), 'shared_human_discussion_is_not_independent': True})
    if sha(original_build) != digest: raise ValueError('Creator changed the build during refinement')
    build.update(construction_lock_sha256=sha(output / 'construction.lock.json'),
        construction_materials=lock['materials'],
        conditionFiles={c: inventory(output / c) for c in ['ambig', 'A', 'B']},
        researchFiles={k: v for k, v in inventory(output / 'researcher-only').items() if k != 'BUILD.json'},
        runner_checked=False)
    save(output / 'researcher-only/BUILD.json', build)
    print(json.dumps({'output': str(output), 'original_unchanged': True, 'paid_calls': 0}))


if __name__ == '__main__': main()
