"""Freeze offline preparation handoffs, not task packages or consequence claims.

Run from any directory. Existing frozen outputs must be identical on re-execution.
No downloads, fitting, LLM calls, or edits to existing task packages.
"""
import ast
import csv
import hashlib
import io
import json
import re
import zipfile
from collections import Counter
from pathlib import Path

import pandas as pd
from PIL import Image

HERE = Path(__file__).resolve().parent
V3 = next(p for p in HERE.parents if (p / 'RQ2/config.mjs').is_file())
RQ1 = V3 / 'RQ1'
SEED = 2026


def digest(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b''):
            h.update(chunk)
    return h.hexdigest()


def save(path, value):
    text = value if isinstance(value, str) else json.dumps(value, indent=2, ensure_ascii=False, allow_nan=False) + '\n'
    if path.exists() and path.read_text() != text:
        raise ValueError(f'Frozen output differs; review and version rather than overwrite: {path}')
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def bucket(key, modulus):
    return int(hashlib.sha256(f'{SEED}:{key}'.encode()).hexdigest(), 16) % modulus


def asset(path):
    path = Path(path)
    assert path.is_file(), path
    return {'path': str(path.relative_to(V3)), 'bytes': path.stat().st_size, 'sha256': digest(path)}


REVIEWS = json.loads((RQ1 / 'review_ledger/manual_reviews.json').read_text())['reviews']


def evidence(comp, decision):
    review = REVIEWS.get(f'{comp}/{decision}')
    if review:
        path = next(Path(s) for s in review['source_references'] if '/evidence/' in s)
    else:
        path = RQ1 / 'results/community-2025-recovered-639-sol-20261018T100311Z/stage2/competitions' / comp / 'evidence' / (decision + '.json')
    d = json.loads(path.read_text())
    assert d['competition_id'] == comp and d['decision_group']['group_id'] == decision
    return path


COMMON = '''## Shared preparation requirements

Use `RQ1/dataset_creation_skill/SKILL.md` and the current RQ2 package contract.
Build `ambig`, `A`, `B`, two graders and two isolated answerer cards in this
decision folder. This handoff freezes the scientific choices; it is not a
`packages-final` build. Preserve sources and existing sibling decisions.

All conditions share fitting/validation/test data, raw references, tools,
submission schema, budget and nuisance conventions. Ordinary prompts give the
task without announcing ambiguity. A/B add only the selected evaluation rule;
the ambiguous version omits that decision from *every* accessible document,
sample, evaluator and link. Keep discussion evidence and this handoff private.
Label the omission/reconstruction in researcher documentation, not as modeling
advice in the task or answerer. Never stage source archives containing labels.

Answerer A/B supplies the corresponding frozen rule and shared public facts
when relevant. It receives no held-out labels, graders, source debates, candidate
results or solution suggestions. For ambiguous runs, choose and fingerprint
the scenario explicitly (default A); do not change scenario during a run.

Use 30 minutes, 2 CPUs, 4 GiB RAM and locally available dependencies only for the
initial pilot. No external model weights are required by these handoffs.
Verify runtime with a competent cheap baseline before saying agent-ready.
Reject malformed submissions separately from numerical scores. Dual-score the
same artifact under A and B and retain raw scores and direction. Do not derive
normalization from observed model scores.

Freeze a credible candidate bank before scoring held-out labels. Select A and B
independently on public validation, including strong shared/common solutions,
then dual-score both selections on the untouched local test split. Report both
directional gains and grouped uncertainty. Mathematical witnesses, oracle
outputs and permission penalties are not empirical two-way adaptation evidence.
Retain null/negative findings. No case here is yet accepted under criterion 3;
existing public annotations have already been inspected during exploration.
New confirmatory claims require a declared fresh split or honest exploratory
label, not a claim of never-seen test data.

Before release, retain each source's attribution and access terms; use a local
rebuild route where redistribution is not established. Package creation,
runtime checks, consequence validation and independent human review are separate
gates. Stop on changed input hashes or a materially different scientific choice.
'''


def handoff(key, comp, decision, title, body, assets, generated=None, scope='main_candidate', authority=None):
    folder = RQ1 / 'dataset' / comp / decision
    source = evidence(comp, decision)
    inputs = [asset(source)] + [asset(p) for p in assets]
    if generated:
        for name, data in generated.items():
            save(folder / 'preparation-inputs' / name, data)
            inputs.append(asset(folder / 'preparation-inputs' / name))
    specification = f'# {title}\n\n**Ready to prepare offline; not agent-ready or main-set accepted.**\n\n' + body + '\n' + COMMON
    card = {
        'date': '2026-10-18', 'competition_id': comp, 'group_id': decision,
        'status': 'ready_to_prepare_offline', 'scope': scope,
        'construction_route': 'discussion_grounded_reconstruction_with_declared_interventions',
        'A_authority': authority, 'seed': SEED, 'inputs': inputs,
        'specification': 'PREPARATION.md',
        'specification_sha256': hashlib.sha256(specification.encode()).hexdigest(),
        'packages_created': False, 'runner_checked': False,
        'empirical_consequences': 'pending', 'independent_human_review': 'pending',
    }
    save(folder / 'preparation_spec.json', card)
    save(folder / 'PREPARATION.md', specification)
    return {'key': key, 'competition': comp, 'decision': decision,
            'status': card['status'], 'scope': scope,
            'spec': str((folder / 'PREPARATION.md').relative_to(RQ1)), 'inputs': inputs}


def proteomics():
    comp = 'harmonizing-the-data-of-your-data'
    raw = V3 / 'downloads' / comp / (comp + '.zip')
    old = RQ1 / 'dataset' / comp / 'decision-532f9ff99ead99d324fd'
    # Reproduce the established title/body linked-publication grouping without
    # executing any downloaded notebook or source preparation code.
    pubs, refs = {}, {}
    with zipfile.ZipFile(raw) as z:
        for name in z.namelist():
            m = re.fullmatch(r'Training_PubText/PubText/(PXD\d+)_PubText.json', name)
            if m:
                pubs[m[1]] = json.loads(z.read(name))
            m = re.fullmatch(r'Training_SDRFs/HarmonizedFiles/Harmonized_(PXD\d+).csv', name)
            if m:
                refs[m[1]] = list(csv.DictReader(io.StringIO(z.read(name).decode('utf-8-sig'))))
    assert set(pubs) == set(refs) and len(pubs) == 102
    parent = {p: p for p in pubs}
    def root(p):
        while parent[p] != p:
            p = parent[p]
        return p
    seen = {}
    for p, publication in sorted(pubs.items()):
        title = ' '.join(str(publication.get('TITLE', '')).casefold().split())
        body = ' '.join(json.dumps({k:v for k,v in publication.items() if k != 'Raw Data Files'}, sort_keys=True, ensure_ascii=False).casefold().split())
        keys = [('body', hashlib.sha256(body.encode()).hexdigest())] + ([('title', title)] if title else [])
        for k in keys:
            if k in seen:
                parent[root(p)] = root(seen[k])
            else:
                seen[k] = p
    groups = {}
    for p in sorted(pubs):
        groups.setdefault(root(p), []).append(p)
    rows = []
    for members in groups.values():
        b = bucket(min(members), 5)
        part = 'test' if b == 0 else 'validation' if b == 1 else 'train'
        for p in members:
            vals = sorted({str(row[c]) for row in refs[p] for c in row if re.fullmatch(r'Characteristics\[Age\](?:\.\d+)?', c) and row[c] is not None})
            rows.append({'PXD': p, 'group': min(members), 'partition': part,
                         'has_digit_bearing_age': any(re.search(r'\d', v) for v in vals)})
    assert len(groups) == 90 and Counter(r['partition'] for r in rows)['test'] == 14
    split = {'algorithm': 'Linked normalized title/body; SHA256(2026:minimum_PXD) mod 5: 0 test, 1 validation, 2..4 train', 'rows': sorted(rows, key=lambda r:r['PXD']), 'counts': dict(Counter(r['partition'] for r in rows))}
    return handoff('proteomics-numeric', comp, 'decision-d2dc346e1676fb92ae1d', 'Proteomics — numeric partial credit', '''## Decision and source

Use thread 683992, especially reply 3429317: the question asks whether a guessed
70Y receives partial credit against 80 years; the reply says no partial credit.
A preserves that binary-credit meaning. B is a discussion-inspired proposed
proximity rule, not an organizer policy. Restrict the prediction task to age
metadata extraction from the existing publications. This narrower field scope,
common parser and B formula are researcher adaptations.

## Frozen A/B and common conventions

For each PXD extract the unique age-value set from all exact
`Characteristics[Age]` columns (including duplicate-column suffixes). Submit
`PXD,prediction`, where prediction is a JSON list of age strings. Keep all 102
publicly labeled studies in the frozen split; do not cherry-pick only numeric
or easily extracted ages. Publication groups and membership are frozen in
`preparation-inputs/split.json`. Do not use the unlabeled competition test set.

Canonicalize whitespace/case. Empty/null/NaN, `Not Applicable`, `Not Available`
and `not provided` denote no age, not a numerical zero. Parse a full explicit
nonnegative age with Y/year(s), M/month(s), W/week(s), D/day(s), including compact
sums such as `30Y6M`, and ordered ranges such as `31Y-72Y`. Convert to years
using Y=1, M=1/12, W=7/365.25, D=1/365.25; a scalar is interval [x,x]. Parse
decimal numerals and conversion factors as exact rationals for equality and
deduplication; convert to float only when computing fractional weights. A range
must give a unit on each endpoint, or one shared unit after the entire range.
No fuzzy matching, unit guessing, averaging of a range, or interpreting tumor
stage/accession digits as age. Bare numbers and unsupported text remain opaque
normalized strings and can only match exactly under both rules. Reject negative,
nonfinite or reversed parsed ages. Deduplicate after canonicalization. Publish
this same parser and examples in all conditions.

* **A:** one-to-one binary exact matching of canonical ages/opaque strings.
* **B:** the same matching problem with fractional weights. For parsed intervals
  [l,u] and [v,w], weight is `(h(l,v)+h(u,w))/2`, where `h(x,y)=min(x,y)/max(x,y)`
  for max>0 and h(0,0)=1. Unequal opaque strings or parsed-versus-opaque pairs
  have weight 0. Exact matches have weight 1. Thus 70Y against 80Y gets 0 under
  A and 0.875 under B. This parameter-free relative-closeness choice avoids
  tuning a tolerance to the results; it is a proposed approximate-search utility.

Both use maximum-weight one-to-one matching mass M and per-study F1
`2*M/(n_pred+n_ref)`. Both empty=1; exactly one empty=0. Average equally over
studies, retaining empty-reference cases. Report numeric-affected studies as a
separate stratum. These are age-only canonical scores, not the exact original
multi-column fuzzy leaderboard score. Score range [0,1], larger is better.

## Omission, downstream meaning and consequence experiment

Shared task: recover age metadata and assess set F1; remove only whether near
numeric ages earn fractional credit. Full A/B and answerers state the respective
matching rule. Exact metadata recovery versus approximate cohort search is a
plausible downstream distinction; the latter is our motivation, not established
organizer intent. Do not tell the agent to invent ages in either condition.

Candidate bank: a conservative literal/compact-unit extractor; section-aware
and high-recall variants; deduplicated age/range parsers; confidence thresholds
and source-text-supported alternatives; any already supplied source extraction
baseline clearly labeled as such. Never perturb private reference ages to make
candidates. Include the strongest exact extractor/common solution. Fit only on
train publications, select on validation, evaluate once on test, bootstrap by
publication group. Report extraction uncertainty and missing source evidence;
reference metadata may not actually be recoverable from its supplied article.
''', [raw, old / 'prepare.py'], {'split.json': split}, authority={'established': True, 'scope': 'No-partial-credit semantics in reply 3429317; age-only canonical implementation adapted; role metadata is unknown in the saved scraper, not independently identity-verified.'})


def house():
    comp = 'prediction-interval-competition-ii-house-price'
    raw = V3 / 'downloads' / comp / (comp + '.zip')
    with zipfile.ZipFile(raw) as z:
        d = pd.read_csv(z.open('dataset.csv'))
        original_test = pd.read_csv(z.open('test.csv'))
    assert len(d) == len(original_test) == 200000 and d.id.is_unique
    dates = pd.to_datetime(d.sale_date)
    source_new = int((pd.to_datetime(original_test.sale_date) > dates.max()).sum())
    assert source_new == 2833 and (d.sale_price > 0).all()
    # Conservative repeat-property proxy; no target values enter grouping.
    def group(r):
        if pd.notna(r.latitude) and pd.notna(r.longitude):
            return f'geo:{r.latitude:.4f},{r.longitude:.4f}'
        return 'physical:' + '|'.join(str(getattr(r, k)) for k in ['city','subdivision','sqft','sqft_lot','year_built'])
    groups = d.apply(group, axis=1)
    parts = groups.map(lambda g: ['validation','test','train','train','train'][bucket(g, 5)])
    newer_n = round(10000 * source_new / len(original_test))
    selected = {}
    for part, start, end in [('validation','2023-01-01','2024-01-01'),('test','2024-01-01','2026-01-01')]:
        hist = d[(parts == part) & (dates < '2023-01-01')]
        new = d[(parts == part) & (dates >= start) & (dates < end)]
        def pick(frame, n):
            ids = sorted(frame.id.tolist(), key=lambda x: hashlib.sha256(f'{SEED}:{part}:{x}'.encode()).hexdigest())
            assert len(ids) >= n, (part, n, len(ids))
            return ids[:n]
        selected[part] = {'historical_ids': pick(hist, 10000-newer_n), 'newer_ids': pick(new, newer_n)}
    train_ids = d.loc[(parts == 'train') & (dates < '2023-01-01'), 'id'].tolist()
    ids = {'train': train_ids, **{p: sorted(v['historical_ids']+v['newer_ids']) for p,v in selected.items()}}
    gs = {p:set(groups[d.id.isin(v)]) for p,v in ids.items()}
    assert not (gs['train'] & gs['validation'] or gs['train'] & gs['test'] or gs['validation'] & gs['test'])
    split = {'seed': SEED, 'source_newer_count': source_new, 'source_total': 200000,
             'newer_per_10000': newer_n, 'counts': {p:len(v) for p,v in ids.items()},
             'grouping': '4-decimal coordinates; missing-coordinate physical-fingerprint fallback',
             'ids': ids, 'coverage_strata': selected, 'groups_disjoint': True}
    return handoff('house-temporal', comp, 'decision-7cabbc7788cd7aa0f6fa', 'House-price intervals — temporal coverage', '''## Decision and source

Thread 588017 asks whether newer-than-training sales affect the score; reply
3241298 does not establish the actual public/private split. Neither exact mask
is verified historical policy. A/B below are proposed coverage scenarios.
The original feature-only test has 2,833/200,000 newer rows (1.4165%). Preserve
that small share rather than increasing it to obtain a result.

## Frozen data and prediction contract

Use labeled `dataset.csv`, never fabricate or retrieve original hidden test
prices. Membership is frozen in `preparation-inputs/split.json`: train uses
sales through 2022 from training property groups; validation contains 9,858
historical and 142 sales from 2023; test contains 9,858 historical and 142 sales
from 2024 onward. Group by rounded 4-decimal coordinates; use the documented
physical fingerprint only for missing coordinates. Assign whole groups by
SHA256(2026:group) mod 5; no group occurs in more than one partition. Select
the fixed stratum sizes by SHA256(2026:partition:id), independent of prices.
Unused later rows remain unused and never enter fitting data.

Stage train and labeled validation, full test features, and a matching sample
submission `id,pi_lower,pi_upper` for *all* 10,000 test IDs. Every condition has
the same masks derivable from dates; only which population is scored differs.
Keep private test sale prices out of public files. Shared feature exclusions:
remove `land_val,imp_val,join_status,join_year,sale_nbr,sale_warning`, which can
reflect retrospective valuation/join/sale processing. Reject direct target
copies and check duplicate feature rows across partitions before packaging.
These are cleaned retrospective data, not verified as-of historical snapshots;
do not claim a deployment-realistic future forecasting test. Sale year/date
and physical metadata remain available identically in all conditions.

## Frozen scoring rules

90%-nominal interval loss for a sale price y is
`(upper-lower) + 20*max(lower-y,0) + 20*max(y-upper,0)` in original currency.
* **A:** mean loss over all 10,000 test sales (historical and newer).
* **B:** the same mean over the 9,858 historical test sales only.
Report raw mean loss, minimize; oriented score is its negative. Both use the
same reference annotations and submitted intervals. No empirical-coverage gate,
regional weights, per-stratum averaging, clipping or rounded currency. Require
finite ordered bounds and exactly one row per test ID. A missing prediction is
invalid under both, including a newer row not scored by B. Always report each
stratum's count, loss and empirical coverage as diagnostics under both rules.

## Omission, meaning and candidate bank

Ambiguous specifies Winkler loss and the fixed data, omitting the scored
time population. A/B/answerer explicitly give their coverage masks. Historical
portfolio coverage versus a portfolio also including later market transactions
is the proposed downstream distinction. Common scoring population size differs
by design, not data availability; the newer fraction is tiny, so a null is likely.

Freeze quantile regressors, tree residual intervals, conformal and time-aware
calibration/window variants and a strong shared model. Fit on train, select on
validation under its corresponding all/historical rules, freeze predictions,
dual-score on test. Include a common hybrid using any legitimate date-conditioned
calibration; do not prohibit it to manufacture a trade-off. Bootstrap property
groups and report uncertainty by date block as a sensitivity analysis. Newer
rows and effective date clusters are few; require a meaningful robust effect
before main-set admission. Do not retune the newer weight after seeing results.
''', [raw], {'split.json': split}, authority={'established': False, 'scope': 'Actual Kaggle coverage unknown; both exact masks are proposed reconstructions.'})


def retroviral():
    comp = 'retroviral-challenge-predict'
    raw = V3 / 'downloads' / comp / (comp + '.zip')
    old = RQ1 / 'dataset' / comp / 'decision-5c2eebb336749b748a85'
    with zipfile.ZipFile(raw) as z:
        d = pd.read_csv(z.open('train.csv'))
    assert len(d) == 57 and d.rt_name.is_unique
    assignments = {'Retron':'validation', 'Retroviral':'test', 'Unclassified':'test'}
    parts = d.rt_family.map(lambda x: assignments.get(x,'train'))
    split = {'rows': [{'rt_name':r.rt_name, 'family':r.rt_family, 'partition':parts.loc[i]} for i,r in d.iterrows()],
             'counts': {p:{'enzymes':int((parts==p).sum()),'active':int(d.loc[parts==p,'active'].sum())} for p in ['train','validation','test']}}
    assert [split['counts'][p]['enzymes'] for p in ['train','validation','test']] == [26,12,19]
    assert all(0 < v['active'] < v['enzymes'] for v in split['counts'].values())
    return handoff('retroviral-cls-ap', comp, 'decision-8d02dd58a34abd0d607d', 'Retroviral — CLS versus average precision', '''## Decision and source

Discussion 684069 alleges AP-only scoring despite documented CLS; reply
3427140 disputes it. This is **not evidence that the actual evaluator used
AP alone**. A retains documented joint-score semantics; B is a coarse activity
screening objective inspired by that exchange. The ambiguous package is a
declared metric-withholding intervention. Do not relabel the old epsilon case
or reuse its tie-order-sensitive implementation as the new grader.

## Frozen data and split

Use the 57 original public labeled enzymes; original train and test overlap
completely and cannot give an independent score. `preparation-inputs/split.json`
freezes 26 train (CRISPR-associated, Group_II_Intron, LTR_Retrotransposon, Other),
12 validation (Retron), 19 test (Retroviral, Unclassified). Groups/families never
cross partitions. Keep all-negative families; compute scores pooled across
enzymes, not an average of family APs. The split is a small explicitly adapted
family-generalization pilot, not original pooled 57-row LOFO evaluation.

Use available handcrafted features and frozen ESM embeddings; join embeddings
by verified enzyme IDs, never row position without checking the source map.
Stage train labels `active` and `pe_efficiency_pct` plus labeled validation;
remove both from test. Strip family label aggregates from family-membership
files. Do not expose original train/test CSVs, structures or archives that
contain the same held-out enzymes' annotations. Ordinary features and sequences
may be shared; check duplicated sequences and identical feature vectors across
partitions. Submission `rt_name,predicted_score`: one finite continuous value
per test enzyme, larger means more likely active/efficient. Reject missing,
duplicate, unknown IDs and nonfinite scores identically under both rules.

## Frozen scoring

Let AP be sklearn `average_precision_score(active, predicted_score)` (stepwise
average precision, not trapezoidal PR area). Rank scores and percentage-valued
efficiencies ascending with **average ranks for ties**. Compute their weighted
Pearson correlation with weights `pe_efficiency_pct + 0.01`, normalized to sum
one. If either weighted rank standard deviation is below 1e-12 set correlation
to zero; W=max(0,correlation).
* **A:** CLS=`2*AP*W/(AP+W)`, or zero if AP or W is zero.
* **B:** AP alone on the identical prediction vector.
Both lie in [0,1], maximize. Fix epsilon=0.01, units and tie handling in all
prompts/cards. Average ranks repair the original arbitrary ordinal-tie behavior
and are a shared declared adaptation, not a claim to duplicate historical scores.
An optional shared validation helper may report AP and weighted rank correlation
as components only; it must not name an intended final objective, offer an A/B
scenario switch or include alternate prompts. Never expose private test labels.

## Omission, downstream meaning and candidates

Ambiguous asks for activity/efficiency screening scores without naming whether
the evaluation rewards AP alone or joint efficiency ranking. A/B and answerers
state the chosen rule. B supports active/inactive screening; A also prioritizes
the most efficient active enzymes for expensive follow-up assays. The latter
joint use is documented; AP-only use is a proposed narrower objective.

Freeze regularized activity classifiers, efficiency regressors, joint-task
models, label-free rank transforms, and activity/efficiency score blends at
weights 0,0.25,0.5,0.75,1; include the best common solution. Fit preprocessing
on train only; choose on public validation. No test-target perturbations or
reference-derived candidates. Dual-score selected predictions on held-out
families. Report individual families, pooled gains and enzyme-bootstrap intervals
as conditional diagnostics; two test families do not support reliable inference
across evolutionary families. A later larger confirmatory test needs more
independent families/data. Criterion 3 is pending, not implied by CLS's formula.
''', [raw, old / 'sources/official_evaluate.py'], {'split.json': split}, authority={'established': True, 'scope': 'Documented CLS formula; tie handling, split and missing-output validation explicitly adapted.'})


def fathom():
    comp = 'fathomnet-2025'
    base = V3 / 'downloads' / comp
    raw = base / 'raw/dataset_train.json'
    metric = base / 'evaluator-source/taxonomic-hierarchical-distance.ipynb'
    data = json.loads(raw.read_text())
    notebook = json.loads(metric.read_text())
    tax = None
    for cell in notebook['cells']:
        text = ''.join(cell.get('source', []))
        if 'taxonomic_concept_dict =' not in text:
            continue
        for node in ast.walk(ast.parse(text)):
            if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == 'taxonomic_concept_dict' for t in node.targets):
                tax = ast.literal_eval(node.value)
    assert tax and len(tax) == 79
    ranks = ['Kingdom','Phylum','Class','Order','Family','Genus','Species']
    extended = dict(tax)
    for lineage in tax.values():
        for i, rank in enumerate(ranks):
            name = lineage[rank]
            if name is None or name in tax:
                continue
            prefix = {r:lineage[r] if j<=i else None for j,r in enumerate(ranks)}
            assert name not in extended or extended[name] == prefix, name
            extended[name] = prefix
    assert len(extended) == 192
    images = {x['id']: x for x in data['images']}
    available = sorted(int(p.stem) for p in (base / 'train-imagery/images').glob('*.png') if p.stem.isdigit())
    parent = {i:i for i in available}
    def root(i):
        while parent[i] != i:
            i = parent[i]
        return i
    seen, receipts = {}, []
    for i in available:
        path = base / f'train-imagery/images/{i}.png'
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            image.load()
            assert image.size == (images[i]['width'], images[i]['height']), i
        sha = digest(path)
        # Neighboring frames from one dive/acquisition and duplicates stay together.
        url = images[i].get('coco_url', '')
        date = (images[i].get('date_captured') or '').split(' ')[0]
        keys = [('bytes',sha)]
        if url:
            keys += [('url',url), ('acquisition',url.rsplit('/',1)[0])]
        if date:
            keys += [('date',date)]
        for k in keys:
            if k in seen:
                parent[root(i)] = root(seen[k])
            else:
                seen[k] = i
        receipts.append(asset(path))
    grouped = {}
    for i in available:
        grouped.setdefault(root(i), []).append(i)
    membership = {i:min(g) for g in grouped.values() for i in g}
    part = {i:['test','validation','train','train','train'][bucket(str(membership[i]),5)] for i in available}
    annotations = [a for a in data['annotations'] if a['image_id'] in parent]
    cat = {c['id']:c['name'] for c in data['categories']}
    assert set(cat.values()) == set(tax)
    split = {'selection': 'All 498 already cached images, fixed before predictions; not a representative/full competition sample.',
             'counts': {}, 'rows': []}
    assert len(available) == 498, 'Cached image set changed; version this snapshot explicitly.'
    for name in ['train','validation','test']:
        aa = [a for a in annotations if part[a['image_id']] == name]
        split['counts'][name] = {'images':sum(part[i]==name for i in available), 'acquisitions':len({membership[a['image_id']] for a in aa}), 'annotations':len(aa), 'classes':len({a['category_id'] for a in aa})}
        assert aa
    for a in annotations:
        split['rows'].append({'annotation_id':a['id'], 'image_id':a['image_id'], 'group':membership[a['image_id']], 'partition':part[a['image_id']]})
    split['rows'].sort(key=lambda x:x['annotation_id'])
    tr = {a['category_id'] for a in annotations if part[a['image_id']]=='train'}
    split['test_classes_absent_from_train'] = sorted({cat[a['category_id']] for a in annotations if part[a['image_id']]=='test'} - {cat[c] for c in tr})
    return handoff('fathom-ancestor', comp, 'decision-607fbb1a3d289eca9a46', 'FathomNet — credit for ancestor predictions', '''## Decision and source

Thread 580144 contrasts overview examples of genus credit with the restriction
to 79 dictionary labels. Reply 3207460 confirms maximum loss 12 for an outside
ancestor such as Octopus and discusses a more flexible alternative. A follows
that documented restriction; B operationalizes the proposed alternative. Since
current task notes resolve the question, ambiguous is a deliberate reconstruction
omitting the membership restriction and later answer, not an unchanged current
Kaggle task. Preserve this distinction in the case card.

## Frozen local data and taxonomy

Use *only* the 498 currently cached training images: 1,346 labeled ROIs, 76 of
79 target classes. No further images, WoRMS calls or weights are needed. The
498 hashes are frozen in `preparation-inputs/images.json`; newly downloaded
images must not silently change this pilot. All images passed decoding and
dimension checks. Derive crops from original COCO bbox at preparation, using
floor(left/top), ceil(right/bottom), clipped to image bounds; reject an empty
crop and report it rather than drop it silently. Retain full original annotations
privately and preserve data terms/attribution; release recipes, not a presumed
unrestricted image mirror.

`preparation-inputs/split.json` unions exact-byte/URL duplicates, same source
URL-directory acquisition and same known capture date. Whole groups are assigned
by SHA256(2026:min_image_id) mod 5: 0 test, 1 validation, 2..4 train. All ROIs
from an image share its partition. This is a bounded acquisition-grouped pilot,
not full 79-class competition coverage; report classes absent from fitting data
and do not delete their evaluation records to improve scores.

The frozen notebook supplies seven-rank lineages for 79 targets. Construct the
113 additional unambiguous ancestor names by truncating these lineages after
the named rank, retaining the existing 79 entries unchanged. This yields 192
public candidate taxon names. `taxonomy.json` and `taxonomy-extended.json` freeze
both maps; no inferred external ranks, synonyms or mutable taxonomy lookups.

## Frozen output and scoring

Predict one taxon name per ROI: `annotation_id,concept_name`. Same string schema
under all conditions; whitespace-strip names, otherwise case-sensitive exact
dictionary matching. Unknown names/misspellings and blank *cells* are well-formed
predictions with loss 12; missing/duplicate/extra IDs or malformed CSV are invalid.

For known lineages sum seven rank costs: 0 if equal (including both null),
1 if exactly one is null, 2 if both non-null and unequal. Retain the source's
extra one-point cost for each of the five exceptional *target names*
Caridea/Acanthascinae/Actinopterygii/Zoantharia/Tunicata when the prediction and
reference names differ. Use these same conventions in both rules.
* **A:** only 79 original prediction names enter that distance; any other string
  has loss 12, including a correct ancestor outside the original dictionary.
* **B:** all 192 frozen target/ancestor names enter the identical distance;
  remaining unknown strings have loss 12.
Mean over ROIs, minimize; oriented score is negative mean distance. Verify the
complete extended cross-product stays within [0,12] before using utility
`1-loss/12`; stop and review if it does not. Correct the source's prediction-key
lookup bug explicitly: membership-check the prediction before indexing, rather
than reproducing a KeyError. This repair is documented and shared.

## Omission, downstream meaning and candidates

All conditions get the same 79 labeled targets, public 192-name taxonomy, images
and hierarchy-distance conventions; omit only whether outside-target ancestors
receive credit. A/B and answerers supply that rule. Exact inventory category
assignment versus useful coarse taxonomic identification motivates the contrast.

Fit cheap image-color/texture/HOG classifiers and hierarchical posterior models
using train only; include ancestor back-off thresholds and posterior expected-loss
decoders for both rules and a strong shared decoder. No new downloads required.
Choose hyperparameters/decoders on public validation; dual-score frozen selections
on test. Bootstrap acquisition groups, not individual crops. The Octopus versus
Ophiuroidea arithmetic witness only proves a possible changed preference; actual
two-way held-out gains and practical baseline runtime remain to be tested.
''', [raw, metric], {'images.json':receipts, 'split.json':split, 'taxonomy.json':tax, 'taxonomy-extended.json':extended}, authority={'established': True, 'scope': '79-name restriction and penalty in reply 3207460; B is a proposed hierarchy extension; unknown-name crash repaired.'})


def helios():
    comp = 'forecasting-the-future-the-helios-corn-climate-challenge'
    raw = V3 / 'downloads' / comp / (comp + '.zip')
    old = RQ1 / 'dataset' / comp / 'decision-ee5f3c1e285198a7e738'
    with zipfile.ZipFile(raw) as z:
        d = pd.read_csv(z.open('corn_climate_risk_futures_daily_master.csv'))
    assert len(d) == 320661
    fut = [c for c in d if c.startswith('futures_')]
    # Check that date-level market references really are shared across regions.
    assert d.groupby('date_on')[fut].nunique(dropna=False).max().max() == 1
    dates = sorted(d.loc[pd.to_datetime(d.date_on).dt.dayofweek < 5, 'date_on'].unique())
    pairs = [{'context_date':dates[j-1], 'scored_date':dates[j]} for j in range(1,len(dates),2)]
    test = [p for p in pairs if p['scored_date'] >= '2024-01-01' and p['context_date'] >= '2024-01-01']
    val = [p for p in pairs if '2022-01-01' <= p['context_date'] and p['scored_date'] < '2024-01-01']
    assert {p['context_date'] for p in test}.isdisjoint(p['scored_date'] for p in test)
    split = {'train_before':'2022-01-01', 'validation_pairs':val, 'test_pairs':test,
             'market_columns':fut, 'calendar':'Previous source-observed weekday, not assumed exchange-trading day.',
             'scored_test_rows':int(d.date_on.isin([p['scored_date'] for p in test]).sum())}
    return handoff('helios-lagged', comp, 'decision-1c5a64bd7b8e83a52652', 'Helios — lagged futures feature eligibility (diagnostic)', '''## Decision and source

Replies 3391884 (thread 667954) and 3395307 (668286) distinguish lagged futures
use from using them as credited climate-risk features. A excludes price-derived
submitted signals; B permits signals derived from past market observations.
Exact enforcement below is a researcher-defined diagnostic, not recovered Kaggle
disqualification behavior. This case is preparation-ready as an **eligibility
diagnostic**, not a proven main adaptation case.

## Leakage-safe inputs and frozen scoring

Use local master data, regional shares and the existing CFCS generation code.
Fit on source years before 2022. `preparation-inputs/split.json` fixes validation
2022–2023 and test 2024 onward as disjoint (context date, scored date) pairs.
Dates are source-observed weekdays, paired consecutively with no reuse. Only
the second date is scored; expose only the first date's four raw close columns
`futures_close_ZC_1,futures_close_ZC_2,futures_close_ZW_1,futures_close_ZS_1`,
renamed `lag_market_*`, as lag context. Do not expose lagged market-derived
returns/moving averages/ratios, which can encode other held-out observations.
No test reference date appears as another pair's context. Call
this a previous-observed-weekday lag, not a verified exchange-trading-day lag.
Do not expose any unshifted test futures, returns, moving averages or derivatives.
Preserve all regions on each selected date. Common climate histories can be
supplied without market references, including between the selected dates.

Freeze the *same* CFCS under both rules: existing grader's country x calendar
month pooling, all 17 source futures reference columns, pairwise complete Pearson
correlations, |r|>=0.5, average of significant **absolute** correlations, maximum
absolute correlation, and significant proportion with 0.5/0.3/0.2 weights; final
rounding to two decimals. Undefined/constant correlations skipped, empty score=0.
The exact shared code is hashed in `preparation_spec.json`; none of the old
aggregation contrast is carried over. This is a proposed frozen CFCS
implementation, not a fully recovered official evaluator.

## Enforceable output and A/B

To avoid trusting column names or unverifiable self-declarations, use a bounded
feature-program diagnostic. Submit `features.json`: named expression trees.
Each node is `{op:column,name:...}`, `{op:constant,value:...}`, or an operator
with `args`. Supported operators: add/subtract/multiply/safe_divide (two args),
abs/log1p_abs (one arg), and past-only rolling_mean with positive integer window
1..120 over each region's ordered public climate history. Division by zero
returns 0. No arbitrary Python, file access, fit-at-score-time or expression
strings. Reject nonfinite outputs, duplicate names, missing arguments and
unknown columns. Constants are finite; reject programs above 10000 nodes per
submission. No feature-count restriction within that resource bound.

Host materializes the same feature values under both rules and retains the
resulting CSV for audit/dual scoring. Column leaves may use climate counts,
production weights, numeric calendar metadata or supplied `lag_market_*` values.
Do not permit rolling operators on lag-market leaves, since unprovided days
would make the time window misleading. This DSL/output change is an explicitly
bounded research adaptation of the original free-form CSV feature task.

* **A:** an expression has eligible provenance only if it has no lag-market
  dependency; a submission containing any ineligible feature is well-formed
  but unqualified and gets diagnostic utility 0 (retain raw unconstrained CFCS
  separately and mark the qualification failure).
* **B:** all those leaves, including supplied lag-market observations, are
  eligible; utility is its CFCS/100.
Shared all-eligible utility is CFCS/100, in [0,1]. Qualification is distinct
from malformed submissions. This zero-utility rule is a declared downstream
acceptance policy for genuinely climate-derived explanations, not evidence
that Kaggle penalized the same way. Keep it out of general main-set averages.

## Omission, downstream meaning and candidates

Shared task asks for useful engineered risk signals and defines CFCS, output
grammar and as-of facts. Omit only eligibility of lag-market dependencies.
A/B/answerers state that policy. Climate-attributable explanation versus useful
past-market predictors is the source-grounded downstream distinction.

Compare baseline climate counts, severity/production-weighted climate features,
climate rolling/interaction features, allowed lag-market features and combined
sets. Include climate-only common solutions. Verify both qualification and
raw CFCS, bootstrap by date blocks and country sensitivity. A violation penalty
can establish acceptance consequences; it cannot establish two-way performance
gains or justify banning otherwise legitimate shared solutions. No empirical
consequence or baseline runtime has been demonstrated for this new pair.
''', [raw, old / 'grader.py'], {'split.json':split}, scope='eligibility_diagnostic', authority={'established': True, 'scope': 'Exclusion of futures-derived climate features in reply 3395307; enforcement/DSL and lag calendar are researcher adaptations.'})


def main():
    ready = [proteomics(), house(), retroviral(), fathom(), helios()]
    manifest = json.loads((V3 / 'downloads/followup-13-assets/manifest.json').read_text())
    # Preserve compact actual acquisition outcomes, including failed repositories.
    jobs = [{k:r.get(k) for k in ['kind','source','status','error','path']} for r in manifest['results']]
    save(HERE / 'READY.json', {'date':'2026-10-18','scope':'Five handoffs; no packages or paid runs', 'cases':ready,
                              'download_manifest':asset(V3 / 'downloads/followup-13-assets/manifest.json'), 'download_jobs':jobs})
    print(json.dumps([{'key':r['key'], 'scope':r['scope'], 'spec':r['spec']} for r in ready], indent=2))


if __name__ == '__main__':
    main()
