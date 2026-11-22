import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from tcaqa.answerability.policy import MarginCalibration
from tcaqa.baseline.scoring import EvidenceScore, SpanCandidate
from tcaqa.cli import main
from tcaqa.pipeline import answer_question

_QUESTION = "What role did Mira hold in 2012?"
_STATEMENT = "Mira served as archivist from 2010 to 2013."
_ROOT = Path(__file__).resolve().parents[1]


def _request(question=_QUESTION, text=_STATEMENT):
    return {
        "request_id": "user-1",
        "question": question,
        "document": {"document_id": "doc-1", "text": text},
    }


@pytest.fixture
def validate_schema():
    schemas = {
        path.name: json.loads(path.read_bytes())
        for path in (_ROOT / "schemas").glob("*.schema.json")
    }
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas.values()
    )

    def validate(name, data):
        Draft202012Validator(schemas[name], registry=registry).validate(data)

    return validate


def test_pipeline_resolves_question_and_preserves_original_provenance(validate_schema):
    question = "Which position did Chloé hold in 2012?"
    preceding = "A prior note mentioned Chloé.\r\n"
    statement = "Chloé served as an archivist from 2010 to 2013."
    request = _request(question, preceding + statement)
    request["document"]["paragraphs"] = [{"paragraph_id": "work", "text": statement}]
    validate_schema("question_request.schema.json", request)

    report = answer_question(request)
    validate_schema("verification_result.schema.json", report["result"])
    assert report["result"]["decision"] == "ANSWER"
    assert report["request_id"] == "user-1"
    assert report["question_scope"]["subject"] == "Chloé"
    assert report["question_scope"]["relation"] == "P39"
    [answer] = report["result"]["candidate_answers"]
    [record] = report["evidence_records"]
    assert answer == {"answer": "archivist", "evidence_ids": [record["evidence_id"]]}
    validate_schema("temporal_evidence_record.schema.json", record)
    for span in record["evidence_spans"]:
        assert span["document_id"] == "doc-1"
        assert span["paragraph_id"] == "work"
        assert (
            request["document"]["text"][span["start_char"] : span["end_char"]]
            == span["text"]
        )
    [finding] = report["evidence_findings"]
    time = finding["valid_time_mention"]
    assert finding["temporal"]["status"] == "MATCH"
    assert time["start_char"] == len(preceding) + statement.index("from")
    query = report["query_time"]
    assert question[query["start_char"] : query["end_char"]] == "in 2012"


@pytest.mark.parametrize(
    ("question", "statement", "answer"),
    [
        (
            "Which team did Mira play for in 2012?",
            "Mira played for River City in 2012.",
            "River City",
        ),
        (
            "Who did Mira work for in 2012?",
            "Mira worked for The Harbor Lab in 2012.",
            "The Harbor Lab",
        ),
        (
            "Which award did Mira receive in 2012?",
            "Mira won the award Laurel in 2012.",
            "Laurel",
        ),
    ],
)
def test_supported_question_and_assertion_forms(question, statement, answer):
    result = answer_question(_request(question, statement))["result"]
    assert result["decision"] == "ANSWER"
    assert result["candidate_answers"][0]["answer"] == answer


@pytest.mark.parametrize(
    ("question", "text", "reason"),
    [
        ("Where did Mira live in 2012?", _STATEMENT, "QUESTION_SCOPE_UNRESOLVED"),
        (
            "What role did Mira hold in 2012 and 2014?",
            _STATEMENT,
            "QUERY_TIME_UNRESOLVED",
        ),
        (
            "What role did Mira hold in 2012 in Paris?",
            _STATEMENT,
            "QUESTION_SCOPE_UNRESOLVED",
        ),
        ("What role did Mira hold?", _STATEMENT, "QUERY_TIME_UNRESOLVED"),
        ("What role did Mira hold in 2008?", _STATEMENT, "DISJOINT_INTERVALS"),
        (
            "What role did Mira hold from 2009 to 2014?",
            _STATEMENT,
            "INCOMPLETE_TEMPORAL_COVERAGE",
        ),
        (
            "What role did Mira hold in February 2010?",
            _STATEMENT,
            "EVIDENCE_PRECISION_TOO_COARSE",
        ),
        (_QUESTION, "Nora served as archivist in 2012.", "NO_SCOPED_ASSERTIONS"),
        (_QUESTION, "Mira served as archivist.", "MISSING_RESOLVED_EVIDENCE_TIME"),
        (
            _QUESTION,
            "Mira served as archivist since 2010.",
            "OPEN_EVIDENCE_SCOPE_UNRESOLVED",
        ),
        (_QUESTION, "Mira served as archivist 2012.", "BARE_EVIDENCE_DATE_UNRESOLVED"),
        (
            _QUESTION,
            "Mira served as archivist and curator in 2012.",
            "UNRESOLVED_SCOPED_ASSERTION",
        ),
        (
            _QUESTION,
            _STATEMENT + " Mira served as curator in 2012.",
            "RELATION_CARDINALITY_UNKNOWN",
        ),
        (
            _QUESTION,
            _STATEMENT + " Mira did not serve as archivist in 2012.",
            "UNRESOLVED_SCOPED_ASSERTION",
        ),
        (
            _QUESTION,
            _STATEMENT + " Mira served as archivist not in 2012.",
            "UNRESOLVED_SCOPED_ASSERTION",
        ),
        (
            "Who did Mira work for in 2012?",
            "Mira worked for nobody in 2012.",
            "UNRESOLVED_SCOPED_ASSERTION",
        ),
        (
            "Who did Mira work for in 2012?",
            "Mira worked for North Labs in Paris in 2012.",
            "UNRESOLVED_SCOPED_ASSERTION",
        ),
        (
            _QUESTION,
            "A report said Mira served as archivist in 2012.",
            "NO_SCOPED_ASSERTIONS",
        ),
    ],
)
def test_pipeline_abstains_without_sufficient_support(
    question, text, reason, validate_schema
):
    report = answer_question(_request(question, text))
    result = report["result"]
    validate_schema("verification_result.schema.json", result)
    assert result["decision"] == "ABSTAIN"
    assert result["candidate_answers"] == []
    assert reason in result["reason_codes"]
    assert result["explanation"].strip()


def test_awards_can_coexist_and_role_succession_does_not_conflict():
    awards = "Mira won the award Laurel in 2012. Mira received the award Medal in 2012."
    result = answer_question(
        _request("Which awards did Mira receive in 2012?", awards)
    )["result"]
    assert [candidate["answer"] for candidate in result["candidate_answers"]] == [
        "Laurel",
        "Medal",
    ]
    roles = "Mira served as curator in 2008. " + _STATEMENT
    result = answer_question(_request(_QUESTION, roles))["result"]
    assert [candidate["answer"] for candidate in result["candidate_answers"]] == [
        "archivist"
    ]


def test_rule_answer_text_comes_from_the_cited_occurrence():
    text = "Mira served as Archivist in 2008. " + _STATEMENT
    report = answer_question(_request(text=text))
    [answer] = report["result"]["candidate_answers"]
    assert answer["answer"] == "archivist"
    [evidence_id] = answer["evidence_ids"]
    record = next(
        item
        for item in report["evidence_records"]
        if item["evidence_id"] == evidence_id
    )
    assert record["evidence_spans"][-1]["text"] == answer["answer"]


def test_pipeline_does_not_link_an_assertion_across_declared_paragraphs():
    text = "Mira served as archivist. " + _STATEMENT
    request = _request(text=text)
    split = text.rindex("from")
    request["document"]["paragraphs"] = [
        {"paragraph_id": "a", "text": text[:split], "start_char": 0, "end_char": split},
        {
            "paragraph_id": "b",
            "text": text[split:],
            "start_char": split,
            "end_char": len(text),
        },
    ]
    report = answer_question(request)
    result = report["result"]
    assert result["decision"] == "ABSTAIN"
    assert "UNRESOLVED_SCOPED_ASSERTION" in result["reason_codes"]
    assert [span["text"] for span in report["extraction"]["unresolved_assertions"]] == [
        _STATEMENT
    ]


@pytest.mark.parametrize(
    "changes",
    [
        {"question": "  "},
        {"language": "id"},
        {"document": []},
        {"document": {"document_id": "doc", "text": " ", "url": "example.com"}},
        {"documents": [{"document_id": "second", "text": _STATEMENT}]},
        {"document": {"document_id": "doc", "text": "", "paragraphs": []}},
        {
            "document": {
                "document_id": "doc",
                "text": _STATEMENT,
                "paragraphs": [
                    {
                        "paragraph_id": "x",
                        "text": "Nora",
                        "start_char": 0,
                        "end_char": 4,
                    }
                ],
            }
        },
    ],
)
def test_pipeline_rejects_invalid_requests(changes):
    with pytest.raises(ValueError):
        answer_question({**_request(), **changes})


class _TestScorer:
    def __init__(self, start, answer="archivist", margin=4):
        self.start = start
        self.answer = answer
        self.margin = margin

    def score(self, question, context):
        assert question == _QUESTION
        return EvidenceScore(
            SpanCandidate(
                self.start, self.start + len(self.answer), self.answer, self.margin
            ),
            0,
            1,
        )


def test_model_requires_a_grounded_candidate_occurrence():
    earlier = "Mira served as archivist in 2008. "
    text = earlier + _STATEMENT
    matched = answer_question(
        _request(text=text), scorer=_TestScorer(text.rindex("archivist"))
    )
    assert matched["result"]["decision"] == "ANSWER"
    assert matched["extraction"]["model"]["candidate"]["start_char"] == text.rindex(
        "archivist"
    )
    wrong_period = answer_question(
        _request(text=text), scorer=_TestScorer(text.index("archivist"))
    )
    assert wrong_period["result"]["decision"] == "ABSTAIN"
    assert (
        "MODEL_SPAN_OUTSIDE_VERIFIED_EVIDENCE" in wrong_period["result"]["reason_codes"]
    )
    wrong_value = answer_question(
        _request(text=text), scorer=_TestScorer(text.index("Mira"), "Mira")
    )
    assert wrong_value["result"]["decision"] == "ABSTAIN"
    assert "MODEL_SPAN_NOT_LINKED" in wrong_value["result"]["reason_codes"]


def test_model_candidate_does_not_hide_other_scoped_facts():
    text = _STATEMENT + " Mira served as curator in 2012."
    result = answer_question(
        _request(text=text), scorer=_TestScorer(text.index("archivist"))
    )["result"]
    assert result["decision"] == "ABSTAIN"
    assert "RELATION_CARDINALITY_UNKNOWN" in result["reason_codes"]


def test_pipeline_applies_optional_dev_veto_to_verified_model_span():
    scorer = _TestScorer(_STATEMENT.index("archivist"), margin=1)
    report = answer_question(
        _request(), scorer=scorer, calibration=MarginCalibration(1, 0.9, 0.3)
    )
    assert report["result"]["decision"] == "ABSTAIN"
    assert report["result"]["reason_codes"] == ["QA_MARGIN_BELOW_THRESHOLD"]
    assert report["result"]["temporal_status"] == "MATCH"
    assert report["confidence_assessment"]["dev_answerable_fraction"] == 0.3
    with pytest.raises(ValueError, match="requires a scorer"):
        answer_question(_request(), calibration=MarginCalibration(1, 0.9, 0.3))


def test_ask_cli_json_and_readable_output(capsys):
    argv = [
        "ask",
        "--document",
        str(_ROOT / "examples/temporal-qa.txt"),
        "--question",
        _QUESTION,
    ]
    assert main(argv) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["result"]["decision"] == "ANSWER"
    assert main([*argv, "--format", "text"]) == 0
    readable = capsys.readouterr().out
    assert "ANSWER" in readable and "archivist" in readable and "2012" in readable
    assert _STATEMENT in readable
    assert (
        main(
            [
                *argv,
                "--question",
                "What role did Mira hold in 2020?",
                "--format",
                "text",
            ]
        )
        == 0
    )
    readable = capsys.readouterr().out
    assert "ABSTAIN" in readable and "DISJOINT_INTERVALS" in readable


def test_ask_cli_reports_invalid_utf8(tmp_path, capsys):
    path = tmp_path / "not-utf8.txt"
    path.write_bytes(b"\xff")
    assert main(["ask", "--document", str(path), "--question", _QUESTION]) == 1
    observed = capsys.readouterr()
    assert observed.out == ""
    assert "UTF-8" in observed.err


def test_ask_cli_rejects_unmatched_calibration(tmp_path, capsys, monkeypatch):
    document = tmp_path / "document.txt"
    document.write_text(_STATEMENT, encoding="utf-8")
    calibration = tmp_path / "dev.json"
    calibration.write_text(
        json.dumps(
            {
                "kind": "tcaqa_dev_margin_replay_v1",
                "split": "dev",
                "provenance": {"model": {"model_id": "old"}},
                "calibration": {
                    "threshold": 0,
                    "bins": {
                        "above": {"answerable_fraction": 1},
                        "at_or_below": {"answerable_fraction": 0},
                    },
                },
            }
        ),
        encoding="utf-8",
    )

    class _CliScorer:
        def __init__(self, _model_dir):
            pass

        def provenance(self):
            return {"model_id": "new"}

    monkeypatch.setattr("tcaqa.cli.MiniLM", _CliScorer)
    argv = [
        "ask",
        "--document",
        str(document),
        "--question",
        _QUESTION,
        "--calibration",
        str(calibration),
    ]
    assert main(argv) == 1
    assert "requires --model-dir" in capsys.readouterr().err
    assert main([*argv, "--model-dir", str(tmp_path)]) == 1
    observed = capsys.readouterr()
    assert observed.out == "" and "does not match the local model" in observed.err
