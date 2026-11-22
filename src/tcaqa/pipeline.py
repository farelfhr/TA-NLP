"""Offline service for one English question and one supplied document."""

import math
import re
from collections.abc import Mapping
from dataclasses import asdict
from typing import Protocol

from tcaqa.answerability.policy import MarginCalibration, decide_answerability
from tcaqa.baseline.scoring import EvidenceScore
from tcaqa.temporal.intervals import validity_windows
from tcaqa.temporal.normalization import TemporalMention
from tcaqa.temporal.parser import parse_question_time
from tcaqa.trace import TraceRecorder, TraceSink, deliver
from tcaqa.verification.consistency import Cardinality, verify_candidates
from tcaqa.verification.evidence import Document, extract_literal_claims

_NAME_WORD = r"[^\W_]+(?:[-'’][^\W_]+)*"
_SUBJECT = rf"(?P<subject>{_NAME_WORD}(?:\s+{_NAME_WORD})*)"
_QUESTION_FORMS = {
    "P39": (
        rf"(?:what|which) (?:roles?|positions?|offices?) did {_SUBJECT} (?:hold|take)",
        rf"what was the position of {_SUBJECT}",
        rf"{_SUBJECT} took which position",
    ),
    "P54": (
        rf"which (?:teams?|clubs?) did {_SUBJECT} play for",
        rf"which team did the player {_SUBJECT} belong to",
        rf"{_SUBJECT} played for which team",
    ),
    "P108": (
        rf"(?:who|which employers?) did {_SUBJECT} work for",
        rf"what was the name of the employer {_SUBJECT} work for",
        rf"{_SUBJECT} was an employee for whom",
    ),
    "P166": (
        rf"(?:what|which) awards? did {_SUBJECT} (?:receive|win)",
        rf"{_SUBJECT} received which award",
        rf"what award was endowed to {_SUBJECT}",
    ),
}
_QUESTION_PATTERNS = tuple(
    (relation, re.compile(pattern, re.IGNORECASE))
    for relation, patterns in _QUESTION_FORMS.items()
    for pattern in patterns
)
_AMBIGUOUS_SUBJECT = re.compile(
    r"\b(?:and|or|while|who|which|not|only|both|just|right|exactly|"
    r"immediately|currently|before|after|during|since|until)\b",
    re.IGNORECASE,
)


class SpanScorer(Protocol):
    """Extract a scored span with offsets into the unmodified document."""

    def score(self, question: str, context: str) -> EvidenceScore: ...


def _object_fields(
    value: object, allowed: set[str], field: str
) -> Mapping[str, object]:
    if not isinstance(value, Mapping):
        raise ValueError(f"{field} must be an object")
    if value.keys() - allowed:
        unknown = ", ".join(sorted(map(str, value.keys() - allowed)))
        raise ValueError(f"{field} has unexpected fields ({unknown})")
    return value


def _optional_text(value: object, field: str) -> None:
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{field} must be text or null")


def _document(value: object) -> Document:
    data = _object_fields(
        value, {"document_id", "text", "title", "paragraphs"}, "document"
    )
    _optional_text(data.get("title"), "document title")
    document = Document(data.get("document_id"), data.get("text"))
    entries = data.get("paragraphs", [])
    if not isinstance(entries, list):
        raise ValueError("document paragraphs must be an array")
    paragraphs = []
    ids = set()
    for raw in entries:
        entry = _object_fields(
            raw,
            {"paragraph_id", "title", "text", "start_char", "end_char"},
            "paragraph",
        )
        paragraph_id, text = entry.get("paragraph_id"), entry.get("text")
        if type(paragraph_id) not in (str, int) or paragraph_id in ids:
            raise ValueError("paragraph IDs must be unique strings or integers")
        ids.add(paragraph_id)
        _optional_text(entry.get("title"), "paragraph title")
        if not isinstance(text, str):
            raise ValueError(f"paragraph {paragraph_id} text must be a string")
        start, stop = entry.get("start_char"), entry.get("end_char")
        if start is None and stop is None:
            start = document.text.find(text)
            if not text or start < 0 or document.text.find(text, start + 1) >= 0:
                raise ValueError(f"paragraph {paragraph_id} needs exact source offsets")
            stop = start + len(text)
        if (
            type(start) is not int
            or type(stop) is not int
            or not 0 <= start <= stop <= len(document.text)
            or text != document.text[start:stop]
        ):
            raise ValueError(
                f"paragraph {paragraph_id} must equal its stated source slice"
            )
        paragraphs.append({**entry, "start_char": start, "end_char": stop})
    paragraphs.sort(key=lambda item: (item["start_char"], item["end_char"]))
    if any(
        left["end_char"] > right["start_char"]
        for left, right in zip(paragraphs, paragraphs[1:])
    ):
        raise ValueError("document paragraphs must have nonoverlapping source offsets")
    return Document(document.document_id, document.text, tuple(paragraphs))


def _question_scope(question: str, time: TemporalMention) -> tuple[str, str] | None:
    start, end = time.start_char, time.end_char
    if (
        start is None
        or end is None
        or start == 0
        or not question[start - 1].isspace()
        or question[end:].strip() not in ("", "?")
    ):
        return None
    body = " ".join(question[:start].split())
    for relation, pattern in _QUESTION_PATTERNS:
        match = pattern.fullmatch(body)
        if match and not _AMBIGUOUS_SUBJECT.search(match["subject"]):
            return match["subject"], relation
    return None


def _abstain(report: dict, reason: str, explanation: str) -> None:
    result = report["result"]
    other_reasons = [
        code
        for code in result["reason_codes"]
        if code not in (reason, "VERIFIED_EVIDENCE")
    ]
    result.update(
        decision="ABSTAIN",
        answerability_status="UNCERTAIN",
        candidate_answers=[],
        reason_codes=[reason, *other_reasons],
        explanation=explanation,
    )


def _check_model_span(scores: EvidenceScore, text: str) -> None:
    span = scores.candidate
    if span is not None and (
        type(span.start_char) is not int
        or type(span.end_char) is not int
        or not 0 <= span.start_char < span.end_char <= len(text)
        or span.text != text[span.start_char : span.end_char]
        or not span.text.strip()
    ):
        raise ValueError("the scorer must return an exact, nonblank document span")
    for value in (span.score if span else None, scores.null_score, scores.margin):
        if value is not None and not math.isfinite(value):
            raise ValueError("the scorer returned a nonfinite score")


def _require_model_link(
    report: dict, verification: dict, scores: EvidenceScore
) -> None:
    if verification["consistency_findings"]:
        return
    span = scores.candidate
    if span is None:
        _abstain(
            report,
            scores.reason_code or "MODEL_NO_CANDIDATE",
            "The span scorer found no candidate in the supplied document."
            if scores.reason_code != "QUESTION_TOO_LONG"
            else "The question is too long for the scorer's context window.",
        )
        return
    anchored = {
        record["evidence_id"]
        for record in verification["evidence_records"]
        for value in record["evidence_spans"][1:]
        if (value["start_char"], value["end_char"], value["text"])
        == (span.start_char, span.end_char, span.text)
    }
    matches = {
        evidence_id
        for candidate in verification["result"]["candidate_answers"]
        for evidence_id in candidate["evidence_ids"]
    }
    if not anchored:
        _abstain(
            report,
            "MODEL_SPAN_NOT_LINKED",
            "The model's exact span could not be linked to a verified assertion for the question.",
        )
    elif matches and not matches.intersection(anchored):
        _abstain(
            report,
            "MODEL_SPAN_OUTSIDE_VERIFIED_EVIDENCE",
            "The model selected an occurrence outside the evidence verified for the requested time.",
        )


def _use_cited_answer_text(report: dict) -> None:
    records = {record["evidence_id"]: record for record in report["evidence_records"]}
    for candidate in report["result"]["candidate_answers"]:
        primary = records[candidate["evidence_ids"][0]]
        candidate["answer"] = primary["evidence_spans"][-1]["text"]


def answer_question(
    request: Mapping[str, object],
    *,
    scorer: SpanScorer | None = None,
    calibration: MarginCalibration | None = None,
    trace_sink: TraceSink | None = None,
) -> dict:
    """Validate a canonical runtime request and return its decision and provenance."""
    if trace_sink is None:
        return _answer_question(request, scorer=scorer, calibration=calibration)
    trace = TraceRecorder(scored=scorer is not None, calibration=calibration)
    try:
        report = _answer_question(
            request, scorer=scorer, calibration=calibration, trace=trace
        )
    except Exception:
        deliver(trace_sink, trace.envelope(None))
        raise
    deliver(trace_sink, trace.envelope(report))
    return report


def _answer_question(
    request: Mapping[str, object],
    *,
    scorer: SpanScorer | None,
    calibration: MarginCalibration | None,
    trace: TraceRecorder | None = None,
) -> dict:
    request = _object_fields(
        request,
        {"question", "document", "request_id", "language", "metadata"},
        "request",
    )
    question = request.get("question")
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be nonblank text")
    if request.get("language", "en") != "en":
        raise ValueError("question language must be en")
    _optional_text(request.get("request_id"), "request ID")
    if "metadata" in request and not isinstance(request["metadata"], Mapping):
        raise ValueError("request metadata must be an object")
    document = _document(request.get("document"))
    if calibration is not None and scorer is None:
        raise ValueError(
            "calibration requires a scorer that uses the calibrated model settings"
        )

    if trace is not None:
        trace.validated(request.get("request_id"), question, document)
    query = parse_question_time(question)
    report = {
        "request_id": request.get("request_id"),
        "document_id": document.document_id,
        "question": question,
        "query_time": query.to_dict(),
        "question_scope": None,
        "extraction": {
            "mode": "scored_top_span" if scorer is not None else "literal_rules",
            "model": None,
            "unresolved_assertions": [],
        },
        "result": {
            "query_interval": query.interval.to_dict(),
            "temporal_status": "UNKNOWN",
            "evidence_status": "UNKNOWN",
            "consistency_status": "UNKNOWN",
            "reason_codes": [],
        },
        "confidence_assessment": None,
        "relation_cardinality": "unknown",
        "evidence_records": [],
        "evidence_findings": [],
        "candidate_findings": [],
        "consistency_findings": [],
    }
    windows = validity_windows(query)
    if trace is not None:
        trace.query(report["query_time"], windows)
    if windows is None:
        _abstain(
            report,
            "QUERY_TIME_UNRESOLVED",
            "The requested time could not be resolved to a comparison interval.",
        )
        return report
    if trace is not None:
        trace.current = "question_scope"
    scope = _question_scope(question, query)
    if trace is not None:
        trace.event(
            "question_scope",
            "PASSED" if scope is not None else "FAILED",
            1,
            int(scope is not None),
            reasons=[] if scope is not None else ["QUESTION_SCOPE_UNRESOLVED"],
            relation=scope[1] if scope is not None else None,
        )
        trace.current = "document_segmentation"
    if scope is None:
        _abstain(
            report,
            "QUESTION_SCOPE_UNRESOLVED",
            "The question did not match a supported subject and relation pattern.",
        )
        return report
    subject, relation = scope
    cardinality: Cardinality = "multi_valued" if relation == "P166" else "unknown"
    report["question_scope"] = {"subject": subject, "relation": relation}
    claims, unresolved = extract_literal_claims(
        document,
        subject=subject,
        relation=relation,
        segment_observer=trace.segment if trace is not None else None,
    )
    if trace is not None:
        trace.extracted(claims, unresolved)
    report["extraction"]["unresolved_assertions"] = [
        asdict(span) for span in unresolved
    ]
    scores = (
        scorer.score(question, document.text) if scorer is not None and claims else None
    )
    if scores is not None:
        _check_model_span(scores, document.text)
        report["extraction"]["model"] = {**asdict(scores), "null_margin": scores.margin}
        candidates = [scores.candidate.text] if scores.candidate is not None else []
    else:
        candidates = [claim.object for claim in claims]
    if trace is not None:
        trace.generated(scores, len(candidates))
    verification = verify_candidates(
        document,
        subject=subject,
        relation=relation,
        query=query,
        candidates=candidates,
        claims=claims,
        cardinality=cardinality,
    )
    if trace is not None:
        trace.verified(verification)
    report.update(
        decide_answerability(
            verification,
            calibration=calibration,
            null_margin=scores.margin
            if scores is not None and calibration is not None
            else None,
        )
    )
    if trace is not None:
        trace.decided(verification, report)
    if unresolved and report["result"]["consistency_status"] != "CONFLICT":
        report["result"]["consistency_status"] = "UNKNOWN"
        _abstain(
            report,
            "UNRESOLVED_SCOPED_ASSERTION",
            "A statement in the requested scope could not be resolved to a single affirmative fact. See the source span in the extraction details.",
        )
    elif not claims:
        _abstain(
            report,
            "NO_SCOPED_ASSERTIONS",
            "No supported statement form for the requested subject and relation was found in the supplied document.",
        )
    elif scores is not None:
        _require_model_link(report, verification, scores)
    else:
        _use_cited_answer_text(report)
    return report
