import hashlib
import json
from pathlib import Path

from tcaqa.diagnostic_groups import SOURCES, grouped_manifest, project_identity
from tcaqa.diagnostics import evaluate_row, run


def row(key, split, page, context, *, raw=None, group=None):
    return {
        "example_id": key,
        "split": split.removeprefix("human_"),
        "source_variant": "human_easy" if split.startswith("human_") else "easy",
        "question": "What role did Mira hold in 2012?",
        "document": {"document_id": page, "text": context},
        "gold_answers": ["archivist"],
        "answer_spans": [],
        "source_metadata": {
            "raw_id": raw or key,
            "group_id": group or key,
            "context_sha256": hashlib.sha256(context.encode()).hexdigest(),
            "source_split": split,
            "relation_id": "P39",
        },
    }


def project(value):
    return project_identity(json.dumps(value).encode())


def test_grouping_is_transitive_deterministic_and_excludes_holdout_and_train():
    rows = [
        row("d1", "dev", "A", "one"),
        row("d2", "dev", "A", "two"),
        row("h", "human_test", "B", "two"),
        row("t", "train", "C", "three", raw="pair"),
        row("d3", "dev", "D", "four", raw="pair"),
        *[row(f"d{i}", "dev", f"p{i}", f"ctx{i}") for i in range(4, 14)],
    ]
    identities = list(map(project, rows))
    manifest = grouped_manifest(identities)
    assert manifest == grouped_manifest(list(reversed(identities)))
    indexed = {entry["example_id"]: entry for entry in manifest}
    assert (
        indexed["d1"]["partition"]
        == indexed["d2"]["partition"]
        == "excluded_holdout_overlap"
    )
    assert indexed["h"]["component_id"] == indexed["d1"]["component_id"]
    assert indexed["d3"]["partition"] == "excluded_train_overlap"
    assert indexed["t"]["partition"] == "train_development"
    assert {
        entry["partition"]
        for entry in manifest
        if entry["partition"].startswith("dev_")
    } == {
        "dev_diagnostic",
        "dev_reporting",
        "dev_calibration",
    }


def test_holdout_projection_ignores_gold_and_json_encoded_source_content():
    value = row("h", "test", "page", 'Text with "example_id": "embedded"')
    value["gold_answers"] = ['"raw_id": "gold-injection"']
    wire = json.dumps(value).encode()
    identity = project_identity(
        wire.replace(b'"gold_answers": [', b'"gold_answers": ![')
    )
    assert identity["pair_id"] == "h"
    assert "gold" not in json.dumps(identity)
    assert "embedded" not in json.dumps(identity)


def test_diagnostic_reads_gold_only_after_runtime_and_reconciles_counts(monkeypatch):
    value = row("d", "dev", "p", "Mira served as archivist in 2012.")
    real = __import__("tcaqa.pipeline", fromlist=["answer_question"]).answer_question
    runtime_ran = False

    class GuardedRow(dict):
        def __getitem__(self, key):
            if key == "gold_answers":
                assert runtime_ran
            return super().__getitem__(key)

    def guarded_inference(request, **kwargs):
        nonlocal runtime_ran
        assert set(request) == {"request_id", "question", "document"}
        assert set(request["document"]) == {"document_id", "text"}
        response = real(request, **kwargs)
        runtime_ran = True
        return response

    monkeypatch.setattr("tcaqa.diagnostics.answer_question", guarded_inference)
    a = evaluate_row(GuardedRow(value))
    b = evaluate_row(GuardedRow(value))
    assert a == b
    trace, result, quality = a
    assert result["result"]["reason_codes"] == trace["final"]["reason_codes"]
    assert quality["normalized_em"] == 1
    assert len(trace["stages"]) == len({event["stage"] for event in trace["stages"]})


def test_frozen_phase09_archive_matches_preflight_digest():
    archived = Path("reports/PHASE_09_FROZEN.json").read_bytes()
    assert hashlib.sha256(archived).hexdigest() == (
        "0ef6f5d3a172980faf083f831b0ae89287fd4e1c787a01e49831d9c1c900f9e0"
    )


def test_runner_is_deterministic_and_keeps_holdout_out_of_inference(tmp_path):
    data = tmp_path / "data"
    data.mkdir()
    text = "Mira served as archivist in 2012."
    key = "timeqa:dev:easy:synthetic"
    holdout = row("heldout", "test", "shared", text)
    dev = row(key, "dev", "shared", text)
    for filename, _, _ in SOURCES:
        payload = ""
        if filename == "dev.easy.jsonl":
            payload = json.dumps(dev) + "\n"
        if filename == "test.easy.jsonl":
            payload = (
                json.dumps(holdout).replace('"gold_answers": [', '"gold_answers": ![')
                + "\n"
            )
        (data / filename).write_text(payload, encoding="utf-8")
    scores = tmp_path / "scores.jsonl"
    start = text.index("archivist")
    scores.write_text(
        json.dumps(
            {
                "example_id": key,
                "partition": "reporting",
                "evidence_scores": {
                    "candidate": {
                        "start_char": start,
                        "end_char": start + 9,
                        "text": "archivist",
                        "score": 1,
                    },
                    "null_score": 0,
                    "windows": 1,
                },
            }
        )
        + "\n",
        encoding="utf-8",
    )
    calibration = tmp_path / "calibration.json"
    calibration.write_text(
        json.dumps(
            {
                "kind": "tcaqa_dev_margin_replay_v1",
                "split": "dev",
                "calibration": {
                    "threshold": -7,
                    "bins": {
                        "above": {"answerable_fraction": 0.9},
                        "at_or_below": {"answerable_fraction": 0.2},
                    },
                },
            }
        ),
        encoding="utf-8",
    )
    template = Path("docs/annotation/phase09_2a_annotation_template.json")
    first, second = tmp_path / "first", tmp_path / "second"
    run(data, first, template, scores, calibration)
    run(data, second, template, scores, calibration)
    for path in first.iterdir():
        if path.name != "latency.json":
            assert path.read_bytes() == (second / path.name).read_bytes()
    trace = json.loads((first / "trace.jsonl").read_bytes())
    assert trace["request_id"] == key
    excluded = json.loads((first / "overlap_exclusions.jsonl").read_bytes())
    assert excluded["partition"] == "excluded_holdout_overlap"
    assert (first / "annotation_pilot.jsonl").read_bytes() == b""
