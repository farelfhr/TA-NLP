"""Metrics shared by the frozen Phase 09 comparisons."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from itertools import groupby

from tcaqa.baseline.metrics import _tokens, answer_scores


@dataclass(frozen=True)
class Prediction:
    answers: tuple[str, ...] = ()
    spans: tuple[tuple[int, int], ...] = ()
    reasons: tuple[str, ...] = ()


@dataclass(frozen=True)
class Observation:
    gold: tuple[str, ...]
    gold_spans: tuple[tuple[int, int], ...]
    prediction: Prediction
    margin: float | None
    risk_correct: int | None


def ratio(numerator: float, denominator: int) -> float | None:
    return numerator / denominator if denominator else None


def quality(answers: tuple[str, ...], gold: tuple[str, ...]) -> tuple[float, float]:
    if not answers or not gold:
        return (1.0, 1.0) if not answers and not gold else (0.0, 0.0)
    scores = [answer_scores(answer, gold) for answer in answers]
    return max(em for em, _ in scores), max(f1 for _, f1 in scores)


def _margin_auc(rows: Sequence[Observation]) -> float | None:
    ranked = sorted((r.margin, bool(r.gold)) for r in rows if r.margin is not None)
    positive = sum(value for _, value in ranked)
    numerator = previous_negatives = 0
    for _, group in groupby(ranked, key=lambda item: item[0]):
        labels = [label for _, label in group]
        pos = sum(labels)
        neg = len(labels) - pos
        numerator += pos * (previous_negatives + neg / 2)
        previous_negatives += neg
    return ratio(numerator, positive * (len(ranked) - positive))


def _curve(rows: Sequence[Observation]) -> dict:
    ranked = sorted(
        (
            (r.margin, r.risk_correct)
            for r in rows
            if r.margin is not None and r.risk_correct is not None
        ),
        reverse=True,
    )
    points = [
        {
            "margin_at_least": None,
            "answered": 0,
            "coverage": ratio(0, len(rows)),
            "risk": None,
        }
    ]
    answered = errors = 0
    area = 0.0
    for margin, group in groupby(ranked, key=lambda item: item[0]):
        values = [correct for _, correct in group]
        answered += len(values)
        errors += len(values) - sum(values)
        risk = errors / answered
        area += risk * len(values)
        points.append(
            {
                "margin_at_least": margin,
                "answered": answered,
                "coverage": answered / len(rows),
                "risk": risk,
            }
        )
    return {"eligible": answered, "aurc": ratio(area, answered), "points": points}


def summarize(rows: Sequence[Observation], *, include_curve: bool = True) -> dict:
    counts, reasons = Counter(), Counter()
    em_sum = f1_sum = 0.0
    for row in rows:
        prediction = row.prediction
        answered, answerable = bool(prediction.answers), bool(row.gold)
        counts[
            ("tp" if answerable else "fp")
            if answered
            else ("fn" if answerable else "tn")
        ] += 1
        em, f1 = quality(prediction.answers, row.gold)
        em_sum += em
        f1_sum += f1
        counts["set_em"] += {tuple(_tokens(x)) for x in prediction.answers} == {
            tuple(_tokens(x)) for x in row.gold
        }
        counts["incorrect_answered"] += answered and not em
        gold, predicted = set(row.gold_spans), set(prediction.spans)
        counts["gold_spans"] += len(gold)
        counts["predicted_spans"] += len(predicted)
        counts["correct_spans"] += len(gold & predicted)
        if not answered and prediction.reasons:
            reasons[prediction.reasons[0]] += 1
    tp, fp, tn, fn = (counts[key] for key in ("tp", "fp", "tn", "fn"))
    answered = tp + fp
    recall, specificity = ratio(tp, tp + fn), ratio(tn, tn + fp)
    hit, pred, gold = (
        counts[key] for key in ("correct_spans", "predicted_spans", "gold_spans")
    )
    return {
        "count": len(rows),
        "answered": answered,
        "em": ratio(em_sum, len(rows)),
        "token_f1": ratio(f1_sum, len(rows)),
        "set_em": ratio(counts["set_em"], len(rows)),
        "coverage": ratio(answered, len(rows)),
        "selective_risk": ratio(counts["incorrect_answered"], answered),
        "answerability": {
            "tp": tp,
            "fp": fp,
            "tn": tn,
            "fn": fn,
            "precision": ratio(tp, answered),
            "recall": recall,
            "f1": ratio(2 * tp, 2 * tp + fp + fn),
            "abstention_precision": ratio(tn, tn + fn),
            "abstention_recall": specificity,
        },
        "decision_auroc": (recall + specificity) / 2
        if recall is not None and specificity is not None
        else None,
        "margin_auroc": _margin_auc(rows),
        "evidence": {
            "exact": hit,
            "predicted": pred,
            "gold": gold,
            "precision": ratio(hit, pred),
            "recall": ratio(hit, gold),
            "f1": ratio(2 * hit, pred + gold),
        },
        "risk_coverage": _curve(rows)
        if include_curve and any(r.margin is not None for r in rows)
        else None,
        "primary_abstention_reasons": reasons,
    }
