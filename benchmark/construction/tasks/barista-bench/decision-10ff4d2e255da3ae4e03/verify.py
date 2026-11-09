"""Offline matching, grouping, reproducibility and unchanged-source verification."""
import argparse
import csv
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
import prepare
from grader import canonical_order, grade, parse_order
from metric_checks import run_checks


def rows(path):
    with path.open(newline="") as file:return list(csv.DictReader(file))


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=prepare.HERE/"packages-final")
    parser.add_argument("--output",type=Path,default=prepare.HERE/"verification/checks.json")
    args=parser.parse_args()
    if args.output.exists():parser.error("Choose a fresh verification record")
    h,root=prepare.HERE,args.root.resolve()
    screening=prepare.V3/"RQ1/results/community-2026-batch-05"
    raw=prepare.V3/f"downloads/{prepare.COMPETITION}/{prepare.COMPETITION}.zip"
    _,before,quotes=prepare.validate_sources(screening,raw,prepare.GROUP,2026)
    build=prepare.read(root/"researcher-only/BUILD.json")
    for folder,field in [("public","publicFiles"),("private","privateFiles")]:assert prepare.inventory(root/folder)==build[field]
    for condition in ["ambig","A","B"]:
        assert prepare.inventory(root/condition)==build["conditionFiles"][condition]
        common=(h/"prompt-common.md").read_text()
        expected=common if condition=="ambig" else common+"\n"+(h/f"resolution_{condition}.md").read_text()
        assert (root/condition/"prompt.md").read_text()==expected
    assert (root/"run.mjs").read_bytes()==(h/"adapter.mjs").read_bytes()
    split=prepare.read(root/"researcher-only/split.json")
    train,test,truth=rows(root/"public/train.csv"),rows(root/"public/test.csv"),rows(root/"private/test_answer.csv")
    assert [x["id"] for x in train]==split["training_ids"] and [x["id"] for x in test]==split["heldout_ids"]
    assert [x["id"] for x in truth]==split["heldout_ids"]
    assert set(split["training_ids"]).isdisjoint(split["heldout_ids"])
    assert all(set(group).issubset(split["training_ids"]) or set(group).issubset(split["heldout_ids"]) for group in split["groups"].values())
    assert all(set(x)=={"id","order"} for x in test)
    with zipfile.ZipFile(raw) as archive:
        original=prepare.dataset(archive,2026)
        assert original["groups"]==split["groups"]
        by_id={x["id"]:x for x in original["rows"]}
        assert all(row["expected_json"]==by_id[row["id"]]["expected_json"] for row in truth)
        assert all(row["order"]==by_id[row["id"]]["order"] for row in test)
        assert (root/"public/menu.md").read_bytes()==archive.read("menu.md")
    checks=run_checks();checks.update({"source_files_verified":len(prepare.read(h/"screening.lock.json")["files"]),
        "quote_entries_verified":quotes,"source_orders_generated":True,"new_reference_targets_generated":False,
        "original_labels_and_orders_unchanged":True,"menu_bytes_unchanged":True,
        "split_disjoint":True,"receipt_and_order_groups_disjoint":True,"matched_prompts":True,
        "n_train":len(train),"n_test":len(test),"groups":len(split["groups"])})
    for rule in ["A","B"]:
        expected=prepare.read(root/"researcher-only/checks.json")["reference_scores"]["sample"][rule]
        actual=grade(root/"private/test_answer.csv",root/"public/sample_submission.csv",rule)
        assert actual==expected and actual["status"]=="passed"
    # Case-only prediction transformations preserve exact prices, quantities and structure.
    for row in truth:
        ref=parse_order(row["expected_json"])
        for style in ["lower","upper"]:
            pred=parse_order(prepare.transform_case(row["expected_json"],style))
            assert canonical_order(ref,"A")==canonical_order(pred,"A")
            assert canonical_order(ref,"B")[1]==canonical_order(pred,"B")[1]
    checks["controlled_variants_change_only_attribute_casing"]=True
    temporary=h/"temporary-builds";temporary.mkdir(exist_ok=True)
    reproduction=Path(tempfile.mkdtemp(prefix="reproduction-",dir=temporary))/"packages"
    with tempfile.TemporaryDirectory(prefix="barista-cwd-") as cwd:
        process=subprocess.run([sys.executable,str(h/"prepare.py"),"--output",str(reproduction)],cwd=cwd,capture_output=True,text=True)
        assert process.returncode==0,process.stderr
    expected={**{"public/"+k:v for k,v in build["publicFiles"].items()},
              **{"private/"+k:v for k,v in build["privateFiles"].items()},
              **{"researcher-only/"+k:v for k,v in build["researchFiles"].items()},
              **{c+"/"+k:v for c,items in build["conditionFiles"].items() for k,v in items.items()}}
    for name in ["run.mjs","researcher-only/BUILD.json"]:expected[name]={"sha256":prepare.sha(root/name),"bytes":(root/name).stat().st_size}
    assert prepare.inventory(reproduction)==expected
    checks["reproduction"]={"byte_identical":True,"files":len(expected),"hashes":expected,"retained_path":str(reproduction.relative_to(h))}
    with tempfile.TemporaryDirectory(prefix="barista-guards-") as cwd:
        cwd=Path(cwd)
        for name,flags,reason in [
            ("changed_seed",["--seed","2027"],"Unreviewed group or seed"),
            ("changed_group",["--group-id","decision-other"],"Unreviewed group or seed"),
            ("missing_zip",["--raw-data",str(cwd/"missing.zip")],"Missing ZIP"),
            ("existing_build",["--output",str(root)],"Refusing to overwrite"),
            ("changed_zip",["--raw-data",str(cwd/"changed.zip")],"Changed raw ZIP")]:
            if name=="changed_zip":(cwd/"changed.zip").write_bytes(b"changed")
            process=subprocess.run([sys.executable,str(h/"prepare.py"),*flags],cwd=cwd,capture_output=True,text=True)
            assert process.returncode==2 and reason in process.stderr,(name,process.stderr)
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
                assert "Frozen source changed" in str(error);checks["changed_evidence_guard"]=True
            else:raise AssertionError("Changed evidence accepted")
        finally:prepare.HERE=h
    assert prepare.sha(raw)==before["sha256"] and raw.stat().st_mtime_ns==before["mtime_ns"]
    prepare.validate_sources(screening,raw,prepare.GROUP,2026)
    checks["archive_and_completed_batch_inputs_unchanged"]=True
    checks["models_launched"]=0
    args.output.parent.mkdir(parents=True,exist_ok=True);prepare.save(args.output,checks)
    print(__import__("json").dumps({"status":"passed","report":str(args.output),"reproducible_files":len(expected),"n_train":len(train),"n_test":len(test)}))


if __name__=="__main__":main()
