import hashlib
import json
import zipfile
from pathlib import Path

from tcaqa.cli import main
from tcaqa.temporal.evaluation import evaluate_dev


def test_dev_metrics_align_template_spans_independently_of_fact_dates(
    tmp_path: Path,
) -> None:
    archive = tmp_path / "timeqa.zip"
    templates = {"P39": {"template": ["Who was $1 $4?"]}}
    with zipfile.ZipFile(archive, "w") as raw:
        raw.writestr("release/relations.json", json.dumps(templates))
    data = tmp_path / "data"
    data.mkdir()
    (data / "validation_report.json").write_text(
        json.dumps(
            {
                "source_archive_sha256": hashlib.sha256(
                    archive.read_bytes()
                ).hexdigest(),
                "issue_count": 0,
                "preprocessing_version": 1,
            }
        ),
        encoding="utf-8",
    )
    questions = {
        "easy": [("Example", "in 2010"), ("Page_1990", "in 2000")],
        "hard": [("Example", "after Jan 2011"), ("Example", "between 2010 and 2012")],
    }
    for variant, examples in questions.items():
        with (data / f"dev.{variant}.jsonl").open("w", encoding="utf-8") as stream:
            for index, (name, clause) in enumerate(examples):
                row = {
                    "split": "dev",
                    "source_variant": variant,
                    "example_id": f"dev:{variant}:{name}:{index}",
                    "question": f"Who was {name.replace('_', ' ')} {clause}?",
                    "source_metadata": {
                        "group_id": f"/wiki/{name}#P39",
                        "annotation": {
                            "source_file": "annotated_dev.json",
                            "raw_record_index": index,
                            "segment_index": 0,
                            "raw_time": {
                                "kind": "interval",
                                "value": ["Jan 1950", "1953"],
                            },
                        },
                    },
                }
                stream.write(json.dumps(row) + "\n")
    output = tmp_path / "report"
    result = evaluate_dev(data, archive, output)
    assert result["overall"]["gold"] == 4
    assert result["overall"]["predicted"] == result["overall"]["true_positive"] == 3
    assert result["overall"]["recall"] == 0.75
    assert result["by_operator"]["point"]["recall"] == 0.5
    assert result["by_operator"]["after"]["precision"] == 1
    assert result["fact_annotation_diagnostics"]["count"] == 2
    assert result["mismatches"][0]["reference"]["raw_text"] == "in 2000"
    assert (
        result["mismatches"][0]["prediction"]["reason_code"]
        == "MULTIPLE_TEMPORAL_EXPRESSIONS"
    )
    replay = tmp_path / "replay"
    evaluate_dev(data, archive, replay)
    assert (output / "metrics.json").read_bytes() == (
        replay / "metrics.json"
    ).read_bytes()


def test_temporal_cli_preserves_evidence_offsets(tmp_path: Path, capsys) -> None:
    evidence = tmp_path / "evidence.txt"
    raw = "📄 Notes\r\nShe served since May 2002."
    evidence.write_bytes(raw.encode("utf-8"))
    assert main(["temporal-parse", "--evidence", str(evidence)]) == 0
    result = json.loads(capsys.readouterr().out)["expressions"][0]
    assert raw[result["start_char"] : result["end_char"]] == "since May 2002"
    assert result["interval"]["start"] == "2002-05"
    assert result["interval"]["is_open_end"]
