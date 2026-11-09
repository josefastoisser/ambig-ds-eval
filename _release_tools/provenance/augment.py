"""Copy missing case-local construction source from the original working tree.

Never overwrite a frozen source copy. Never include observational data.
"""
from pathlib import Path
from collections import Counter
import ast
import hashlib
import json
import shutil
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from assemble import has_observations

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parents[1]


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def main():
    cases = [json.loads(l) for l in (ROOT / 'cases.jsonl').open()]
    manifest = [json.loads(l) for l in (ROOT / 'release_manifest.jsonl').open()]
    known = {x['path'] for x in manifest}
    added = []
    for case in cases:
        base = REPO / case['primary_package_root']
        # Locate the builder closest to the retained evaluated revision.
        for parent in base.parents:
            if parent == REPO:
                break
            if (parent / 'prepare.py').is_file():
                builder = parent / 'prepare.py'
                break
        else:
            raise ValueError('Cannot find builder for case ' + str(case['case_number']))
        case['preparation_script'] = str(builder.relative_to(REPO))
        source_folder = builder.parent
        code_suffixes = {'.py', '.mjs', '.js', '.c', '.h', '.toml', '.yml', '.yaml'}
        for source in sorted(source_folder.iterdir()):
            if not source.is_file() or source.is_symlink():
                continue
            eligible = source.suffix in code_suffixes or source.name in {'README.md', 'CURRENT_BUILD.md', 'LICENSE', 'Dockerfile'} or source.name.startswith('requirements')
            if source.suffix == '.json' and (source.name.endswith('.lock.json') or source.name in {'case-card.json', 'study-protocol.json', 'scoring-profile.json'}):
                try:
                    eligible = not has_observations(json.loads(source.read_text()))
                except ValueError:
                    eligible = False
            if not eligible:
                continue
            rel = str(source.relative_to(REPO))
            target = ROOT / rel
            if rel in known:
                continue
            if target.exists():
                raise ValueError('Unmanifested target: ' + rel)
            before = sha(source)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            assert sha(target) == before == sha(source)
            assert source.stat().st_ino != target.stat().st_ino
            record = {'path': rel, 'sha256': before, 'bytes': source.stat().st_size, 'origin': 'original_case_local_construction_source', 'source_file_unchanged_verified': True}
            manifest.append(record)
            added.append(record)
            known.add(rel)
        # Read supported arguments from the actually released builder.
        target_builder = ROOT / case['preparation_script']
        options = []
        for node in ast.walk(ast.parse(target_builder.read_text())):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'add_argument':
                options.extend(x.value for x in node.args if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.startswith('--'))
        case['preparation_options'] = options
        # Friendly documentation must point to the evaluated revision's builder.
        readme = ROOT / f"cases/{case['case_number']:03d}/README.md"
        text = readme.read_text()
        start = text.index('The original deterministic builder is ')
        end = text.index('\n', start)
        text = text[:start] + f"The original deterministic builder is [`prepare.py`](../../{case['preparation_script']}). Its supported options are `{', '.join(options)}`." + text[end:]
        readme.write_text(text)
    sources = json.loads((ROOT / 'data_access.json').read_text())
    destinations = {
        26: 'Ambig-DS-v3/downloads/active-candidates-20261022/payloads/financial-performance-prediction',
        32: 'Ambig-DS-v3/downloads/kaggle-top4/event-based-eye-tracking-ais2024',
    }
    for case in cases:
        n = case['case_number']
        if n >= 44:
            destinations[n] = f"Ambig-DS-v3/RQ1/data/downloads-2022-2023/{case['competition_id']}"
        if n in destinations:
            sources[case['source_id']]['destination'] = destinations[n]
    (ROOT / 'cases.jsonl').write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in cases))
    (ROOT / 'data_access.json').write_text(json.dumps(sources, indent=2, ensure_ascii=False) + '\n')
    (ROOT / 'release_manifest.jsonl').write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in manifest))
    (ROOT / 'construction_source_additions.json').write_text(json.dumps(added, indent=2) + '\n')
    print(json.dumps({'added_source_files': len(added), 'added_bytes': sum(x['bytes'] for x in added)}))


if __name__ == '__main__':
    main()
