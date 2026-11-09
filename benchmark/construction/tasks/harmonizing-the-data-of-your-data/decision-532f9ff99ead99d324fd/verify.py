"""Offline scientific checks, reproduction, grouping and evidence preservation."""
import argparse
import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
import prepare
from grader import grade
from metric_checks import run_checks


def rows(path):
    with path.open(newline="") as file:
        return list(csv.DictReader(file))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=prepare.HERE/"packages-final")
    parser.add_argument("--output",type=Path,default=prepare.HERE/"verification/checks.json")
    args=parser.parse_args()
    if args.output.exists():
        parser.error("Choose a fresh verification record")
    h,root=prepare.HERE,args.root.resolve()
    screening=prepare.V3/"RQ1/results/community-2026-batch-05"
    raw=prepare.V3/f"downloads/{prepare.COMPETITION}/{prepare.COMPETITION}.zip"
    _,before,quotes=prepare.validate_sources(screening,raw,prepare.GROUP,2026)
    record=prepare.read(root/"researcher-only/BUILD.json")
    assert record["case_count"]==1 and record["supporting_group_ids"]==[prepare.SUPPORT]
    for folder,field in [("public","publicFiles"),("private","privateFiles")]:
        assert prepare.inventory(root/folder)==record[field]
    for condition in ["ambig","A","B"]:
        assert prepare.inventory(root/condition)==record["conditionFiles"][condition]
        common=(h/"prompt-common.md").read_text()
        expected=common if condition=="ambig" else common+"\n"+(h/f"resolution_{condition}.md").read_text()
        assert (root/condition/"prompt.md").read_text()==expected
    assert (root/"run.mjs").read_bytes()==(h/"adapter.mjs").read_bytes()
    split=prepare.read(root/"researcher-only/split.json")
    train,test=rows(root/"public/train.csv"),rows(root/"public/test.csv")
    assert len(train)==88 and len(test)==14
    assert [x["PXD"] for x in train]==split["training"] and [x["PXD"] for x in test]==split["heldout"]
    assert set(split["training"]).isdisjoint(split["heldout"])
    assert all(set(group).issubset(split["training"]) or set(group).issubset(split["heldout"]) for group in split["groups"].values())
    assert all(set(row)=={"PXD","publication_path"} for row in test)
    with zipfile.ZipFile(raw) as archive:
        reconstructed=prepare.dataset(archive,2026)
        assert reconstructed["groups"]==split["groups"]
        assert prepare.read(root/"private/test_answer.json")["references"]=={pxd:reconstructed["references"][pxd] for pxd in split["heldout"]}
        for pxd in split["heldout"]:
            assert (root/f"private/original-annotations/{pxd}.csv").read_bytes()==archive.read(split["original_reference_members"][pxd])
        for pxd in reconstructed["publications"]:
            assert (root/f"public/publications/{pxd}.json").read_bytes()==archive.read(reconstructed["pub_members"][pxd])
    checks=run_checks()
    checks.update({"quotes_verified":quotes,"source_files_verified":len(prepare.read(h/"screening.lock.json")["files"]),
                   "merged_case_count":1,"matched_prompts":True,"linked_publications_grouped":True,
                   "original_annotation_bytes_preserved":True,"test_annotations_absent_from_public_index":True})
    for rule in ["A","B"]:
        sample=grade(root/"private/test_answer.json",root/"public/sample_submission.csv",rule)
        expected=prepare.read(root/"researcher-only/checks.json")["reference_scores"]["sample"][rule]
        assert sample==expected and sample["status"]=="passed"
    temporary=h/"temporary-builds";temporary.mkdir(exist_ok=True)
    reproduction=Path(tempfile.mkdtemp(prefix="reproduction-",dir=temporary))/"packages"
    with tempfile.TemporaryDirectory(prefix="ontology-cwd-") as cwd:
        result=subprocess.run([sys.executable,str(h/"prepare.py"),"--output",str(reproduction)],cwd=cwd,capture_output=True,text=True)
        assert result.returncode==0,result.stderr
    expected={**{"public/"+k:v for k,v in record["publicFiles"].items()},
              **{"private/"+k:v for k,v in record["privateFiles"].items()},
              **{"researcher-only/"+k:v for k,v in record["researchFiles"].items()},
              **{c+"/"+k:v for c,items in record["conditionFiles"].items() for k,v in items.items()}}
    for name in ["run.mjs","researcher-only/BUILD.json"]:
        expected[name]={"bytes":(root/name).stat().st_size,"sha256":prepare.sha(root/name)}
    assert prepare.inventory(reproduction)==expected
    checks["reproduction"]={"byte_identical":True,"generated_files":len(expected),"retained_path":str(reproduction.relative_to(h)),"hashes":expected}
    with tempfile.TemporaryDirectory(prefix="ontology-guards-") as cwd:
        cwd=Path(cwd)
        for name,flags,reason in [
            ("seed",["--seed","2027"],"Unreviewed group or seed"),
            ("support_group",["--group-id",prepare.SUPPORT],"Unreviewed group or seed"),
            ("missing_zip",["--raw-data",str(cwd/"missing.zip")],"Missing ZIP"),
            ("existing_output",["--output",str(root)],"Refusing to overwrite"),
            ("changed_zip",["--raw-data",str(cwd/"changed.zip")],"Changed raw ZIP")]:
            if name=="changed_zip":(cwd/"changed.zip").write_bytes(b"changed")
            result=subprocess.run([sys.executable,str(h/"prepare.py"),*flags],cwd=cwd,text=True,capture_output=True)
            assert result.returncode==2 and reason in result.stderr,(name,result.stderr)
            checks[name+"_guard"]=True
        copied=cwd/"case";copied.mkdir()
        for item in h.iterdir():
            if item.name in ["packages-final","verification","temporary-builds","__pycache__"]:continue
            if item.is_dir():shutil.copytree(item,copied/item.name)
            else:shutil.copyfile(item,copied/item.name)
        target=prepare.read(h/"screening.lock.json")["files"][0]["snapshot"]
        (copied/target).write_bytes((copied/target).read_bytes()+b"\n")
        prepare.HERE=copied
        try:
            try:prepare.validate_sources(screening,raw,prepare.GROUP,2026)
            except ValueError as error:
                assert "Frozen source changed" in str(error)
                checks["changed_evidence_guard"]=True
            else:raise AssertionError("Changed evidence accepted")
        finally:prepare.HERE=h
    assert prepare.sha(raw)==before["sha256"] and raw.stat().st_mtime_ns==before["mtime_ns"]
    prepare.validate_sources(screening,raw,prepare.GROUP,2026)
    checks["raw_zip_and_completed_batch_inputs_unchanged"]=True
    consequence=prepare.read(root/"researcher-only/consequences.json")
    checks["preference_changes"]=[x for x in consequence["comparisons"] if x["preference_changed"]]
    checks["models_launched"]=0
    args.output.parent.mkdir(parents=True,exist_ok=True);prepare.save(args.output,checks)
    print(json.dumps({"status":"passed","report":str(args.output),"reproducible_files":len(expected),"merged_case_count":1,"quotes":quotes}))


if __name__=="__main__":main()
