"""Read-only re-verification of the frozen, already prepared row-weight pilot."""
import csv
import hashlib
import itertools
import json
import math
from pathlib import Path
import sys
import zipfile
from collections import Counter, defaultdict

sys.dont_write_bytecode = True
AUDIT = Path(__file__).resolve().parent
PAIR = AUDIT.parent.parent
ROOT = PAIR / 'packages-final'
sys.path.insert(0, str(PAIR))
from grader import evaluate
from metric_core import aggregate, losses

def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def load(p): return json.loads(p.read_text())
def rows(p):
    with p.open(encoding='utf-8', newline='') as f: return list(csv.DictReader(f))
def save(name, x): (AUDIT / name).write_text(json.dumps(x, indent=2, ensure_ascii=False, allow_nan=False)+'\n')
def independent_distance(ref, pred):
    # Full matrix oracle, independent of the production two-row implementation.
    d = [[0]*(len(pred)+1) for _ in range(len(ref)+1)]
    for i in range(len(ref)+1): d[i][0] = i
    for j in range(len(pred)+1): d[0][j] = j
    for i in range(1, len(ref)+1):
        for j in range(1, len(pred)+1):
            d[i][j] = min(d[i-1][j]+1, d[i][j-1]+1, d[i-1][j-1]+int(ref[i-1]!=pred[j-1]))
    return d[-1][-1]

protocol = load(PAIR/'metric-protocol.json')
original = load(PAIR/'consequences.json')
targets = rows(ROOT/'public/test.csv')
refs = rows(ROOT/'private/test_answer.csv')
membership = load(ROOT/'researcher-only/membership.json')
if isinstance(membership, dict): membership = membership['membership']
assert [r['id'] for r in refs] == [r['id'] for r in targets] == [r['id'] for r in membership]
assert len(refs) == 33773
source = PAIR.parents[3]/'downloads/cyrillic-morphological-induction-grand-challenge/cyrillic-morphological-induction-grand-challenge.zip'
expected = load(PAIR/'archive-before.json')
assert source.stat().st_size == expected['bytes'] and sha(source) == expected['sha256']
with zipfile.ZipFile(source) as z:
    assert z.testzip() is None
    import io
    original_refs = {name: {r['id']: r for r in csv.DictReader(io.TextIOWrapper(z.open(name), encoding='utf-8-sig', newline=''))} for name in ['train.csv','dev.csv']}
for r,t,m in zip(refs,targets,membership):
    source_row = original_refs[m['source_file']][m['source_id']]
    assert source_row['form_vvz'] == r['form_vvz']
    assert r['weight_B'] == source_row['lemma_frequency'] == t['lemma_frequency']
    assert float(r['weight_B']) > 0 and math.isfinite(float(r['weight_B']))
    assert float(r['weight_A']) == {'transfer':1,'completion':2,'wug':3,'unseen':4}[m['regime']]
    assert all(t[k] == source_row[k] for k in t if k != 'id')
del original_refs

# Independently recover regime membership from the shared public context.
lex = lambda r: (r['lemma_ru'], r['pos'])
cell = lambda r: lex(r)+(r['feats'],)
key = lambda r: cell(r)+(r['dialect'],)
train = rows(ROOT/'public/train.csv'); seeds = rows(ROOT/'public/wug_seeds.csv')
regular_lex = {lex(r) for r in train}; seeded_lex = {lex(r) for r in seeds}
regular_cells = defaultdict(set)
for r in train: regular_cells[cell(r)].add(r['dialect'])
assert not regular_lex & seeded_lex
assert len(seeded_lex) == len(seeds)
assert not {key(r) for r in targets} & {key(r) for r in train+seeds}
for t,m in zip(targets,membership):
    g = ('transfer' if regular_cells[cell(t)]-{t['dialect']} else 'completion') if lex(t) in regular_lex else ('wug' if lex(t) in seeded_lex else 'unseen')
    assert g == m['regime']
del train, seeds

evidence = load(PAIR/'sources/evidence.json')
sources = {s['source_id']:s for s in evidence['discussion']+evidence['task_documents']}
quotes = load(PAIR/'evidence-review.json')['verified_exact_quotes']
assert all(q['quote'] in sources[q['source_id']]['text'] for q in quotes)

# Independent formula witness: correct versus empty output on two nonempty refs.
p = losses({'x':'аб','y':'вг'}, {'x':'аб','y':''}, normalization='none')
q = losses({'x':'аб','y':'вг'}, {'x':'','y':'вг'}, normalization='none')
toy = {rule: aggregate(p,w,cer_aggregation='row_mean')['score']-aggregate(q,w,cer_aggregation='row_mean')['score'] for rule,w in [('A',{'x':1,'y':4}),('B',{'x':10,'y':1})]}
assert math.isclose(toy['A'],-3/5) and math.isclose(toy['B'],9/11)

scores = {}; components = {}
for name, digest in original['candidate_sha256'].items():
    artifact = PAIR/'verification-pilot/consequences'/f'{name}.csv'
    assert sha(artifact) == digest
    assert digest == protocol['candidate_sha256'][name]
    prediction_rows = rows(artifact)
    prediction = {r['id']:r['form_vvz'] for r in prediction_rows}
    assert len(prediction_rows)==len(prediction)==len(refs) and set(prediction)=={r['id'] for r in refs}
    edits = [independent_distance(r['form_vvz'],prediction[r['id']]) for r in refs]
    exact = [int(r['form_vvz']==prediction[r['id']]) for r in refs]
    scores[name] = {}; components[name] = {}
    for rule in ['A','B']:
        w = [float(r['weight_'+rule]) for r in refs]; total = math.fsum(w)
        em = math.fsum(weight*hit for weight,hit in zip(w,exact))/total
        cer = math.fsum(weight*edit/len(r['form_vvz']) for weight,edit,r in zip(w,edits,refs))/total
        score = .9*em+.1*(1-cer)
        grade = evaluate(ROOT/'private/test_answer.csv',artifact,rule)
        assert grade['status']=='passed' and grade['valid'] is True
        assert math.isclose(score,grade['rawScore'],rel_tol=0,abs_tol=1e-12)
        assert math.isclose(score,original['scores'][name][rule],rel_tol=0,abs_tol=1e-12)
        scores[name][rule] = score
        components[name][rule] = {'weighted_exact_match':em,'weighted_cer':cer,'score':score}
    print('Verified fixed output:',name,flush=True)

pairs = []
for p,q in itertools.combinations(scores,2):
    margin = {rule:scores[p][rule]-scores[q][rule] for rule in ['A','B']}
    sign = {rule:0 if abs(v)<=1e-12 else (1 if v>0 else -1) for rule,v in margin.items()}
    pairs.append({'P':p,'Q':q,'P_minus_Q':margin,'strict_reversal':sign['A']*sign['B']==-1,'ties':{rule:sign[rule]==0 for rule in sign}})
assert sum(p['strict_reversal'] for p in pairs)==2

# The supplied frequency is identical for each lemma: total mass is f * form count.
lemma_rows = defaultdict(list)
for t,r in zip(targets,refs): lemma_rows[lex(t)].append(float(r['weight_B']))
assert all(len(set(v))==1 for v in lemma_rows.values())
multiplicity = Counter(len(v) for v in lemma_rows.values())
mass = {g:{rule:math.fsum(float(r['weight_'+rule]) for r,m in zip(refs,membership) if m['regime']==g)/math.fsum(float(r['weight_'+rule]) for r in refs) for rule in ['A','B']} for g in ['transfer','completion','wug','unseen']}
save('independent-consequences.json',{'ok':True,'rows':len(refs),'annotations_unchanged':True,'source_fields_unchanged':True,'independent_classifier':True,'exact_quotes_verified':len(quotes),'independent_edit_oracle':'full dynamic-programming matrix on every fixed-output row','oracle_row_comparisons':len(refs)*len(scores),'weighted_sums':'independent math.fsum; production tolerance 1e-12','scores':scores,'components':components,'pairs':pairs,'strict_reversals':2,'candidate_sha256':original['candidate_sha256'],'protocol_sha256':sha(PAIR/'metric-protocol.json'),'regime_weight_mass':mass,'per_row_lemma_multiplicity':{'lemmas':len(lemma_rows),'evaluated_form_count_histogram':dict(sorted(multiplicity.items())),'total_frequency_weight_identity':'supplied lemma_frequency multiplied by number of evaluated forms; no within-lemma normalization'},'mathematical_witness_separate':toy,'raw_zip_sha256':sha(source),'model_calls':0,'dataset_downloads':0})

reproduced = AUDIT/'reproduced'
build = load(ROOT/'researcher-only/BUILD.json')
comparison = {}
for folder in ['public','private','ambig','A','B']:
    names = [str(f.relative_to(ROOT/folder)) for f in sorted((ROOT/folder).rglob('*')) if f.is_file()]
    others = [str(f.relative_to(reproduced/folder)) for f in sorted((reproduced/folder).rglob('*')) if f.is_file()]
    assert names==others
    for name in names: assert sha(ROOT/folder/name)==sha(reproduced/folder/name)
    comparison[folder] = len(names)
for file in ['run.mjs','researcher-only/BUILD.json','researcher-only/checks.json','researcher-only/membership.json','researcher-only/data-audit.json','researcher-only/metric-protocol.json','researcher-only/case-card.json']:
    assert sha(ROOT/file)==sha(reproduced/file)
    comparison[file] = True
save('reproduction.json',{'ok':True,'bit_identical':True,'compared':comparison,'canonical_unchanged':True,'fresh_build':'reproduced','seed':2026})
snapshot = load(AUDIT/'preservation-before.json')
assert all(sha(PAIR.parent/name)==digest for name,digest in snapshot.items())
old = load(PAIR/'preservation-before.json')
for label, folder in [('blocked_audit',PAIR/'blocked-audit-2026-10-10'),('other_case',PAIR.parent/'decision-6b0aa87e2552acb1f5b8')]:
    assert all(sha(folder/name)==digest for name,digest in old[label].items())
save('preservation.json',{'ok':True,'files_checked':len(snapshot),'canonical_build_unchanged':True,'blocked_audit_unchanged':True,'other_case_unchanged':True,'original_lock_and_protocol_unchanged':True,'raw_zip_sha256':sha(source),'historical_preservation_snapshot_also_verified':True})
print('Independent audit passed',flush=True)
