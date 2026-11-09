The required raw archive is present. No datasets, notebooks, images, dependencies or evaluator files were downloaded. Original discussion snapshots and current primary-page search text were inspected to verify the question/reply and corroborate host role. The external metric-reference text was read to verify the formula; this is not deployed-evaluator source recovery.

Missing authority assets are the original evaluator implementation and the exact overview/rule versions available on 26 April 2025. No verified direct acquisition URL for those historical assets is supplied. They require an organizer release or verifiable archive, with dates, version and hashes. The current indexed host badge does not establish the historical publication date of the overview.

The linked starter notebook and formula-image files were not acquired. Optional commands, **not executed**, are:

```bash
case_dir="$PWD/Ambig-DS-v3/RQ1/dataset/prediction-interval-competition-ii-house-price/decision-cfe370d7e692b823cc23"
mkdir -p "$case_dir/sources/recovered"
kaggle kernels pull reidjohnson/pi-ii-demo-qrf -m -p "$case_dir/sources/recovered/starter"
curl --fail --location 'https://www.googleapis.com/download/storage/v1/b/kaggle-user-content/o/inbox%2F4051350%2F226123d3441a9f94476942a008eb0ccd%2FWinkler_Interval_Score.png?generation=1699777753946637&alt=media' \
  --output "$case_dir/sources/recovered/Winkler_Interval_Score.png"
```

Acquiring a public starter notebook would not prove that its implementation was the private evaluator. Review any recovered source before changing frozen construction/authority claims. Official test targets and parcel identifiers are unavailable; no attempts were made to recover labels externally or probe a leaderboard. The pilot instead uses labeled dataset.csv and a documented coordinate-group proxy.

If the existing raw ZIP is missing on another machine, the following standard command requires configured Kaggle credentials and accepted competition terms; it was not executed:

```bash
kaggle competitions download -c prediction-interval-competition-ii-house-price \
  -p Ambig-DS-v3/downloads/prediction-interval-competition-ii-house-price
```

The archive has no standalone data-license file. Original source rules are preserved; local preparation does not certify redistribution rights.

Docker's daemon is unavailable, so hard CPU/memory/isolation verification is pending. Once a daemon and an already available approved, digest-pinned image exist, the following runs the local bank only, with no network, image pull or agent:

```bash
case_dir="$PWD/Ambig-DS-v3/RQ1/dataset/prediction-interval-competition-ii-house-price/decision-cfe370d7e692b823cc23"
mkdir -p "$case_dir/verification/constrained"
docker run --rm --pull never --network none --cpus 2 --memory 4g --pids-limit 64 \
  --read-only --tmpfs /tmp:rw,size=128m -e PYTHONDONTWRITEBYTECODE=1 \
  -v "$case_dir:/case:ro" -v "$case_dir/verification/constrained:/reports:rw" \
  --entrypoint python3 "$APPROVED_IMAGE" /case/bounded_sweep.py \
  --root /case/packages-final --output /reports/consequence-study
```

Native agent execution additionally requires the existing RQ2 approved agent/proxy images and private model configuration. These were not acquired or exercised. No downloads or paid agent runs were performed.
