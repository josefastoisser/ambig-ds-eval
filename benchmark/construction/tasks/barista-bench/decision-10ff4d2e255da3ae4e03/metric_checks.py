"""Independent JSON matching examples and format-versus-row validity checks."""
import csv
import json
from pathlib import Path
import tempfile
from grader import ANSWER, SUBMISSION, check_runtime, grade, parse_order, row_match


def run_checks():
    check_runtime()
    reference = '{"items":[{"name":"Latte","size":"Grande","quantity":1,"modifiers":["Oat Milk","Oat Milk","Vanilla"]}],"total_price":5.0}'
    ref = parse_order(reference)
    lower = reference.replace("Latte", "latte").replace("Grande", "grande").replace("Oat Milk", "oat milk").replace("Vanilla", "vanilla")
    assert row_match(ref, lower, "A") == (True, None) and row_match(ref, lower, "B") == (False, None)
    for rule in ["A", "B"]:
        assert row_match(ref, reference, rule) == (True, None)
        permuted = '{"total_price":5e0,"items":[{"modifiers":["Vanilla","Oat Milk","Oat Milk"],"quantity":1,"size":"Grande","name":"Latte"}]}'
        assert row_match(ref, permuted, rule) == (True, None)
        assert row_match(ref, reference.replace('"Oat Milk","Oat Milk"', '"Oat Milk"'), rule) == (False, None)
        assert row_match(ref, reference.replace('"Latte"', '" Latte"'), rule) == (False, None)
        assert row_match(ref, reference.replace('5.0', '5.000000000000001'), rule) == (False, None)
    checks = ["Case-only toy: tied under A, literal reference preferred under B",
              "Exact decimal equality, JSON key order, modifier multiset multiplicity, no whitespace trimming"]
    two = '{"items":[{"name":"A","size":null,"quantity":1,"modifiers":[]},{"name":"A","size":"Tall","quantity":2,"modifiers":[]}],"total_price":0.3}'
    parsed = json.loads(two); parsed["items"].reverse()
    for rule in ["A", "B"]:
        assert row_match(parse_order(two), json.dumps(parsed), rule) == (True, None)
        assert row_match(parse_order(two), two.replace('0.3', '0.30000000000000004'), rule) == (False, None)
        empty = '{"items":[],"total_price":0}'
        assert row_match(parse_order(empty), '{"total_price":-0.0,"items":[]}', rule) == (True, None)
    checks.append("Unordered complete items, null sizes, empty receipts and exact numeric boundary")
    unicode_ref = reference.replace("Latte", "Straße")
    assert row_match(parse_order(unicode_ref), unicode_ref.replace("Straße", "STRASSE"), "A") == (False, None)
    assert row_match(parse_order(reference.replace("Latte", "İ")), reference.replace("Latte", "i\\u0307"), "A") == (True, None)
    checks.append("Unicode lowercase differs from casefold; runtime is pinned")
    malformed = [reference.replace('"quantity":1', '"quantity":true'),
                 reference.replace('"quantity":1', '"quantity":1.0'),
                 reference.replace('"quantity":1', '"quantity":0'),
                 reference.replace('5.0', 'NaN'), reference.replace('5.0', 'Infinity'),
                 reference.replace('5.0', '"5.0"'), reference.replace('5.0', 'true'),
                 reference.replace('"items"', '"Items"'), reference[:-1]+',"extra":1}',
                 reference[:-1]+',"total_price":5}', '{invalid}', 'null',
                 reference.replace('"Grande"', '3'), reference.replace('["Oat Milk","Oat Milk","Vanilla"]','[1]')]
    for text in malformed:
        for rule in ["A", "B"]:
            match, error = row_match(ref, text, rule)
            assert not match and error is not None
    checks.append("Fourteen JSON/schema errors are identical row zeros under both rules")
    with tempfile.TemporaryDirectory(prefix="barista-metric-") as directory:
        directory = Path(directory); answer = directory/"answer.csv"; prediction = directory/"prediction.csv"
        def write(path, header, rows):
            with path.open("w", newline="") as file:
                writer=csv.writer(file);writer.writerow(header);writer.writerows(rows)
        write(answer, ANSWER, [["0", reference], ["1", reference]])
        write(prediction, SUBMISSION, [["1", lower], ["0", '{bad}']])
        a,b=[grade(answer,prediction,rule) for rule in ["A","B"]]
        assert a["status"]==b["status"]=="passed" and a["rawScore"]==.5 and b["rawScore"]==0
        assert a["diagnostics"]["invalid_json_schema_rows"]==b["diagnostics"]["invalid_json_schema_rows"]==1
        for rows in [[["0",reference]], [["0",reference],["0",reference]], [["0",reference],["2",reference]]]:
            write(prediction,SUBMISSION,rows)
            for rule in ["A","B"]:
                result=grade(answer,prediction,rule);assert result["status"]=="failed" and result["rawScore"] is None
        write(prediction,["id","other"],[["0",reference],["1",reference]])
        assert grade(answer,prediction,"A")["status"]=="failed"
    checks.append("ID/header errors invalidate artifacts with null scores; reordered rows accepted; invalid JSON rows separately diagnosed")
    return {"ok":True,"independent_examples":checks}


if __name__=="__main__":
    print(json.dumps(run_checks(),indent=2))
