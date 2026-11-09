All required TRAIN_NEW data are present in the existing ZIP. The following linked authority assets are absent and were not fetched, following the user's no-download instruction. The chosen common binary-F1 convention is explicitly researcher selected; a library scoring oracle does not establish Kaggle's deployed implementation.

The original Tutorials & Resources page links Workshop 3's notebook. The original March 28 discussion embeds a code image. Neither content nor authorship has been verified here. These optional acquisition commands are **not executed**:

```bash
case_dir="$PWD/Ambig-DS-v3/RQ1/dataset/widsdatathon2025/decision-fba72f551270ea6611b5"
mkdir -p "$case_dir/sources/recovered"
curl --fail --location 'https://drive.google.com/uc?export=download&id=1texL3JnRdTHyevP3_GzousIFKjTj0LmY' \
  --output "$case_dir/sources/recovered/workshop3.ipynb"
python3 -m json.tool "$case_dir/sources/recovered/workshop3.ipynb" > /dev/null
curl --fail --location 'https://www.googleapis.com/download/storage/v1/b/kaggle-forum-message-attachments/o/inbox%2F16303884%2Fa585c4b286e6a20baa73c85c25c35e2c%2Fcode.png?generation=1743135573824946&alt=media' \
  --output "$case_dir/sources/recovered/march28-code.png"
shasum -a 256 "$case_dir/sources/recovered/"*
```

A Drive response may require authentication or contain a login page. Review the actual notebook, version/date, provenance and role before changing any official-authority claim. A workshop or participant function alone is not proof of the deployed evaluator. No verified download URL is supplied for that evaluator, historical Evaluation-page revisions or role attestations; these need an organizer release or verifiable archive. Official held-out Kaggle labels/mask are absent, so the local pilot uses public TRAIN_NEW labels instead.

On a machine missing the raw archive, this standard Kaggle acquisition command requires accepted terms and configured credentials; it was not run here:

```bash
kaggle competitions download -c widsdatathon2025 -p Ambig-DS-v3/downloads/widsdatathon2025
```

Newly acquired assets may differ from frozen hashes and must be reviewed rather than silently replacing this case's inputs. Do not redistribute participant files.

The Docker daemon is unavailable in this workspace, so hard resource/isolation verification is pending. Once a daemon and an already available approved, digest-pinned image exist, this command runs the baseline only under hard CPU/memory limits, with no network, image pull or agent:

```bash
case_dir="$PWD/Ambig-DS-v3/RQ1/dataset/widsdatathon2025/decision-fba72f551270ea6611b5"
mkdir -p "$case_dir/verification/constrained"
docker run --rm --pull never --network none --cpus 2 --memory 4g --pids-limit 64 \
  --read-only --tmpfs /tmp:rw,size=128m -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$case_dir:/case:ro" -v "$case_dir/verification/constrained:/reports:rw" \
  --entrypoint python3 "$APPROVED_IMAGE" /case/bounded_sweep.py \
  --root /case/packages-final --output /reports/consequence-study
```

The copied host watchdog records its own platform/library versions. Native agent execution additionally requires the existing RQ2 approved images, private model configuration and API access. None were acquired or exercised here. No missing scientific asset is being disguised as a completed authority or hard-resource check.
