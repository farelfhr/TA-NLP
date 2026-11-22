import json
from datetime import date
from itertools import combinations, product

import pytest

from tcaqa.cli import main
from tcaqa.temporal.intervals import DayWindow, allen_relation, match_intervals
from tcaqa.temporal.normalization import normalize_fact_interval
from tcaqa.temporal.parser import parse_question_time


def _interval(start, end, *, granularity="year", operator="range", **flags):
    return {
        "raw_text": f"{start} through {end}",
        "operator": operator,
        "granularity": granularity,
        "normalization_status": "normalized",
        "start": start,
        "end": end,
        **flags,
    }


@pytest.mark.parametrize(
    ("question", "start", "end", "status", "reason"),
    [
        ("in 2010", "2010", "2010", "MATCH", "QUERY_COVERED"),
        ("from 2010 to 2012", "2010", "2013", "MATCH", "QUERY_COVERED"),
        ("between 2010 and 2012", "2011", "2012", "PARTIAL", "PARTIAL_QUERY_COVERAGE"),
        ("during 2010", "2010-01", "2010-11", "PARTIAL", "PARTIAL_QUERY_COVERAGE"),
        ("in 2012", "2009", "2011", "NO_MATCH", "DISJOINT_INTERVALS"),
        ("before 2010", "2009", "2009", "MATCH", "EVIDENCE_WITHIN_CUTOFF"),
        ("before 2010", "2010", "2010", "NO_MATCH", "DISJOINT_INTERVALS"),
        ("on or before 2010", "2010", "2010", "MATCH", "EVIDENCE_WITHIN_CUTOFF"),
        ("before 2010", "2009", "2011", "PARTIAL", "PARTIAL_DIRECTIONAL_SUPPORT"),
        ("after May 2010", "June 2010", "June 2010", "MATCH", "EVIDENCE_WITHIN_CUTOFF"),
        ("after May 2010", "May 2010", "May 2010", "NO_MATCH", "DISJOINT_INTERVALS"),
        ("on or after 2010", "2010", "2010", "MATCH", "EVIDENCE_WITHIN_CUTOFF"),
        (
            "on 29 February 2020",
            "29 February 2020",
            "29 February 2020",
            "MATCH",
            "QUERY_COVERED",
        ),
        ("in February 2012", "2010", "2013", "MATCH", "QUERY_COVERED"),
        (
            "in February 2010",
            "2010",
            "2013",
            "UNKNOWN",
            "EVIDENCE_PRECISION_TOO_COARSE",
        ),
        ("in February 2009", "2010", "2013", "NO_MATCH", "DISJOINT_INTERVALS"),
        (
            "before June 2010",
            "2010",
            "2010",
            "UNKNOWN",
            "EVIDENCE_PRECISION_TOO_COARSE",
        ),
        ("before June 2011", "2010", "2010", "MATCH", "EVIDENCE_WITHIN_CUTOFF"),
        (
            "from Dec 2010 to Feb 2011",
            "2010",
            "2013",
            "PARTIAL",
            "PARTIAL_QUERY_COVERAGE",
        ),
        ("in the 1990s", "1990", "1999", "MATCH", "QUERY_COVERED"),
        (
            "in May 1995",
            "the 1990s",
            "the 1990s",
            "UNKNOWN",
            "EVIDENCE_PRECISION_TOO_COARSE",
        ),
        ("since 2010", "2012", "2014", "PARTIAL", "PARTIAL_QUERY_COVERAGE"),
        ("until 2010", "2010", "2010", "NO_MATCH", "DISJOINT_INTERVALS"),
        ("until 2010", "2009", "2009", "PARTIAL", "PARTIAL_QUERY_COVERAGE"),
        ("through 2010", "2010", "2010", "PARTIAL", "PARTIAL_QUERY_COVERAGE"),
        ("in early 1980s", "1980", "1989", "UNKNOWN", "APPROXIMATE_QUERY"),
        ("in 2010", "around 2009", "2012", "UNKNOWN", "APPROXIMATE_EVIDENCE"),
        ("after the war", "2015", "2016", "UNKNOWN", "QUERY_UNRESOLVED"),
        ("in 1990", "2010", None, "UNKNOWN", "EVIDENCE_UNRESOLVED"),
    ],
)
def test_temporal_matching_policy(question, start, end, status, reason) -> None:
    result = match_intervals(
        parse_question_time(f"Who served {question}?"),
        normalize_fact_interval(start, end),
    )
    assert (result.status, result.reason_code) == (status, reason)
    assert result.explanation


def test_partial_reports_only_known_shared_comparison_days() -> None:
    query = parse_question_time("Who served from Dec 2010 to Feb 2011?")
    result = match_intervals(query, normalize_fact_interval("2010", "2013"))
    assert result.status == "PARTIAL"
    assert result.guaranteed_overlap == DayWindow(
        date(2011, 1, 1).toordinal(), date(2011, 3, 1).toordinal()
    )
    assert result.evidence_to_query is None
    assert (
        result.to_dict()["guaranteed_overlap"]["end_day_exclusive"]
        == date(2011, 3, 1).toordinal()
    )


def test_mixed_decade_metadata_preserves_coarse_evidence() -> None:
    evidence = normalize_fact_interval("the 1990s", "May 2003")
    assert evidence.interval.granularity == "unknown"
    still_uncertain = match_intervals(parse_question_time("in April 1997"), evidence)
    after_boundary_bucket = match_intervals(
        parse_question_time("in April 2000"), evidence
    )
    assert still_uncertain.status == "UNKNOWN"
    assert after_boundary_bucket.status == "MATCH"
    serialized = match_intervals(
        parse_question_time("in April 1997").to_dict(), evidence.to_dict()
    )
    assert serialized == still_uncertain
    without_endpoint_precision = match_intervals(
        parse_question_time("in April 1997"), evidence.interval.to_dict()
    )
    assert without_endpoint_precision.status == "UNKNOWN"
    assert without_endpoint_precision.reason_code == "UNKNOWN_EVIDENCE_GRANULARITY"


def test_guaranteed_interior_survives_every_boundary_extreme() -> None:
    query = parse_question_time("from Dec 2010 to Jan 2012")
    coarse = match_intervals(query, normalize_fact_interval("2010", "2012"))
    assert coarse.status == "PARTIAL"
    assert coarse.guaranteed_overlap == DayWindow(
        date(2011, 1, 1).toordinal(), date(2012, 1, 1).toordinal()
    )
    for start, end in product(
        ("2010-01-01", "2010-12-31"), ("2012-01-01", "2012-12-31")
    ):
        exact = match_intervals(query, normalize_fact_interval(start, end))
        assert exact.guaranteed_overlap.contains(coarse.guaranteed_overlap)


def test_non_default_flags_and_confirmed_open_side() -> None:
    evidence = _interval("2010", "2012", start_inclusive=False, end_inclusive=False)
    assert match_intervals(parse_question_time("in 2011"), evidence).status == "MATCH"
    assert (
        match_intervals(parse_question_time("in 2012"), evidence).status == "NO_MATCH"
    )
    open_evidence = _interval("2010", None, is_open_end=True)
    result = match_intervals(parse_question_time("since 2010"), open_evidence)
    assert result.status == "MATCH"
    assert result.to_dict()["guaranteed_overlap"]["end_day_exclusive"] is None
    assert result.to_dict()["evidence_to_query"] == "EQUALS"
    unknown_end = match_intervals(
        parse_question_time("in 2015"), _interval("2010", None)
    )
    assert (unknown_end.status, unknown_end.reason_code) == (
        "UNKNOWN",
        "UNKNOWN_EVIDENCE_BOUNDARY",
    )


@pytest.mark.parametrize(
    "evidence",
    [
        _interval("2012", "2010"),
        _interval("2010", "2010", start_inclusive=False),
        _interval("2010", "2012", is_open_start=True),
        _interval(None, None, is_open_start=True, is_open_end=True),
        _interval("2019-02-29", "2019-03-01", granularity="day"),
        _interval("1992", "1999", granularity="decade"),
        _interval("2010-05", "2011", granularity="year"),
        _interval("2010", "2011", end_inclusive="false"),
    ],
)
def test_invalid_normalized_intervals_remain_unknown(evidence) -> None:
    result = match_intervals(parse_question_time("in 2010"), evidence)
    assert (result.status, result.reason_code) == (
        "UNKNOWN",
        "INVALID_EVIDENCE_INTERVAL",
    )


def test_overlap_is_existential_and_boundary_contact_is_disjoint() -> None:
    query = _interval("2010-01-01", "2010-01-05", granularity="day", operator="overlap")
    inside = _interval("2010-01-04", "2010-01-10", granularity="day")
    touching = _interval("2010-01-06", "2010-01-10", granularity="day")
    assert match_intervals(query, inside).status == "MATCH"
    result = match_intervals(query, touching)
    assert (result.status, result.evidence_to_query, result.guaranteed_overlap) == (
        "NO_MATCH",
        "MET_BY",
        None,
    )
    whole_year = _interval(
        "2010-01-01", "2010-12-31", granularity="day", operator="overlap"
    )
    month_only = _interval("2010-05", "2010-05", granularity="month")
    possible_and_contained = match_intervals(whole_year, month_only)
    assert possible_and_contained.status == "MATCH"
    assert possible_and_contained.guaranteed_overlap is None


def test_end_of_supported_calendar_has_an_exclusive_fence() -> None:
    query = parse_question_time("on 9999-12-31")
    result = match_intervals(query, normalize_fact_interval("9999-12-31", "9999-12-31"))
    assert result.status == "MATCH"
    assert result.guaranteed_overlap.end_day_exclusive == date.max.toordinal() + 1


@pytest.mark.parametrize(
    ("window", "relation"),
    [
        ((1, 2), "BEFORE"),
        ((1, 3), "MEETS"),
        ((1, 5), "OVERLAPS"),
        ((3, 5), "STARTS"),
        ((4, 5), "DURING"),
        ((4, 6), "FINISHES"),
        ((3, 6), "EQUALS"),
        ((1, 6), "FINISHED_BY"),
        ((1, 7), "CONTAINS"),
        ((3, 7), "STARTED_BY"),
        ((4, 7), "OVERLAPPED_BY"),
        ((6, 7), "MET_BY"),
        ((7, 8), "AFTER"),
    ],
)
def test_all_allen_relations(window, relation) -> None:
    assert allen_relation(DayWindow(*window), DayWindow(3, 6)) == relation


def test_all_small_day_windows_obey_allen_converse_and_set_coverage() -> None:
    inverse = {
        "BEFORE": "AFTER",
        "MEETS": "MET_BY",
        "OVERLAPS": "OVERLAPPED_BY",
        "STARTS": "STARTED_BY",
        "DURING": "CONTAINS",
        "FINISHES": "FINISHED_BY",
        "EQUALS": "EQUALS",
    }
    inverse.update({right: left for left, right in inverse.copy().items()})
    windows = tuple(combinations(range(1, 7), 2))
    for (qs, qe), (es, ee) in product(windows, repeat=2):
        left, right = DayWindow(es, ee), DayWindow(qs, qe)
        assert allen_relation(left, right) == inverse[allen_relation(right, left)]
        query = _interval(f"2012-01-{qs:02}", f"2012-01-{qe - 1:02}", granularity="day")
        evidence = _interval(
            f"2012-01-{es:02}", f"2012-01-{ee - 1:02}", granularity="day"
        )
        requested, supported = set(range(qs, qe)), set(range(es, ee))
        expected = (
            "MATCH"
            if requested <= supported
            else "PARTIAL"
            if requested & supported
            else "NO_MATCH"
        )
        assert match_intervals(query, evidence).status == expected


def test_cli_runs_parser_to_reasoning_without_a_model(capsys) -> None:
    assert (
        main(
            [
                "temporal-match",
                "--question",
                "Who held office before June 2010?",
                "--evidence-start",
                "May 2009",
                "--evidence-end",
                "May 2010",
            ]
        )
        == 0
    )
    output = json.loads(capsys.readouterr().out)
    assert output["status"] == "MATCH"
    assert output["reason_code"] == "EVIDENCE_WITHIN_CUTOFF"
