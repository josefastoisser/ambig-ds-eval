# Public layout and original source paths

The public repository uses `benchmark/construction` for task construction and `benchmark/runner` for agent execution. Task templates live under `construction/tasks`; source metadata and screening evidence are separated into descriptive directories. Internal dataset-version tokens have been removed from public filenames and directories, including nested historical package folders.

Scientific source files, prompt text, graders, locks and captured source documents keep their original bytes. Some code and historical documents therefore retain old internal identifiers. Changing those identifiers inside source files would alter the evidence hashes and require a separate scientific-code migration.

Each `release_manifest.jsonl` entry contains the public `path`, the original `restoration_path`, the expected SHA256, and its size. `release.py prepare --execute` verifies and copies the manifest's files into an external working directory at their original paths before invoking the original builder. `cases.jsonl` records both the public preparation path and the original working path. This keeps source checks and adapter discovery compatible without adding legacy-named directories to the upload.

Do not execute the preserved package adapters directly against the data-free public templates. First download source inputs and prepare an external working package as described in RECONSTRUCTION.md. The previously documented historical-material prerequisites remain unchanged.

`_release_tools/validate.py` checks the public layout and source hashes. `_release_tools/provenance/` contains the earlier workspace assembly scripts for provenance; they are not consumer entry points.
