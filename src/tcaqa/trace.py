"""Opt-in observations of the existing offline QA pipeline."""

import hashlib
import json
import re
from collections import Counter
from collections.abc import Callable
from pathlib import Path

from tcaqa.verification.evidence import Document

STAGES = (
    "request_validation",
    "query_time_parse",
    "query_time_resolution",
    "question_scope",
    "document_segmentation",
    "assertion_extraction",
    "candidate_scoring",
    "candidate_generation",
    "evidence_grounding",
    "temporal_attachment",
    "temporal_matching",
    "consistency",
    "answerability",
    "final_decision",
)
TraceSink = Callable[[dict], None]


def digest(*parts: object) -> str:
    return hashlib.sha256(json.dumps(parts, separators=(",", ":")).encode()).hexdigest()


def _span(start, end):
    return {"start": start, "end": end}


def candidate_id(document, kind, origin, start, end, parents=()) -> str:
    return "cand-" + digest(document, kind, origin, start, end, parents)


def reason_codes(reasons) -> list[str]:
    return list(
        dict.fromkeys(
            reason if re.fullmatch(r"[A-Z][A-Z0-9_]*", reason) else "UNSAFE_REASON_CODE"
            for reason in reasons
            if reason
        )
    )


def _mention_offsets(mention):
    if mention["start_char"] is None or mention["end_char"] is None:
        return None
    return _span(mention["start_char"], mention["end_char"])


def deliver(sink: TraceSink, record: dict) -> None:
    """Isolate a sidecar consumer from the public QA path."""
    try:
        sink(record)
    except Exception:
        pass


class TraceRecorder:
    def __init__(self, *, scored: bool, calibration) -> None:
        self.document = {"document_id": None, "sha256": None}
        self.request_id = None
        self.question_hash = None
        self.pipeline = {
            "version": "0.1.0",
            "config_id": digest(
                "scored_top_span" if scored else "literal_rules",
                calibration.threshold if calibration is not None else None,
            ),
        }
        self.scored = scored
        self.events = {}
        self.segments: list[tuple[int, int]] = []
        self.candidates = {}
        self.claims = {}
        self.current = "request_validation"

    def event(
        self,
        stage,
        status,
        inputs=0,
        outputs=0,
        *,
        entered=True,
        eligible=True,
        reasons=(),
        refs=(),
        **metadata,
    ) -> None:
        self.events[stage] = {
            "stage": stage,
            "status": status,
            "entered": entered,
            "eligible": eligible,
            "input_count": inputs,
            "output_count": outputs,
            "reason_codes": reason_codes(reasons),
            "candidate_refs": list(refs),
            "metadata": metadata,
        }

    def validated(self, request_id, question: str, document: Document) -> None:
        self.request_id = request_id
        self.question_hash = digest(question)
        self.document = {
            "document_id": document.document_id,
            "sha256": hashlib.sha256(
                document.text.encode("utf-8", "surrogatepass")
            ).hexdigest(),
        }
        self.paragraph_count = len(document.paragraphs)
        self.event("request_validation", "PASSED", 1, 1)
        self.current = "query_time_parse"

    def query(self, mention: dict, windows) -> None:
        cue = _mention_offsets(mention)
        reason = mention["reason_code"]
        selected = cue is not None and reason != "MULTIPLE_TEMPORAL_EXPRESSIONS"
        self.event(
            "query_time_parse",
            "PASSED" if selected else "FAILED",
            1,
            int(selected),
            reasons=[reason or ("NO_SELECTED_TIME_CUE" if cue is None else None)],
            cue_span=cue if selected else None,
            ambiguous_cue_range=cue
            if reason == "MULTIPLE_TEMPORAL_EXPRESSIONS"
            else None,
            operator=mention["interval"]["operator"],
            normalization_status=mention["interval"]["normalization_status"],
            cue_count=int(cue is not None)
            if reason != "MULTIPLE_TEMPORAL_EXPRESSIONS"
            else None,
        )
        self.event(
            "query_time_resolution",
            "PASSED" if windows is not None else "FAILED",
            1,
            int(windows is not None),
            reasons=[reason, "QUERY_TIME_UNRESOLVED"] if windows is None else [],
        )

    def segment(self, start: int, end: int) -> None:
        self.segments.append((start, end))

    def candidate(self, kind, origin, start, end, parents=()):
        identifier = candidate_id(self.document, kind, origin, start, end, parents)
        segment = next(
            (
                (left, right)
                for left, right in self.segments
                if left <= start < end <= right
            ),
            None,
        )
        self.candidates[identifier] = {
            "candidate_id": identifier,
            "candidate_type": kind,
            "origin": origin,
            "document_id": self.document["document_id"],
            "document_sha256": self.document["sha256"],
            "span": _span(start, end),
            "segment_id": "segment-" + digest(self.document, *segment)
            if segment
            else None,
            "segment_span": _span(*segment) if segment else None,
            "parent_candidate_ids": list(parents),
        }
        return identifier

    def extracted(self, claims, unresolved) -> None:
        self.event(
            "document_segmentation",
            "PASSED" if self.segments else "FAILED",
            1,
            len(self.segments),
            reasons=[] if self.segments else ["NO_SEGMENTS"],
            explicit_paragraph_count=self.paragraph_count,
        )
        for item in claims:
            self.claims[item.evidence_id] = self.candidate(
                "ASSERTION_HYPOTHESIS", "RULE", item.span.start_char, item.span.end_char
            )
        fragments = [
            self.candidate(
                "UNRESOLVED_ASSERTION", "RULE", span.start_char, span.end_char
            )
            for span in unresolved
        ]
        reasons = []
        if not claims:
            reasons.append("NO_SCOPED_ASSERTIONS")
        if fragments:
            reasons.append("UNRESOLVED_SCOPED_ASSERTION")
        self.event(
            "assertion_extraction",
            "PASSED" if claims else "FAILED",
            len(self.segments),
            len(claims),
            reasons=reasons,
            refs=[*self.claims.values(), *fragments],
            unresolved_count=len(fragments),
        )
        self.current = "candidate_scoring"

    def generated(self, scores, candidate_count: int) -> None:
        if scores is not None:
            span = scores.candidate
            refs = (
                [self.candidate("TOP_SPAN", "MODEL", span.start_char, span.end_char)]
                if span
                else []
            )
            self.event(
                "candidate_scoring",
                "PASSED" if refs else "FAILED",
                1,
                len(refs),
                refs=refs,
                reasons=[] if refs else [scores.reason_code or "MODEL_NO_CANDIDATE"],
                invoked=True,
                input_kind="QUESTION_DOCUMENT",
                input_candidate_refs=[],
                scope_claim_refs=list(self.claims.values()),
            )
        else:
            refs = list(self.claims.values())
            self.event(
                "candidate_scoring",
                "SKIPPED" if self.scored else "NOT_APPLICABLE",
                entered=False,
                eligible=False,
                invoked=False,
                reasons=[
                    "NO_SCOPED_ASSERTIONS" if self.scored else "SCORER_NOT_CONFIGURED"
                ],
            )
        self.event(
            "candidate_generation",
            "PASSED" if candidate_count else "FAILED",
            1 if scores is not None else len(self.claims),
            candidate_count,
            refs=refs,
            reasons=[] if candidate_count else ["NO_CANDIDATES"],
        )
        self.current = "evidence_grounding"

    def verified(self, verification: dict) -> None:
        findings = verification["evidence_findings"]
        grounded = [item for item in findings if item["evidence_status"] == "SUPPORTED"]
        supported_ids = {item["evidence_id"] for item in grounded}
        answer_refs = {}
        for record in verification["evidence_records"]:
            key = record["evidence_id"]
            if key not in supported_ids:
                continue
            for span in record["evidence_spans"][1:]:
                answer_refs[key] = self.candidate(
                    "ANSWER_EVIDENCE",
                    "VERIFIER",
                    span["start_char"],
                    span["end_char"],
                    (self.claims[key],),
                )
        self.answer_refs = answer_refs
        self.event(
            "evidence_grounding",
            "PASSED" if grounded else "FAILED" if findings else "SKIPPED",
            len(findings),
            len(grounded),
            entered=bool(findings),
            eligible=bool(findings),
            reasons=[item["reason_code"] for item in findings]
            or ["NO_SCOPED_ASSERTIONS"],
            refs=[*self.claims.values(), *answer_refs.values()],
            verifier_input_candidate_refs=list(
                self.events["candidate_generation"]["candidate_refs"]
            ),
        )
        attached = []
        time_reasons = []
        comparisons = Counter()
        match_reasons = []
        compared_refs = []
        for item in grounded:
            identifier = self.claims[item["evidence_id"]]
            mention = item["valid_time_mention"]
            attached.append(
                {
                    "candidate_id": identifier,
                    "cue_span": _mention_offsets(mention),
                    "normalization_status": mention["interval"]["normalization_status"],
                }
            )
            time_reasons.append(item["valid_time_reason_code"])
            if item["temporal"] is not None:
                comparisons[item["temporal"]["status"]] += 1
                compared_refs.append(identifier)
                match_reasons.extend(
                    [item["temporal"]["reason_code"], item["temporal_reason_code"]]
                )
        resolved = sum(
            entry["normalization_status"] == "normalized" for entry in attached
        )
        self.event(
            "temporal_attachment",
            "PASSED" if resolved else "FAILED" if grounded else "SKIPPED",
            len(grounded),
            resolved,
            entered=bool(grounded),
            eligible=bool(grounded),
            refs=[entry["candidate_id"] for entry in attached],
            attachments=attached,
            reasons=time_reasons
            + (
                []
                if resolved
                else [
                    "EVIDENCE_TIME_UNRESOLVED" if grounded else "NO_GROUNDED_EVIDENCE"
                ]
            ),
        )
        self.event(
            "temporal_matching",
            "PASSED"
            if comparisons["MATCH"]
            else "FAILED"
            if comparisons
            else "SKIPPED",
            sum(comparisons.values()),
            comparisons["MATCH"],
            entered=bool(comparisons),
            eligible=bool(compared_refs),
            refs=compared_refs,
            outcomes=dict(comparisons),
            reasons=match_reasons or ["NO_COMPARABLE_EVIDENCE"],
        )
        result = verification["result"]
        consistency = verification["consistency_findings"]
        outcome = result["consistency_status"]
        self.event(
            "consistency",
            "PASSED" if outcome == "CONSISTENT" else "FAILED",
            len(grounded),
            len(consistency),
            eligible=bool(grounded),
            refs=[self.claims[item["evidence_id"]] for item in grounded],
            reasons=[item.get("reason_code") for item in consistency]
            or (
                ["NO_GROUNDED_EVIDENCE"]
                if not grounded
                else ["CONSISTENCY_UNRESOLVED"]
                if outcome != "CONSISTENT"
                else []
            ),
            outcome=outcome,
            pairs_evaluated=None,
            reported_pairs=[
                {
                    "candidate_refs": [
                        self.claims[key] for key in item["evidence_ids"]
                    ],
                    "reason_code": item["reason_code"],
                }
                for item in consistency
            ],
        )
        self.current = "answerability"

    def decided(self, verification: dict, report: dict) -> None:
        pre, post = verification["result"], report["result"]
        assessment = report["confidence_assessment"]
        eligible = pre["decision"] == "ANSWER"
        released = post["decision"] == "ANSWER"
        self.event(
            "answerability",
            "PASSED" if released else "FAILED",
            len(pre["candidate_answers"]),
            len(post["candidate_answers"]),
            eligible=eligible,
            reasons=[
                *pre["reason_codes"],
                *post["reason_codes"],
                *(
                    reason
                    for candidate in verification["candidate_findings"]
                    for reason in candidate["reason_codes"]
                ),
            ],
            calibration_invoked=assessment is not None,
            calibration_vetoed=eligible and not released and assessment is not None,
            margin_available=assessment is not None
            and assessment["null_margin"] is not None,
            calibration_passed=assessment["passes"] if assessment is not None else None,
            verifier_decision=pre["decision"],
            policy_decision=post["decision"],
            refs=self._answer_references(post),
        )

    def _answer_references(self, result: dict) -> list:
        return list(
            dict.fromkeys(
                self.answer_refs[key]
                for answer in result["candidate_answers"]
                for key in answer["evidence_ids"]
                if key in self.answer_refs
            )
        )

    def envelope(self, report: dict | None) -> dict:
        final = None
        if report is not None:
            result = report["result"]
            final = {
                key: result[key]
                for key in (
                    "decision",
                    "temporal_status",
                    "consistency_status",
                    "evidence_status",
                )
            }
            final["reason_codes"] = reason_codes(result["reason_codes"])
            self.event(
                "final_decision",
                "PASSED",
                1,
                len(result["candidate_answers"]),
                reasons=final["reason_codes"],
                refs=self._answer_references(result)
                if result["candidate_answers"]
                else [],
            )
            skip_reason = final["reason_codes"][0]
        else:
            skip_reason = "PIPELINE_ERROR"
            self.event(
                self.current,
                "FAILED",
                1,
                reasons=[
                    "INVALID_REQUEST"
                    if self.current == "request_validation"
                    else "PIPELINE_ERROR"
                ],
            )
        for stage in STAGES:
            if stage not in self.events:
                self.event(
                    stage,
                    "SKIPPED",
                    entered=False,
                    eligible=False,
                    reasons=[skip_reason],
                    **({"invoked": False} if stage == "candidate_scoring" else {}),
                )
        return {
            "schema_version": "1.0",
            "trace_id": "trace-"
            + digest(self.request_id, self.document, self.question_hash, self.pipeline),
            "request_id": self.request_id,
            "document": self.document,
            "pipeline": self.pipeline,
            "stages": [self.events[stage] for stage in STAGES],
            "candidates": list(self.candidates.values()),
            "final": final,
        }


def write_trace(path: Path, record: dict) -> None:
    """Write one local sidecar, with exclusive creation."""
    payload = json.dumps(record, ensure_ascii=True, allow_nan=False) + "\n"
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(payload)
