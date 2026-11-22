import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from tcaqa.cli import main
from tcaqa.temporal.parser import parse_question_time
from tcaqa.verification.consistency import verify_candidates
from tcaqa.verification.evidence import Document, EvidenceClaim, EvidenceSpan


def _verify(
    sentences,
    objects,
    *,
    question="Who served in 2012?",
    candidates=None,
    subject="Mira",
    relation="P39",
    cardinality="unknown",
    keys=None,
    mode="unknown",
):
    document = Document("doc", " ".join(sentences))
    claims = []
    position = 0
    for i, (sentence, value) in enumerate(zip(sentences, objects, strict=True), 1):
        claims.append(
            EvidenceClaim(
                f"e{i}",
                subject,
                relation,
                value,
                EvidenceSpan("doc", None, position, position + len(sentence), sentence),
                object_id=keys[i - 1] if keys else None,
                relation_mode=mode,
            )
        )
        position += len(sentence) + 1
    return verify_candidates(
        document,
        subject=subject,
        relation=relation,
        query=parse_question_time(question),
        candidates=objects if candidates is None else candidates,
        claims=claims,
        cardinality=cardinality,
    )


def test_grounded_candidate_round_trips_through_canonical_schemas() -> None:
    sentence = "Café Mira served as an archivist from 2010 to 2013."
    report = _verify([sentence], ["archivist"], subject="Café Mira")
    result = report["result"]
    assert result["decision"] == "ANSWER"
    assert (result["temporal_status"], result["consistency_status"]) == (
        "MATCH",
        "CONSISTENT",
    )
    assert result["candidate_answers"] == [
        {"answer": "archivist", "evidence_ids": ["e1"]}
    ]
    record = report["evidence_records"][0]
    assert record["valid_time"]["start"] == "2010"
    for span in record["evidence_spans"]:
        assert sentence[span["start_char"] : span["end_char"]] == span["text"]
    assert record["evidence_spans"][-1]["text"] == "archivist"

    schema_dir = Path(__file__).resolve().parents[1] / "schemas"
    schemas = [
        json.loads(path.read_bytes()) for path in schema_dir.glob("*.schema.json")
    ]
    by_name = {schema["$id"].rsplit("/", 1)[-1]: schema for schema in schemas}
    registry = Registry().with_resources(
        (schema["$id"], Resource.from_contents(schema)) for schema in schemas
    )
    for filename, payload in (
        ("verification_result.schema.json", result),
        ("temporal_evidence_record.schema.json", record),
    ):
        Draft202012Validator(by_name[filename], registry=registry).validate(payload)


def test_legitimate_succession_and_all_historical_answers() -> None:
    report = _verify(
        [
            "Mira served as archivist from 2000 through 2004.",
            "Mira served as curator from 2005 through 2009.",
        ],
        ["archivist", "curator"],
        question="What roles did Mira hold before 2010?",
        cardinality="exclusive",
        keys=["arch", "cur"],
    )
    assert report["result"]["consistency_status"] == "CONSISTENT"
    assert [
        candidate["answer"] for candidate in report["result"]["candidate_answers"]
    ] == ["archivist", "curator"]
    assert report["consistency_findings"] == []


def test_simultaneous_awards_preserve_multiple_answers() -> None:
    report = _verify(
        [
            "Mira won the award Laurel in 2012.",
            "Mira received the award Medal in 2012.",
        ],
        ["Laurel", "Medal"],
        relation="P166",
        cardinality="multi_valued",
        mode="pointwise",
    )
    assert report["result"]["decision"] == "ANSWER"
    assert [item["answer"] for item in report["result"]["candidate_answers"]] == [
        "Laurel",
        "Medal",
    ]
    assert report["consistency_findings"] == []


def test_exclusive_conflict_checks_supplied_facts_outside_candidate_list() -> None:
    report = _verify(
        [
            "Mira served as archivist from 2010-01-01 to 2013-12-31.",
            "Mira served as curator from 2011-01-01 to 2014-12-31.",
        ],
        ["archivist", "curator"],
        candidates=["archivist"],
        cardinality="exclusive",
        keys=["arch", "cur"],
    )
    assert report["result"]["decision"] == "ABSTAIN"
    assert report["result"]["consistency_status"] == "CONFLICT"
    assert report["result"]["candidate_answers"] == []
    finding = report["consistency_findings"][0]
    assert finding["evidence_ids"] == ["e1", "e2"]
    assert finding["reason_code"] == "EXCLUSIVE_FACT_CONFLICT"
    assert finding["guaranteed_overlap"]


def test_conflict_outside_requested_time_does_not_block_supported_value() -> None:
    report = _verify(
        [
            "Mira served as archivist from 2010-01-01 to 2015-12-31.",
            "Mira served as curator from 2013-01-01 to 2015-12-31.",
        ],
        ["archivist", "curator"],
        question="Who served in 2011?",
        cardinality="exclusive",
        keys=["arch", "cur"],
    )
    assert report["result"]["decision"] == "ANSWER"
    assert report["result"]["candidate_answers"][0]["answer"] == "archivist"
    assert report["consistency_findings"] == []


@pytest.mark.parametrize(
    ("cardinality", "keys", "reason"),
    [
        ("unknown", ["arch", "cur"], "RELATION_CARDINALITY_UNKNOWN"),
        ("exclusive", None, "OBJECT_IDENTITY_UNKNOWN"),
        ("exclusive", ["arch", "cur"], "OVERLAP_NOT_ESTABLISHED"),
    ],
)
def test_coarse_boundary_and_missing_review_stay_unknown(
    cardinality, keys, reason
) -> None:
    report = _verify(
        [
            "Mira served as archivist from 2010 to 2012.",
            "Mira served as curator from 2012 to 2014.",
        ],
        ["archivist", "curator"],
        cardinality=cardinality,
        keys=keys,
        mode="pointwise",
    )
    assert report["result"]["consistency_status"] == "UNKNOWN"
    assert report["result"]["decision"] == "ABSTAIN"
    assert report["consistency_findings"][0]["reason_code"] == reason


def test_alias_ids_do_not_conflict_in_an_exclusive_relation() -> None:
    report = _verify(
        [
            "Mira served as archivist from 2010 to 2014.",
            "Mira served as records officer from 2010 to 2014.",
        ],
        ["archivist", "records officer"],
        cardinality="exclusive",
        keys=["same-role", " same-role "],
    )
    assert report["result"]["consistency_status"] == "CONSISTENT"


def test_time_provenance_uses_document_relative_offsets() -> None:
    sentences = [
        "Mira served as archivist from 2000 to 2004.",
        "Mira served as curator from 2005 to 2009.",
    ]
    report = _verify(sentences, ["archivist", "curator"], question="before 2010")
    time = report["evidence_findings"][1]["valid_time_mention"]
    assert (
        " ".join(sentences)[time["start_char"] : time["end_char"]]
        == "from 2005 to 2009"
    )


def test_verified_paragraph_offsets_and_unrelated_scope() -> None:
    first = "Mira served as archivist in 2012."
    second = "Nora served as curator in 2012."
    text = first + "\n" + second
    doc = Document(
        "doc",
        text,
        (
            {"paragraph_id": 1, "start_char": 0, "end_char": len(first)},
            {"paragraph_id": 2, "text": second},
        ),
    )
    claims = [
        EvidenceClaim(
            "correct",
            "Mira",
            "P39",
            "archivist",
            EvidenceSpan("doc", 1, 0, len(first), first),
        ),
        EvidenceClaim(
            "wrong-paragraph",
            "Mira",
            "P39",
            "archivist",
            EvidenceSpan("doc", 2, 0, len(first), first),
        ),
        EvidenceClaim(
            "other-subject",
            "Nora",
            "P39",
            "curator",
            EvidenceSpan("doc", 2, len(first) + 1, len(text), second),
        ),
    ]
    report = verify_candidates(
        doc,
        subject="Mira",
        relation="P39",
        query=parse_question_time("in 2012"),
        candidates=["archivist", "curator"],
        claims=claims,
        cardinality="exclusive",
    )
    assert report["result"]["candidate_answers"] == [
        {"answer": "archivist", "evidence_ids": ["correct"]}
    ]
    assert [x["reason_code"] for x in report["evidence_findings"]] == [
        "FACT_LINK_VERIFIED",
        "PARAGRAPH_MISMATCH",
        "FACT_SCOPE_MISMATCH",
    ]
    assert report["consistency_findings"] == []


def test_scope_does_not_link_an_object_and_time_across_sentences() -> None:
    report = _verify(
        ["Mira served as archivist. Nora served as curator in 2012."],
        ["archivist. Nora served as curator"],
    )
    assert report["result"]["decision"] == "ABSTAIN"
    assert report["evidence_findings"][0]["reason_code"] == "FACT_LINK_UNVERIFIED"


def test_sentence_boundary_requires_source_separation() -> None:
    source = "Unclear.Mira served as archivist in 2012."
    claim = EvidenceClaim(
        "clipped",
        "Mira",
        "P39",
        "archivist",
        EvidenceSpan("doc", None, 8, len(source), source[8:]),
    )
    report = verify_candidates(
        Document("doc", source),
        subject="Mira",
        relation="P39",
        query=parse_question_time("in 2012"),
        candidates=["archivist"],
        claims=[claim],
    )
    assert report["result"]["decision"] == "ABSTAIN"
    assert report["evidence_findings"][0]["reason_code"] == "INCOMPLETE_ASSERTION"


@pytest.mark.parametrize(
    ("sentence", "question", "status", "reason"),
    [
        (
            "Mira did not serve as archivist in 2012.",
            "What did Mira do in 2012?",
            "UNKNOWN",
            "FACT_LINK_UNVERIFIED",
        ),
        (
            "Mira met the archivist in 2012.",
            "What did Mira do in 2012?",
            "UNKNOWN",
            "FACT_LINK_UNVERIFIED",
        ),
        (
            "Mira served as chief archivist in 2012.",
            "What did Mira do in 2012?",
            "UNKNOWN",
            "FACT_LINK_UNVERIFIED",
        ),
        (
            "Mira served as archivist in 2000.",
            "What did Mira do in 2012?",
            "NO_MATCH",
            "DISJOINT_INTERVALS",
        ),
        (
            "Mira served as archivist from 2010 to 2012.",
            "What did Mira do from 2010 to 2014?",
            "PARTIAL",
            "PARTIAL_QUERY_COVERAGE",
        ),
        (
            "Mira served as archivist around 2012.",
            "What did Mira do in 2012?",
            "UNKNOWN",
            "APPROXIMATE_EVIDENCE",
        ),
        (
            "Mira served as archivist since 2010.",
            "What did Mira do in 2012?",
            "UNKNOWN",
            "OPEN_EVIDENCE_SCOPE_UNRESOLVED",
        ),
        (
            "Mira served as archivist.",
            "What did Mira do in 2012?",
            "UNKNOWN",
            "EVIDENCE_TIME_UNRESOLVED",
        ),
        (
            "Mira served as archivist 2012.",
            "What did Mira do in 2012?",
            "UNKNOWN",
            "BARE_EVIDENCE_DATE_UNRESOLVED",
        ),
    ],
)
def test_linkage_and_temporal_reasons_are_distinct(
    sentence, question, status, reason
) -> None:
    report = _verify([sentence], ["archivist"], question=question)
    assert report["result"]["decision"] == "ABSTAIN"
    assert report["result"]["temporal_status"] == status
    assert reason in report["result"]["reason_codes"]
    assert report["evidence_findings"][0]["evidence_id"] == "e1"


def test_wrong_doc_or_truncated_assertion_cannot_support_candidate() -> None:
    quote = "Mira served as archivist in 2012."
    body = "They denied that " + quote
    doc = Document("doc", body)
    claims = [
        EvidenceClaim(
            "foreign",
            "Mira",
            "P39",
            "archivist",
            EvidenceSpan("other", None, 17, len(body), quote),
        ),
        EvidenceClaim(
            "clipped",
            "Mira",
            "P39",
            "archivist",
            EvidenceSpan("doc", None, 17, len(body), quote),
        ),
        EvidenceClaim(
            "tampered",
            "Mira",
            "P39",
            "archivist",
            EvidenceSpan("doc", None, 17, len(body), quote.replace("2012", "2013")),
        ),
    ]
    report = verify_candidates(
        doc,
        subject="Mira",
        relation="P39",
        query=parse_question_time("in 2012"),
        candidates=["archivist"],
        claims=claims,
    )
    assert report["result"]["decision"] == "ABSTAIN"
    assert [item["reason_code"] for item in report["evidence_findings"]] == [
        "WRONG_DOCUMENT",
        "INCOMPLETE_ASSERTION",
        "SOURCE_TEXT_MISMATCH",
    ]


def test_verify_evidence_cli_uses_supplied_document(tmp_path, capsys) -> None:
    text = "Mira held the position of archivist in 2012."
    payload = {
        "request": {
            "question": "What role did Mira hold in 2012?",
            "document": {"document_id": "doc", "text": text},
        },
        "subject": "Mira",
        "relation": "P39",
        "candidates": ["archivist"],
        "claims": [
            {
                "evidence_id": "fact",
                "subject": "Mira",
                "relation": "P39",
                "object": "archivist",
                "span": {
                    "document_id": "doc",
                    "paragraph_id": None,
                    "start_char": 0,
                    "end_char": len(text),
                    "text": text,
                },
            }
        ],
    }
    file = tmp_path / "request.json"
    file.write_text(json.dumps(payload), encoding="utf-8")
    assert main(["verify-evidence", "--input", str(file)]) == 0
    output = json.loads(capsys.readouterr().out)
    assert output["result"]["candidate_answers"] == [
        {"answer": "archivist", "evidence_ids": ["fact"]}
    ]
