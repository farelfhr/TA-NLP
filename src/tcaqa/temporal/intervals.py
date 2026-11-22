"""Deterministic comparison of temporal constraints and evidence validity intervals."""

from __future__ import annotations

import re
from calendar import monthrange
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from math import inf
from typing import Literal

from tcaqa.temporal.normalization import TemporalInterval, TemporalMention

type IntervalInput = TemporalMention | TemporalInterval | Mapping[str, object]
type MatchStatus = Literal["MATCH", "PARTIAL", "NO_MATCH", "UNKNOWN"]
type _Fence = int | float

_DATE = re.compile(r"([0-9]{4})(?:-([0-9]{2})(?:-([0-9]{2}))?)?")
_PRECISION = {"decade": 0, "year": 1, "month": 2, "day": 3}
_OPERATORS = {
    "point",
    "range",
    "before",
    "after",
    "since",
    "until",
    "during",
    "overlap",
}
_OPEN_START = {"before", "until"}
_OPEN_END = {"after", "since"}


class AllenRelation(StrEnum):
    BEFORE = "BEFORE"
    MEETS = "MEETS"
    OVERLAPS = "OVERLAPS"
    STARTS = "STARTS"
    DURING = "DURING"
    FINISHES = "FINISHES"
    EQUALS = "EQUALS"
    FINISHED_BY = "FINISHED_BY"
    CONTAINS = "CONTAINS"
    STARTED_BY = "STARTED_BY"
    OVERLAPPED_BY = "OVERLAPPED_BY"
    MET_BY = "MET_BY"
    AFTER = "AFTER"


@dataclass(frozen=True)
class DayWindow:
    """A nonempty half-open window of comparison days with optional unbounded sides."""

    start_day: _Fence
    end_day_exclusive: _Fence

    def __post_init__(self) -> None:
        if (
            (type(self.start_day) is not int and self.start_day != -inf)
            or (
                type(self.end_day_exclusive) is not int
                and self.end_day_exclusive != inf
            )
            or self.start_day >= self.end_day_exclusive
        ):
            raise ValueError("comparison window requires ordered integer day fences")

    def contains(self, other: DayWindow) -> bool:
        return (
            self.start_day <= other.start_day
            and self.end_day_exclusive >= other.end_day_exclusive
        )

    def intersection(self, other: DayWindow) -> DayWindow | None:
        start = max(self.start_day, other.start_day)
        end = min(self.end_day_exclusive, other.end_day_exclusive)
        return DayWindow(start, end) if start < end else None

    def to_dict(self) -> dict[str, int | None]:
        return {
            "start_day": self.start_day if type(self.start_day) is int else None,
            "end_day_exclusive": self.end_day_exclusive
            if type(self.end_day_exclusive) is int
            else None,
        }


def allen_relation(left: DayWindow, right: DayWindow) -> AllenRelation:
    """Classify the left window relative to the right window."""
    a, b = left.start_day, left.end_day_exclusive
    c, d = right.start_day, right.end_day_exclusive
    if b < c:
        return AllenRelation.BEFORE
    if b == c:
        return AllenRelation.MEETS
    if a > d:
        return AllenRelation.AFTER
    if a == d:
        return AllenRelation.MET_BY
    if a == c:
        if b == d:
            return AllenRelation.EQUALS
        return AllenRelation.STARTS if b < d else AllenRelation.STARTED_BY
    if b == d:
        return AllenRelation.FINISHES if a > c else AllenRelation.FINISHED_BY
    if a < c:
        return AllenRelation.OVERLAPS if b < d else AllenRelation.CONTAINS
    return AllenRelation.DURING if b < d else AllenRelation.OVERLAPPED_BY


@dataclass(frozen=True)
class TemporalMatch:
    status: MatchStatus
    reason_code: str
    explanation: str
    evidence_to_query: AllenRelation | None = None
    guaranteed_overlap: DayWindow | None = None

    def to_dict(self) -> dict:
        return {
            "status": self.status,
            "reason_code": self.reason_code,
            "explanation": self.explanation,
            "evidence_to_query": self.evidence_to_query,
            "guaranteed_overlap": (
                self.guaranteed_overlap.to_dict()
                if self.guaranteed_overlap is not None
                else None
            ),
        }


@dataclass(frozen=True)
class ValidityWindows:
    possible: DayWindow
    guaranteed: DayWindow | None


def validity_windows(source: IntervalInput) -> ValidityWindows | None:
    """Expose possible support and the conservative day-resolution interior."""
    try:
        projection = _project(source)
    except ValueError:
        return None
    return ValidityWindows(
        projection.window, projection.guaranteed_at(_PRECISION["day"])
    )


@dataclass(frozen=True)
class _Bucket:
    first_day: int
    end_day_exclusive: int
    precision: int


def _bucket(value: object, granularity: object, *, is_start: bool) -> _Bucket:
    match = _DATE.fullmatch(value) if isinstance(value, str) else None
    if match is None:
        raise ValueError("expected a normalized YYYY, YYYY-MM or YYYY-MM-DD bound")
    raw_year, raw_month, raw_day = match.groups()
    year = int(raw_year)
    month = int(raw_month) if raw_month is not None else 1
    day = int(raw_day) if raw_day is not None else 1
    first = date(year, month, day)
    precision = (
        "day" if raw_day is not None else "month" if raw_month is not None else "year"
    )
    if granularity == "decade":
        base = year if is_start else year - 9
        if precision != "year" or base < 10 or base % 10:
            raise ValueError(
                "decade bounds must use the first and last years of their labeled decades"
            )
        return _Bucket(
            date(base, 1, 1).toordinal(),
            date(base + 9, 12, 31).toordinal() + 1,
            _PRECISION["decade"],
        )
    if granularity not in ("unknown", precision):
        raise ValueError("calendar label and endpoint granularity disagree")
    if (
        granularity == "unknown"
        and precision == "year"
        and year >= 10
        and year % 10 == (0 if is_start else 9)
    ):
        raise _Uncomparable(
            "UNKNOWN_{role}_GRANULARITY",
            "needs endpoint precision to distinguish a year from a decade boundary",
        )
    if precision == "day":
        last = first
    elif precision == "month":
        last = date(year, month, monthrange(year, month)[1])
    else:
        last = date(year, 12, 31)
    return _Bucket(first.toordinal(), last.toordinal() + 1, _PRECISION[precision])


@dataclass(frozen=True)
class _Projection:
    operator: str
    window: DayWindow
    lower: _Bucket | None
    upper: _Bucket | None
    start_inclusive: bool
    end_inclusive: bool

    @property
    def precision(self) -> int:
        return max(
            bucket.precision
            for bucket in (self.lower, self.upper)
            if bucket is not None
        )

    def guaranteed_at(self, precision: int) -> DayWindow | None:
        start, end = self.window.start_day, self.window.end_day_exclusive
        if self.lower and self.start_inclusive and self.lower.precision < precision:
            start = self.lower.end_day_exclusive
        if self.upper and self.end_inclusive and self.upper.precision < precision:
            end = self.upper.first_day
        return DayWindow(start, end) if start < end else None


class _Uncomparable(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _flag(data: Mapping[str, object], name: str, default: bool) -> bool:
    value = data.get(name, default)
    if value is None and name.endswith("_inclusive"):
        return default
    if type(value) is not bool:
        raise ValueError(f"{name} must be boolean")
    return value


def _project(source: IntervalInput) -> _Projection:
    start_hint = end_hint = None
    if isinstance(source, TemporalMention):
        start_hint, end_hint = source.start_granularity, source.end_granularity
        source = source.interval
    data = source.to_dict() if isinstance(source, TemporalInterval) else source
    if isinstance(data, Mapping) and "interval" in data:
        start_hint = data.get("start_granularity")
        end_hint = data.get("end_granularity")
        data = data["interval"]
    if not isinstance(data, Mapping):
        raise ValueError("expected a canonical interval or temporal mention")
    operator = data.get("operator")
    status = data.get("normalization_status")
    if status == "unresolved" or operator == "unknown":
        raise _Uncomparable(
            "{role}_UNRESOLVED", "has an unresolved temporal expression"
        )
    if status == "approximate" or _flag(data, "is_approximate", False):
        raise _Uncomparable(
            "APPROXIMATE_{role}", "is approximate and has no exact comparison window"
        )
    if (
        status != "normalized"
        or not isinstance(operator, str)
        or operator not in _OPERATORS
    ):
        raise ValueError("expected a normalized interval with a supported operator")

    start, end = data.get("start"), data.get("end")
    open_start = _flag(data, "is_open_start", False) or operator in _OPEN_START
    open_end = _flag(data, "is_open_end", False) or operator in _OPEN_END
    if (open_start and start is not None) or (open_end and end is not None):
        raise ValueError(
            "a boundary cannot carry both an open flag and a calendar label"
        )
    if open_start and open_end:
        raise ValueError("a comparison interval needs at least one finite boundary")
    if (start is None and not open_start) or (end is None and not open_end):
        raise _Uncomparable(
            "UNKNOWN_{role}_BOUNDARY",
            "has a missing boundary without an explicit open side",
        )

    granularity = data.get("granularity")
    lower = (
        _bucket(
            start, start_hint if start_hint is not None else granularity, is_start=True
        )
        if start is not None
        else None
    )
    upper = (
        _bucket(end, end_hint if end_hint is not None else granularity, is_start=False)
        if end is not None
        else None
    )
    if operator == "point" and (lower is None or upper is None or lower != upper):
        raise ValueError("a point must identify one calendar bucket")
    include_start = _flag(data, "start_inclusive", operator != "after")
    include_end = _flag(data, "end_inclusive", operator not in _OPEN_START)
    first = (
        (lower.first_day if include_start else lower.end_day_exclusive)
        if lower
        else -inf
    )
    stop = (
        (upper.end_day_exclusive if include_end else upper.first_day) if upper else inf
    )
    if first >= stop:
        raise ValueError("calendar boundaries form an empty or reversed interval")
    return _Projection(
        operator, DayWindow(first, stop), lower, upper, include_start, include_end
    )


def match_intervals(query: IntervalInput, evidence: IntervalInput) -> TemporalMatch:
    """Compare a query with a supplied evidence validity interval."""
    role = "query"
    try:
        requested = _project(query)
        role = "evidence"
        supported = _project(evidence)
    except _Uncomparable as error:
        return TemporalMatch(
            "UNKNOWN", error.code.format(role=role.upper()), f"The {role} {error}."
        )
    except ValueError as error:
        return TemporalMatch(
            "UNKNOWN",
            f"INVALID_{role.upper()}_INTERVAL",
            f"Invalid {role} interval ({error}).",
        )

    query_window, possible = requested.window, supported.window
    guaranteed = supported.guaranteed_at(requested.precision)
    shared = guaranteed.intersection(query_window) if guaranteed is not None else None
    relation = (
        allen_relation(possible, query_window) if guaranteed == possible else None
    )
    if possible.intersection(query_window) is None:
        return TemporalMatch(
            "NO_MATCH",
            "DISJOINT_INTERVALS",
            "The evidence and query have no shared comparison days.",
            relation,
        )

    if requested.operator == "overlap" and (
        shared is not None or query_window.contains(possible)
    ):
        return TemporalMatch(
            "MATCH",
            "OVERLAP_ESTABLISHED",
            "The supplied validity interval establishes an overlap.",
            relation,
            shared,
        )
    if requested.operator in ("before", "after"):
        if query_window.contains(possible):
            return TemporalMatch(
                "MATCH",
                "EVIDENCE_WITHIN_CUTOFF",
                "The evidence lies entirely on the requested side of the cutoff.",
                relation,
                shared,
            )
        if shared is not None:
            return TemporalMatch(
                "PARTIAL",
                "PARTIAL_DIRECTIONAL_SUPPORT",
                "Only part of the evidence is established on the requested side of the cutoff.",
                relation,
                shared,
            )
    elif guaranteed is not None and guaranteed.contains(query_window):
        return TemporalMatch(
            "MATCH",
            "QUERY_COVERED",
            "The evidence covers the requested interval at the query precision.",
            relation,
            shared,
        )
    elif shared is not None:
        return TemporalMatch(
            "PARTIAL",
            "PARTIAL_QUERY_COVERAGE",
            "The evidence establishes a shared portion of the requested interval.",
            relation,
            shared,
        )
    return TemporalMatch(
        "UNKNOWN",
        "EVIDENCE_PRECISION_TOO_COARSE",
        "The evidence boundary granularity leaves the requested overlap uncertain.",
    )
