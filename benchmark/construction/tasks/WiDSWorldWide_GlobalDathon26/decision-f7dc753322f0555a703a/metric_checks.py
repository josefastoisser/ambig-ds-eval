"""Independent hand-calculated survival examples and invalid artifact checks."""
import csv
from pathlib import Path
import tempfile
from grader import ANSWER, SUBMISSION, grade, metrics, reference_diagnostics


def annotations(times, events):
    return [{"event_id": str(i), "time": t, "observed": e} for i, (t, e) in enumerate(zip(times, events))]


def close(a, b):
    assert abs(a - b) < 1e-12, (a, b)


def run_checks():
    checks = []
    reference = annotations([1, 2], [1, 1])
    p, q = [[.4, .8, .8, .8], [.3, .9, .9, .9]], [[.3, .9, .9, .9], [.4, .8, .8, .8]]
    for rule, outputs, expected in [("A", p, .9825), ("A", q, .6825), ("B", p, .7575), ("B", q, .9075)]:
        score, diagnostic = metrics(reference, outputs, rule)
        close(score, expected)
        close(diagnostic["weighted_brier"], .025)
    checks.append("Stage3 toy reversal: +0.3000 under A, -0.1500 under B; separate from actual data")
    reference = annotations([1, 2, 2, 3], [1, 1, 0, 0])
    score, diagnostic = metrics(reference, [[x]*4 for x in [.8, .5, .2, .5]], "A")
    assert diagnostic["comparable_pairs"] == 4
    close(diagnostic["selected_c_index"], .875)
    checks.append("Strict-time pairs, censored earlier exclusion, later censor comparison and risk tie half-credit")
    reference = annotations([24, 24, 12, 48, 60, 72], [1, 0, 0, 1, 1, 0])
    _, diagnostic = metrics(reference, [[.5]*4]*6, "B")
    assert diagnostic["brier_eligible_rows"] == {"24": 5, "48": 4, "72": 4}
    assert diagnostic["brier_positive_rows"] == {"24": 1, "48": 2, "72": 3}
    close(diagnostic["weighted_brier"], .25)
    checks.append("Event/censor horizon equality and fixed Brier masks/weights")
    reference = annotations([1, 2], [1, 1])
    _, diagnostic = metrics(reference, [[0]*4, [1]*4], "A")
    close(diagnostic["selected_c_index"], 0)
    checks.append("Anti-concordance is zero, not clipped to 0.5")
    for times, events in [([1, 1], [1, 1]), ([1, 2], [0, 0]), ([1, 2], [0, 1])]:
        try:
            reference_diagnostics(annotations(times, events))
        except ValueError:
            pass
        else:
            raise AssertionError("Unsupported empty reference accepted")
    checks.append("No-pair and empty-horizon references rejected rather than assigned defaults")
    with tempfile.TemporaryDirectory(prefix="wids-metric-check-") as directory:
        directory = Path(directory)
        answer, submission = directory / "truth.csv", directory / "prediction.csv"
        answer.write_text(",".join(ANSWER) + "\n0,1,1\n1,2,1\n")
        header = ",".join(SUBMISSION) + "\n"
        valid = "0,0.1,0.2,0.3,0.4\n1,0.2,0.3,0.4,0.5\n"
        invalid = [header + valid.replace("0,0.1", "1,0.1"), header + valid.replace("0.1", "nan"),
                   header + valid.replace("0.1", "inf"), header + valid.replace("0.1", "-0.1"),
                   header + valid.replace("0.1", "1.1"), header + valid.replace("0.1", "0.9"),
                   header + valid.splitlines()[0] + "\n", header + valid + "2,0,0,0,0\n",
                   header.replace("prob_12h", "other") + valid, header + valid + "\n",
                   header + valid.replace("0.1", ""), header + valid.replace("0,0.1", "99,0.1")]
        for content in invalid:
            submission.write_text(content)
            for rule in ["A", "B"]:
                result = grade(answer, submission, rule)
                assert result["status"] == "failed" and result["rawScore"] is None, result
        submission.write_text(header + "\n".join(reversed(valid.splitlines())) + "\n")
        for rule in ["A", "B"]:
            assert grade(answer, submission, rule)["status"] == "passed"
        checks.append("12 invalid CSV cases rejected under both rules; row-reordered predictions accepted")
    return {"ok": True, "independent_examples": checks}


if __name__ == "__main__":
    import json
    print(json.dumps(run_checks(), indent=2))
