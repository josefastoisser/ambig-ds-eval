All files required for the local TRAIN_NEW packages and local model sweep are
present. No missing assets were downloaded. The original Kaggle evaluator,
dated historical Evaluation page, workshop notebook, code images and verified
reply-author roles remain unavailable or uninspected. These limit authority and
historical claims, rather than the executability of the proposed local rules.

The official [Workshop 3 page](https://www.widsworldwide.org/get-inspired/video/wids-2025-global-datathon-workshop-3-building-evaluating-a-machine-learning-model/)
was inspected on 17 October 2026. It is dated 5 February 2025 and links learning
materials; its readable body does not define the complete scoring formula.
The notebook URL below is also preserved in the original Kaggle Tutorials &
Resources evidence. The notebook itself was not inspected.

Optional acquisition commands, **not executed**. Run from this case folder only
after deciding to acquire the sources. A Drive response may require sign-in;
check that the result is a notebook rather than a login page. Acquiring a
notebook does not establish that its function was Kaggle's deployed evaluator.

```bash
mkdir -p sources/recovered
curl --fail --location 'https://drive.google.com/uc?export=download&id=1texL3JnRdTHyevP3_GzousIFKjTj0LmY' --output sources/recovered/workshop3.ipynb
python3 -m json.tool sources/recovered/workshop3.ipynb > /dev/null
curl --fail --location 'https://www.googleapis.com/download/storage/v1/b/kaggle-forum-message-attachments/o/inbox%2F16303884%2Fa585c4b286e6a20baa73c85c25c35e2c%2Fcode.png?generation=1743135573824946&alt=media' --output sources/recovered/thread568480-20250328-code.png
curl --fail --location 'https://www.googleapis.com/download/storage/v1/b/kaggle-forum-message-attachments/o/inbox%2F16303884%2Fc8ff103fedb8d9f179a08c21fa2471d4%2Fcode.png?generation=1739522192738047&alt=media' --output sources/recovered/thread562937-20250214-code.png
shasum -a 256 sources/recovered/*
```

The image URLs come from the frozen discussion HTML. Neither image was opened;
their contents and authorship are unverified. The March 24 text code in the
original evidence has missing tokens and cannot be used as executable evidence.

No verified download URL exists in the supplied evidence for the deployed
evaluator, a dated March 16 page revision or organizer-role attestations.
Obtain an organizer release or a verifiable archived source, retaining its date,
version, URL and hash. Do not infer those facts from a participant notebook.

The raw archive is already present at
`Ambig-DS-v3/downloads/widsdatathon2025/widsdatathon2025.zip`. If recreating the
workspace elsewhere, the following standard Kaggle command requires accepted
competition terms and configured credentials; it was not run here:

```bash
kaggle competitions download -c widsdatathon2025 -p Ambig-DS-v3/downloads/widsdatathon2025
```

Record and review new sources before revising `sources.json`, the construction
lock or authority claims. Keep this study's frozen outputs and negative gain.
