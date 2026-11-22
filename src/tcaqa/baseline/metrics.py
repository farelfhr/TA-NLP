"""TimeQA-compatible answer scores and Dev-only threshold calibration."""

import math
import re
import string
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass

from tcaqa.baseline.scoring import EvidenceScore, decide

_PUNCTUATION = str.maketrans("", "", string.punctuation)
_ARTICLES = re.compile(r"\b(a|an|the)\b")


@dataclass(frozen=True)
class LabeledScore:
    example_id: str
    variant: str
    gold_answers: tuple[str, ...]
    evidence: EvidenceScore
    gold_spans: tuple[tuple[int, int], ...] = ()


def _tokens(text: str) -> list[str]:
    return _ARTICLES.sub(" ", text.lower().translate(_PUNCTUATION)).split()


def answer_scores(prediction: str, gold: Sequence[str]) -> tuple[float, float]:
    predicted = _tokens(prediction)
    exact, f1 = 0.0, 0.0
    for answer in gold or ("",):
        target = _tokens(answer)
        exact = max(exact, float(predicted == target))
        if not predicted or not target:
            score = float(predicted == target)
        else:
            shared = sum((Counter(predicted) & Counter(target)).values())
            score = 2 * shared / (len(predicted) + len(target))
        f1 = max(f1, score)
    return exact, f1


def _ratio(numerator: float, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def summarize(rows: Sequence[LabeledScore], threshold: float) -> dict:
    exact, f1, incorrect_answered = 0.0, 0.0, 0
    tp, tn, fp, fn = 0, 0, 0, 0
    span_hits, span_references = 0, 0
    by_answerability: dict[str, list[tuple[float, float]]] = {
        "answerable": [],
        "unanswerable": [],
    }
    for row in rows:
        if row.gold_spans:
            span_references += 1
            candidate = row.evidence.candidate
            if candidate is not None:
                span_hits += (
                    candidate.start_char,
                    candidate.end_char,
                ) in row.gold_spans
        prediction = decide(row.evidence, threshold)
        answered = prediction["span"] is not None
        answerable = bool(row.gold_answers)
        em, token_f1 = answer_scores(prediction["answer"], row.gold_answers)
        exact += em
        f1 += token_f1
        incorrect_answered += answered and not em
        tp += answered and answerable
        tn += not answered and not answerable
        fp += answered and not answerable
        fn += not answered and answerable
        by_answerability["answerable" if answerable else "unanswerable"].append(
            (em, token_f1)
        )
    covered = tp + fp
    recall = _ratio(tp, tp + fn)
    specificity = _ratio(tn, tn + fp)
    balanced = (
        (recall + specificity) / 2
        if recall is not None and specificity is not None
        else None
    )
    return {
        "count": len(rows),
        "em": _ratio(exact, len(rows)),
        "f1": _ratio(f1, len(rows)),
        "coverage": _ratio(covered, len(rows)),
        "selective_risk": _ratio(incorrect_answered, covered),
        "top_span_recall_at_1": _ratio(span_hits, span_references),
        "span_reference_count": span_references,
        "answerability": {
            "tp": tp,
            "tn": tn,
            "fp": fp,
            "fn": fn,
            "accuracy": _ratio(tp + tn, len(rows)),
            "balanced_accuracy": balanced,
            "precision": _ratio(tp, covered),
            "recall": recall,
            "f1": _ratio(2 * tp, 2 * tp + fp + fn),
            "abstention_precision": _ratio(tn, tn + fn),
            "abstention_recall": specificity,
        },
        "by_gold_answerability": {
            name: {
                "count": len(scores),
                "em": _ratio(sum(em for em, _ in scores), len(scores)),
                "f1": _ratio(sum(f1 for _, f1 in scores), len(scores)),
            }
            for name, scores in by_answerability.items()
        },
    }


def calibrate_threshold(rows: Sequence[LabeledScore]) -> float:
    if {bool(row.gold_answers) for row in rows} != {False, True}:
        raise ValueError(
            "Dev calibration requires both answerable and unanswerable rows"
        )
    margins = {margin for row in rows if (margin := row.evidence.margin) is not None}
    candidates = margins | {0.0}
    if margins:
        candidates.add(math.nextafter(min(margins), -math.inf))

    def rank(threshold: float) -> tuple[float, float, float, float]:
        result = summarize(rows, threshold)
        return (
            result["answerability"]["balanced_accuracy"],
            result["f1"],
            -abs(threshold),
            threshold,
        )

    return max(candidates, key=rank)
