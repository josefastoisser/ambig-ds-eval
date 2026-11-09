"""Offline CSV validation and source-grounded diagnostic holdout proposal.

This module does not decide a scoring alternative or build task packages.
"""
import csv
import hashlib
import io
import math
from collections import Counter,defaultdict
import unicodedata
import zipfile

FILES=('train.csv','dev.csv','wug_seeds.csv','test_features.csv','sample_submission.csv')
FEATURES=('lemma_ru','pos','feats','dialect','yat_flag')
REGIME_WEIGHTS={'transfer':1,'completion':2,'wug':3,'unseen':4}


def lemma(row):return row['lemma_ru'],row['pos']
def cell(row):return lemma(row)+(row['feats'],)
def key(row):return cell(row)+(row['dialect'],)


def read_archive(path):
    with zipfile.ZipFile(path) as z:
        names=z.namelist()
        if len(names)!=len(set(names)):raise ValueError('Duplicate ZIP member names')
        missing=set(FILES)-set(names)
        if missing:raise ValueError('Missing public files: '+str(sorted(missing)))
        data={}
        for name in FILES:
            required={'id','form_vvz'} if name=='sample_submission.csv' else set(FEATURES)
            if name not in {'wug_seeds.csv','sample_submission.csv'}:required|={'id','lemma_frequency'}
            if name in {'train.csv','dev.csv','wug_seeds.csv'}:required.add('form_vvz')
            with z.open(name) as raw:
                reader=csv.DictReader(io.TextIOWrapper(raw,encoding='utf-8-sig',newline=''))
                if not required<=set(reader.fieldnames or []):raise ValueError('Missing CSV columns: '+name)
                rows=list(reader)
            if not rows:raise ValueError('Empty CSV: '+name)
            if any(None in r or any(v is None for v in r.values()) for r in rows):raise ValueError('Malformed CSV row: '+name)
            if 'id' in required and len({r['id'] for r in rows})!=len(rows):raise ValueError('Duplicate IDs: '+name)
            if any(any(r[c]=='' for c in required if c!='form_vvz') for r in rows):raise ValueError('Empty required field: '+name)
            if 'form_vvz' in required and any(not r['form_vvz'] for r in rows):raise ValueError('Empty reference/sample form: '+name)
            if 'lemma_frequency' in required:
                for r in rows:
                    f=float(r['lemma_frequency'])
                    if not math.isfinite(f) or f<=0:raise ValueError('Nonpositive/nonfinite frequency: '+name)
            if name!='sample_submission.csv' and len({key(r) for r in rows})!=len(rows):raise ValueError('Duplicate linguistic cells: '+name)
            data[name]=rows
        if [r['id'] for r in data['test_features.csv']]!=[r['id'] for r in data['sample_submission.csv']]:
            raise ValueError('Sample IDs/order differ from test features')
        member_hashes={n:hashlib.sha256(z.read(n)).hexdigest() for n in FILES}
    return data,member_hashes


class Evidence:
    def __init__(self,regular,seeds):
        self.regular_keys={key(r) for r in regular}
        self.regular_lemmas={lemma(r) for r in regular}
        self.regular_cells=defaultdict(set)
        for r in regular:self.regular_cells[cell(r)].add(r['dialect'])
        self.seed_lemmas={lemma(r) for r in seeds}
        self.seed_keys={key(r) for r in seeds}
        if self.regular_lemmas & self.seed_lemmas:raise ValueError('Overlapping regular/seed lemma evidence: unresolved regime')
        if len(self.seed_lemmas)!=len(seeds):raise ValueError('More than one seed per lemma')
        for r in seeds:
            expected={'N':'N;ACC;SG','V':'V;PRS;3;SG'}.get(r['pos'])
            if r['dialect']!='SEV' or r['feats']!=expected:raise ValueError('Seed differs from recovered one-SEV-cell convention')

    def classify(self,row):
        if key(row) in self.regular_keys or key(row) in self.seed_keys:
            raise ValueError('Evaluation cell has an exposed exact reference')
        if lemma(row) in self.regular_lemmas:
            return 'transfer' if self.regular_cells.get(cell(row),set())-{row['dialect']} else 'completion'
        return 'wug' if lemma(row) in self.seed_lemmas else 'unseen'


def summarize(data):
    report={};frequencies=defaultdict(set);flags=defaultdict(set)
    for name,rows in data.items():
        forms=[r['form_vvz'] for r in rows if 'form_vvz' in r]
        report[name]={'rows':len(rows),'columns':list(rows[0]),
            'non_NFC_forms':sum(unicodedata.normalize('NFC',s)!=s for s in forms),
            'empty_forms':sum(s=='' for s in forms)}
        if 'lemma_ru' in rows[0]:report[name]['unique_lemmas']=len({lemma(r) for r in rows})
        if 'lemma_frequency' in rows[0]:
            values=[float(r['lemma_frequency']) for r in rows]
            report[name]['frequency']={'minimum':min(values),'maximum':max(values),'distinct':len(set(values))}
            for r in rows:frequencies[lemma(r)].add(r['lemma_frequency'])
        for r in rows:
            if 'yat_flag' in r:flags[lemma(r)].add(r['yat_flag'])
    if any(len(s)>1 for s in frequencies.values()):raise ValueError('Inconsistent lemma frequency')
    if any(len(s)>1 for s in flags.values()):raise ValueError('Inconsistent lexical yat flag')
    if {key(r) for r in data['train.csv']} & {key(r) for r in data['dev.csv']}:raise ValueError('Train/dev exact-cell overlap')
    observations=Evidence(data['train.csv']+data['dev.csv'],data['wug_seeds.csv'])
    counts=Counter(observations.classify(r) for r in data['test_features.csv'])
    dev_evidence=Evidence(data['train.csv'],data['wug_seeds.csv'])
    dev_counts=Counter(dev_evidence.classify(r) for r in data['dev.csv'])
    total=sum(counts[g]*REGIME_WEIGHTS[g] for g in counts)
    report['test_regimes_under_proposed_classifier']=dict(counts)
    report['dev_regimes_with_train_and_seed_evidence']=dict(dev_counts)
    report['proposed_stratum_weight_mass']={g:counts[g]*REGIME_WEIGHTS[g]/total for g in counts}
    report['frequency_metadata_warning']='All inspected frequencies equal 1e6 / integer rank within floating precision. This does not establish corpus token probabilities or an intended weighting transform.'
    report['maximum_inverse_rank_residual']=max(abs(1e6/float(r['lemma_frequency'])-round(1e6/float(r['lemma_frequency'])))
        for name in ['train.csv','dev.csv','test_features.csv'] for r in data[name])
    report['official_test_references_available']=False
    return report


def diagnostic_holdout(data,seed):
    """Mimic the participant's 500 seeded / 250 unseen lemma holdout.

    Selection is by seeded hashes before looking at predictions, loss or noise.
    The result is a research proposal, not an approved package split.
    """
    train=data['train.csv'];dev=data['dev.csv'];seeds=data['wug_seeds.csv']
    seedable={lemma(r):r for r in train if r['dialect']=='SEV' and
              r['feats']=={'N':'N;ACC;SG','V':'V;PRS;3;SG'}.get(r['pos'])}
    adjective={lemma(r) for r in train if r['pos']=='ADJ'}
    order=lambda k:hashlib.sha256((str(seed)+'\0'+'\0'.join(k)).encode('utf-8')).hexdigest()
    if len(seedable)<500 or len(adjective)<250:raise ValueError('Source-inspired holdout candidate pool too small')
    wug=set(sorted(seedable,key=order)[:500]);unseen=set(sorted(adjective,key=order)[:250])
    held=wug|unseen;new_seeds=[seedable[k] for k in sorted(wug)];seed_keys={key(r) for r in new_seeds}
    observed=[r for r in train if lemma(r) not in held]
    evidence=Evidence(observed,seeds+new_seeds)
    targets=[('train',r) for r in train if lemma(r) in held and key(r) not in seed_keys]+[('dev',r) for r in dev]
    membership=[{'id':source+':'+r['id'],'source_file':source+'.csv','source_id':r['id'],
                 'regime':evidence.classify(r),'lemma_ru':r['lemma_ru'],'pos':r['pos'],
                 'lemma_frequency':r['lemma_frequency']} for source,r in targets]
    counts=Counter(r['regime'] for r in membership)
    if set(counts)!=set(REGIME_WEIGHTS):raise ValueError('Holdout does not cover all four regimes')
    return {'status':'diagnostic_split_proposal_not_a_task_package','seed':seed,
            'selection':'500 seedable N/V lemmas and 250 adjective lemmas by SHA256(seed, lemma_ru, pos); no selection by score or errors.',
            'evidence':'Filtered train only plus original seeds and one retained SEV seed for each held-out N/V lemma; dev is entirely withheld.',
            'group_policy':'Entire selected lemma paradigms withheld except deliberately public one-cell wug seeds. Transfer/completion intentionally have other-cell/dialect evidence; exact target keys never exposed.',
            'observed_train_rows':len(observed),'original_seed_rows':len(seeds),'additional_seed_rows':len(new_seeds),
            'target_rows':len(membership),'counts':dict(counts),'wug_lemmas':[list(k) for k in sorted(wug)],
            'unseen_lemmas':[list(k) for k in sorted(unseen)],'membership':membership,
            'adaptations':['Namespaced train/dev IDs to avoid collision.','Original test labels not inferred or manufactured.','Published noisy training forms retained as references; not denoised to improve a contrast.'],
            'scope':'A deterministic discussion-inspired proposal, pending scientific approval/freeze; no labels or prompts staged.'}
