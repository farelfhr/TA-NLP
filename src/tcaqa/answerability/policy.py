"""Decide from trusted, source-resolved verification findings."""

from dataclasses import dataclass
from datetime import date
from math import inf


def _finite_number(value: object) -> bool:
    return type(value) in (float, int) and -inf < value < inf


@dataclass(frozen=True)
class MarginCalibration:
    """Apply an operating point and empirical answerability rates from Dev."""

    threshold: float
    above_answerable_fraction: float | None
    at_or_below_answerable_fraction: float | None

    def __post_init__(self) -> None:
        if not _finite_number(self.threshold):
            raise ValueError("calibration threshold must be finite")
        for rate in (
            self.above_answerable_fraction,
            self.at_or_below_answerable_fraction,
        ):
            if rate is not None and (not _finite_number(rate) or not 0 <= rate <= 1):
                raise ValueError("calibration fractions must be in [0, 1]")

    @classmethod
    def from_dev_report(cls, report: object) -> "MarginCalibration":
        if (
            not isinstance(report, dict)
            or report.get("kind") != "tcaqa_dev_margin_replay_v1"
            or report.get("split") != "dev"
        ):
            raise ValueError("calibration must come from a Phase 07 Dev replay")
        calibration = report["calibration"]
        bins = calibration["bins"]
        return cls(
            calibration["threshold"],
            bins["above"]["answerable_fraction"],
            bins["at_or_below"]["answerable_fraction"],
        )

    def assess(self, margin: float | None) -> dict:
        passes = margin is not None and margin > self.threshold
        probability = (
            self.above_answerable_fraction
            if passes
            else self.at_or_below_answerable_fraction
        )
        return {
            "null_margin": margin,
            "threshold": self.threshold,
            "passes": passes,
            "dev_answerable_fraction": probability if margin is not None else None,
        }


def _coverage_text(temporal: dict) -> str:
    overlap = temporal["guaranteed_overlap"]
    if overlap is None:
        return ""
    start, stop = overlap["start_day"], overlap["end_day_exclusive"]
    first = date.fromordinal(start).isoformat() if start is not None else None
    last = date.fromordinal(stop - 1).isoformat() if stop is not None else None
    if first and last:
        return first if first == last else f"{first} through {last}"
    if first:
        return f"from {first}"
    return f"through {last}" if last else ""


def _evidence_abstention(report: dict, result: dict) -> tuple[str, str, str]:
    scoped = [
        finding for finding in report["evidence_findings"] if finding["scope_matches"]
    ]
    candidate_ids = {
        evidence_id
        for candidate in report["candidate_findings"]
        for evidence_id in candidate["evidence_ids"]
    }
    linked = [
        finding
        for finding in scoped
        if finding["evidence_id"] in candidate_ids and finding["temporal"] is not None
    ]

    if report["consistency_findings"]:
        finding = next(
            (
                item
                for item in report["consistency_findings"]
                if item["status"] == "CONFLICT"
            ),
            report["consistency_findings"][0],
        )
        window = _coverage_text(finding)
        explanation = f"Consistency in the requested period could not be established. {finding['explanation']}"
        if window:
            explanation += (
                f" The documented overlap in the requested period is {window}."
            )
        return "UNCERTAIN", finding["reason_code"], explanation

    query = result["query_interval"]
    if query["normalization_status"] != "normalized":
        return (
            "UNCERTAIN",
            "QUERY_TIME_UNRESOLVED",
            ("The requested time cannot be resolved to a comparison interval."),
        )

    if not report["candidate_findings"]:
        return (
            "UNCERTAIN",
            "NO_CANDIDATES",
            "No candidate was supplied for verification.",
        )
    if not linked:
        return (
            "UNCERTAIN",
            "INSUFFICIENT_SOURCE_EVIDENCE",
            (
                "No supplied candidate is supported by a verified assertion in the document."
            ),
        )

    status = result["temporal_status"]
    if status == "PARTIAL":
        windows = dict.fromkeys(
            window
            for finding in linked
            if finding["temporal"]["status"] == "PARTIAL"
            and (window := _coverage_text(finding["temporal"]))
        )
        explanation = "The linked evidence establishes only partial temporal support."
        if windows:
            explanation += f" The supported portions are {', '.join(windows)}."
        return "UNCERTAIN", "INCOMPLETE_TEMPORAL_COVERAGE", explanation

    if status == "NO_MATCH":
        all_disjoint = all(
            candidate["temporal_status"] == "NO_MATCH"
            for candidate in report["candidate_findings"]
        ) and all(
            finding["temporal"] is not None
            and finding["temporal"]["status"] == "NO_MATCH"
            for finding in scoped
        )
        labels = dict.fromkeys(
            finding["valid_time_mention"]["interval"]["raw_text"] for finding in linked
        )
        explanation = (
            f"The linked times ({', '.join(labels)}) fall outside the requested period."
        )
        return (
            "UNANSWERABLE" if all_disjoint else "UNCERTAIN",
            "DISJOINT_INTERVALS",
            explanation,
        )

    for finding in linked:
        if finding["temporal_reason_code"] == "EVIDENCE_PRECISION_TOO_COARSE":
            return (
                "UNCERTAIN",
                "EVIDENCE_PRECISION_TOO_COARSE",
                (finding["temporal"]["explanation"]),
            )
    if any(
        finding["temporal"]["reason_code"] == "EVIDENCE_UNRESOLVED"
        for finding in linked
    ):
        return (
            "UNCERTAIN",
            "MISSING_RESOLVED_EVIDENCE_TIME",
            (
                "The supplied assertion has no linked validity time that can be compared with the requested time."
            ),
        )
    temporal = next(
        finding["temporal"]
        for finding in linked
        if finding["temporal"]["status"] == "UNKNOWN"
    )
    return "UNCERTAIN", temporal["reason_code"], temporal["explanation"]


def decide_answerability(
    report: dict,
    *,
    calibration: MarginCalibration | None = None,
    null_margin: float | None = None,
) -> dict:
    """Apply a conservative policy to a report produced by the Phase 06 verifier."""
    if null_margin is not None and not _finite_number(null_margin):
        raise ValueError("QA null margin must be finite")
    if calibration is None and null_margin is not None:
        raise ValueError("QA null margin requires Dev calibration")
    if calibration is not None:
        count = len(report["candidate_findings"])
        if count > 1 or (count != 1 and null_margin is not None):
            raise ValueError(
                "a calibrated margin applies to a single top-span candidate"
            )

    verification = report["result"]
    result = dict(verification)
    assessment = calibration.assess(null_margin) if calibration is not None else None
    if verification["decision"] != "ANSWER":
        status, reason, explanation = _evidence_abstention(report, verification)
        result.update(
            answerability_status=status,
            reason_codes=list(dict.fromkeys([reason, *verification["reason_codes"]])),
            explanation=explanation,
        )
    elif assessment is not None and not assessment["passes"]:
        reason = (
            "QA_MARGIN_MISSING" if null_margin is None else "QA_MARGIN_BELOW_THRESHOLD"
        )
        explanation = (
            "The document supports the candidate at the requested time. A calibrated QA score is missing."
            if null_margin is None
            else "The document supports the candidate at the requested time. The QA score did not exceed the Dev threshold."
        )
        result.update(
            decision="ABSTAIN",
            answerability_status="UNCERTAIN",
            candidate_answers=[],
            reason_codes=[reason],
            explanation=explanation,
        )
    return {**report, "result": result, "confidence_assessment": assessment}
