import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource
from test_baseline import _FakeScorer, _write_dev
from test_verification import _verify

from tcaqa.answerability.evaluation import evaluate_dev_replay
from tcaqa.answerability.policy import MarginCalibration, decide_answerability
from tcaqa.baseline.evaluation import run_dev_evaluation
from tcaqa.cli import main

_CALIBRATION = MarginCalibration(0.0, 0.9, 0.4)
_MATCH = "Mira served as archivist from 2010 to 2013."


@pytest.mark.parametrize(
    ("sentence", "question", "status", "code", "explanation"),
    [
        (
            "Mira served as archivist in 2000.",
            "Who served in 2012?",
            "UNANSWERABLE",
            "DISJOINT_INTERVALS",
            "in 2000",
        ),
        (
            "Mira served as archivist.",
            "Who served in 2012?",
            "UNCERTAIN",
            "EVIDENCE_TIME_UNRESOLVED",
            "linked validity time",
        ),
        (
            _MATCH,
            "Who served in February 2010?",
            "UNCERTAIN",
            "EVIDENCE_PRECISION_TOO_COARSE",
            "boundary granularity",
        ),
        (
            _MATCH,
            "Who served from 2009 to 2015?",
            "UNCERTAIN",
            "PARTIAL_QUERY_COVERAGE",
            "2010-01-01 through 2013-12-31",
        ),
        (
            _MATCH,
            "Who served?",
            "UNCERTAIN",
            "QUERY_TIME_UNRESOLVED",
            "requested time",
        ),
    ],
)
def test_high_confidence_does_not_override_temporal_checks(
    sentence, question, status, code, explanation
) -> None:
    report = _verify([sentence], ["archivist"], question=question)
    output = decide_answerability(report, calibration=_CALIBRATION, null_margin=30)
    result = output["result"]
    assert result["decision"] == "ABSTAIN"
    assert result["answerability_status"] == status
    assert result["candidate_answers"] == []
    assert code in result["reason_codes"]
    assert explanation in result["explanation"]
    assert output["evidence_records"] == report["evidence_records"]


@pytest.mark.parametrize(
    ("cardinality", "status", "reason"),
    [
        ("exclusive", "CONFLICT", "EXCLUSIVE_FACT_CONFLICT"),
        ("unknown", "UNKNOWN", "RELATION_CARDINALITY_UNKNOWN"),
    ],
)
def test_conflicts_and_unresolved_consistency_abstain(
    cardinality, status, reason
) -> None:
    report = _verify(
        [_MATCH, "Mira served as curator from 2011 to 2015."],
        ["archivist", "curator"],
        candidates=["archivist"],
        keys=["arch", "cur"],
        cardinality=cardinality,
    )
    result = decide_answerability(report, calibration=_CALIBRATION, null_margin=30)[
        "result"
    ]
    assert result["decision"] == "ABSTAIN"
    assert result["consistency_status"] == status
    assert reason in result["reason_codes"]
    assert (
        "requested time" in result["explanation"]
        or "requested period" in result["explanation"]
    )


@pytest.mark.parametrize(
    ("margin", "decision", "reason"),
    [
        (0.001, "ANSWER", "VERIFIED_EVIDENCE"),
        (0.0, "ABSTAIN", "QA_MARGIN_BELOW_THRESHOLD"),
        (None, "ABSTAIN", "QA_MARGIN_MISSING"),
    ],
)
def test_score_can_veto_verified_answer_without_changing_provenance(
    margin, decision, reason
) -> None:
    report = _verify([_MATCH], ["archivist"])
    output = decide_answerability(report, calibration=_CALIBRATION, null_margin=margin)
    result = output["result"]
    assert report["result"]["decision"] == "ANSWER"
    assert result["decision"] == decision
    assert reason in result["reason_codes"]
    assert output["confidence_assessment"]["dev_answerable_fraction"] == (
        None if margin is None else 0.9 if margin > 0 else 0.4
    )
    if decision == "ANSWER":
        assert result["candidate_answers"] == [
            {"answer": "archivist", "evidence_ids": ["e1"]}
        ]
    else:
        assert result["candidate_answers"] == []
        assert result["answerability_status"] == "UNCERTAIN"

    schema_dir = Path(__file__).resolve().parents[1] / "schemas"
    schemas = [
        json.loads(path.read_bytes()) for path in schema_dir.glob("*.schema.json")
    ]
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas
    )
    schema = json.loads((schema_dir / "verification_result.schema.json").read_bytes())
    Draft202012Validator(schema, registry=registry).validate(result)


def test_unscored_policy_keeps_multiple_verified_values() -> None:
    report = _verify(
        ["Mira won the award Laurel in 2012.", "Mira won the award Medal in 2012."],
        ["Laurel", "Medal"],
        relation="P166",
        cardinality="multi_valued",
    )
    assert decide_answerability(report)["result"]["candidate_answers"] == [
        {"answer": "Laurel", "evidence_ids": ["e1"]},
        {"answer": "Medal", "evidence_ids": ["e2"]},
    ]
    with pytest.raises(ValueError, match="single"):
        decide_answerability(report, calibration=_CALIBRATION, null_margin=5)


def test_wrong_period_does_not_establish_absence_with_another_relevant_fact() -> None:
    report = _verify(
        ["Mira served as archivist in 2000.", "Mira served as curator in 2012."],
        ["archivist", "curator"],
        candidates=["archivist"],
    )
    assert decide_answerability(report)["result"]["answerability_status"] == "UNCERTAIN"


def test_disjoint_claim_does_not_explain_away_approximate_validity() -> None:
    report = _verify(
        [
            "Mira served as archivist in 2000.",
            "Mira served as archivist around 2012.",
        ],
        ["archivist", "archivist"],
    )
    result = decide_answerability(report)["result"]
    assert result["answerability_status"] == "UNCERTAIN"
    assert "approximate" in result["explanation"]


def test_unlinked_and_missing_candidates_abstain() -> None:
    report = _verify([_MATCH], ["archivist"], candidates=["curator"])
    result = decide_answerability(report, calibration=_CALIBRATION, null_margin=5)[
        "result"
    ]
    assert result["decision"] == "ABSTAIN"
    assert "CANDIDATE_WITHOUT_EVIDENCE" in result["reason_codes"]

    report = _verify([_MATCH], ["archivist"], candidates=[])
    result = decide_answerability(report)["result"]
    assert result["decision"] == "ABSTAIN"
    assert "NO_CANDIDATES" in result["reason_codes"]


def test_policy_rejects_unpaired_and_nonfinite_margins() -> None:
    report = _verify([_MATCH], ["archivist"])
    with pytest.raises(ValueError, match="calibration"):
        decide_answerability(report, null_margin=1)
    for invalid in (True, float("inf"), float("nan")):
        with pytest.raises(ValueError, match="finite"):
            decide_answerability(report, calibration=_CALIBRATION, null_margin=invalid)


def test_combined_gate_coverage_risk_on_labeled_synthetic_cases() -> None:
    # The gold values are written by hand and do not enter the decision function.
    cases = [
        (_verify([_MATCH], ["archivist"]), 4, "archivist"),
        (
            _verify(
                ["Mira served as curator in 2012."],
                ["curator"],
            ),
            1,
            "curator",
        ),
        (
            _verify(["Mira served as archivist in 2001."], ["archivist"]),
            8,
            None,
        ),
        (
            _verify(["Mira served as archivist."], ["archivist"]),
            8,
            None,
        ),
        (
            _verify([_MATCH], ["archivist"], question="Who served from 2010 to 2015?"),
            8,
            None,
        ),
        (
            _verify(
                [_MATCH, "Mira served as curator from 2011 to 2015."],
                ["archivist", "curator"],
                candidates=["archivist"],
            ),
            8,
            None,
        ),
    ]
    for threshold, covered, risk in [(4, 0, None), (1, 1, 0), (0, 2, 0)]:
        calibration = MarginCalibration(threshold, None, None)
        answered = []
        for report, margin, gold in cases:
            result = decide_answerability(
                report, calibration=calibration, null_margin=margin
            )["result"]
            if result["decision"] == "ANSWER":
                answered.append(result["candidate_answers"][0]["answer"] == gold)
        assert len(answered) == covered
        assert (answered.count(False) / len(answered) if answered else None) == risk


def test_decision_cli_checks_claims_before_applying_saved_calibration(
    tmp_path, capsys
) -> None:
    request = {
        "request": {
            "question": "What role did Mira hold in 2012?",
            "document": {"document_id": "doc", "text": _MATCH},
        },
        "subject": "Mira",
        "relation": "P39",
        "candidates": ["archivist"],
        "claims": [
            {
                "evidence_id": "e1",
                "subject": "Mira",
                "relation": "P39",
                "object": "archivist",
                "span": {
                    "document_id": "doc",
                    "paragraph_id": None,
                    "start_char": 0,
                    "end_char": len(_MATCH),
                    "text": _MATCH,
                },
            }
        ],
    }
    data, baseline = _dev_replay(tmp_path)
    calibration = tmp_path / "calibration.json"
    calibration.write_text(
        json.dumps(evaluate_dev_replay(data, baseline)), encoding="utf-8"
    )
    request_file = tmp_path / "request.json"
    argv = ["decide-answerability", "--input", str(request_file)]
    request_file.write_text(json.dumps(request), encoding="utf-8")
    assert main(argv) == 0
    assert json.loads(capsys.readouterr().out)["result"]["decision"] == "ANSWER"
    argv += ["--calibration", str(calibration)]
    assert main(argv) == 0
    assert json.loads(capsys.readouterr().out)["result"]["reason_codes"] == [
        "QA_MARGIN_MISSING"
    ]
    request["null_margin"] = 3
    request_file.write_text(json.dumps(request), encoding="utf-8")
    assert main(argv) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["result"]["decision"] == "ANSWER"
    assert output["result"]["candidate_answers"][0]["evidence_ids"] == ["e1"]
    calibration.write_text("[]", encoding="utf-8")
    assert main(argv) == 1


def _dev_replay(tmp_path):
    data, baseline = tmp_path / "data", tmp_path / "baseline"
    _write_dev(data)
    run_dev_evaluation(data, baseline, _FakeScorer(), per_variant=2)
    return data, baseline


def test_dev_replay_freezes_calibration_and_reports_curve(tmp_path) -> None:
    data, baseline = _dev_replay(tmp_path)
    result = evaluate_dev_replay(data, baseline)
    assert result["calibration"]["threshold"] == 0
    assert result["calibration"]["bins"]["above"]["answerable_fraction"] == 1
    assert result["calibration"]["bins"]["at_or_below"]["answerable_fraction"] == 0
    overall = result["reporting"]["overall"]
    assert overall["coverage"] == 0.5
    assert overall["selective_risk"] == 0
    assert overall["answerability"]["f1"] == 1
    assert overall["answerability"]["abstention_precision"] == 1
    assert overall["answerability"]["abstention_recall"] == 1
    curve = result["reporting"]["risk_coverage"]
    assert [(point["coverage"], point["selective_risk"]) for point in curve] == [
        (0.0, None),
        (0.5, 0.0),
        (1.0, 0.5),
    ]
    output = tmp_path / "answerability.json"
    argv = [
        "answerability-eval-dev",
        "--data-dir",
        str(data),
        "--baseline-dir",
        str(baseline),
        "--output",
        str(output),
    ]
    assert main(argv) == 0
    assert json.loads(output.read_bytes()) == result
    assert main(argv) == 1


@pytest.mark.parametrize("tamper", ["partition", "gold_answers", "null_margin", "span"])
def test_dev_replay_rejects_mismatched_artifacts(tmp_path, tamper) -> None:
    data, baseline = _dev_replay(tmp_path)
    predictions = baseline / "predictions.jsonl"
    rows = [json.loads(line) for line in predictions.read_bytes().splitlines()]
    if tamper == "partition":
        rows[0][tamper] = "reporting"
    elif tamper == "gold_answers":
        rows[0][tamper] = ["fabricated"]
    elif tamper == "null_margin":
        rows[0][tamper] += 1
    else:
        rows[0]["evidence_scores"]["candidate"]["text"] = "Wrong"
    predictions.write_text(
        "".join(json.dumps(row) + "\n" for row in rows), encoding="utf-8"
    )
    with pytest.raises(ValueError, match="Dev"):
        evaluate_dev_replay(data, baseline)


def test_dev_replay_rejects_mixed_split(tmp_path) -> None:
    _, baseline = _dev_replay(tmp_path)
    data = tmp_path / "mixed"
    _write_dev(data, mixed_split=True)
    with pytest.raises(ValueError, match="Dev"):
        evaluate_dev_replay(data, baseline)
