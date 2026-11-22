import json
from pathlib import Path

import pytest
from jsonschema import Draft202012Validator

from tcaqa.temporal.normalization import normalize_fact_interval
from tcaqa.temporal.parser import extract_temporal_expressions, parse_question_time


@pytest.mark.parametrize(
    ("phrase", "operator", "start", "end", "granularity", "status"),
    [
        (
            "from May 1955 to Apr 1956",
            "range",
            "1955-05",
            "1956-04",
            "month",
            "normalized",
        ),
        (
            "between Jan 2010 and 2011",
            "range",
            "2010-01",
            "2011",
            "unknown",
            "normalized",
        ),
        ("in January 2000", "point", "2000-01", "2000-01", "month", "normalized"),
        (
            "on 29 February 2000",
            "point",
            "2000-02-29",
            "2000-02-29",
            "day",
            "normalized",
        ),
        (
            "on 29TH February 2000",
            "point",
            "2000-02-29",
            "2000-02-29",
            "day",
            "normalized",
        ),
        (
            "on February 29, 2020",
            "point",
            "2020-02-29",
            "2020-02-29",
            "day",
            "normalized",
        ),
        ("on 2020-02-29", "point", "2020-02-29", "2020-02-29", "day", "normalized"),
        ("prior to 2010", "before", None, "2010", "year", "normalized"),
        ("after Apr 1998", "after", "1998-04", None, "month", "normalized"),
        ("since 2015", "since", "2015", None, "year", "normalized"),
        ("from 2015 onwards", "since", "2015", None, "year", "normalized"),
        ("until May 2015", "until", None, "2015-05", "month", "normalized"),
        ("during the 1990s", "during", "1990", "1999", "decade", "normalized"),
        ("in the early 1980s", "point", None, None, "decade", "approximate"),
        ("around 2004", "point", "2004", "2004", "year", "approximate"),
        ("c. 1990", "point", "1990", "1990", "year", "approximate"),
        ("in around the 1980s", "point", "1980", "1989", "decade", "approximate"),
        ("1998–2000", "range", "1998", "2000", "year", "normalized"),
        ("from 1998–2000", "range", "1998", "2000", "year", "normalized"),
    ],
)
def test_question_forms_preserve_source_and_precision(
    phrase: str,
    operator: str,
    start: str | None,
    end: str | None,
    granularity: str,
    status: str,
) -> None:
    question = f"Which office did she hold {phrase}?"
    time = parse_question_time(question)
    assert question[time.start_char : time.end_char] == time.interval.raw_text == phrase
    interval = time.interval
    assert (interval.operator, interval.start, interval.end) == (operator, start, end)
    assert (interval.granularity, interval.normalization_status) == (
        granularity,
        status,
    )


def test_strict_open_and_unknown_boundaries_are_distinct() -> None:
    before = parse_question_time("Who served before 2010?").interval
    after = parse_question_time("Who served after 2010?").interval
    assert (before.is_open_start, before.end_inclusive) == (True, False)
    assert (after.is_open_end, after.start_inclusive) == (True, False)
    inclusive = parse_question_time("Who served on or before 2010?").interval
    assert inclusive.operator == "before" and inclusive.end_inclusive is True
    ranged = parse_question_time("Who served between 2010 and 2012?").interval
    assert ranged.start_inclusive is ranged.end_inclusive is None
    through = parse_question_time("Who served from 2010 through 2012?").interval
    assert through.end_inclusive is True
    unknown = parse_question_time("Who served from 2010 to unknown?")
    assert unknown.interval.start == "2010" and unknown.interval.end is None
    assert not unknown.interval.is_open_end
    assert unknown.interval.normalization_status == "unresolved"
    assert unknown.reason_code == "UNKNOWN_BOUNDARY"
    current = parse_question_time("Who served from 2010 to present?")
    assert (
        current.reason_code == "RELATIVE_REFERENCE" and not current.interval.is_open_end
    )


@pytest.mark.parametrize(
    ("phrase", "reason"),
    [
        ("on Feb 29, 2019", "INVALID_CALENDAR_DATE"),
        ("before 11/12/2000", "AMBIGUOUS_NUMERIC_DATE"),
        ("on 02/29", "AMBIGUOUS_NUMERIC_DATE"),
        ("after 1999 BC", "UNSUPPORTED_ERA"),
        ("not between 2010 and 2012", "NEGATED_TEMPORAL_EXPRESSION"),
        ("in 2000.5", "UNSUPPORTED_EXPRESSION"),
        ("on 2020-01-01-02", "UNSUPPORTED_EXPRESSION"),
        ("2010 to 15", "AMBIGUOUS_SHORT_YEAR"),
        ("in Sep 19", "AMBIGUOUS_SHORT_YEAR"),
        ("in March", "MISSING_YEAR"),
        ("after the war", "RELATIVE_REFERENCE"),
        ("in the 90s", "AMBIGUOUS_SHORT_YEAR"),
        ("from 2020 to 2019", "REVERSED_RANGE"),
        ("from 2020 to", "UNKNOWN_BOUNDARY"),
    ],
)
def test_unresolvable_expressions_are_not_guessed(phrase: str, reason: str) -> None:
    question = f"Who played {phrase}?"
    time = parse_question_time(question)
    assert time.interval.raw_text == phrase
    assert time.interval.normalization_status == "unresolved"
    assert time.reason_code == reason


def test_no_time_and_compound_questions_do_not_become_constraints() -> None:
    no_time = parse_question_time("Who is the president of ISO9001?")
    assert no_time.reason_code == "NO_TEMPORAL_EXPRESSION"
    assert no_time.start_char is no_time.end_char is None
    assert not extract_temporal_expressions("She researched the war in a book.")
    compound = parse_question_time("Who served in 2010 or 2012?")
    assert compound.reason_code == "MULTIPLE_TEMPORAL_EXPRESSIONS"
    assert compound.interval.operator == "unknown"
    assert compound.interval.start is None and compound.interval.end is None


def test_source_annotation_keeps_unknown_and_reverse_distinct() -> None:
    mixed = normalize_fact_interval(" Dec 2010 ", "2010")
    assert mixed.raw_bounds == (" Dec 2010 ", "2010")
    assert (mixed.interval.start, mixed.interval.end) == ("2010-12", "2010")
    assert mixed.interval.granularity == "unknown"
    assert mixed.interval.normalization_status == "normalized"
    reversed_months = normalize_fact_interval("Jan 2011", "2010")
    assert reversed_months.reason_code == "REVERSED_RANGE"
    assert reversed_months.interval.start == "2011-01"
    missing = normalize_fact_interval(None, "Jan 2006")
    assert missing.raw_bounds == (None, "Jan 2006")
    assert not missing.interval.is_open_start and missing.interval.end == "2006-01"


def test_document_mentions_use_exact_unicode_offsets() -> None:
    document = "📄 Café records\r\nFrom March 2000 to April 2002, she led the office. She left in 2003."
    mentions = extract_temporal_expressions(document)
    assert [document[x.start_char : x.end_char] for x in mentions] == [
        "From March 2000 to April 2002",
        "in 2003",
    ]
    assert [x.interval.start for x in mentions] == ["2000-03", "2003"]


def test_audited_human_train_paraphrases() -> None:
    question = "Who owned the Newton D. Baker House in Washington DC between Nov 1918 and Jul 1919?"
    time = parse_question_time(question).interval
    assert (time.operator, time.start, time.end) == ("range", "1918-11", "1919-07")
    clue = "The German who was born on 2 March 1911 held what position from Apr 1939 to Jul 1941?"
    assert parse_question_time(clue).reason_code == "MULTIPLE_TEMPORAL_EXPRESSIONS"
    assert [x.interval.start for x in extract_temporal_expressions(clue)] == [
        "1911-03-02",
        "1939-04",
    ]


def test_canonical_schema_accepts_normalized_and_unresolved_forms() -> None:
    root = Path(__file__).resolve().parents[1]
    schema = json.loads(
        (root / "schemas" / "temporal_interval.schema.json").read_bytes()
    )
    validator = Draft202012Validator(schema)
    for text in (
        "before 2010",
        "before 11/12/2000",
        "after the war",
        "since 2015",
        "in early 1980s",
        "no date",
    ):
        validator.validate(parse_question_time(text).interval.to_dict())
