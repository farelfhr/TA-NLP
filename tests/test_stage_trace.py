import hashlib
import json
import random
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from tcaqa.answerability.policy import MarginCalibration
from tcaqa.baseline.scoring import EvidenceScore, SpanCandidate
from tcaqa.benchmark import model_variants
from tcaqa.cli import main
from tcaqa.pipeline import answer_question
from tcaqa.trace import STAGES

QUESTION = "What role did Mira hold in 2012?"
TEXT = "Mira served as archivist in 2012."
SCHEMA = Path("schemas/stage_trace.schema.json")


def _request(question=QUESTION, text=TEXT):
    return {"question": question, "document": {"document_id": "mira.txt", "text": text}}


def _stages(trace):
    return {item["stage"]: item for item in trace["stages"]}


@pytest.mark.parametrize(
    ("question", "text", "reason"),
    [
        (QUESTION, TEXT, "VERIFIED_EVIDENCE"),
        ("What role did Mira hold?", TEXT, "QUERY_TIME_UNRESOLVED"),
        ("In 2012, what role did Mira hold?", TEXT, "QUESTION_SCOPE_UNRESOLVED"),
        (QUESTION, "Mira was appointed archivist in 2012.", "NO_SCOPED_ASSERTIONS"),
        (
            QUESTION,
            "Mira served as archivist and trainer in 2012.",
            "UNRESOLVED_SCOPED_ASSERTION",
        ),
        (
            QUESTION,
            "Mira served as archivist since 2010.",
            "MISSING_RESOLVED_EVIDENCE_TIME",
        ),
        ("What role did Mira hold in 2020?", TEXT, "DISJOINT_INTERVALS"),
    ],
)
def test_trace_preserves_public_output_and_all_dispositions(question, text, reason):
    request = _request(question, text)
    events = []
    public = answer_question(request)
    assert answer_question(request, trace_sink=events.append) == public
    assert public["result"]["reason_codes"][0] == reason
    [trace] = events
    Draft202012Validator(json.loads(SCHEMA.read_bytes())).validate(trace)
    assert [item["stage"] for item in trace["stages"]] == list(STAGES)
    assert trace["final"]["reason_codes"] == public["result"]["reason_codes"]
    assert all(
        item["reason_codes"]
        for item in trace["stages"]
        if item["status"] in {"FAILED", "SKIPPED"}
    )
    serialized = json.dumps(trace)
    assert question not in serialized
    assert text not in serialized
    stages = _stages(trace)
    if reason == "NO_SCOPED_ASSERTIONS":
        assert stages["document_segmentation"]["output_count"] == 1
        assert stages["assertion_extraction"]["output_count"] == 0
        assert stages["evidence_grounding"]["entered"] is False
        assert stages["consistency"]["entered"] is True
        assert stages["consistency"]["eligible"] is False


def test_provenance_ids_are_stable_and_unicode_offsets_are_exact():
    text = "Le café était fermé. " + TEXT
    captured = []
    result = answer_question(_request(text=text), trace_sink=captured.append)
    answer_question(_request(text=text), trace_sink=captured.append)
    a, b = captured
    assert a == b
    digest = hashlib.sha256(text.encode()).hexdigest()
    assert a["document"] == {"document_id": "mira.txt", "sha256": digest}
    ids = {candidate["candidate_id"] for candidate in a["candidates"]}
    assert len(ids) == len(a["candidates"])
    for item in a["stages"]:
        assert set(item["candidate_refs"]) <= ids
    for candidate in a["candidates"]:
        assert candidate["document_sha256"] == digest
        assert set(candidate["parent_candidate_ids"]) <= ids
        span, segment = candidate["span"], candidate["segment_span"]
        assert (
            0
            <= segment["start"]
            <= span["start"]
            < span["end"]
            <= segment["end"]
            <= len(text)
        )
        assert text[span["start"] : span["end"]] in {TEXT, "archivist", "in 2012"}
    assert result["result"]["candidate_answers"][0]["answer"] == "archivist"
    [attachment] = _stages(a)["temporal_attachment"]["metadata"]["attachments"]
    cue = attachment["cue_span"]
    assert text[cue["start"] : cue["end"]] == "in 2012"


def test_sink_failure_does_not_escape_or_mutate_result():
    def fail(trace):
        trace["final"]["reason_codes"].clear()
        raise OSError("trace sink failed")

    assert answer_question(_request(), trace_sink=fail) == answer_question(_request())


def test_invalid_request_trace_has_no_unsanitized_metadata():
    seen = []
    request = {**_request(), "gold_answers": ["secret"]}
    with pytest.raises(ValueError, match="unexpected fields"):
        answer_question(request, trace_sink=seen.append)
    [trace] = seen
    assert _stages(trace)["request_validation"]["status"] == "FAILED"
    assert "secret" not in json.dumps(trace)


class _Scorer:
    def __init__(self, scores):
        self.scores = scores
        self.calls = []

    def score(self, question, context):
        self.calls.append((question, context))
        return self.scores


def test_trace_has_no_effect_on_scorer_order_calls_or_random_state():
    start = TEXT.index("archivist")
    scores = EvidenceScore(SpanCandidate(start, start + 9, "archivist", -10.0), 0.0, 1)
    calibration = MarginCalibration(-7.0, 0.9, 0.2)
    off, on = _Scorer(scores), _Scorer(scores)
    state = random.getstate()
    seen = []
    a = answer_question(_request(), scorer=off, calibration=calibration)
    b = answer_question(
        _request(), scorer=on, calibration=calibration, trace_sink=seen.append
    )
    assert a == b
    assert off.calls == on.calls == [(QUESTION, TEXT)]
    assert random.getstate() == state
    assert _stages(seen[0])["answerability"]["metadata"]["calibration_vetoed"] is True
    assert _stages(seen[0])["candidate_scoring"]["metadata"]["invoked"] is True


def test_cli_trace_parity_and_exclusive_sink(tmp_path, capsys):
    doc = tmp_path / "mira.txt"
    doc.write_text(TEXT, encoding="utf8")
    sidecar = tmp_path / "trace.json"
    argv = ["ask", "--document", str(doc), "--question", QUESTION]
    assert main(argv) == 0
    expected = json.loads(capsys.readouterr().out)
    assert main(argv + ["--trace-output", str(sidecar)]) == 0
    assert (
        json.loads(capsys.readouterr().out) == expected == answer_question(_request())
    )
    captured = sidecar.read_bytes()
    direct = []
    answer_question(_request(), trace_sink=direct.append)
    assert json.loads(captured) == direct[0]
    assert main(argv + ["--trace-output", str(sidecar)]) == 0
    assert json.loads(capsys.readouterr().out) == expected
    assert sidecar.read_bytes() == captured


def test_benchmark_and_direct_core_trace_parity():
    span = TEXT.index("archivist")
    scores = EvidenceScore(SpanCandidate(span, span + 9, "archivist", 1.0), 0.0, 1)
    captured, direct = [], []
    before = model_variants(_request(), scores, -7.0)
    assert (
        model_variants(_request(), scores, -7.0, trace_sink=captured.append) == before
    )
    public = answer_question(
        _request(), scorer=_Scorer(scores), trace_sink=direct.append
    )
    [trace] = captured
    benchmark = trace.pop("benchmark")
    assert trace == direct[0]
    assert benchmark["full_decision"] == public["result"]["decision"]
    assert benchmark["external_score_status"] == "PRECOMPUTED"
    [scored] = _stages(trace)["candidate_scoring"]["candidate_refs"]
    assert benchmark["external_candidate"]["candidate_id"] == scored


@pytest.mark.parametrize(
    ("null_score", "core_reason"),
    [(15.0, "QA_MARGIN_BELOW_THRESHOLD"), (None, "QA_MARGIN_MISSING")],
)
def test_benchmark_local_margin_veto_matches_decision_with_its_own_reason(
    null_score, core_reason
):
    start = TEXT.index("archivist")
    scores = EvidenceScore(
        SpanCandidate(start, start + 9, "archivist", 1.0), null_score, 1
    )
    captured = []
    variants, eligible = model_variants(
        _request(), scores, -7.0, trace_sink=captured.append
    )
    report = answer_question(
        _request(),
        scorer=_Scorer(scores),
        calibration=MarginCalibration(-7.0, 0.9, 0.2),
    )
    [trace] = captured
    Draft202012Validator(json.loads(SCHEMA.read_bytes())).validate(trace)
    assert eligible["full"].answers == ("archivist",)
    assert not variants["full"].answers
    assert (
        report["result"]["decision"] == trace["benchmark"]["full_decision"] == "ABSTAIN"
    )
    assert report["result"]["reason_codes"] == [core_reason]
    assert trace["benchmark"]["full_reason_codes"] == ["QA_MARGIN_BELOW_THRESHOLD"]


def test_verifier_and_public_reasons_are_both_present():
    seen = []
    text = (
        TEXT + " Mira served as director in 2012. Mira never served as teacher in 2012."
    )
    request = _request(text=text)
    report = answer_question(request, trace_sink=seen.append)
    assert report == answer_question(request)
    [trace] = seen
    expected = ["UNRESOLVED_SCOPED_ASSERTION", "RELATION_CARDINALITY_UNKNOWN"]
    assert all(code in trace["final"]["reason_codes"] for code in expected)
    [pair] = _stages(trace)["consistency"]["metadata"]["reported_pairs"]
    assert pair["reason_code"] == "RELATION_CARDINALITY_UNKNOWN"
    assert len(pair["candidate_refs"]) == 2


def test_trace_omits_unstructured_third_party_score_reason():
    seen = []
    scores = EvidenceScore(None, None, 0, TEXT)
    report = answer_question(_request(), scorer=_Scorer(scores), trace_sink=seen.append)
    assert report == answer_question(_request(), scorer=_Scorer(scores))
    assert TEXT not in json.dumps(seen)
    assert "UNSAFE_REASON_CODE" in seen[0]["final"]["reason_codes"]
