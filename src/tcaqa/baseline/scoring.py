"""Model-independent context span selection and null decisions."""

from collections.abc import Sequence
from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class SpanCandidate:
    start_char: int
    end_char: int
    text: str
    score: float


@dataclass(frozen=True)
class EvidenceScore:
    candidate: SpanCandidate | None
    null_score: float | None
    windows: int
    reason_code: str | None = None

    @property
    def margin(self) -> float | None:
        if self.candidate is None or self.null_score is None:
            return None
        return self.candidate.score - self.null_score

    def answers_at(self, threshold: float) -> bool:
        margin = self.margin
        return margin is not None and margin > threshold


def candidate_key(span: SpanCandidate) -> tuple[float, int, int]:
    return span.score, -span.start_char, -span.end_char


def select_window_span(
    document: str,
    sequence_ids: Sequence[int | None],
    offsets: Sequence[tuple[int, int]],
    start_logits: Sequence[float],
    end_logits: Sequence[float],
    *,
    max_answer_tokens: int,
) -> SpanCandidate | None:
    """Find the best joint span across valid context tokens within one window."""
    best: tuple[float, int, int] | None = None
    valid = [
        seq == 1 and 0 <= start < end <= len(document)
        for seq, (start, end) in zip(sequence_ids, offsets, strict=True)
    ]
    for i, start_ok in enumerate(valid):
        if not start_ok:
            continue
        start_char = offsets[i][0]
        for j in range(i, min(len(valid), i + max_answer_tokens)):
            if not valid[j]:
                break
            end_char = offsets[j][1]
            candidate = (start_logits[i] + end_logits[j], -start_char, -end_char)
            if start_char < end_char and (best is None or candidate > best):
                best = candidate
    if best is None:
        return None
    score, neg_start, neg_end = best
    start_char, end_char = -neg_start, -neg_end
    return SpanCandidate(start_char, end_char, document[start_char:end_char], score)


def decide(scores: EvidenceScore, threshold: float) -> dict:
    if scores.answers_at(threshold) and scores.candidate is not None:
        span = scores.candidate
        return {
            "answer": span.text,
            "span": asdict(span),
            "reason_code": None,
            "explanation": None,
        }

    reason = scores.reason_code or (
        "NO_CONTEXT_SPAN" if scores.candidate is None else "NULL_MARGIN_BELOW_THRESHOLD"
    )
    explanations = {
        "NO_CONTEXT_SPAN": "The model found no eligible span in the supplied document.",
        "QUESTION_TOO_LONG": "The question leaves too few tokens for a context window.",
        "NULL_MARGIN_BELOW_THRESHOLD": "The best span did not exceed the null margin threshold.",
    }
    return {
        "answer": "",
        "span": None,
        "reason_code": reason,
        "explanation": explanations[reason],
    }
