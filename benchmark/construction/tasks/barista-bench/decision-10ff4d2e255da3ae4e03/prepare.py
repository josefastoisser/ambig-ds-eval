"""Build matched case-normalization packages from untouched generated source data."""
import argparse
import csv
from decimal import Decimal
import hashlib
import io
import itertools
import json
from pathlib import Path
import shutil
import zipfile
from grader import ANSWER, SUBMISSION, canonical_order, check_runtime, grade, parse_order
from metric_checks import run_checks

HERE=Path(__file__).resolve().parent
V3=HERE.parents[3]
COMPETITION="barista-bench"
GROUP="decision-10ff4d2e255da3ae4e03"


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def read(path):return json.loads(path.read_text())
def canonical(value):return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def save(path,value):path.write_text(json.dumps(value,sort_keys=True,ensure_ascii=False,indent=2)+"\n")
def require(condition,message):
    if not condition:raise ValueError(message)


def csv_write(path,rows,fields):
    with path.open("w",newline="",encoding="utf-8") as file:
        writer=csv.DictWriter(file,fieldnames=fields,lineterminator="\n",extrasaction="ignore")
        writer.writeheader();writer.writerows(rows)


def inventory(folder):
    return {str(p.relative_to(folder)):{"sha256":sha(p),"bytes":p.stat().st_size} for p in sorted(folder.rglob("*")) if p.is_file()}


def validate_sources(screening,raw,group,seed):
    require(group==GROUP and seed==2026,"Unreviewed group or seed")
    check_runtime()
    lock=read(HERE/"construction.lock.json")
    for name,expected in lock["materials"].items():
        require(sha(HERE/name)==expected,"Reviewed construction changed: "+name)
    frozen=read(HERE/"screening.lock.json")
    for item in frozen["files"]:
        require(sha(screening/item["path"])==item["sha256"],"Active completed source changed: "+item["path"])
        require(sha(HERE/item["snapshot"])==item["sha256"],"Frozen source changed: "+item["snapshot"])
    stem=screening/f"stage3/competitions/{COMPETITION}/{GROUP}"
    state,assessment=read(stem/"state.json"),read(stem/"output.json")
    evidence=read(screening/f"stage2/competitions/{COMPETITION}/evidence/{GROUP}.json")
    require(state["status"]=="complete" and canonical(assessment)==state["output_sha256"],"Assessment differs from completed accepted state")
    require(evidence==read(stem/"input.json") and canonical(evidence)==state["input_sha256"],"Original evidence differs from assessment input")
    require(assessment["group_id"]==GROUP and evidence["decision_group"]["group_id"]==GROUP,"Wrong decision")
    groups=read(screening/f"stage2/competitions/{COMPETITION}/groups.json")["groups"]
    require(next(x for x in groups if x["group_id"]==GROUP)==evidence["decision_group"],"Active group changed")
    texts={x["source_id"]:x["text"] for x in evidence["task_documents"]+evidence["discussion"]+evidence["additional_evidence"]}
    a=assessment["assessment"];quotes=a["human_question"]["evidence"]+a["evidence"]+a["resolution"]["evidence"]
    for item in quotes:
        require(" ".join(item["quote"].split()) in " ".join(texts[item["source_id"]].split()),"Source quotation mismatch")
    require("generated" in texts[COMPETITION+":page:0:data-description"],"Generated source provenance changed")
    before=read(HERE/"archive-before.json")
    require(raw.is_file(),"Missing ZIP; download separately: "+read(HERE/"missing-assets.json")["download_command_not_executed"])
    require(sha(raw)==before["sha256"] and raw.stat().st_size==before["bytes"],"Changed raw ZIP requires review")
    with zipfile.ZipFile(raw) as archive:
        require(archive.testzip() is None,"ZIP CRC failure")
        require(set(archive.namelist())==set(before["members"]),"ZIP members changed")
        for name,expected in before["members"].items():
            require(hashlib.sha256(archive.read(name)).hexdigest()==expected["sha256"],"Changed raw CSV/menu")
    return lock,before,len(quotes)


def receipt_key(text):
    items,price=canonical_order(parse_order(text),"B")
    # Decimal equality and both multiset multiplicities are retained in grouping.
    normalized_price=format((price if price else Decimal(0)).normalize(),"f")
    return json.dumps([sorted(items.items()),normalized_price],ensure_ascii=False,separators=(",",":"))


def dataset(archive,seed):
    rows=list(csv.DictReader(io.StringIO(archive.read("train.csv").decode("utf-8-sig"))))
    require(len(rows)==500 and set(rows[0])=={"id","order","expected_json"},"Reviewed labeled data shape changed")
    ids=[row["id"] for row in rows]
    require(len(set(ids))==len(ids) and all(x.isdigit() for x in ids),"Duplicate/non-numeric source IDs")
    parent={x:x for x in ids};seen={}
    def root(key):
        while parent[key]!=key:
            parent[key]=parent[parent[key]];key=parent[key]
        return key
    for row in rows:
        keys=[("input"," ".join(row["order"].casefold().split())),("receipt",receipt_key(row["expected_json"]))]
        for key in keys:
            if key in seen:parent[root(row["id"])]=root(seen[key])
            else:seen[key]=row["id"]
    members={}
    for key in ids:members.setdefault(root(key),[]).append(key)
    groups={min(values,key=int):sorted(values,key=int) for values in members.values()}
    held_ids={key for minimum,values in groups.items() if int(hashlib.sha256((str(seed)+":"+minimum).encode()).hexdigest(),16)%5==0 for key in values}
    training=[row for row in rows if row["id"] not in held_ids]
    heldout=[row for row in rows if row["id"] in held_ids]
    require(training and heldout,"Empty grouped split")
    official=list(csv.DictReader(io.StringIO(archive.read("test.csv").decode("utf-8-sig"))))
    template=list(csv.DictReader(io.StringIO(archive.read("sample_submission.csv").decode("utf-8-sig"))))
    require(len(official)==len(template)==3500,"Official source shapes changed")
    require(set(x["id"] for x in official)==set(x["id"] for x in template),"Official test/template IDs differ")
    require(set(ids).isdisjoint(x["id"] for x in official),"Original train/test IDs overlap")
    return {"training":training,"heldout":heldout,"groups":groups,"rows":rows}


def transform_case(text,style):
    # Source labels are not rewritten; these are researcher-only fixed predictions.
    value=parse_order(text)
    for item in value["items"]:
        item["name"]=getattr(item["name"],style)()
        if item["size"] is not None:item["size"]=getattr(item["size"],style)()
        item["modifiers"]=[getattr(s,style)() for s in item["modifiers"]]
    def encode(item):
        if isinstance(item,Decimal):return str(item)
        if isinstance(item,dict):return "{"+",".join(json.dumps(k)+":"+encode(v) for k,v in item.items())+"}"
        if isinstance(item,list):return "["+",".join(encode(v) for v in item)+"]"
        return json.dumps(item,ensure_ascii=False,separators=(",",":"))
    return encode(value)


def consequences(data,researcher,answer):
    folder=researcher/"diagnostic-predictions";folder.mkdir()
    candidates={"source_reference_rendering":[],"lowercase_rendering":[],"uppercase_rendering":[]}
    changed={"lower":0,"upper":0}
    for row in data["heldout"]:
        candidates["source_reference_rendering"].append({"id":row["id"],"predicted_json":row["expected_json"]})
        reference=parse_order(row["expected_json"])
        for name,style in [("lowercase_rendering","lower"),("uppercase_rendering","upper")]:
            text=transform_case(row["expected_json"],style)
            candidates[name].append({"id":row["id"],"predicted_json":text})
            changed[style]+=canonical_order(reference,"B")!=canonical_order(parse_order(text),"B")
    scores={}
    for name,rows in candidates.items():
        file=folder/(name+".csv");csv_write(file,rows,SUBMISSION)
        scores[name]={rule:grade(answer,file,rule) for rule in ["A","B"]}
        require(all(x["status"]=="passed" for x in scores[name].values()),"Invalid diagnostic artifact")
        require(scores[name]["A"]["diagnostics"]["invalid_json_schema_rows"]==scores[name]["B"]["diagnostics"]["invalid_json_schema_rows"],"Row validity differs across rules")
    comparisons=[]
    for left,right in itertools.combinations(scores,2):
        margins={rule:scores[left][rule]["rawScore"]-scores[right][rule]["rawScore"] for rule in ["A","B"]}
        sign=lambda x:0 if abs(x)<1e-12 else 1 if x>0 else -1
        comparisons.append({"left":left,"right":right,"margins":margins,"preference_changed":sign(margins["A"])!=sign(margins["B"]),"strict_reversal":margins["A"]*margins["B"]<0})
    return {"kind":"Controlled casing variants of existing generated-source labels; sensitivity diagnostics, not model performance",
            "source_orders_generated":True,"new_orders_or_reference_targets_generated":False,
            "predictions_derived_from_labels":True,"model_launches":0,"affected_rows":changed,"scores":scores,"comparisons":comparisons,
            "natural_model_output_pairs_available":False,"practical_model_ranking_effects_validated":False}


def build(screening,raw,output,group,seed):
    lock,before,quotes=validate_sources(screening,raw,group,seed)
    require(not output.exists(),"Refusing to overwrite a build")
    require(output.resolve().is_relative_to(HERE),"Output must remain inside this case")
    with zipfile.ZipFile(raw) as archive:
        data=dataset(archive,seed);output.mkdir(parents=True)
        for name in ["public","private","researcher-only","ambig","A","B"]:(output/name).mkdir()
        public,private,researcher=(output/x for x in ["public","private","researcher-only"])
        csv_write(public/"train.csv",data["training"],["id","order","expected_json"])
        csv_write(public/"test.csv",data["heldout"],["id","order"])
        answer=private/"test_answer.csv";csv_write(answer,data["heldout"],ANSWER)
        placeholder='{"items":[],"total_price":0}'
        csv_write(public/"sample_submission.csv",[{"id":row["id"],"predicted_json":placeholder} for row in data["heldout"]],SUBMISSION)
        (public/"menu.md").write_bytes(archive.read("menu.md"));shutil.copyfile(HERE/"DATA.md",public/"DATA.md")
    shutil.copyfile(HERE/"grader.py",private/"grader.py")
    for rule in ["A","B"]:
        (private/f"grade_{rule}.py").write_text(f"from grader import main\nif __name__ == '__main__':\n    main('{rule}')\n")
        shutil.copyfile(HERE/f"answerer_{rule}.md",private/f"answerer_{rule}.md")
    for condition in ["ambig","A","B"]:
        common=(HERE/"prompt-common.md").read_text();text=common if condition=="ambig" else common+"\n"+(HERE/f"resolution_{condition}.md").read_text()
        (output/condition/"prompt.md").write_text(text)
        save(output/condition/"manifest.json",{"competition_id":COMPETITION,"group_id":GROUP,"package":condition,"public":"../public","submission_columns":SUBMISSION,"host_only":True})
    shutil.copyfile(HERE/"adapter.mjs",output/"run.mjs")
    save(researcher/"split.json",{"seed":seed,"training_ids":[r["id"] for r in data["training"]],"heldout_ids":[r["id"] for r in data["heldout"]],"groups":data["groups"],"algorithm":"Link equal normalized orders or literal canonical final receipts, then hash 2026:minimum_numeric_ID mod 5 == 0","source_generated":True})
    shutil.copyfile(HERE/"case-card.json",researcher/"case-card.json")
    save(researcher/"sources.json",{"screening_lock":read(HERE/"screening.lock.json"),"archive":before,"inspection":read(HERE/"sources/inspection.json"),"quote_entries_verified":quotes})
    checks=run_checks();checks["reference_scores"]={"sample":{rule:grade(answer,public/"sample_submission.csv",rule) for rule in ["A","B"]}}
    save(researcher/"checks.json",checks)
    save(researcher/"consequences.json",consequences(data,researcher,answer))
    record={"competition_id":COMPETITION,"group_id":GROUP,"seed":seed,"n_train":len(data["training"]),"n_test":len(data["heldout"]),"source_orders_generated":True,
            "adapter_sha256":sha(HERE/"adapter.mjs"),"construction_lock_sha256":sha(HERE/"construction.lock.json"),"construction_materials":lock["materials"],
            "raw_zip_sha256":before["sha256"],"publicFiles":inventory(public),"privateFiles":inventory(private),"researchFiles":inventory(researcher),
            "conditionFiles":{c:inventory(output/c) for c in ["ambig","A","B"]},"prepared":True,"runner_checked":False,"human_reviewed":False,"historical_replay":False,"model_calls":0}
    save(researcher/"BUILD.json",record)
    require(sha(raw)==before["sha256"] and raw.stat().st_mtime_ns==before["mtime_ns"],"Archive changed during preparation")
    return {"status":"prepared","output":str(output),"n_train":record["n_train"],"n_test":record["n_test"],"groups":len(data["groups"]),"quotes":quotes,"source_orders_generated":True,"model_launches":0}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screening-run",type=Path,default=V3/"RQ1/results/community-2026-batch-05")
    parser.add_argument("--group-id",default=GROUP)
    parser.add_argument("--raw-data",type=Path,default=V3/f"downloads/{COMPETITION}/{COMPETITION}.zip")
    parser.add_argument("--output",type=Path,default=HERE/"packages-final")
    parser.add_argument("--seed",type=int,default=2026)
    args=parser.parse_args()
    try:print(json.dumps(build(args.screening_run,args.raw_data,args.output,args.group_id,args.seed)))
    except (ValueError,OSError,KeyError,StopIteration,zipfile.BadZipFile) as error:parser.error(str(error))


if __name__=="__main__":main()
