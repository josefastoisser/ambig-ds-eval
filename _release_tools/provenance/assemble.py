"""Assemble a new code/prompt release; never write to the source repository.

Source: verified 50-case migration snapshot. This program deliberately omits
competition observations, labels, media, archives, outputs and run records.
"""
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, timezone
import ast
import csv
import hashlib
import json
import re
import shutil

DEST = Path(__file__).resolve().parents[1]
REPO = DEST.parents[1]
MIGRATION = REPO / 'tmp/dataset50-migration-20261107'
SOURCE = MIGRATION / 'snapshot'
CODE = {'.py', '.mjs', '.js', '.sh', '.c', '.h', '.toml', '.yaml', '.yml'}
DATA = {'.csv', '.tsv', '.jsonl', '.parquet', '.npy', '.npz', '.pkl', '.pickle', '.joblib', '.pt', '.pth', '.h5', '.hdf5', '.sqlite', '.db', '.zip', '.gz', '.tgz', '.tar', '.jpg', '.jpeg', '.png', '.webp', '.tif', '.tiff', '.obj', '.stl', '.ply', '.xlsx', '.xls', '.pdf', '.ipynb', '.gexf'}
BLOCK_PARTS = {'runs', 'workspaces', 'node_modules', '.git', '.venv', 'venv', '__pycache__', 'secrets', 'credentials', 'source-cache', 'raw', 'raw-data', 'authentic-corpus', 'corpus', 'predictions', 'heldout-predictions', 'model-outputs', 'candidate-outputs', 'preparation-cache-v1'}
META_NAMES = {'case-card.json', 'construction.lock.json', 'source-lock.json', 'sources.lock.json', 'raw.lock.json', 'screening.lock.json', 'environment.lock.json', 'metric-protocol.json', 'rules.json', 'ACTIVE_PACKAGE.json', 'supplemental-sources.lock.json'}
PACKAGE_META = {'manifest.json', 'BUILD.json', 'case-card.json', 'rules.json'}
RAWISH_JSON = re.compile(r'(?:test_answer|train_annotation|test_annotation|reference(?:s)?\.json|canonical.corpus|source.rows|dataset_train|dataset_test|records\.json|corpus\.json|examples\.json|sample.rows|data.inspection|preview|raw.inspection|diagnostic.split|split.membership)')


def digest(p):
    h = hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda: f.read(4 * 1024 * 1024), b''):
            h.update(b)
    return h.hexdigest()


def save(p, x):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(x, indent=2, ensure_ascii=False) + '\n')


def lines(p, records):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('w') as f:
        for x in records:
            f.write(json.dumps(x, ensure_ascii=False) + '\n')


def has_observations(value, depth=0):
    if depth > 12:
        return False
    if isinstance(value, dict):
        keys = {str(k).lower() for k in value}
        if {'text', 'tags'} <= keys or {'question1', 'question2'} <= keys:
            return True
        if {'segmentation', 'bbox', 'image_id'} <= keys:
            return True
        # Derived feature/target tables and source transforms are data too.
        if keys & {'source_prices', 'source_rows'} or {'gene', 'pert'} <= keys:
            return True
        if {'month', 'sector', 'id'} <= keys or {'pxd', 'has_digit_bearing_age'} <= keys:
            return True
        if {'matrix', 'source_role'} <= keys or {'feature_group_sha256', 'records'} <= keys:
            return True
        if any(k in keys for k in ['sample_rows', 'example_rows', 'data_preview', 'sample_records']):
            return True
        return any(has_observations(x, depth + 1) for x in value.values())
    if isinstance(value, list):
        return any(has_observations(x, depth + 1) for x in value)
    return False


def main():
    audit = json.loads((MIGRATION / 'dependency_audit.json').read_text())
    manifest = [json.loads(l) for l in (MIGRATION / 'snapshot_manifest.jsonl').open()]
    index = {x['path']: x for x in manifest}
    cases = audit['cases']
    assert len(cases) == 50 and len(audit['package_roots']) == 52
    prefixes = ['Ambig-DS-v3/RQ1/dataset/' + c['task'] + '/' for c in cases]
    package_roots = audit['package_roots']
    locked_materials = set()
    for c in cases:
        task = 'Ambig-DS-v3/RQ1/dataset/' + c['task']
        lock = SOURCE / task / 'construction.lock.json'
        if lock.is_file():
            value = json.loads(lock.read_text())
            for key in ['materials', 'construction_materials']:
                materials = value.get(key, {})
                if isinstance(materials, dict):
                    locked_materials.update(str(Path(task) / n) for n in materials)
    copied = []
    omitted = []
    source_bytes_before = {}
    denied_metadata = []
    def relevant(name):
        return any(name.startswith(p) for p in prefixes) or name.startswith(('Ambig-DS-v3/RQ2/interactive_runner/', 'Ambig-DS-v3/RQ2/native_question_answerer/', 'Ambig-DS-v3/RQ1/results/', 'Ambig-DS-v3/RQ1/data/community-')) or name in {'Ambig-DS-v3/RQ2/config.mjs', 'Ambig-DS-v3/RQ2/package.json', 'Ambig-DS-v3/RQ2/package-lock.json', 'Ambig-DS-v3/RQ2/TASK_PACKAGE_CONTRACT.md', 'Ambig-DS-v3/RQ2/requirements.txt', 'Ambig-DS-v3/RQ2/requirements-dev.txt', 'Ambig-DS-v3/RQ2/LICENSE', 'Ambig-DS-v3/RQ2/THIRD_PARTY_LICENSES.md'}
    for x in manifest:
        name = x['path']
        if not relevant(name):
            continue
        p = Path(name)
        reason = None
        forum_document = p.suffix == '.json' and ('/sources/' in name or '/RQ1/data/community-' in name) and (p.name in {'competition.json', 'pages.json', 'task.json'} or '/threads/' in name or '/topic_index/' in name)
        blocked = BLOCK_PARTS - ({'raw'} if forum_document else set())
        in_retained_package = any(name.startswith(root + '/') for root in package_roots)
        historical_output = any(part.startswith(('verification', 'offline-check', 'consequence-', 'repair-history', 'packages-old', 'preparation-first', 'reused-')) or part in {'study', 'calls', 'human_review_queue'} for part in p.parts)
        if any(part in blocked or part.startswith(('.venv', 'ws-', '.env')) for part in p.parts) or p.name in {'auth.json', 'kaggle.json', 'credentials.json', 'token.txt', 'opencode.json'}:
            reason = 'run/cache/observation/credential directory'
        elif historical_output and not in_retained_package and p.suffix not in CODE and name not in locked_materials:
            reason = 'historical research output or temporary verification metadata'
        elif p.suffix.lower() in DATA:
            reason = 'externally sourced or generated data/output payload'
        allow = False
        if reason is None:
            if p.suffix in CODE or p.name in {'Dockerfile', 'LICENSE', 'THIRD_PARTY_LICENSES.md'}:
                allow = True
            elif p.suffix == '.md':
                allow = True
            elif p.suffix == '.txt' and (p.name.startswith('requirements') or p.name in {'DATA.txt'} or 'LICENSE' in p.name.upper() or '/sources/' in name):
                allow = True
            elif p.suffix == '.json':
                package = next((root for root in package_roots if name.startswith(root + '/')), None)
                if p.name in {'local-data-inventory.json', 'local-inventory.json', '20-local-inventory.json'}:
                    reason = 'source-data inventory includes derived per-item observations'
                elif RAWISH_JSON.search(p.name.lower()):
                    reason = 'observation-bearing JSON or per-row label/reference file'
                elif package and p.name not in PACKAGE_META:
                    reason = 'package data/research output JSON; not required executable/schema metadata'
                elif x['bytes'] > 2_000_000 and not (name in locked_materials and p.name in {'source_index.json', 'split.json'}):
                    reason = 'large JSON payload; excluded conservatively'
                else:
                    try:
                        data = json.loads((SOURCE / name).read_text())
                        if has_observations(data):
                            reason = 'JSON includes observations/annotations/previews'
                            denied_metadata.append(name)
                        else:
                            allow = True
                    except (OSError, ValueError):
                        reason = 'unassessable JSON'
        if not allow:
            omitted.append({'path': name, 'bytes': x['bytes'], 'sha256': x.get('sha256'), 'reason': reason or 'not code, prompt, documentation or construction metadata'})
            continue
        source = SOURCE / name
        if source.is_symlink():
            resolved = source.resolve()
            if not resolved.is_relative_to(SOURCE.resolve()):
                raise ValueError('External source symlink: ' + name)
            source = resolved
        sha = digest(source)
        if x['type'] == 'file':
            assert sha == x['sha256'], name
        target = DEST / name
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            assert digest(target) == sha, 'Refusing to overwrite a differing release file: ' + str(target)
        else:
            shutil.copy2(source, target)
        assert digest(target) == sha
        assert target.stat().st_ino != source.stat().st_ino
        source_bytes_before[str(source)] = sha
        copied.append({'path': name, 'sha256': sha, 'bytes': source.stat().st_size, 'origin': 'frozen_50case_snapshot', 'source_manifest_sha256': x.get('sha256'), 'source_link_materialized_as_independent_file': x['type'] != 'file'})
    # Licensing belongs with the copied runner, but do not assign a new license
    # to other authors' source or to upstream data.
    for name in ['LICENSE', 'THIRD_PARTY_LICENSES.md']:
        p = REPO / 'Ambig-DS-v3/RQ2' / name
        if p.is_file() and not (DEST / 'Ambig-DS-v3/RQ2' / name).exists():
            target = DEST / 'Ambig-DS-v3/RQ2' / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, target)
            copied.append({'path': str(target.relative_to(DEST)), 'sha256': digest(p), 'bytes': p.stat().st_size, 'origin': 'original_runner_notice'})
            source_bytes_before[str(p)] = digest(p)
    # Public original routes are taken from the saved source review, with the
    # downloaded inputs' exact hashes retained for version checks.
    review_path = SOURCE / 'Ambig-DS-v3/RQ1/dataset/machine-learning-for-business-with-r-and-rstudio/public-source-rmse-vs-rmsle/sources/review.json'
    review = json.loads(review_path.read_text())
    proposals = {x['competition_id']: x for x in review['candidate_list']}
    original_paths = {35: ('california-housing', ['cal_housing.tgz']), 36: ('ett-temperature', ['ETTh1.csv']), 37: ('online-shoppers', ['online-shoppers.zip']), 38: ('quora-qqp', ['train.parquet', 'validation.parquet']), 39: ('ames-housing', ['train.csv']), 40: ('employment', ['employment_08_09.xlsx']), 41: ('saheart', ['SAheart.csv']), 42: ('used-car-prices', ['train-data.csv']), 43: ('reservation-cancellation', ['train.csv'])}
    access = {}
    catalog = []
    root_checks = []
    for case in cases:
        n = case['number']
        case_dir = 'Ambig-DS-v3/RQ1/dataset/' + case['task']
        competition = case['task'].split('/')[0]
        source_id = competition
        raw = {'kind': 'kaggle_competition', 'competition': competition, 'rules_url': f'https://www.kaggle.com/competitions/{competition}/rules', 'data_url': f'https://www.kaggle.com/competitions/{competition}/data', 'destination': f'Ambig-DS-v3/downloads/{competition}', 'source_version_change': False}
        if n in original_paths:
            source_id, files = original_paths[n]
            prop = proposals.get(competition, {})
            route = prop.get('public_data_route', {})
            raw = {'kind': 'http', 'source_id': source_id, 'source_url': route.get('url'), 'download_url': route.get('download'), 'destination': f'Ambig-DS-v3/RQ1/data/public-originals-20261103/{source_id}', 'files': files, 'source_version_change': True, 'version_note': prop.get('source_version_adaptation', 'Public original dataset replaces the original classroom release; use the retained prompts for actual rule definitions.')}
            if n == 39:
                raw.update(kind='kaggle_competition', competition='house-prices-advanced-regression-techniques', rules_url='https://www.kaggle.com/competitions/house-prices-advanced-regression-techniques/rules', data_url='https://www.kaggle.com/competitions/house-prices-advanced-regression-techniques/data')
            elif n == 42:
                raw.update(kind='kaggle_dataset', dataset='avikasliwal/used-cars-price-prediction', data_url='https://www.kaggle.com/datasets/avikasliwal/used-cars-price-prediction')
            elif n == 43:
                raw.update(kind='kaggle_competition', competition='playground-series-s3e7', rules_url='https://www.kaggle.com/competitions/playground-series-s3e7/rules', data_url='https://www.kaggle.com/competitions/playground-series-s3e7/data')
            raw['expected_files'] = []
            for filename in files:
                key = raw['destination'] + '/' + filename
                record = index.get(key)
                if record:
                    raw['expected_files'].append({'path': key, 'bytes': record['bytes'], 'sha256': record['sha256']})
        raw['cases'] = sorted(set(access.get(source_id, {}).get('cases', []) + [n]))
        access[source_id] = raw
        friendly = f'cases/{n:03d}'
        primary = case['audited_package_roots'][0]
        prompts = {}
        for condition, package in [('ambiguous', 'ambig'), ('full_A', 'A'), ('full_B', 'B')]:
            source = SOURCE / primary / package / 'prompt.md'
            target = DEST / friendly / 'prompts' / (condition + '.md')
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                shutil.copy2(source, target)
            assert digest(source) == digest(target)
            prompts[condition] = {'path': str(target.relative_to(DEST)), 'text': target.read_text(), 'sha256': digest(target)}
        package_rows = []
        for root in case['audited_package_roots']:
            expected = ['run.mjs', 'private/grader.py', 'private/grade_A.py', 'private/grade_B.py', 'private/answerer_A.md', 'private/answerer_B.md'] + [p + '/' + leaf for p in ['ambig', 'A', 'B'] for leaf in ['prompt.md', 'manifest.json']]
            missing = [f for f in expected if not (DEST / root / f).is_file()]
            assert not missing, (n, root, missing)
            root_checks.append({'case_number': n, 'package_root': root, 'core_files_present': True})
            package_rows.append({'path': root, 'grader_A': root + '/private/grade_A.py', 'grader_B': root + '/private/grade_B.py', 'adapter': root + '/run.mjs'})
        prep = SOURCE / case_dir / 'prepare.py'
        argument_options = []
        if prep.is_file():
            for node in ast.walk(ast.parse(prep.read_text())):
                if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == 'add_argument':
                    argument_options += [x.value for x in node.args if isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.startswith('--')]
        entry = {'case_number': n, 'case_id': case['case_id'], 'name': case['case'], 'task_id': case['task'], 'competition_id': competition, 'source_id': source_id, 'source_version_change': n in original_paths, 'package_revisions': package_rows, 'primary_package_root': primary, 'preparation_script': case_dir + '/prepare.py', 'preparation_options': argument_options, 'data_access': f'data_access.json#{source_id}', 'prompts': prompts}
        catalog.append(entry)
        readme = f'''# Case {n:03d}: {case['case']}

Task ID: `{case['task']}`. Source: `{source_id}`.

## Prompts and grading

- [Ambiguous](prompts/ambiguous.md)
- [Full A](prompts/full_A.md)
- [Full B](prompts/full_B.md)
- Primary package: [`{primary}`](../../{primary})
- Graders: `private/grade_A.py`, `private/grade_B.py`, `private/grader.py` inside that package.
- Clarification answer cards are in `private/answerer_A.md` and `private/answerer_B.md`; do not expose these or private labels to the evaluated agent.

{('SOURCE-VERSION CHANGE: ' + raw.get('version_note', '') + chr(10)) if n in original_paths else ''}
## Obtain the data

See [DATA_ACCESS.md](../../DATA_ACCESS.md), source `{source_id}`. Original competition rules: https://www.kaggle.com/competitions/{competition}/rules . Access depends on the source host and your account; a rules page is not an access guarantee.

No observations, labels, images, prepared public datasets or private reference answers are included. The original deterministic builder is [`prepare.py`](../../{case_dir}/prepare.py). Its supported options are `{', '.join(argument_options)}`.

From the release root, inspect the exact command without executing it:

```bash
python3 release.py prepare {n:03d} --plan
```

The retained code is copied without edits. Some builders require additional frozen source/evaluator metadata, extracted archive layouts or source-repository files. [RECONSTRUCTION.md](../../RECONSTRUCTION.md) explains the preflight and missing-input manifest; it does not claim a new end-to-end rebuild was performed for this release.

Historical source READMEs/checks retain their original dates and statuses; the authoritative release membership is the 50 entries in `cases.jsonl`.
'''
        (DEST / friendly / 'README.md').write_text(readme)
    lines(DEST / 'cases.jsonl', catalog)
    with (DEST / 'cases.tsv').open('w') as f:
        writer = csv.writer(f, delimiter='\t')
        writer.writerow(['case_number', 'case_id', 'name', 'competition_id', 'source_id', 'primary_package_root'])
        for c in catalog:
            writer.writerow([c[k] for k in ['case_number', 'case_id', 'name', 'competition_id', 'source_id', 'primary_package_root']])
    save(DEST / 'data_access.json', access)
    lines(DEST / 'release_manifest.jsonl', copied)
    lines(DEST / 'omitted_source_files.jsonl', omitted)
    save(DEST / 'release_checks.json', {'built_utc': datetime.now(timezone.utc).isoformat(), 'cases': len(catalog), 'competitions': len({x['competition_id'] for x in catalog}), 'package_revisions': len(root_checks), 'friendly_prompt_files': 150, 'package_core_file_checks': root_checks, 'copied_files': len(copied), 'copied_bytes': sum(x['bytes'] for x in copied), 'omitted_files': len(omitted), 'omitted_bytes': sum(x['bytes'] for x in omitted), 'observation_metadata_rejected': denied_metadata, 'source_manifest_sha256': digest(MIGRATION / 'snapshot_manifest.jsonl'), 'source_file_hashes_unchanged': all(digest(Path(p)) == sha for p, sha in source_bytes_before.items()), 'all_copies_independent_files': True, 'original_files_modified': False, 'data_downloaded_during_assembly': False, 'uploaded': False})
    print(json.dumps({'cases': len(catalog), 'package_revisions': len(root_checks), 'copied_files': len(copied), 'copied_bytes': sum(x['bytes'] for x in copied), 'omitted_bytes': sum(x['bytes'] for x in omitted)}, indent=2))


if __name__ == '__main__':
    main()
