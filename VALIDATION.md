# Code-only release validation

Validated offline on 2026-12-02T19:41:57.917647+00:00.

| Check | Result |
|---|---|
| Retained logical cases / source competitions | 50 / 42 |
| Primary prompt identity and SHA256 | 150 / 150 match the retained package prompts |
| Packages with core grader/adapter/cards | 50 / 50 |
| Copied-source file hashes and sizes | 2799 / 2799 match their manifest (4 runner files are marked `origin: release_fix`; see PROMPT_PROTOCOL.md) |
| Included construction materials matching original locks | 797 / 797 |
| Python syntax | 710 executable source files parse; two captured browser excerpts recorded separately |
| JavaScript syntax | 212 / 212 pass Node syntax checks |
| JSON syntax | 1496 / 1496 parse at the validation snapshot |
| Download/fetch/preparation/run offline plans | 200 / 200 pass, covering every case |
| `release.py` helper tests (doctor, fetch, prepare, verify, reconstruct; no network) | 18 / 18 pass |
| Instruction conditions | Runner tests check that the three conditions produce the paper text exactly; wrappers match those recorded in the paper runs |
| Data destination guard | Rejects downloads inside the release folder |
| Forbidden data file formats / external symlinks / credential literals | No findings in the checked release files |
| Hugging Face card parsing | DatasetCard parser accepts the local metadata and cases.jsonl split configuration |

`validation_report.json` retains the detailed structural checks. `python3 _release_tools/validate.py` reruns them (add `--write-report` to refresh `validation_report.json`; by default it changes no files) without network requests, model calls or data preparation. `release_manifest.jsonl` records copied-source hashes. `SHA256SUMS` covers the upload's files, excluding itself.

Competition observations, prepared public tables, private held-out answers, images, arrays, archive payloads, model weights, exported predictions and agent execution traces are excluded. JSON review also excluded observation-bearing previews, target/feature records and source transformation matrices. Data-free split identifiers, source-document evidence, rules, schemas, hashes and aggregate construction metadata can remain. New catalogue/manifests are metadata, despite their .jsonl/.tsv suffixes.

Two files named `sources/torchmetrics-functional-dice-v1.8.2.browser.py` are historical browser-captured text excerpts with Python-looking filenames; they are not executable modules. Their original bytes and hashes remain unchanged, and they are explicitly listed separately in the report.

## Limits

This validates the **code/prompt export**, not end-to-end execution on reconstructed data. No downloads, source-rule acceptance, preparation runs, container builds, model calls or uploads were performed. The 13 cases listed in [PREPARATION_STATUS.md](PREPARATION_STATUS.md) additionally require historical locked intermediate material. Other source/screening/raw-input gates also remain in the original builders. Source hashes do not establish present-day access permission or current host availability.

Most files were copied from the verified 50-case snapshot; missing FLARES case-local construction code and non-observational receipts/gate records were additionally copied from the original working tree, with hashes recorded. Existing research files and inventories were not modified; release files are independent copies with no links back to research data.

## Descriptive layout verification

The public tree contains no version-labelled filenames/directories and no research-question directory labels. All 2,799 copied source files match their manifest hashes; four runner files were deliberately changed for the paper-matched instruction conditions and keep their frozen snapshot hash as `source_manifest_sha256`; all 150 primary prompts and 50 package cores pass. The 200 offline download/fetch/preparation/run plans also pass. `layout_mapping_audit.json` verifies a one-to-one restoration map, runner-root discovery for all 50 adapters, and working links in the newly authored documentation. This is read-only mapping verification; an actual full restoration and data rebuild were not executed for this rename.
