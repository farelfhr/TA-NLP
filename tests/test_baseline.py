import hashlib
import json
from pathlib import Path

import pytest

from tcaqa.baseline.evaluation import run_dev_evaluation, select_dev_sample
from tcaqa.baseline.metrics import (
    LabeledScore,
    answer_scores,
    calibrate_threshold,
    summarize,
)
from tcaqa.baseline.scoring import (
    EvidenceScore,
    SpanCandidate,
    decide,
    select_window_span,
)
from tcaqa.cli import main


def test_span_scoring_uses_only_context_and_respects_token_length() -> None:
    document = "Café red fox jumped"
    span = select_window_span(
        document,
        [None, 0, None, 1, 1, 1, 1, None],
        [(0, 0), (0, 20), (0, 0), (0, 4), (5, 8), (9, 12), (13, 19), (0, 0)],
        [100, 90, 100, 9, 1, 6, 0, 100],
        [100, 90, 100, 0, 2, 8, 14, 100],
        max_answer_tokens=2,
    )
    assert span == SpanCandidate(9, 19, "fox jumped", 20)


def test_null_decision_includes_reason_and_document_offsets() -> None:
    candidate = SpanCandidate(5, 8, "red", 10)
    scores = EvidenceScore(candidate, null_score=7, windows=2)
    assert decide(scores, threshold=2)["span"] == {
        "start_char": 5,
        "end_char": 8,
        "text": "red",
        "score": 10,
    }
    assert decide(scores, threshold=3)["reason_code"] == "NULL_MARGIN_BELOW_THRESHOLD"
    assert (
        decide(EvidenceScore(None, None, 0, "QUESTION_TOO_LONG"), 0)["reason_code"]
        == "QUESTION_TOO_LONG"
    )


def test_benchmark_scores_use_best_gold_and_define_empty_answers() -> None:
    assert answer_scores("The RED fox!", ("wolf", "red fox")) == (1.0, 1.0)
    assert answer_scores("red fox", ("red dog",)) == (0.0, 0.5)
    assert answer_scores("", ()) == (1.0, 1.0)


def test_calibration_and_selective_metrics_have_explicit_denominators() -> None:
    right = SpanCandidate(0, 5, "Paris", 5)
    rows = [
        LabeledScore("a", "easy", ("Paris",), EvidenceScore(right, 1, 1)),
        LabeledScore("b", "hard", (), EvidenceScore(right, 8, 1)),
        LabeledScore("c", "hard", ("Rome",), EvidenceScore(right, 1, 1)),
    ]
    assert calibrate_threshold(rows) == 0
    stats = summarize(rows, 0)
    assert stats["count"] == 3
    assert stats["em"] == pytest.approx(2 / 3)
    assert stats["coverage"] == pytest.approx(2 / 3)
    assert stats["selective_risk"] == 0.5
    assert stats["answerability"]["balanced_accuracy"] == 1
    assert summarize(rows, 10)["selective_risk"] is None
    with pytest.raises(ValueError, match="both"):
        calibrate_threshold(rows[:1])


def _write_dev(directory: Path, *, mixed_split: bool = False) -> None:
    directory.mkdir()
    groups = {}
    for index in range(12):
        page = f"/wiki/Page_{index}"
        key = hashlib.sha256(f"17:document:{page}".encode()).digest()[0] % 2
        groups.setdefault(key, page)
    assert set(groups) == {0, 1}
    for variant in ("easy", "hard"):
        rows = []
        for document_id in groups.values():
            for answerable in (True, False):
                rows.append(
                    {
                        "example_id": f"dev:{variant}:{document_id}:{answerable}",
                        "split": "test" if mixed_split else "dev",
                        "source_variant": variant,
                        "question": "Yes?" if answerable else "No?",
                        "document": {
                            "document_id": document_id,
                            "text": "Paris, France",
                        },
                        "gold_answers": ["Paris"] if answerable else [],
                        "answer_spans": [{"start_char": 0, "end_char": 5}]
                        if answerable
                        else [],
                        "is_unanswerable": not answerable,
                    }
                )
        (directory / f"dev.{variant}.jsonl").write_text(
            "".join(json.dumps(row) + "\n" for row in rows),
            encoding="utf-8",
        )
    (directory / "validation_report.json").write_text(
        json.dumps(
            {
                "issue_count": 0,
                "schema_version": 1,
                "preprocessing_version": 1,
                "source_archive_sha256": "fixture",
            }
        ),
        encoding="utf-8",
    )


class _FakeScorer:
    def score(self, question: str, context: str) -> EvidenceScore:
        assert context == "Paris, France"
        span = SpanCandidate(0, 5, "Paris", 8)
        return EvidenceScore(span, 4 if question == "Yes?" else 12, 1)

    def provenance(self) -> dict:
        return {"model_id": "fixture"}


def test_dev_evaluation_freezes_threshold_and_reproduces_outputs(
    tmp_path: Path,
) -> None:
    data = tmp_path / "data"
    _write_dev(data)
    sample = select_dev_sample(data, seed=17, per_variant=2)
    assert {row.document_id for row in sample.calibration}.isdisjoint(
        row.document_id for row in sample.reporting
    )
    first, second = tmp_path / "first", tmp_path / "second"
    metrics = run_dev_evaluation(data, first, _FakeScorer(), per_variant=2, seed=17)
    assert metrics["dev"]["overall"]["em"] == 1
    assert metrics["dev"]["overall"]["count"] == 4
    assert metrics["dev"]["overall"]["top_span_recall_at_1"] == 1
    frozen = json.loads((first / "frozen_config.json").read_text(encoding="utf-8"))
    assert frozen["null_margin_threshold"] == 0
    assert frozen["calibration"]["split"] == "dev"
    assert sorted(p.name for p in first.iterdir()) == [
        "frozen_config.json",
        "metrics.json",
        "predictions.jsonl",
    ]
    run_dev_evaluation(data, second, _FakeScorer(), per_variant=2, seed=17)
    assert {p.name: p.read_bytes() for p in first.iterdir()} == {
        p.name: p.read_bytes() for p in second.iterdir()
    }


def test_dev_input_rejects_test_rows(tmp_path: Path) -> None:
    _write_dev(tmp_path / "data", mixed_split=True)
    with pytest.raises(ValueError, match="Dev"):
        select_dev_sample(tmp_path / "data", seed=17, per_variant=2)


def test_answer_cli_keeps_exact_newlines_for_offsets(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    document = tmp_path / "document.txt"
    document.write_bytes(b"Line\r\nParis")

    class Scorer:
        def score(self, question: str, context: str) -> EvidenceScore:
            assert question == "Where?"
            assert context == "Line\r\nParis"
            return EvidenceScore(SpanCandidate(6, 11, "Paris", 5), 0, 1)

    monkeypatch.setattr("tcaqa.cli.MiniLM", lambda _: Scorer())
    assert (
        main(
            [
                "baseline-answer",
                "--model-dir",
                str(tmp_path),
                "--document",
                str(document),
                "--question",
                "Where?",
            ]
        )
        == 0
    )
    answer = json.loads(capsys.readouterr().out)
    assert answer["answer"] == "Paris"
    assert answer["span"]["start_char"] == 6
