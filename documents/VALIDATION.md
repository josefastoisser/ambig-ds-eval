# Validation

`python3 _release_tools/validate.py` checks the release offline. It runs no builder, makes no network request and calls no model. It writes no files.

| Check | Result |
|---|---|
| Released files exist and map one-to-one to their original paths (`layout.jsonl`) | 2762 / 2762 |
| Primary prompts: `cases.jsonl`, `cases/NNN/prompts/` and each package's `prompt.md` are identical | 150 / 150 |
| Packages with the core grader, adapter, answer cards and prompts | 50 / 50 |
| Python files parse | 678 |
| JavaScript files pass `node --check` | 210 / 210 |
| JSON files parse | 1327 / 1327 |
| Command plans (download, fetch, prepare, run) for every case | 200 / 200 |
| `release.py` helper tests (doctor, fetch, prepare, verify, reconstruct; no network) | 18 / 18 |
| No data payloads, credentials, symlinks, or the old gateway host | no findings |

Two files named `torchmetrics-functional-dice-v1.8.2.browser.py` are text excerpts captured from a web page, not Python modules; the validator lists them and skips them.

## What the validator does not check

- It does not run the builders or the packages. Running them needs the competition data, which this repository does not contain.
- It does not compare rebuilt data with the released data. `release.py verify` compares prompts and recorded row counts only, after a rebuild.
- It does not check that downloaded sources are the versions the paper used. See [DATA_ACCESS.md](DATA_ACCESS.md).

This release validates the **code and prompt export**, not an end-to-end run on reconstructed data. Model runs, source-rule acceptance and container builds were not performed for this release. Thirteen cases also need locked intermediate files that are not distributed (see [PREPARATION_STATUS.md](PREPARATION_STATUS.md)).

## Layout

The public tree uses descriptive folder names (`benchmark/construction`, `benchmark/runner`, `cases`). Builders still expect the original internal folder names; `layout.jsonl` maps each released file back to them, and `release.py prepare` restores that layout in a separate working directory. The one-time assembly scripts that built the layout are not part of the release.
