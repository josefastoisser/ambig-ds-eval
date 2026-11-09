"""Rename this release's public layout; preserve original source-file bytes."""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
import csv
import hashlib
import json
import re
import shutil

ROOT = Path(__file__).resolve().parents[1]


def component(name, parent=''):
    if name == 'Ambig-DS-v3':
        return 'benchmark'
    if name == 'RQ1':
        return 'construction'
    if name == 'RQ2':
        return 'runner'
    if parent == 'RQ1':
        return {'dataset': 'tasks', 'results': 'screening', 'data': 'source_metadata'}.get(name, name)
    if parent == 'Ambig-DS-v3' and name == 'downloads':
        return 'acquisition_receipts'
    name = re.sub(r'-v3(?=-|$)', '', name, flags=re.I)
    return re.sub('v3', '', name, flags=re.I)


def public_path(path):
    parts = Path(path).parts
    return '/'.join(component(part, parts[i-1] if i else '') for i, part in enumerate(parts))


def doc_text(text):
    replacements = [
        ('Ambig-DS-v3/RQ1/dataset', 'benchmark/construction/tasks'),
        ('Ambig-DS-v3/RQ1/results', 'benchmark/construction/screening'),
        ('Ambig-DS-v3/RQ1/data', 'benchmark/construction/source_metadata'),
        ('Ambig-DS-v3/RQ2', 'benchmark/runner'),
        ('Ambig-DS-v3/downloads', 'benchmark/acquisition_receipts'),
        ('Ambig-DS-v3', 'benchmark'),
        ('RQ2/', 'benchmark/runner/'),
        ('RQ2', 'runner'),
    ]
    for old, new in replacements:
        text = text.replace(old, new)
    return re.sub(r'-v3(?=[/\-`.)\s]|$)', '', text)


def main():
    global ROOT
    if not (ROOT / 'Ambig-DS-v3').is_dir():
        raise ValueError('The release has already been renamed')
    files = [p for p in ROOT.rglob('*') if p.is_file()]
    source_manifest = [json.loads(line) for line in (ROOT / 'release_manifest.jsonl').open()]
    original_hashes = {x['path']: hashlib.sha256((ROOT / x['path']).read_bytes()).hexdigest() for x in source_manifest}
    destinations = [public_path(str(p.relative_to(ROOT))) for p in files]
    assert len(destinations) == len(set(destinations)), 'Renaming would merge distinct files'
    # Copy actual files into a clean public folder; omit empty historical staging
    # directories and leave the prior draft/source workspace available as-is.
    source_root = ROOT
    destination_root = ROOT.parent / 'ambig-ds-50cases'
    if destination_root.exists():
        raise ValueError('Refusing to overwrite an existing release folder')
    renamed = []
    for path in files:
        relative = str(path.relative_to(source_root))
        new = public_path(relative)
        destination = destination_root / new
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, destination)
        if relative != new:
            renamed.append({'old_path': relative, 'path': new})
    ROOT = destination_root
    for item in source_manifest:
        old = item['path']
        item['restoration_path'] = old
        item['path'] = public_path(old)
        assert hashlib.sha256((ROOT / item['path']).read_bytes()).hexdigest() == original_hashes[old] == item['sha256']
    (ROOT / 'release_manifest.jsonl').write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in source_manifest))
    cases = [json.loads(line) for line in (ROOT / 'cases.jsonl').open()]
    for case in cases:
        case['restoration_preparation_script'] = case['preparation_script']
        case['preparation_script'] = public_path(case['preparation_script'])
        case['primary_package_root'] = public_path(case['primary_package_root'])
        case['source_task_id'] = case['task_id']
        case['task_id'] = public_path(case['task_id'])
        for revision in case['package_revisions']:
            for key in ['path', 'grader_A', 'grader_B', 'adapter']:
                revision[key] = public_path(revision[key])
    (ROOT / 'cases.jsonl').write_text(''.join(json.dumps(x, ensure_ascii=False) + '\n' for x in cases))
    with (ROOT / 'cases.tsv').open('w') as handle:
        columns = ['case_number', 'case_id', 'name', 'competition_id', 'source_id', 'primary_package_root']
        writer = csv.DictWriter(handle, fieldnames=columns, extrasaction='ignore', delimiter='\t')
        writer.writeheader(); writer.writerows(cases)
    sources = json.loads((ROOT / 'data_access.json').read_text())
    for source in sources.values():
        source['restoration_destination'] = source['destination']
        source['destination'] = public_path(source['destination'])
        for acquisition in source.get('acquisitions', []):
            acquisition['receipt_path'] = public_path(acquisition['receipt_path'])
        for item in source.get('expected_files', []):
            item['restoration_path'] = item['path']
            item['path'] = public_path(item['path'])
    (ROOT / 'data_access.json').write_text(json.dumps(sources, indent=2, ensure_ascii=False) + '\n')
    for name in ['preparation_dependencies.json', 'construction_source_additions.json', 'release_checks.json']:
        data = json.loads((ROOT / name).read_text())
        def update(value):
            if isinstance(value, dict):
                return {k: update(v) for k, v in value.items()}
            if isinstance(value, list):
                return [update(v) for v in value]
            if isinstance(value, str) and value.startswith('Ambig-DS-v3/'):
                return public_path(value)
            return value
        (ROOT / name).write_text(json.dumps(update(data), indent=2, ensure_ascii=False) + '\n')
    # Rewrite only release-authored documentation. Captured source documents stay exact.
    docs = [*ROOT.glob('*.md'), *ROOT.glob('cases/*/README.md')]
    for path in docs:
        path.write_text(doc_text(path.read_text()))
    report = {'renamed_utc': datetime.now(timezone.utc).isoformat(),
              'public_source_root': 'benchmark', 'construction_directory': 'benchmark/construction',
              'runner_directory': 'benchmark/runner', 'renamed_components': renamed,
              'copied_source_files_byte_identical': len(source_manifest),
              'original_research_files_modified': False,
              'restoration_mapping': 'release_manifest.jsonl: restoration_path'}
    (ROOT / 'layout_change_report.json').write_text(json.dumps(report, indent=2) + '\n')
    print(json.dumps({'renamed_components': len(renamed), 'source_hashes_preserved': len(source_manifest)}))


if __name__ == '__main__':
    main()
