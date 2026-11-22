"""Normalize lexical bounds while retaining their precision and uncertainty."""

import re
from calendar import monthrange
from dataclasses import asdict, dataclass
from datetime import date
from typing import Literal

type Granularity = Literal["day", "month", "year", "decade", "unknown"]
type Status = Literal["normalized", "approximate", "unresolved"]
type Operator = Literal[
    "point", "range", "before", "after", "since", "until", "during", "unknown"
]

_MONTH_NAMES = (
    "January",
    "February",
    "March",
    "April",
    "May",
    "June",
    "July",
    "August",
    "September",
    "October",
    "November",
    "December",
)
_MONTHS = {
    form.lower(): index
    for index, month in enumerate(_MONTH_NAMES, 1)
    for form in (month, month[:3])
}
_MONTHS["sept"] = 9
_MONTH = "(?:" + "|".join(sorted(_MONTHS, key=len, reverse=True)) + r")\.?"
_DAY = r"[0-9]{1,2}(?:st|nd|rd|th)?"
_YEAR = r"[0-9]{1,4}"
_SLASH = r"[0-9]{1,4}/[0-9]{1,4}(?:/[0-9]{1,4})?"
_DECIMAL = r"[0-9]{1,4}\.[0-9]+"
_ERA = r"\s+(?-i:BCE|BC|CE|AD)"
_DECADE = r"(?:[0-9]{4}|[0-9]{2})['’]?s"
_ISO = r"[0-9]{4}(?:-[0-9]{1,2}(?:-[0-9]{1,2})?)?"
_LONG_NUMERIC = r"[0-9]{4}(?:-[0-9]{1,4}){3,}"
_ENGLISH = rf"(?:{_DAY}\s+{_MONTH}\s+{_YEAR}|{_MONTH}\s+{_DAY}(?:,\s*|\s+){_YEAR}|{_MONTH}\s+{_YEAR})"
_QUALIFIER = r"(?:early|mid|late|around|about|approximately|circa|ca?\.)"
_ARTICLE = r"(?:the\s+)?"
_STANDALONE_RELATIVE = (
    r"(?:last|next|this|previous|following)\s+(?:day|week|month|year|decade)"
    r"|(?:[0-9]+|one|two|three|four|five|several)\s+(?:days?|weeks?|months?|years?)\s+(?:ago|later|earlier)"
    r"|today|yesterday|tomorrow"
)
_RELATIVE = rf"{_STANDALONE_RELATIVE}|(?:the\s+)?(?:war|revolution)|World War (?:II|I)|present|now"
_UNKNOWN = r"unknown|not recorded|unspecified|undated"
_PREFIX = rf"{_ARTICLE}(?:{_QUALIFIER}(?:\s+|-){_ARTICLE})?"
_EXPLICIT = rf"(?:{_SLASH}|{_ENGLISH}|{_DECADE}|{_LONG_NUMERIC}|{_ISO})(?:{_ERA})?"
_END = r"(?![\w/]|\.[0-9])"
BOUND_PATTERN = rf"{_PREFIX}(?:{_DECIMAL}|{_EXPLICIT}|{_RELATIVE}|{_UNKNOWN}|{_MONTH}|{_YEAR}){_END}"
BARE_PATTERN = rf"{_PREFIX}{_EXPLICIT}{_END}"
RELATIVE_PATTERN = rf"(?:{_STANDALONE_RELATIVE})(?!\w)"

_ISO_RE = re.compile(r"([0-9]{4})(?:-([0-9]{1,2})(?:-([0-9]{1,2}))?)?")
_DECADE_RE = re.compile(r"([0-9]{3}0)['’]?s", re.IGNORECASE)
_QUALIFIER_RE = re.compile(rf"({_QUALIFIER})(?:\s+|-)", re.IGNORECASE)
_ARTICLE_RE = re.compile(r"^the\s+", re.IGNORECASE)
_DAY_FIRST_RE = re.compile(rf"({_DAY})\s+({_MONTH})\s+({_YEAR})", re.IGNORECASE)
_MONTH_FIRST_RE = re.compile(
    rf"({_MONTH})\s+({_DAY})(?:,\s*|\s+)({_YEAR})", re.IGNORECASE
)
_MONTH_YEAR_RE = re.compile(rf"({_MONTH})\s+({_YEAR})", re.IGNORECASE)


@dataclass(frozen=True)
class TemporalInterval:
    raw_text: str
    operator: Operator
    granularity: Granularity
    normalization_status: Status
    start: str | None = None
    end: str | None = None
    is_approximate: bool = False
    is_open_start: bool = False
    is_open_end: bool = False
    start_inclusive: bool | None = None
    end_inclusive: bool | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        for field in ("start_inclusive", "end_inclusive"):
            if data[field] is None:
                del data[field]
        if self.operator == "before" and self.end is None:
            del data["end"]
        if self.operator == "after" and self.start is None:
            del data["start"]
        return data


@dataclass(frozen=True)
class TemporalMention:
    interval: TemporalInterval
    reason_code: str | None = None
    start_char: int | None = None
    end_char: int | None = None
    raw_bounds: tuple[str | None, str | None] | None = None
    start_granularity: Granularity | None = None
    end_granularity: Granularity | None = None

    def to_dict(self) -> dict:
        data = asdict(self)
        data["interval"] = self.interval.to_dict()
        return data


@dataclass(frozen=True)
class Bound:
    start: str | None = None
    end: str | None = None
    granularity: Granularity = "unknown"
    status: Status = "unresolved"
    approximate: bool = False
    reason: str | None = None


def _calendar_bound(year: str, month: int | None, day: int | None) -> Bound:
    if len(year) != 4:
        return Bound(reason="AMBIGUOUS_SHORT_YEAR")
    granularity: Granularity = (
        "day" if day is not None else ("month" if month is not None else "year")
    )
    try:
        point = date(
            int(year), month if month is not None else 1, day if day is not None else 1
        )
    except ValueError:
        return Bound(granularity=granularity, reason="INVALID_CALENDAR_DATE")
    width = {"year": 4, "month": 7, "day": 10}[granularity]
    value = point.isoformat()[:width]
    return Bound(value, value, granularity, "normalized")


def _explicit_bound(text: str) -> Bound:
    if re.search(rf"{_ERA}$", text):
        return Bound(reason="UNSUPPORTED_ERA")
    if re.fullmatch(_SLASH, text):
        return Bound(reason="AMBIGUOUS_NUMERIC_DATE")
    if match := _DECADE_RE.fullmatch(text):
        decade = int(match[1])
        if decade == 0:
            return Bound(granularity="decade", reason="INVALID_CALENDAR_DATE")
        return Bound(f"{decade:04d}", f"{decade + 9:04d}", "decade", "normalized")
    if match := _ISO_RE.fullmatch(text):
        return _calendar_bound(
            match[1],
            int(match[2]) if match[2] else None,
            int(match[3]) if match[3] else None,
        )
    if match := _DAY_FIRST_RE.fullmatch(text):
        day, month, year = match.groups()
    elif match := _MONTH_FIRST_RE.fullmatch(text):
        month, day, year = match.groups()
    elif match := _MONTH_YEAR_RE.fullmatch(text):
        month, year = match.groups()
        day = None
    else:
        if re.fullmatch(_YEAR, text) or re.fullmatch(
            r"[0-9]{2}['’]?s", text, re.IGNORECASE
        ):
            return Bound(reason="AMBIGUOUS_SHORT_YEAR")
        if re.fullmatch(_MONTH, text, re.IGNORECASE):
            return Bound(granularity="month", reason="MISSING_YEAR")
        return Bound(reason="UNSUPPORTED_EXPRESSION")
    day_number = int(day.lower().rstrip("stndrh")) if day else None
    return _calendar_bound(year, _MONTHS[month.lower().rstrip(".")], day_number)


def parse_bound(raw: str | None) -> Bound:
    text = _ARTICLE_RE.sub("", raw.strip() if raw else "")
    qualifier = _QUALIFIER_RE.match(text)
    if qualifier:
        text = _ARTICLE_RE.sub("", text[qualifier.end() :])
    if not text or re.fullmatch(_UNKNOWN, text, re.IGNORECASE) or text == "?":
        return Bound(approximate=qualifier is not None, reason="UNKNOWN_BOUNDARY")
    if re.fullmatch(_RELATIVE, text, re.IGNORECASE):
        return Bound(approximate=qualifier is not None, reason="RELATIVE_REFERENCE")
    bound = _explicit_bound(text)
    if qualifier is None:
        return bound
    if bound.status == "unresolved":
        return Bound(
            granularity=bound.granularity, approximate=True, reason=bound.reason
        )
    if (
        qualifier[1].lower() in ("early", "mid", "late")
        and bound.granularity == "decade"
    ):
        return Bound(
            granularity="decade",
            status="approximate",
            approximate=True,
            reason="APPROXIMATE_DECADE_PART",
        )
    return Bound(bound.start, bound.end, bound.granularity, "approximate", True)


def _comparison_day(value: str, *, latest: bool) -> date:
    parts = [int(part) for part in value.split("-")]
    year = parts[0]
    month = parts[1] if len(parts) > 1 else (12 if latest else 1)
    day = parts[2] if len(parts) > 2 else (monthrange(year, month)[1] if latest else 1)
    return date(year, month, day)


def assemble_mention(
    raw_text: str,
    operator: Operator,
    left: Bound | None,
    right: Bound | None,
    *,
    location: tuple[int, int] | None = None,
    raw_bounds: tuple[str | None, str | None] | None = None,
    open_start: bool = False,
    open_end: bool = False,
    start_inclusive: bool | None = None,
    end_inclusive: bool | None = None,
    reason: str | None = None,
) -> TemporalMention:
    bounds = [bound for bound in (left, right) if bound is not None]
    granularities = {bound.granularity for bound in bounds}
    granularity = granularities.pop() if len(granularities) == 1 else "unknown"
    start = left.start if left else None
    end = right.end if right else None
    approximate = any(bound.approximate for bound in bounds)
    unresolved = next(
        (bound.reason for bound in bounds if bound.status == "unresolved"), None
    )
    if (
        start
        and end
        and not approximate
        and _comparison_day(start, latest=False) > _comparison_day(end, latest=True)
    ):
        unresolved = "REVERSED_RANGE"
    status: Status = (
        "unresolved"
        if unresolved or reason
        else ("approximate" if approximate else "normalized")
    )
    explanation = (
        reason
        or unresolved
        or next((bound.reason for bound in bounds if bound.reason), None)
    )
    start_char, end_char = location or (None, None)
    return TemporalMention(
        interval=TemporalInterval(
            raw_text=raw_text,
            operator=operator,
            granularity=granularity,
            normalization_status=status,
            start=start,
            end=end,
            is_approximate=approximate,
            is_open_start=open_start,
            is_open_end=open_end,
            start_inclusive=start_inclusive,
            end_inclusive=end_inclusive,
        ),
        reason_code=explanation,
        start_char=start_char,
        end_char=end_char,
        raw_bounds=raw_bounds,
        start_granularity=left.granularity if left else None,
        end_granularity=right.granularity if right else None,
    )


def normalize_fact_interval(
    raw_start: str | None, raw_end: str | None
) -> TemporalMention:
    """Normalize two source annotation labels. Missing labels stay unknown."""
    return assemble_mention(
        f"{raw_start or ''} – {raw_end or ''}",
        "range",
        parse_bound(raw_start),
        parse_bound(raw_end),
        raw_bounds=(raw_start, raw_end),
    )
