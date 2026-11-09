"""Prepare one merged, matched ontology-accession case from the existing ZIP."""
import argparse
import csv
import hashlib
import io
import itertools
import json
from pathlib import Path
import re
import shutil
import zipfile
from grader import SUBMISSION, grade, nonnull, parse_entity
from metric_checks import run_checks

HERE = Path(__file__).resolve().parent
V3 = HERE.parents[3]
COMPETITION = "harmonizing-the-data-of-your-data"
GROUP = "decision-532f9ff99ead99d324fd"
SUPPORT = "decision-7bd8550610459e847815"
EXCLUDED = {"ID", "PXD", "Raw Data File", "Usage"}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text())


def save(path, value):
    path.write_text(json.dumps(value, sort_keys=True, ensure_ascii=False, indent=2) + "\n")


def canonical(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode()).hexdigest()


def require(condition, message):
    if not condition:
        raise ValueError(message)


def csv_write(path, rows, fields):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader(); writer.writerows(rows)


def inventory(folder):
    return {str(p.relative_to(folder)): {"sha256": sha(p), "bytes": p.stat().st_size}
            for p in sorted(folder.rglob("*")) if p.is_file()}


def validate_sources(screening, raw, group, seed):
    require(group == GROUP and seed == 2026, "Unreviewed group or seed")
    lock = read(HERE / "construction.lock.json")
    for name, expected in lock["materials"].items():
        require(sha(HERE / name) == expected, "Reviewed material changed: " + name)
    frozen = read(HERE / "screening.lock.json")
    for item in frozen["files"]:
        require(sha(screening / item["path"]) == item["sha256"], "Active completed source changed: " + item["path"])
        require(sha(HERE / item["snapshot"]) == item["sha256"], "Frozen source changed: " + item["snapshot"])
    groups = read(screening / f"stage2/competitions/{COMPETITION}/groups.json")["groups"]
    quotes = []
    for decision in [GROUP, SUPPORT]:
        stem = screening / f"stage3/competitions/{COMPETITION}/{decision}"
        state, assessment = read(stem / "state.json"), read(stem / "output.json")
        evidence = read(screening / f"stage2/competitions/{COMPETITION}/evidence/{decision}.json")
        require(state["status"] == "complete" and canonical(assessment) == state["output_sha256"], "Assessment not completed accepted version")
        require(evidence == read(stem / "input.json") and canonical(evidence) == state["input_sha256"], "Original evidence not assessment input")
        require(assessment["group_id"] == decision and evidence["decision_group"]["group_id"] == decision, "Wrong decision")
        require(next(x for x in groups if x["group_id"] == decision) == evidence["decision_group"], "Active selection changed")
        texts = {x["source_id"]: x["text"] for x in evidence["task_documents"] + evidence["discussion"] + evidence["additional_evidence"]}
        a = assessment["assessment"]
        entries = a["human_question"]["evidence"] + a["evidence"] + a["resolution"]["evidence"]
        for item in entries:
            require(" ".join(item["quote"].split()) in " ".join(texts[item["source_id"]].split()), "Quotation mismatch")
            quotes.append((item["source_id"], item["quote"]))
    before = read(HERE / "archive-before.json")
    require(raw.is_file(), "Missing ZIP; download separately: " + read(HERE / "missing-assets.json")["download_command_not_executed"])
    require(sha(raw) == before["sha256"] and raw.stat().st_size == before["bytes"], "Changed raw ZIP requires review")
    with zipfile.ZipFile(raw) as archive:
        require(archive.testzip() is None, "ZIP CRC failure")
        require(set(archive.namelist()) == set(before["members"]), "Archive members changed")
    return lock, before, {"entries": len(quotes), "distinct": len(set(quotes))}


def dataset(archive, seed):
    publications, annotations, annotation_members, pub_members = {}, {}, {}, {}
    for name in archive.namelist():
        match = re.fullmatch(r"Training_PubText/PubText/(PXD\d+)_PubText.json", name)
        if match:
            pxd = match[1]; publications[pxd] = json.loads(archive.read(name)); pub_members[pxd] = name
        match = re.fullmatch(r"Training_SDRFs/HarmonizedFiles/Harmonized_(PXD\d+).csv", name)
        if match:
            pxd = match[1]
            reader = csv.DictReader(io.StringIO(archive.read(name).decode("utf-8-sig")))
            columns = reader.fieldnames
            require(columns and len(columns) == len(set(columns)), "Duplicate exact headers require review")
            rows = list(reader)
            require(rows and all(row["PXD"] == pxd and None not in row for row in rows), "Annotation publication/schema mismatch")
            annotations[pxd] = {column: nonnull([row[column] for row in rows]) for column in columns if column not in EXCLUDED}
            annotation_members[pxd] = name
    require(set(publications) == set(annotations) and len(publications) == 102, "Paired public asset count changed")
    # Union titles AND full bodies; raw-file lists differ between related studies.
    parent = {pxd: pxd for pxd in publications}
    def root(pxd):
        while parent[pxd] != pxd:
            parent[pxd] = parent[parent[pxd]]; pxd = parent[pxd]
        return pxd
    seen = {}
    for pxd, publication in sorted(publications.items()):
        title = " ".join(str(publication.get("TITLE", "")).casefold().split())
        body = " ".join(json.dumps({k:v for k,v in publication.items() if k != "Raw Data Files"}, sort_keys=True, ensure_ascii=False).casefold().split())
        keys = [("body", hashlib.sha256(body.encode()).hexdigest())] + ([("title", title)] if title else [])
        for key in keys:
            if key in seen:
                parent[root(pxd)] = root(seen[key])
            else:
                seen[key] = pxd
    members = {}
    for pxd in sorted(publications):
        members.setdefault(root(pxd), []).append(pxd)
    groups = {min(values): sorted(values) for values in members.values()}
    heldout = sorted(pxd for key, values in groups.items()
                     if int(hashlib.sha256((str(seed)+":"+key).encode()).hexdigest(), 16) % 5 == 0 for pxd in values)
    training = sorted(set(publications) - set(heldout))
    require(len(groups) == 90 and len(heldout) == 14 and len(training) == 88, "Reviewed grouped split changed")
    columns = sorted({column for values in annotations.values() for column in values})
    return {"publications": publications, "references": annotations, "annotation_members": annotation_members,
            "pub_members": pub_members, "groups": groups, "training": training, "heldout": heldout, "columns": columns}


def prediction_rows(predictions):
    return [{"PXD": pxd, "prediction": json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"))}
            for pxd, value in sorted(predictions.items())]


def consequences(archive, data, output, answer):
    folder = output / "diagnostic-predictions"; folder.mkdir()
    full = {pxd:data["references"][pxd] for pxd in data["heldout"]}
    name_only = {pxd:{column:[parse_entity(value)[0] if parse_entity(value)[1] is not None else value for value in values]
                     for column,values in columns.items()} for pxd,columns in full.items()}
    baseline = {}
    mapping = {}
    for column in data["columns"]:
        match = re.fullmatch(r"(Characteristics|Comment|FactorValue)\[([^]]+)\]", column)
        if match:
            mapping.setdefault(match[2], []).append(column)
    # Explicit deterministic precedence for unsuffixed GPT metadata keys.
    priorities = {"Characteristics": 0, "Comment": 1, "FactorValue": 2}
    mapping = {tag:min(columns,key=lambda c:priorities[c.split("[")[0]]) for tag,columns in mapping.items()}
    ignored = {}
    for pxd in data["heldout"]:
        member = f"Training_GPT_Extract/GPT_Extract/o4-mini-2025-04-16/{pxd}_Metadata.txt"
        require(member in archive.namelist(), "Missing frozen baseline: " + member)
        values = {}; ignored[pxd] = 0
        for line in archive.read(member).decode("utf-8-sig").splitlines():
            if ":" not in line:
                continue
            tag, value = (x.strip() for x in line.split(":",1))
            if tag not in mapping:
                ignored[pxd] += 1; continue
            if value:
                values.setdefault(mapping[tag], []).append(value)
        baseline[pxd] = values
    catalog = {}
    for pxd in data["training"]:
        for column, values in data["references"][pxd].items():
            for value in values:
                name, accession = parse_entity(value)
                if accession is not None:
                    catalog.setdefault((column, name), set()).add(accession)
    augmented = {}
    for pxd, columns in baseline.items():
        augmented[pxd] = {}
        for column, values in columns.items():
            result = []
            for value in values:
                name, accession = parse_entity(value); candidates = catalog.get((column,name),set())
                if accession is None and len(candidates) == 1:
                    value = "AC=" + next(iter(candidates)) + ";NT=" + value.strip()
                result.append(value)
            augmented[pxd][column] = result
    predictions = {"reference_rendering":full, "reference_without_accessions":name_only,
                   "existing_GPT_extract":baseline, "existing_GPT_training_catalog_accessions":augmented}
    scores = {}
    for name, prediction in predictions.items():
        file = folder / (name+".csv"); csv_write(file,prediction_rows(prediction),SUBMISSION)
        scores[name] = {rule:grade(answer,file,rule) for rule in ["A","B"]}
        require(all(result["status"] == "passed" for result in scores[name].values()), "Invalid fixed candidate output")
        require(scores[name]["A"]["diagnostics"]["evaluated_pairs"] == scores[name]["B"]["diagnostics"]["evaluated_pairs"], "Coverage differs across rules")
    comparisons=[]
    for left,right in itertools.combinations(scores,2):
        margins={rule:scores[left][rule]["rawScore"]-scores[right][rule]["rawScore"] for rule in ["A","B"]}
        sign=lambda value: 0 if abs(value)<1e-12 else 1 if value>0 else -1
        comparisons.append({"left":left,"right":right,"margins":margins,"preference_changed":sign(margins["A"])!=sign(margins["B"]),"strict_reversal":margins["A"]*margins["B"]<0})
    return {"scores":scores,"comparisons":comparisons,"model_launches":0,
            "reference_renderings":"Gold-derived diagnostic counterfactuals, not extraction-system performance or synthetic targets.",
            "existing_outputs":"Downloaded o4-mini extraction results; no model calls. Fixed tag mapping to unsuffixed headers; unknown tags dropped.",
            "augmentation":"Exact-name unique-accession lookup built solely from public training profiles, no held-out labels.",
            "ignored_baseline_lines":ignored,"historical_competition_effects_validated":False}


def build(screening, raw, output, group, seed):
    lock,before,quotes=validate_sources(screening,raw,group,seed)
    require(not output.exists(), "Refusing to overwrite a build")
    require(output.resolve().is_relative_to(HERE), "Output must remain inside this case")
    with zipfile.ZipFile(raw) as archive:
        data=dataset(archive,seed)
        output.mkdir(parents=True)
        for folder in ["public","private","researcher-only","ambig","A","B"]:
            (output/folder).mkdir()
        public,private,researcher=(output/x for x in ["public","private","researcher-only"])
        (public/"publications").mkdir(); (private/"original-annotations").mkdir()
        for pxd in sorted(data["publications"]):
            (public/f"publications/{pxd}.json").write_bytes(archive.read(data["pub_members"][pxd]))
        csv_write(public/"train.csv",[{"PXD":pxd,"publication_path":f"publications/{pxd}.json","prediction":json.dumps(data["references"][pxd],sort_keys=True,ensure_ascii=False,separators=(",",":"))} for pxd in data["training"]],["PXD","publication_path","prediction"])
        csv_write(public/"test.csv",[{"PXD":pxd,"publication_path":f"publications/{pxd}.json"} for pxd in data["heldout"]],["PXD","publication_path"])
        csv_write(public/"sample_submission.csv",prediction_rows({pxd:{} for pxd in data["heldout"]}),SUBMISSION)
        for pxd in data["heldout"]:
            (private/f"original-annotations/{pxd}.csv").write_bytes(archive.read(data["annotation_members"][pxd]))
        answer=private/"test_answer.json"
        save(answer,{"columns":data["columns"],"references":{pxd:data["references"][pxd] for pxd in data["heldout"]}})
        save(public/"SCHEMA.json",{"submission_columns":SUBMISSION,"metadata_columns":data["columns"],"value_type":"list of strings","max_values_per_PXD":10000,"max_value_characters":10000})
        shutil.copyfile(HERE/"DATA.md",public/"DATA.md")
        shutil.copyfile(HERE/"grader.py",private/"grader.py")
        for rule in ["A","B"]:
            (private/f"grade_{rule}.py").write_text(f"from grader import main\nif __name__ == '__main__':\n    main('{rule}')\n")
            shutil.copyfile(HERE/f"answerer_{rule}.md",private/f"answerer_{rule}.md")
        for condition in ["ambig","A","B"]:
            common=(HERE/"prompt-common.md").read_text()
            prompt=common if condition=="ambig" else common+"\n"+(HERE/f"resolution_{condition}.md").read_text()
            (output/condition/"prompt.md").write_text(prompt)
            save(output/condition/"manifest.json",{"competition_id":COMPETITION,"group_id":GROUP,"supporting_groups":[SUPPORT],"package":condition,"submission_columns":SUBMISSION,"public":"../public","host_only":True})
        shutil.copyfile(HERE/"adapter.mjs",output/"run.mjs")
        save(researcher/"split.json",{"seed":seed,"training":data["training"],"heldout":data["heldout"],"groups":data["groups"],"algorithm":"Linked normalized publication title/full body; SHA256(2026:minimum_PXD) integer mod 5 == 0","original_reference_members":data["annotation_members"]})
        shutil.copyfile(HERE/"case-card.json",researcher/"case-card.json")
        save(researcher/"sources.json",{"screening_lock":read(HERE/"screening.lock.json"),"merged_sources_sha256":sha(HERE/"sources/merged-evidence.json"),"archive":before,"scorer_inspection":read(HERE/"sources/scorer-inspection.json"),"quotes_verified":quotes})
        checked=run_checks()
        checked["reference_scores"]={"sample":{rule:grade(answer,public/"sample_submission.csv",rule) for rule in ["A","B"]}}
        save(researcher/"checks.json",checked)
        result=consequences(archive,data,researcher,answer)
        save(researcher/"consequences.json",result)
    record={"competition_id":COMPETITION,"group_id":GROUP,"supporting_group_ids":[SUPPORT],"case_count":1,"seed":seed,
            "n_train":len(data["training"]),"n_test":len(data["heldout"]),"adapter_sha256":sha(HERE/"adapter.mjs"),
            "construction_lock_sha256":sha(HERE/"construction.lock.json"),"construction_materials":lock["materials"],
            "raw_zip_sha256":before["sha256"],"publicFiles":inventory(public),"privateFiles":inventory(private),"researchFiles":inventory(researcher),
            "conditionFiles":{c:inventory(output/c) for c in ["ambig","A","B"]},"prepared":True,"runner_checked":False,"human_reviewed":False,"historical_replay":False,"model_calls":0}
    save(researcher/"BUILD.json",record)
    require(sha(raw)==before["sha256"] and raw.stat().st_mtime_ns==before["mtime_ns"], "Archive changed during build")
    return {"status":"prepared","output":str(output),"n_train":record["n_train"],"n_test":record["n_test"],"merged_case_count":1,"quotes":quotes,"models_launched":0}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screening-run",type=Path,default=V3/"RQ1/results/community-2026-batch-05")
    parser.add_argument("--group-id",default=GROUP)
    parser.add_argument("--raw-data",type=Path,default=V3/f"downloads/{COMPETITION}/{COMPETITION}.zip")
    parser.add_argument("--output",type=Path,default=HERE/"packages-final")
    parser.add_argument("--seed",type=int,default=2026)
    args=parser.parse_args()
    try:
        print(json.dumps(build(args.screening_run,args.raw_data,args.output,args.group_id,args.seed)))
    except (ValueError,OSError,KeyError,StopIteration,zipfile.BadZipFile) as error:
        parser.error(str(error))


if __name__=="__main__":
    main()
