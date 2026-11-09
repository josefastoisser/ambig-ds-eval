"""Generate release documentation and explicit reconstruction dependency reports."""
from pathlib import Path
from collections import Counter
import json

ROOT = Path(__file__).resolve().parents[1]


def main():
    cases = [json.loads(l) for l in (ROOT / 'cases.jsonl').open()]
    sources = json.loads((ROOT / 'data_access.json').read_text())
    omitted = {x['path']: x for x in map(json.loads, (ROOT / 'omitted_source_files.jsonl').open())}
    blockers = []
    for c in cases:
        script = ROOT / c['preparation_script']
        lock = script.parent / 'construction.lock.json'
        record = {'case_number': c['case_number'], 'case_name': c['name'], 'script': c['preparation_script'], 'missing_locked_materials': []}
        if lock.is_file():
            value = json.loads(lock.read_text())
            for key in ['materials', 'construction_materials']:
                materials = value.get(key, {})
                if not isinstance(materials, dict):
                    continue
                for name, sha in materials.items():
                    p = script.parent / name
                    if not p.is_file():
                        rel = str(p.relative_to(ROOT))
                        x = omitted.get(rel, {})
                        record['missing_locked_materials'].append({'path': rel, 'expected_sha256': sha, 'omission_reason': x.get('reason', 'not captured by the original frozen source snapshot'), 'kind': 'derived_or_source_data' if Path(name).suffix.lower() in {'.csv', '.jsonl', '.npy', '.npz', '.parquet', '.mlp'} else 'auxiliary_historical_material'})
        blockers.append(record)
    (ROOT / 'preparation_dependencies.json').write_text(json.dumps(blockers, indent=2) + '\n')
    data = ['# Data access: accept rules and download your own inputs\n', 'This release supplies task instructions and executable scoring code. It excludes competition observations, prepared datasets, private reference answers, media, archives and model outputs. Public-original substitutions are also downloaded by the user. Original rules/source terms continue to apply.\n', '## Kaggle access\n', '1. Open the rules link for the actual data source below while signed into your own Kaggle account.\n2. Read and accept the applicable rules through Kaggle\'s join/accept flow. Some hosts require an invitation or additional approval; this repository cannot grant access.\n3. Install and authenticate the official Kaggle CLI using its [documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/README.md). Keep credentials outside this release folder.\n4. Inspect commands first, then explicitly download into an external directory:\n\n```bash\npython3 release.py download 001 --plan --data-root /path/to/ambig-ds-data\npython3 release.py download 001 --execute --extract --data-root /path/to/ambig-ds-data\n```\n', 'The helper uses the positional competition syntax documented by the current CLI. With an older CLI, use `kaggle competitions download -c COMPETITION -p DIRECTORY` instead. ZIP extraction is optional and keeps the ZIP because some original builders read archives directly.\n', 'Review individual file sizes before downloading a full competition. Several original sources are large or use supplementary image/evaluator repositories. The original case README, prepare.py and frozen metadata document these dependencies. Do not treat an invitation-only source as publicly accessible.\n', '## Source registry\n', '| Source ID | Cases | Actual acquisition route | Rules / terms |\n|---|---|---|---|']
    for sid, src in sorted(sources.items(), key=lambda kv: min(kv[1]['cases'])):
        if src['kind'] == 'pinned_receipts':
            route = '[Pinned organizer repositories](' + src['source_url'] + ') · use `python3 release.py download 028 --plan`'
            terms = 'Review each pinned repository and original source terms; receipt URLs/hashes are in `data_access.json`'
        elif src['kind'] == 'kaggle_competition':
            command = f"kaggle competitions download {src['competition']} -p DATA/{sid}" + (f" -f {src['files'][0]}" if src.get('files') and len(src['files']) == 1 else '')
            terms = f"[Accept rules]({src['rules_url']})"
            route = '`' + command + '`'
        elif src['kind'] == 'kaggle_dataset':
            route = '`' + f"kaggle datasets download -d {src['dataset']} -p DATA/{sid}" + '`'
            terms = f"[Dataset page and terms]({src['data_url']})"
        else:
            route = f"[Source]({src.get('source_url')}) · [download]({src.get('download_url')})"
            terms = 'Review the upstream dataset terms'
        data.append(f"| `{sid}` | {', '.join(f'{n:03d}' for n in src['cases'])} | {route} | {terms} |")
    data += ['\n## Nine disclosed public-original replacements\n', 'Cases 035–043 use the actual public originals described in `data_access.json`, rather than assuming access to their closed classroom releases. For example, Quora uses **both** GLUE QQP train and validation Parquet files; case 043 uses Playground S3E7, not a private classroom file. These are source-version adaptations. The retained prompt files define the local A/B rules; older proposal notes are not authoritative for A/B orientation.\n', 'The helper records and checks expected source hashes where the frozen dependency manifest contains them. A hash mismatch is a version mismatch to investigate, not permission to silently substitute new rows or labels. Network access, current account eligibility and upstream availability were not tested by this release assembly.\n', 'No rule acceptance or data download is performed when running a plan command.\n']
    (ROOT / 'DATA_ACCESS.md').write_text('\n'.join(data))
    (ROOT / 'RECONSTRUCTION.md').write_text('''# Reconstruct data in a separate working tree

The released files are copied from the retained 50-case source snapshot. Preparation scripts and graders are unmodified. This folder contains no observations or held-out answers, so grading a real submission requires data reconstruction first.

## Workflow

1. Find the case with `python3 release.py list` or `python3 release.py show 001`.
2. Follow DATA_ACCESS.md. Accept the actual source's terms and download its inputs outside this folder. FLARES additionally uses the pinned organizer/RUN-AS sources in the acquisition receipts. Preserve archived ZIPs; extract them if the case expects a directory layout.
3. Install the original preparation dependencies listed in copied requirements and case documentation. Python 3.11, Node and the Python scientific stack are commonly needed. Additional cases use Pillow, PyArrow, OpenCV, h5py or trimesh. No environment or credentials are included.
4. Plan and then prepare a separate copy:

```bash
python3 release.py prepare 001 --plan --work-dir /path/to/ambig-ds-working --data-root /path/to/ambig-ds-data
python3 release.py prepare 001 --execute --work-dir /path/to/ambig-ds-working --data-root /path/to/ambig-ds-data --raw-data /path/to/extracted/filament-data
```

`prepare --execute` copies the source tree into a fresh working directory, points the documented raw location at the external download directory, and calls the original builder with a fresh `packages-reconstructed` output under the copied case directory. Keeping this location is necessary because the original adapters find the construction lock and RQ2 code through their parent directories. It never overwrites the release's template package. Use `--builder-args` for case-specific options such as a reader Python or screening-run path. Several source archives need further subdirectory layout or supplementary files; inspect the original case README and script.

## Historical construction gates

The original research builders sometimes require **more than the raw competition download**: frozen source reviews, split/acquisition receipts, evaluator notebooks, cached taxonomy, data-inspection files, or earlier study artifacts whose hashes were locked. The release keeps code and non-observational construction metadata. It intentionally omits observation-bearing JSON, private references, derived data and historical prediction CSVs.

`preparation_dependencies.json` lists every locked material absent from this release. `omitted_source_files.jsonl` provides original relative paths, sizes and hashes for omitted files available in the source snapshot. An entry in this list is an external/reconstruction prerequisite, not a missing grader or prompt. These dependencies must be obtained under the original terms or regenerated using the retained research code. No new end-to-end 50-case reconstruction from fresh downloads has been claimed. Do not bypass source checks or relabel an altered build as the retained benchmark.

## After preparation

The fresh package contains public inputs and private grading references. Its original `run.mjs` supports offline package checks and model runs as documented in the copied RQ2 contract. For example:

```bash
node /path/to/ambig-ds-working/Ambig-DS-v3/RQ1/dataset/filament-segmentation-2026/decision-7e2f1537c264301f8747/packages-reconstructed/run.mjs --check
node /path/to/ambig-ds-working/Ambig-DS-v3/RQ1/dataset/filament-segmentation-2026/decision-7e2f1537c264301f8747/packages-reconstructed/run.mjs --package ambig --scenario A --dry-run
```

Use the fresh package's own grader CLI for local scoring. Inspect `private/grade_A.py`, `private/grade_B.py`, and `private/grader.py`; argument contracts vary across cases. Keep grading references and clarification cards outside the evaluated agent's workspace.

## Evaluated revisions

There are 50 logical cases and 52 retained package revisions, including FLAME and Metafood history. `cases.jsonl` records every retained root. The convenient `cases/NNN/prompts/` copies use that case's primary audited package. Package-local prompt files preserve alternate revisions.
''')
    (ROOT / 'LICENSES.md').write_text('''# Licensing and source terms

This is a code-and-instructions release. It grants no rights to access or redistribute an upstream competition dataset. Every reader must obtain source data independently and comply with the relevant Kaggle/organizer or public-source terms.

Original source notices are preserved, including `Ambig-DS-v3/RQ2/LICENSE` and third-party notices where available. The copied RQ2 MIT notice applies within its stated scope; this release does not extend it to other authors' material, captured source documents, third-party evaluators or datasets. No new blanket license is assigned to all 50 cases by this assembly. Source documents retain their respective provenance and terms.

No credentials, API tokens, environments or raw competition archives are included. Archived source READMEs retain their original status statements; they are historical provenance, not a new assertion of official organizer authority or redistribution permission.
''')
    (ROOT / 'README.md').write_text('''---
language:
- en
license: other
license_name: component-specific-notices
license_link: LICENSES.md
task_categories:
- other
tags:
- benchmark
- agents
- ambiguity
- evaluation
- data-science
configs:
- config_name: default
  data_files:
  - split: cases
    path: cases.jsonl
---

# Ambig-DS: 50-case code and prompt release

This repository contains the 50 retained evaluation-ambiguity cases from 42 source competitions: **150 primary prompts** (Ambiguous, Full A, Full B), local A/B graders, clarification answer cards, deterministic preparation source, adapter code, source/schema metadata and the shared evaluation runner. The 52 retained package revisions preserve the FLAME and Metafood revision history.

**Competition datasets are not distributed here.** Download the applicable source files yourself after accepting the source's rules/terms. Public-original replacement data for cases 035–043 are also excluded. There are no prepared train/validation/test tables, private answer tables, images, arrays, data archives, model weights, prediction files or experiment traces in this release.

## Start here

```bash
python3 release.py list
python3 release.py show 001
python3 release.py download 001 --plan
python3 release.py prepare 001 --plan
```

The plan commands do not download data or run models. See [DATA_ACCESS.md](DATA_ACCESS.md) for the complete source registry, rules links and download commands. See [RECONSTRUCTION.md](RECONSTRUCTION.md) before executing preparation. Data and builds belong outside this upload folder.

## Files

| Path | Contents |
|---|---|
| `cases.jsonl`, `cases.tsv` | 50-case catalogue with exact prompt text, hashes, package paths and source mapping. |
| `cases/001/` … `cases/050/` | Per-case entry point and three convenient prompt copies. |
| `Ambig-DS-v3/RQ1/dataset/` | Copied original preparation, grading, prompts and construction/source metadata at their original relative paths. |
| `Ambig-DS-v3/RQ2/` | Shared runner, question-answering scaffold, package contract, dependencies and source notices. |
| `PROMPT_PROTOCOL.md` | Shared scaffold, clarification instructions and reporting requirements. |
| `data_access.json` | Machine-readable acquisition routes; nine source-version substitutions are explicitly marked. |
| `release.py` | Inspect cases, plan/download source inputs, and prepare an external working copy. |
| `release_manifest.jsonl` | Hash/size provenance for copied source files. |
| `omitted_source_files.jsonl` | Paths, hashes and reasons for excluded source-snapshot files. |
| `preparation_dependencies.json` | Historical locked inputs that must be obtained or regenerated before the unmodified builders can run. |
| `release_checks.json`, `VALIDATION.md` | Assembly and code-only validation results and their limits. |

## Conditions and scoring

Each case isolates a local evaluation choice. Ambiguous omits that choice; Full A and Full B specify the corresponding rule. These are documented local reconstructions and interventions; the A label is not a general claim of official organizer authority. Consult the copied case cards and exact prompts for the definitions.

The private answer cards are for the simulated clarification user. They and all reconstructed held-out references must remain unavailable to the evaluated agent. Score submissions with the matched case/package grader. Counts and error/aggregation conventions differ by case.

## Acquisition and reconstruction limits

Rules acceptance does not guarantee access: hosts may impose invitation, timing or other restrictions. Cases035–043 use the disclosed public routes rather than silently replacing an inaccessible classroom file. Original frozen preparation scripts can additionally require historical source reviews or derived audit artifacts; these dependencies are explicitly recorded. The code-only assembly is not a claim that all 50 data builds were freshly rerun or that every upstream endpoint is currently accessible.

## Provenance

Most source files were copied without editing their bytes from the verified retained 50-case snapshot (source manifest SHA256 `fbf2b93685d00f7e9abab3f9437e45a2fb08da4c5e1a3ec91037e04a6beab4ca`). A small set of missing case-local construction files and data-free acquisition receipts was additionally copied from the original working tree, preserving bytes and recording source hashes in `release_manifest.jsonl`. Original source GitHub pin: `be81909334cc2afd2c0bde9cdf4f0deaa439c7b7`. Copied historical documents retain their original dates/statuses and may mention retired experimental requirements. Membership is fixed by this release's 50 catalogue entries.

Only a separate release directory was created; original research files were not modified. No data downloads, rules acceptance, paid model calls or uploads were performed by the assembly.

See [LICENSES.md](LICENSES.md) for the scope of preserved notices and upstream terms. Documentation format follows [Hugging Face dataset cards](https://huggingface.co/docs/hub/datasets-cards); download syntax is linked to the [official Kaggle CLI documentation](https://github.com/Kaggle/kaggle-cli/blob/main/docs/competitions.md).
''')
    (ROOT / '.gitignore').write_text('''__pycache__/
*.pyc
.venv/
.env
.env.*
kaggle.json
auth.json
credentials.json
*token*
*.csv
*.parquet
*.npy
*.npz
*.pkl
*.joblib
*.zip
*.tgz
*.tar
*.gz
*.h5
*.hdf5
*.sqlite
*.db
*.jpg
*.jpeg
*.png
*.obj
*.xlsx
/downloads/
prepared/
workspaces/
runs/
''')
    (ROOT / '.gitattributes').write_text('* text=auto\n*.jsonl text eol=lf\n*.md text eol=lf\n*.py text eol=lf\n')
    print(json.dumps({'sources': len(sources), 'cases_with_historical_locked_inputs_absent': sum(bool(x['missing_locked_materials']) for x in blockers), 'documentation_created': True}, indent=2))


if __name__ == '__main__':
    main()
