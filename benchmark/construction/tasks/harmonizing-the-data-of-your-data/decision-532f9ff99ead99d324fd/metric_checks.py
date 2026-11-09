"""Hand-calculated entity matching checks independent of the prepared data."""
import csv
import json
from pathlib import Path
import tempfile
from grader import SUBMISSION, grade, match_count, name_components, pair_score, parse_entity


def run_checks():
    checks = []
    ref = ["AC=MS:1001911;NT=Q Exactive"]
    for prediction, a, b in [(["Q Exactive"], 1, 0), (ref, 1, 1),
                              (["AC=MS:wrong;NT=Q Exactive"], 1, 0),
                              (["AC=ms:1001911;NT=Q Exactive"], 1, 0)]:
        assert pair_score(ref, prediction, "A")[0] == a
        assert pair_score(ref, prediction, "B")[0] == b
    checks.append("Name sufficiency, missing/wrong/case-mismatched AC, full match; toy tie-to-preference margins 0 and -1")
    for rule in ["A", "B"]:
        assert pair_score(["Trypsin"], ["AC=X;NT=trypsin"], rule)[0] == 1
        assert pair_score([], [], rule)[0] == 1
        assert pair_score(["A"], [], rule)[0] == 0
        assert pair_score(["A"], ["A", "Z"], rule)[0] == 2/3
    checks.append("Plain references, both-empty and missing/extra entities use fixed set F1")
    assert parse_entity(" AC=MS:1 ; NT= Trypsin ") == ("trypsin", "MS:1")
    assert parse_entity("AC=MS:1") == ("ac=ms:1", None)
    assert parse_entity("NT=A;NT=B") == ("nt=a;nt=b", None)
    assert parse_entity("AC=;NT=A") == ("ac=;nt=a", None)
    checks.append("Frozen parser handles malformed, missing and whitespace fields")
    components = name_components(["abcde", "abcdf", "abgdf"])
    assert len(set(components.values())) == 1
    assert name_components(["abcde", "abgdf"])["abcde"] != name_components(["abcde", "abgdf"])["abgdf"]
    assert len(set(name_components(["abcde", "abcdf"]).values())) == 1
    checks.append("Inclusive 0.80 threshold and transitive connected components")
    assert match_count([(0, None), (0, "A")], [(0, "A"), (0, "B")]) == 2
    assert pair_score(["NT=A;AC=1", "NT=A;AC=2"], ["A"], "A")[0] == 1
    assert pair_score(["NT=A;AC=1", "NT=A;AC=2"], ["NT=A;AC=1"], "B")[0] == 2/3
    checks.append("Maximum rather than greedy matching and rule-defined deduplication")
    with tempfile.TemporaryDirectory(prefix="ontology-metric-") as directory:
        directory = Path(directory)
        answer, prediction = directory / "answer.json", directory / "submission.csv"
        answer.write_text(json.dumps({"columns": ["Instrument", "Plain", "NA"],
            "references": {"P1": {"Instrument": ref, "Plain": ["Trypsin"], "NA": ["Not Applicable"]}}}))
        def write(payload, pxd="P1", header=SUBMISSION):
            with prediction.open("w", newline="") as file:
                writer = csv.writer(file); writer.writerow(header); writer.writerow([pxd, payload])
        write(json.dumps({"Instrument": ["Q Exactive"], "Plain": ["Trypsin"], "NA": ["junk"]}))
        a, b = [grade(answer, prediction, rule) for rule in ["A", "B"]]
        assert a["rawScore"] == 1 and b["rawScore"] == .5
        assert a["diagnostics"]["evaluated_pairs"] == b["diagnostics"]["evaluated_pairs"] == 2
        write("{}")
        assert grade(answer, prediction, "A")["rawScore"] == 0
        invalid = ["[]", "{bad}", '{"Instrument":[1]}', '{"Other":[]}',
                   '{"Instrument":[],"Instrument":[]}', '{"Instrument":"x"}']
        for payload in invalid:
            write(payload)
            for rule in ["A", "B"]:
                result = grade(answer, prediction, rule)
                assert result["status"] == "failed" and result["rawScore"] is None
        write("{}", pxd="P2")
        assert grade(answer, prediction, "A")["status"] == "failed"
        write("{}", header=["PXD", "other"])
        assert grade(answer, prediction, "A")["status"] == "failed"
        write("{}")
        with prediction.open("a") as file:
            file.write('P1,{}\n')
        assert grade(answer, prediction, "A")["status"] == "failed"
    checks.append("Reference-only NA mask, missing-key penalties and nine invalid artifact cases")
    return {"ok": True, "independent_examples": checks}


if __name__ == "__main__":
    print(json.dumps(run_checks(), indent=2))
