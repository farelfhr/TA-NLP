"""Hand-labeled temporal and consistency cases, separate from TimeQA."""

from tcaqa.answerability.policy import decide_answerability
from tcaqa.benchmark_metrics import ratio
from tcaqa.temporal.parser import parse_question_time
from tcaqa.verification.consistency import verify_candidates
from tcaqa.verification.evidence import Document, EvidenceClaim, EvidenceSpan

_ROLE = "Mira served as archivist from 2010 to 2012."
_OTHER_ROLE = "Mira served as curator from 2013 to 2015."
_OVERLAPPING = "Mira served as curator from 2011-01-01 to 2014-12-31."
_AWARDS = ("Mira won the award Laurel in 2012.", "Mira won the award Medal in 2012.")

# ID, question, assertions, expected temporal status, consistency, and answers.
_CASES = (
    ("before_validity", "in 2009", (_ROLE,), "NO_MATCH", "UNKNOWN", ()),
    ("start_boundary", "in 2010", (_ROLE,), "MATCH", "CONSISTENT", ("archivist",)),
    ("end_boundary", "in 2012", (_ROLE,), "MATCH", "CONSISTENT", ("archivist",)),
    ("after_validity", "in 2013", (_ROLE,), "NO_MATCH", "UNKNOWN", ()),
    (
        "counterfactual",
        "in 2011",
        (_ROLE, _OTHER_ROLE),
        "MATCH",
        "CONSISTENT",
        ("archivist",),
    ),
    (
        "counterfactual_shifted",
        "in 2014",
        (_ROLE, _OTHER_ROLE),
        "MATCH",
        "CONSISTENT",
        ("curator",),
    ),
    (
        "paraphrase",
        "during 2011",
        (_ROLE, _OTHER_ROLE),
        "MATCH",
        "CONSISTENT",
        ("archivist",),
    ),
    ("partial_coverage", "from 2009 to 2011", (_ROLE,), "PARTIAL", "CONSISTENT", ()),
    (
        "missing_time",
        "in 2011",
        ("Mira served as archivist.",),
        "UNKNOWN",
        "UNKNOWN",
        (),
    ),
    (
        "open_scope",
        "in 2012",
        ("Mira served as archivist since 2010.",),
        "UNKNOWN",
        "UNKNOWN",
        (),
    ),
    ("too_coarse", "in February 2010", (_ROLE,), "UNKNOWN", "UNKNOWN", ()),
    (
        "approximate",
        "in 2012",
        ("Mira served as archivist around 2012.",),
        "UNKNOWN",
        "UNKNOWN",
        (),
    ),
    ("reviewed_conflict", "in 2011", (_ROLE, _OVERLAPPING), "MATCH", "CONFLICT", ()),
    ("unreviewed_overlap", "in 2011", (_ROLE, _OVERLAPPING), "MATCH", "UNKNOWN", ()),
    ("multi_answer", "in 2012", _AWARDS, "MATCH", "CONSISTENT", ("Laurel", "Medal")),
)


def evaluate_fixtures() -> dict:
    outcomes = []
    for case, question, statements, temporal, consistency, expected in _CASES:
        values = (
            ("Laurel", "Medal")
            if case == "multi_answer"
            else (("archivist", "curator") if len(statements) > 1 else ("archivist",))
        )
        relation = "P166" if case == "multi_answer" else "P39"
        cardinality = (
            "multi_valued"
            if relation == "P166"
            else ("unknown" if case == "unreviewed_overlap" else "exclusive")
        )
        document = Document(case, " ".join(statements))
        claims = []
        offset = 0
        for statement, value in zip(statements, values, strict=True):
            end = offset + len(statement)
            claims.append(
                EvidenceClaim(
                    value,
                    "Mira",
                    relation,
                    value,
                    EvidenceSpan(case, None, offset, end, statement),
                    object_id=value,
                )
            )
            offset = end + 1
        result = decide_answerability(
            verify_candidates(
                document,
                subject="Mira",
                relation=relation,
                query=parse_question_time(question),
                candidates=values,
                claims=claims,
                cardinality=cardinality,
            )
        )["result"]
        actual = tuple(item["answer"] for item in result["candidate_answers"])
        outcomes.append(
            {
                "id": case,
                "question_time": question,
                "sentences": statements,
                "gold_temporal": temporal,
                "temporal": result["temporal_status"],
                "gold_consistency": consistency,
                "consistency": result["consistency_status"],
                "gold_answers": expected,
                "answers": actual,
                "decision": result["decision"],
                "reason_codes": result["reason_codes"],
            }
        )

    true_conflicts = sum(row["gold_consistency"] == "CONFLICT" for row in outcomes)
    predicted_conflicts = sum(row["consistency"] == "CONFLICT" for row in outcomes)
    true_positives = sum(
        row["gold_consistency"] == row["consistency"] == "CONFLICT" for row in outcomes
    )
    return {
        "kind": "synthetic",
        "count": len(outcomes),
        "temporal_match": {
            "accuracy": ratio(
                sum(r["temporal"] == r["gold_temporal"] for r in outcomes),
                len(outcomes),
            ),
            "boundary_accuracy": ratio(
                sum(r["temporal"] == r["gold_temporal"] for r in outcomes[:4]), 4
            ),
        },
        "consistency": {
            "accuracy": ratio(
                sum(r["consistency"] == r["gold_consistency"] for r in outcomes),
                len(outcomes),
            ),
            "gold_conflicts": true_conflicts,
            "conflict_precision": ratio(true_positives, predicted_conflicts),
            "conflict_recall": ratio(true_positives, true_conflicts),
            "conflict_f1": ratio(
                2 * true_positives, true_conflicts + predicted_conflicts
            ),
            "false_conflict_rate": ratio(
                predicted_conflicts - true_positives, len(outcomes) - true_conflicts
            ),
        },
        "decision_accuracy": ratio(
            sum(
                r["answers"] == r["gold_answers"]
                and (r["decision"] == "ANSWER") == bool(r["gold_answers"])
                for r in outcomes
            ),
            len(outcomes),
        ),
        "cases": outcomes,
    }
