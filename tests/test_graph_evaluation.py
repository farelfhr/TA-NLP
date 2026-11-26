import json
from pathlib import Path

import pytest

from tcaqa.graph_evaluation import evaluate_dev, main


def _record(text, relation, facts):
    def answer(value):
        start = text.index(value) if value else 0
        return {"para": 1, "from": start, "end": start + len(value), "answer": value}

    return {
        "index": f"/wiki/Mira#{relation}",
        "type": relation,
        "link": "/wiki/Mira",
        "paras": ["Mira ( politician )", text],
        "questions": [[bounds, [answer(value)]] for bounds, value in facts],
    }


def _write(tmp_path, rows):
    path = tmp_path / "annotated_dev.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def test_scores_facts_by_article_and_relation_with_separate_time_diagnostics(tmp_path):
    text = (
        "Mira served as archivist from 2010 to 2013. "
        "Mira served as curator from 2017 to 2020. "
        "Mira served as curator from 2025 to 2026. "
        "Mira won the award Laurel in 2020. "
        "Mira represented River Club from 2000 to 2003."
    )
    path = _write(
        tmp_path,
        [
            _record(
                text,
                "P39",
                [(["2010", "2013"], "archivist"), (["May 2017", "2019"], "curator")],
            ),
            _record(text, "P54", [(["2000", "2003"], "River Club")]),
        ],
    )

    report = evaluate_dev(path)

    assert report["documents"]["total"] == report["documents"]["with_edges"] == 1
    assert report["triples"] == {
        "gold": 3,
        "predicted": 2,
        "matched": 2,
        "precision": 1.0,
        "recall": 2 / 3,
        "f1": 0.8,
    }
    assert report["exact_temporal_facts"]["matched"] == 1
    assert report["exact_temporal_facts"]["predicted"] == 3
    assert report["gold_relation_types"]["matched"] == 1
    assert report["edges"]["outside_annotated_scope"] == 1
    assert [item["assessment"] for item in report["predictions"]] == [
        "EXACT_ENDPOINTS",
        "OVERLAPPING",
        "DISJOINT",
        "UNANNOTATED_RELATION",
    ]
    assert report["evidence_spans"] == {"exact_source_slices": 4, "total": 4}


def test_invalid_time_keeps_the_gold_triple_and_empty_targets_are_skipped(tmp_path):
    text = "Mira served as archivist from 2010 to 2013."
    path = _write(
        tmp_path,
        [
            _record(
                text, "P39", [(["2013", "2010"], "archivist"), (["2014", "2017"], "")]
            )
        ],
    )

    report = evaluate_dev(path)
    assert report["triples"]["matched"] == 1
    assert report["exact_temporal_facts"]["gold"] == 0
    assert report["exact_temporal_facts"]["recall"] is None
    assert report["references"]["positive_segments_with_unusable_time"] == 1
    assert report["predictions"][0]["assessment"] == "UNRESOLVED"


def test_preserves_mixed_endpoint_granularity_in_predictions(tmp_path):
    text = "Mira served as curator from May 2017 to 2019."
    path = _write(tmp_path, [_record(text, "P39", [(["May 2017", "2019"], "curator")])])
    result = evaluate_dev(path)["predictions"][0]
    assert result["assessment"] == "EXACT_ENDPOINTS"
    assert result["gold_endpoints"] == [("2017-05", "2019")]


def test_conflicting_article_texts_fail_before_scoring(tmp_path):
    path = _write(
        tmp_path,
        [
            _record(
                "Mira served as archivist in 2010.",
                "P39",
                [(["2010", "2010"], "archivist")],
            ),
            _record(
                "Mira worked for Trust in 2012.", "P108", [(["2012", "2012"], "Trust")]
            ),
        ],
    )
    with pytest.raises(ValueError, match="multiple TimeQA texts"):
        evaluate_dev(path)


def test_cli_writes_reproducible_json(tmp_path: Path):
    text = "Mira won the award Laurel in 2020."
    path = _write(tmp_path, [_record(text, "P166", [(["2020", "2020"], "Laurel")])])
    first, second = (tmp_path / name for name in ("first.json", "second.json"))
    for output in (first, second):
        assert main(["--dev-annotations", str(path), "--output", str(output)]) == 0
    assert first.read_bytes() == second.read_bytes()
    assert json.loads(first.read_bytes())["exact_temporal_facts"]["matched"] == 1
