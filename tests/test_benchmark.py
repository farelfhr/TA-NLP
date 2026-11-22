from pathlib import Path

import pytest

from tcaqa.baseline.scoring import EvidenceScore, SpanCandidate
from tcaqa.benchmark import _read_rows, _request, _sample, model_variants
from tcaqa.benchmark_fixtures import evaluate_fixtures
from tcaqa.benchmark_metrics import Observation, Prediction, summarize

_TEXT = "Mira served as archivist in 2012."


def test_summarize_keeps_abstention_and_evidence_denominators_explicit():
    rows = [
        Observation(
            ("Laurel", "Medal"),
            ((0, 6), (9, 14)),
            Prediction(("Laurel",), ((0, 6),)),
            4,
            1,
        ),
        Observation((), (), Prediction(), -1, None),
        Observation(
            ("curator",), ((20, 27),), Prediction(("archivist",), ((0, 9),)), 2, 0
        ),
    ]
    report = summarize(rows)
    assert report["em"] == pytest.approx(2 / 3)
    assert report["set_em"] == pytest.approx(1 / 3)
    assert report["coverage"] == pytest.approx(2 / 3)
    assert report["selective_risk"] == 0.5
    assert report["answerability"]["abstention_recall"] == 1
    assert report["evidence"]["precision"] == 0.5
    assert report["evidence"]["recall"] == pytest.approx(1 / 3)
    assert report["margin_auroc"] == 1
    assert report["risk_coverage"]["aurc"] == 0.25
    assert summarize([])["selective_risk"] is None
    assert (
        summarize([Observation((), (), Prediction(), 0, None)])["decision_auroc"]
        is None
    )


def test_neural_ablation_toggles_time_conflict_and_confidence_separately():
    position = _TEXT.index("archivist")
    scores = EvidenceScore(SpanCandidate(position, position + 9, "archivist", 5), 0, 1)
    request = {
        "question": "What role did Mira hold in 2019?",
        "document": {"document_id": "m", "text": _TEXT},
    }
    variants, _ = model_variants(request, scores, 0)
    assert variants["standard"].answers == ("archivist",)
    assert variants["temporal"].answers == ()
    assert variants["full"].answers == ()
    assert variants["without_temporal_reasoning"].answers == ("archivist",)
    assert variants["without_consistency"].answers == ()

    request["question"] = "What role did Mira hold in 2012?"
    variants, _ = model_variants(request, scores, 6)
    assert variants["full"].answers == ()
    assert variants["without_answerability"].answers == ("archivist",)

    request["document"]["text"] += " Mira served as curator in 2012."
    variants, _ = model_variants(request, scores, 0)
    assert variants["full"].answers == ()
    assert variants["without_consistency"].answers == ("archivist",)
    assert variants["without_temporal_reasoning"].answers == ()


def test_request_adapter_never_passes_annotations_or_gold():
    row = {
        "question": "What role did Mira hold in 2012?",
        "document": {"document_id": "m", "text": _TEXT, "paragraphs": [{"gold": True}]},
        "gold_answers": ["archivist"],
        "source_metadata": {"annotation": {"temporal": "2012"}},
    }
    assert _request(row) == {
        "question": row["question"],
        "document": {"document_id": "m", "text": _TEXT},
    }


def test_split_reader_rejects_foreign_rows(tmp_path: Path):
    file = tmp_path / "test.easy.jsonl"
    file.write_text('{"split": "dev", "source_variant": "easy"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="test/easy"):
        _read_rows(file, "test", "easy", 1)


def test_sampling_is_independent_of_labels_and_order():
    rows = [
        {
            "example_id": str(i),
            "source_metadata": {"raw_id": f"raw-{i}"},
            "gold_answers": [],
        }
        for i in range(10)
    ]
    first = _sample(rows, 3)
    for row in rows:
        row["gold_answers"] = ["changed"]
    assert first == _sample(list(reversed(rows)), 3)


def test_fixed_robustness_fixtures_pass():
    report = evaluate_fixtures()
    assert report["kind"] == "synthetic"
    assert report["temporal_match"]["accuracy"] == 1
    assert report["consistency"]["conflict_f1"] == 1
    assert report["consistency"]["false_conflict_rate"] == 0
    assert report["decision_accuracy"] == 1
