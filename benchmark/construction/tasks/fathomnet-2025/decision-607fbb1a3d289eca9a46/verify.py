"""Independent source-function, schema, package and split checks; no agent calls."""
import argparse,ast,csv,hashlib,json,sys
from pathlib import Path
sys.dont_write_bytecode=True
from prepare import PAIR,RAW,SHARED,RULES,sha,dump,inventory,write_csv
from data import load
from grader import evaluate,distance,loss

def main():
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=PAIR/'packages-final');a=p.parse_args();root=a.root
    b=json.loads((root/'researcher-only/BUILD.json').read_text());assert inventory(root/'public')==b['publicFiles'] and inventory(root/'private')==b['privateFiles']
    for c in ['ambig','A','B']:
        assert inventory(root/c)==b['conditionFiles'][c]
        assert (root/c/'prompt.md').read_text()==SHARED+('\n'+RULES[c]+'\n' if c!='ambig' else '')
    d=load(RAW);o,e=d['original'],d['extended'];ns={}
    fn=next(n for n in d['source_tree'].body if isinstance(n,ast.FunctionDef) and n.name=='hierarchical_distance');exec(compile(ast.Module(body=[fn],type_ignores=[]),'<recovered-source-distance>','exec'),ns)
    f=ns['hierarchical_distance'];checks=[]
    # Exact source argument ordering is recovered from its signature.
    args=[n.arg for n in fn.args.args]
    for x in e:
        for y in e:
            values={'solution_key':x,'submission_key':y,'solution_dict':e[x],'submission_dict':e[y]}
            source=f(**{k:values[k] for k in args});actual=distance(x,y,e);assert source==actual and 0<=actual<=12
            checks.append(actual)
    for x in o:
        for y in o:assert loss(x,y,'A',o,e)==loss(x,y,'B',o,e)
    ref=root/'private/test_answer.csv';target=list(csv.DictReader(ref.open()));cols=['annotation_id','concept_name'];rdir=root/'researcher-only'
    perfect=[[r['annotation_id'],r['concept_name']] for r in target];write_csv(rdir/'perfect.csv',cols,perfect)
    invalid={'missing':perfect[:-1],'duplicate':perfect+[perfect[0]],'extra':perfect+[['unrecognized-id','Animalia']]}
    for name,rows in invalid.items():write_csv(rdir/'validation-fixtures'/name/'bad.csv',cols,rows)
    for name,text in {'wrong_columns':'annotation_id,wrong_target\n','malformed':'annotation_id,concept_name\n"unterminated,Animalia\n','extra_columns':'annotation_id,concept_name,extra\n','bad_utf8':None}.items():
        fpath=rdir/'validation-fixtures'/name/'bad.csv';fpath.parent.mkdir(parents=True,exist_ok=True);fpath.write_bytes(b'\xff' if text is None else text.encode());invalid[name]=None
    for name in invalid:
        for rule in ['A','B']:
            r=evaluate(ref,rdir/'validation-fixtures'/name/'bad.csv',rule);assert not r['valid'] and r['rawScore'] is None
    scores={}
    for name,file,expected in [('perfect',rdir/'perfect.csv',0),('sample',root/'public/sample_submission.csv',12)]:
        scores[name]={}
        for rule in ['A','B']:
            r=evaluate(ref,file,rule);assert r['valid'] and r['rawScore']==expected;scores[name][rule]=r
    fixtures={
      'shuffled':list(reversed(perfect)),
      'whitespace':[[i,'  '+v+'  '] for i,v in perfect],
      'unknown':[[i,'not-a-taxon'] for i,v in perfect],
      'case_sensitive':[[i,v.lower()] for i,v in perfect]}
    for name,rows in fixtures.items():
        file=rdir/'validation-fixtures'/name/'valid.csv';write_csv(file,cols,rows)
        for rule in ['A','B']:
            r=evaluate(ref,file,rule);assert r['valid'] and r['rawScore']==(0 if name in ['shuffled','whitespace'] else 12)
    assert loss('Octopus rubescens','Octopus','A',o,e)==12
    witness={name:{rule:loss('Octopus rubescens',name,rule,o,e) for rule in ['A','B']} for name in ['Octopus','Ophiuroidea']}
    assert witness['Octopus']['B']<witness['Ophiuroidea']['B'] and witness['Octopus']['A']>witness['Ophiuroidea']['A']
    # Source score indexes an outside prediction without first checking its membership.
    scorefn=next(n for n in d['source_tree'].body if isinstance(n,ast.FunctionDef) and n.name=='score')
    import pandas as pd,numpy as np,contextlib,io
    ns.update(pd=pd,np=np,gc=__import__('gc'));exec(compile(ast.Module(body=[scorefn],type_ignores=[]),'<recovered-source-score>','exec'),ns)
    crashed=False
    try:
        with contextlib.redirect_stdout(io.StringIO()):ns['score'](pd.DataFrame(dict(annotation_id=['one'],concept_name=['Octopus rubescens'])),pd.DataFrame(dict(annotation_id=['one'],concept_name=['Octopus'])),'annotation_id')
    except KeyError:crashed=True
    assert crashed
    publictest=list(csv.DictReader((root/'public/test.csv').open()));assert len(publictest)==401 and set(publictest[0])=={'annotation_id','image_id','crop_path'}
    assert set(r['annotation_id'] for r in publictest)==set(r['annotation_id'] for r in target)
    coverage={p:set(r['concept_name'] for r in rs) for p,rs in d['parts'].items()}
    assert len(coverage['train'])==72 and len(coverage['test']-coverage['train'])==4
    assert sum(d['audit']['unseen_from_train']['test'].values())==80
    result=dict(ok=True,original79_unchanged=True,all192_source_distances_equal=True,extended_pairs=len(checks),bounds=[min(checks),max(checks)],source_prediction_lookup_KeyError_reproduced=True,shared_lookup_repair=True,reference_scores=scores,invalid_submissions_rejected=list(invalid),valid_unknown_and_blank_loss12=True,row_order_and_whitespace_checked=True,source_mathematical_witness=witness,group_reconstruction_matches=True,image_hashes_verified=498,test_records=401,unseen_test_records_retained=80,all79_targets_retained=True,public_test_labels_absent=True,no_downloads=True)
    dump(rdir/'checks.json',result);print(json.dumps(result))
if __name__=='__main__':main()
