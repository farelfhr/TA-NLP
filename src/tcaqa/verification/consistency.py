"""Verify supplied candidates and detect conflicts in the requested time window."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations
from typing import Literal

from tcaqa.temporal.intervals import (
    DayWindow,
    MatchStatus,
    TemporalMatch,
    match_intervals,
    validity_windows,
)
from tcaqa.temporal.normalization import TemporalMention
from tcaqa.temporal.parser import parse_question_time
from tcaqa.verification.evidence import (
    Document,
    EvidenceCheck,
    EvidenceClaim,
    EvidenceSpan,
    EvidenceStatus,
    build_evidence_record,
    text_key,
)

type Cardinality = Literal["exclusive", "multi_valued", "unknown"]
type ConsistencyStatus = Literal["CONSISTENT", "CONFLICT", "UNKNOWN"]

_MATCH_PRIORITY: tuple[MatchStatus, ...] = ("MATCH", "PARTIAL", "UNKNOWN", "NO_MATCH")


@dataclass(frozen=True)
class _Assessment:
    evidence: EvidenceCheck
    scoped: bool
    temporal: TemporalMatch | None

    @property
    def claim(self) -> EvidenceClaim:
        return self.evidence.record.claim

    @property
    def reason_code(self) -> str:
        if not self.scoped:
            return "FACT_SCOPE_MISMATCH"
        return self.evidence.reason_code

    @property
    def temporal_reason(self) -> str | None:
        if self.temporal is None:
            return None
        if self.temporal.reason_code == "EVIDENCE_UNRESOLVED":
            reason = self.evidence.record.valid_time.reason_code
            if reason in (
                "OPEN_EVIDENCE_SCOPE_UNRESOLVED",
                "BARE_EVIDENCE_DATE_UNRESOLVED",
            ):
                return reason
            return "EVIDENCE_TIME_UNRESOLVED"
        return self.temporal.reason_code

    def to_dict(self) -> dict:
        return {
            "evidence_id": self.claim.evidence_id,
            "object_id": self.claim.object_id,
            "scope_matches": self.scoped,
            "evidence_status": self.evidence.status if self.scoped else "UNSUPPORTED",
            "reason_code": self.reason_code,
            "explanation": self.evidence.explanation
            if self.scoped
            else "The subject or relation differs from the request.",
            "valid_time_reason_code": self.evidence.record.valid_time.reason_code,
            "valid_time_mention": self.evidence.record.valid_time.to_dict(),
            "temporal_reason_code": self.temporal_reason,
            "temporal": self.temporal.to_dict() if self.temporal is not None else None,
        }


def _aggregate_temporal(items: Sequence[_Assessment]) -> MatchStatus:
    seen = {item.temporal.status for item in items if item.temporal is not None}
    return next((status for status in _MATCH_PRIORITY if status in seen), "UNKNOWN")


def _aggregate_evidence(items: Sequence[_Assessment]) -> EvidenceStatus:
    observed = {item.evidence.status for item in items if item.scoped}
    if "SUPPORTED" in observed:
        return "SUPPORTED"
    if "AMBIGUOUS" in observed:
        return "AMBIGUOUS"
    return "UNSUPPORTED" if items else "UNKNOWN"


def _intersect(*windows: DayWindow) -> DayWindow | None:
    start = max(window.start_day for window in windows)
    end = min(window.end_day_exclusive for window in windows)
    return DayWindow(start, end) if start < end else None


def _consistency(
    query: TemporalMention, assessments: Sequence[_Assessment], cardinality: Cardinality
) -> tuple[ConsistencyStatus, list[dict]]:
    relevant = [
        item
        for item in assessments
        if item.temporal is not None and item.temporal.status != "NO_MATCH"
    ]
    query_bounds = validity_windows(query)
    has_positive_time = any(
        item.temporal.status in ("MATCH", "PARTIAL") for item in relevant
    )
    default: ConsistencyStatus = "CONSISTENT" if has_positive_time else "UNKNOWN"
    if cardinality == "multi_valued":
        return default, []

    findings: list[dict] = []
    windows = {
        item.claim.evidence_id: validity_windows(item.evidence.record.valid_time)
        for item in relevant
    }
    for left, right in combinations(relevant, 2):
        a, b = left.claim, right.claim
        a_id = a.object_id.strip() if a.object_id is not None else None
        b_id = b.object_id.strip() if b.object_id is not None else None
        reviewed = a_id is not None and b_id is not None
        if reviewed and a_id == b_id:
            continue
        if not reviewed and text_key(a.object) == text_key(b.object):
            continue

        a_bounds, b_bounds = windows[a.evidence_id], windows[b.evidence_id]
        shared = None
        possible = [
            item.possible
            for item in (query_bounds, a_bounds, b_bounds)
            if item is not None
        ]
        if possible and _intersect(*possible) is None:
            continue
        if (
            query_bounds
            and a_bounds
            and b_bounds
            and a_bounds.guaranteed
            and b_bounds.guaranteed
        ):
            shared = _intersect(
                query_bounds.possible, a_bounds.guaranteed, b_bounds.guaranteed
            )

        status = "UNKNOWN"
        if cardinality == "unknown":
            reason = "RELATION_CARDINALITY_UNKNOWN"
            explanation = "The scope has no reviewed exclusivity policy for potentially simultaneous values."
        elif not reviewed:
            reason = "OBJECT_IDENTITY_UNKNOWN"
            explanation = (
                "Potentially simultaneous values lack reviewed object identities."
            )
        elif shared is None:
            reason = "OVERLAP_NOT_ESTABLISHED"
            explanation = "The facts may overlap in the requested time, and their shared days remain uncertain."
        else:
            status = "CONFLICT"
            reason = "EXCLUSIVE_FACT_CONFLICT"
            explanation = "Two distinct reviewed values hold on shared days in this exclusive relation."
        findings.append(
            {
                "status": status,
                "reason_code": reason,
                "explanation": explanation,
                "evidence_ids": [a.evidence_id, b.evidence_id],
                "guaranteed_overlap": shared.to_dict() if shared is not None else None,
            }
        )

    if any(item["status"] == "CONFLICT" for item in findings):
        return "CONFLICT", findings
    return ("UNKNOWN" if findings else default), findings


def verify_candidates(
    document: Document,
    *,
    subject: str,
    relation: str,
    query: TemporalMention,
    candidates: Sequence[str],
    claims: Sequence[EvidenceClaim],
    cardinality: Cardinality = "unknown",
) -> dict:
    """Return a strict verification gate and source-resolved diagnostics."""
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("request subject must be a nonblank string")
    if not isinstance(relation, str) or not relation.strip():
        raise ValueError("request relation must be a nonblank string")
    if isinstance(candidates, str) or any(
        not isinstance(value, str) or not value.strip() for value in candidates
    ):
        raise ValueError("candidates must contain nonblank strings")
    if cardinality not in ("exclusive", "multi_valued", "unknown"):
        raise ValueError("cardinality must be exclusive, multi_valued or unknown")
    if len({claim.evidence_id for claim in claims}) != len(claims):
        raise ValueError("evidence IDs must be unique within a request")

    assessments = []
    for claim in claims:
        check = build_evidence_record(document, claim)
        scoped = (
            text_key(claim.subject) == text_key(subject)
            and claim.relation.strip().upper() == relation.strip().upper()
        )
        temporal = (
            match_intervals(query, check.record.valid_time)
            if scoped and check.status == "SUPPORTED"
            else None
        )
        assessments.append(_Assessment(check, scoped, temporal))

    consistency, conflicts = _consistency(query, assessments, cardinality)
    candidates_by_key: dict[str, str] = {}
    for candidate in candidates:
        candidates_by_key.setdefault(text_key(candidate), candidate)

    candidate_findings = []
    matched_answers = []
    applicable = []
    reasons = [item["reason_code"] for item in conflicts]
    for key, answer in candidates_by_key.items():
        related = [item for item in assessments if text_key(item.claim.object) == key]
        applicable.extend(related)
        matched = [
            item.claim.evidence_id
            for item in related
            if item.temporal is not None and item.temporal.status == "MATCH"
        ]
        codes = [
            item.temporal_reason or item.reason_code
            for item in related
            if item.temporal is None or item.temporal.status != "MATCH"
        ]
        if not related:
            codes.append("CANDIDATE_WITHOUT_EVIDENCE")
        if matched:
            matched_answers.append({"answer": answer, "evidence_ids": matched})
        else:
            reasons.extend(codes)
        candidate_findings.append(
            {
                "answer": answer,
                "evidence_ids": [item.claim.evidence_id for item in related],
                "matched_evidence_ids": matched,
                "temporal_status": _aggregate_temporal(related),
                "evidence_status": _aggregate_evidence(related),
                "reason_codes": list(dict.fromkeys(codes)),
            }
        )

    can_answer = bool(matched_answers) and consistency == "CONSISTENT"
    if can_answer:
        reasons = ["VERIFIED_EVIDENCE"]
        explanation = "The returned candidates have exact document support, temporal matches and consistent supplied facts."
    elif consistency == "CONFLICT":
        explanation = "Incompatible exclusive facts overlap in the requested time."
    elif consistency == "UNKNOWN" and conflicts:
        explanation = "The supplied facts leave a potentially relevant consistency issue unresolved."
    else:
        explanation = (
            "The supplied evidence does not establish full support for a candidate."
        )
        if not candidates_by_key:
            reasons.append("NO_CANDIDATES")
    if not reasons:
        reasons.append("UNVERIFIED_EVIDENCE")

    return {
        "result": {
            "decision": "ANSWER" if can_answer else "ABSTAIN",
            "query_interval": query.interval.to_dict(),
            "temporal_status": _aggregate_temporal(applicable),
            "evidence_status": _aggregate_evidence(applicable),
            "consistency_status": consistency,
            "answerability_status": "ANSWERABLE" if can_answer else "UNCERTAIN",
            "candidate_answers": matched_answers if can_answer else [],
            "reason_codes": list(dict.fromkeys(reasons)),
            "explanation": explanation,
        },
        "relation_cardinality": cardinality,
        "evidence_records": [item.evidence.record.to_dict() for item in assessments],
        "evidence_findings": [item.to_dict() for item in assessments],
        "candidate_findings": candidate_findings,
        "consistency_findings": conflicts,
    }


def verify_request(payload: Mapping[str, object]) -> dict:
    """Read the verifier's single-document JSON input."""
    if not isinstance(payload, Mapping):
        raise ValueError("verification input must be an object")
    request = payload["request"]
    if not isinstance(request, Mapping) or request.get("language", "en") != "en":
        raise ValueError("request must be an English single-document question object")
    source = request["document"]
    if not isinstance(source, Mapping):
        raise ValueError("request document must be an object")
    question = request["question"]
    if not isinstance(question, str) or not question.strip():
        raise ValueError("question must be a nonblank string")
    document = Document(
        source["document_id"], source["text"], tuple(source.get("paragraphs", ()))
    )
    raw_claims = payload["claims"]
    candidates = payload["candidates"]
    if not isinstance(raw_claims, list) or not isinstance(candidates, list):
        raise ValueError("claims and candidates must be arrays")
    claims = []
    for raw in raw_claims:
        if not isinstance(raw, dict) or not isinstance(raw.get("span"), dict):
            raise ValueError("each claim needs a span object")
        claims.append(EvidenceClaim(**{**raw, "span": EvidenceSpan(**raw["span"])}))
    return verify_candidates(
        document,
        subject=payload["subject"],
        relation=payload["relation"],
        query=parse_question_time(question),
        candidates=candidates,
        claims=claims,
        cardinality=payload.get("cardinality", "unknown"),
    )
