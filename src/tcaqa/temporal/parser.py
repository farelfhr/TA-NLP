"""Extract time mentions from text and select unambiguous question constraints."""

import re
from dataclasses import replace

from tcaqa.temporal.normalization import (
    BARE_PATTERN,
    BOUND_PATTERN,
    RELATIVE_PATTERN,
    Bound,
    TemporalMention,
    assemble_mention,
    parse_bound,
)

_PATTERN = re.compile(
    rf"(?<![\w/])(?<![0-9]\.)(?P<negated>not\s+)?(?:"
    rf"(?P<from_range>from\s+(?P<from_left>{BOUND_PATTERN})"
    rf"(?P<join>\s+(?:to|through|until)\b|\s*[-–—])\s*(?P<from_right>{BOUND_PATTERN})?)"
    rf"|(?P<between>between\s+(?P<between_left>{BOUND_PATTERN})\s+and\b"
    rf"(?:\s+(?P<between_right>{BOUND_PATTERN}))?)"
    rf"|(?P<onwards>from\s+(?P<onwards_left>{BOUND_PATTERN})\s+onwards?\b)"
    rf"|(?P<bare_range>(?P<bare_left>{BARE_PATTERN})\s*(?:[-–—]|\bto\b)\s*(?P<bare_right>{BOUND_PATTERN}))"
    rf"|(?P<unary>(?P<marker>on or before|on or after|no earlier than|prior to|"
    rf"before|after|since|until|through|no later than|by|during|in|on|from)\s+(?P<operand>{BOUND_PATTERN}))"
    rf"|(?P<bare>{BARE_PATTERN})"
    rf"|(?P<relative>{RELATIVE_PATTERN}))",
    re.IGNORECASE,
)


def _single_cutoff(bound: Bound) -> Bound:
    if bound.start != bound.end:
        return replace(
            bound,
            start=None,
            end=None,
            status="unresolved",
            reason="AMBIGUOUS_PERIOD_BOUNDARY",
        )
    return bound


def _mention(match: re.Match[str]) -> TemporalMention:
    text, location = match[0], match.span()
    kind = match.lastgroup
    if match["negated"]:
        return assemble_mention(
            text,
            "unknown",
            None,
            None,
            location=location,
            reason="NEGATED_TEMPORAL_EXPRESSION",
        )
    if kind in ("from_range", "between", "bare_range"):
        starts, ends = {
            "from_range": ("from_left", "from_right"),
            "between": ("between_left", "between_right"),
            "bare_range": ("bare_left", "bare_right"),
        }[kind]
        left, right = match[starts], match[ends]
        return assemble_mention(
            text,
            "range",
            parse_bound(left),
            parse_bound(right),
            location=location,
            raw_bounds=(left, right),
            end_inclusive=True
            if (match["join"] or "").strip().lower() == "through"
            else None,
        )

    bound = parse_bound(match["operand"] or match["onwards_left"] or text)
    marker = (match["marker"] or ("since" if kind == "onwards" else "")).lower()
    if marker in ("before", "prior to", "on or before"):
        return assemble_mention(
            text,
            "before",
            None,
            _single_cutoff(bound),
            location=location,
            open_start=True,
            end_inclusive=marker == "on or before",
        )
    if marker in ("after", "since", "on or after", "no earlier than"):
        return assemble_mention(
            text,
            "since" if marker == "since" else "after",
            _single_cutoff(bound),
            None,
            location=location,
            open_end=True,
            start_inclusive=None if marker == "since" else marker != "after",
        )
    if marker in ("until", "through", "by", "no later than"):
        return assemble_mention(
            text,
            "until",
            None,
            _single_cutoff(bound),
            location=location,
            open_start=True,
            end_inclusive=True if marker != "until" else None,
        )
    if marker == "from":
        return assemble_mention(
            text, "range", bound, parse_bound(None), location=location
        )
    return assemble_mention(
        text,
        "during" if marker == "during" else "point",
        bound,
        bound,
        location=location,
    )


def extract_temporal_expressions(text: str) -> list[TemporalMention]:
    """Return lexical time mentions with offsets into the unchanged supplied text."""
    return [_mention(match) for match in _PATTERN.finditer(text)]


def parse_question_time(question: str) -> TemporalMention:
    """Choose a single question time, leaving compound or absent constraints unresolved."""
    mentions = extract_temporal_expressions(question)
    if len(mentions) == 1:
        return mentions[0]
    if mentions:
        start, end = mentions[0].start_char, mentions[-1].end_char
        assert start is not None and end is not None
        return assemble_mention(
            question[start:end],
            "unknown",
            None,
            None,
            location=(start, end),
            reason="MULTIPLE_TEMPORAL_EXPRESSIONS",
        )
    return assemble_mention(
        question, "unknown", None, None, reason="NO_TEMPORAL_EXPRESSION"
    )
