import gzip
import json
import zipfile
from pathlib import Path

import pytest

from tcaqa.cli import main

ROOT = "release/"
DATASET = ROOT + "dataset/"
GROUP = "/wiki/Fixture#P39"
PARAGRAPHS = ["Fixture 🌱", "Café and Café"]
CONTEXT = " ".join(PARAGRAPHS)
PREFIX = len(PARAGRAPHS[0]) + 1


def _jsonl(rows: list[dict]) -> bytes:
    return "".join(json.dumps(row) + "\n" for row in rows).encode("utf-8")


def _write_archive(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as archive:
        for name, payload in members.items():
            archive.writestr(name, payload)
    return path


def _members() -> dict[str, bytes]:
    members = {ROOT + "relations.json": b'{"P39":{"mode":"accumulate"}}'}
    for family in ("train", "dev", "test", "human_train", "human_test"):
        human = family.startswith("human_")
        if family == "dev":
            answers = [{"para": 1, "from": 5, "end": 8, "answer": "and"}]
        else:
            answers = [{"para": 1, "from": 9, "end": 13, "answer": "Café"}]
            if family.endswith("train"):
                answers.insert(0, {"para": 1, "from": 0, "end": 4, "answer": "Café"})
        time = "When was it?" if human else ["Jan 2000", "1999"]
        sentinel = {"para": 0, "from": 0, "end": 0, "answer": ""}
        annotation = {
            "index": GROUP,
            "type": "P39",
            "link": "/wiki/Fixture",
            "paras": PARAGRAPHS,
            "questions": [[time, answers], [time, [sentinel]]],
        }
        annotation_file = (
            family.replace("human_", "human_annotated_")
            if human
            else f"annotated_{family}"
        )
        members[f"{DATASET}{annotation_file}.json"] = json.dumps([annotation]).encode()

        for difficulty in ("easy", "hard"):
            segments = [answers, [sentinel]]
            if difficulty == "hard" and not human:
                segments.append([sentinel])
            rows = []
            for ordinal, spans in enumerate(segments):
                row = {
                    "idx": f"{GROUP}#{ordinal}",
                    "context": CONTEXT,
                    "question": f"Fixture question {ordinal}?",
                    "paragraphs": [{"title": "Chunk", "text": "Café and Café"}],
                    "targets": [span["answer"] for span in spans],
                }
                if family.endswith("train"):
                    for key in ("from", "end"):
                        row[key] = [
                            span[key] + (PREFIX if span["para"] == 1 else 0)
                            for span in spans
                        ]
                rows.append(row)
            filename = f"{DATASET}{family}.{difficulty}.json"
            payload = _jsonl(rows)
            if family.endswith("train"):
                filename += ".gzip"
                payload = gzip.compress(payload, mtime=0)
            members[filename] = payload
    return members


def _normalize(archive: Path, output: Path) -> int:
    schema = (
        Path(__file__).resolve().parents[1]
        / "schemas"
        / "canonical_qa_example.schema.json"
    )
    return main(
        [
            "normalize-timeqa",
            "--archive",
            str(archive),
            "--output",
            str(output),
            "--schema",
            str(schema),
        ]
    )


def _read_rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_normalizes_all_formats_and_preserves_split_scoped_evidence(
    tmp_path: Path,
) -> None:
    archive = _write_archive(tmp_path / "source.zip", _members())
    original = archive.read_bytes()
    output = tmp_path / "normalized"
    assert _normalize(archive, output) == 0
    assert archive.read_bytes() == original
    assert len(list(output.glob("*.jsonl"))) == 11

    train, empty = _read_rows(output / "train.easy.jsonl")
    assert train["split"] == "train"
    assert train["source_variant"] == "easy"
    assert train["gold_answers"] == ["Café"]
    assert train["document"]["text"] == CONTEXT
    assert train["document"]["paragraphs"][1] == {
        "paragraph_id": 1,
        "start_char": PREFIX,
        "end_char": len(CONTEXT),
    }
    assert train["answer_spans"] == [
        {
            "start_char": PREFIX,
            "end_char": PREFIX + 4,
            "text": "Café",
            "paragraph_id": 1,
        },
        {
            "start_char": PREFIX + 9,
            "end_char": PREFIX + 13,
            "text": "Café",
            "paragraph_id": 1,
        },
    ]
    metadata = train["source_metadata"]
    assert metadata["schema_version"] == 1
    assert metadata["source_file"] == f"{DATASET}train.easy.json.gzip"
    assert metadata["raw_id"] == f"{GROUP}#0"
    assert metadata["raw_record_index"] == 0
    assert metadata["raw_target_value"] == ["Café", "Café"]
    assert metadata["raw_offsets"]["from"] == [PREFIX, PREFIX + 9]
    assert metadata["annotation"]["raw_time"] == {
        "kind": "interval",
        "value": ["Jan 2000", "1999"],
        "normalization_status": "unresolved",
    }
    assert metadata["annotation"]["answer_locations"][0] == {
        "para": 1,
        "from": 0,
        "end": 4,
    }

    dev = _read_rows(output / "dev.easy.jsonl")[0]
    assert dev["example_id"] != train["example_id"]
    assert dev["gold_answers"] == ["and"]
    assert dev["source_metadata"]["answer_span_source"] == "annotation_offsets"
    assert (
        dev["source_metadata"]["annotation"]["source_file"]
        == f"{DATASET}annotated_dev.json"
    )
    assert dev["answer_spans"][0]["start_char"] == PREFIX + 5

    human = _read_rows(output / "human_test.hard.jsonl")[0]
    assert human["split"] == "test"
    assert human["source_variant"] == "human_hard"
    assert human["source_metadata"]["annotation"]["raw_time"]["value"] == "When was it?"

    generated = _read_rows(output / "train.hard.jsonl")[2]
    for row in (empty, generated):
        assert row["is_unanswerable"]
        assert row["gold_answers"] == row["answer_spans"] == []
        assert row["source_metadata"]["raw_target_value"] == [""]
    assert not empty["source_metadata"]["generated_hard_negative"]
    assert generated["source_metadata"]["generated_hard_negative"]
    assert generated["source_metadata"]["annotation"]["segment_index"] is None

    report = json.loads((output / "validation_report.json").read_text(encoding="utf-8"))
    assert report["qa"]["records_normalized"] == 23
    assert report["qa"]["generated_hard_negatives"] == 3
    assert report["annotations"]["records_valid"] == 5
    assert report["issue_count"] == 0
    overlap = next(
        pair
        for pair in report["split_integrity"]["overlaps"]
        if (pair["left"], pair["right"]) == ("train", "test")
    )
    assert overlap["raw_ids"] == 3
    assert overlap["shared_groups"] == [GROUP]
    all_rows = [
        row
        for path in output.glob("*.jsonl")
        if path.name != "validation_errors.jsonl"
        for row in _read_rows(path)
    ]
    assert len({row["example_id"] for row in all_rows}) == len(all_rows) == 23


def test_repeated_runs_are_identical_and_existing_output_is_protected(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    archive = _write_archive(tmp_path / "source.zip", _members())
    first, second = (tmp_path / name for name in ("first", "second"))
    assert _normalize(archive, first) == _normalize(archive, second) == 0
    first_files = {file.name: file.read_bytes() for file in first.iterdir()}
    assert first_files == {file.name: file.read_bytes() for file in second.iterdir()}
    assert _normalize(archive, first) == 1
    assert "already exists" in capsys.readouterr().err
    assert first_files == {file.name: file.read_bytes() for file in first.iterdir()}


def test_reports_every_bad_row_with_a_source_locator(tmp_path: Path) -> None:
    members = _members()
    name = f"{DATASET}train.easy.json.gzip"
    original = gzip.decompress(members[name])
    answer, empty = map(json.loads, original.splitlines())
    bad_offset = {**answer, "idx": f"{GROUP}#2", "from": [True, PREFIX + 9]}
    bad_empty = {**empty, "idx": f"{GROUP}#3", "end": [1]}
    bad_target = {**answer, "idx": f"{GROUP}#4", "targets": ["Café", ""]}
    unproven_empty = {**empty, "idx": f"{GROUP}#5"}
    additions = _jsonl([answer, bad_offset, bad_empty, bad_target, unproven_empty])
    members[name] = gzip.compress(original + b"{bad JSON\n\xff\n" + additions)
    archive = _write_archive(tmp_path / "source.zip", members)
    output = tmp_path / "normalized"

    assert _normalize(archive, output) == 1
    assert len(_read_rows(output / "train.easy.jsonl")) == 2
    issues = _read_rows(output / "validation_errors.jsonl")
    assert [issue["raw_record_index"] for issue in issues] == list(range(2, 9))
    assert {issue["source_file"] for issue in issues} == {name}
    assert [issue["code"] for issue in issues] == [
        "invalid_json",
        "invalid_json",
        "duplicate_id",
        "invalid_offsets",
        "invalid_offsets",
        "invalid_targets",
        "missing_annotation",
    ]
    assert issues[2]["raw_id"] == f"{GROUP}#0"
    report = json.loads((output / "validation_report.json").read_text(encoding="utf-8"))
    assert report["qa"]["records_seen"] == 30
    assert report["qa"]["records_invalid"] == report["issue_count"] == 7


def test_missing_or_invalid_annotations_cannot_use_other_splits(tmp_path: Path) -> None:
    members = _members()
    members.pop(f"{DATASET}annotated_test.json")
    annotation_name = f"{DATASET}annotated_dev.json"
    groups = json.loads(members[annotation_name])
    groups[0]["questions"][0][1][0]["end"] = 999
    members[annotation_name] = json.dumps(groups).encode()
    archive = _write_archive(tmp_path / "source.zip", members)
    output = tmp_path / "normalized"

    assert _normalize(archive, output) == 1
    assert _read_rows(output / "test.easy.jsonl") == []
    assert _read_rows(output / "dev.easy.jsonl") == []
    assert len(_read_rows(output / "human_test.easy.jsonl")) == 2
    issues = _read_rows(output / "validation_errors.jsonl")
    assert any(
        (issue["source_file"], issue["raw_record_index"], issue["code"])
        == (annotation_name, 0, "invalid_offsets")
        for issue in issues
    )
    assert any(
        (issue["source_file"], issue["raw_record_index"], issue["code"])
        == (f"{DATASET}annotated_test.json", None, "missing_source")
        for issue in issues
    )


def test_corrupt_inner_gzip_is_reported_as_a_file_error(tmp_path: Path) -> None:
    members = _members()
    name = f"{DATASET}human_train.easy.json.gzip"
    members[name] = b"plain JSON despite the gzip filename"
    archive = _write_archive(tmp_path / "source.zip", members)
    output = tmp_path / "normalized"

    assert _normalize(archive, output) == 1
    assert _read_rows(output / "human_train.easy.jsonl") == []
    issues = _read_rows(output / "validation_errors.jsonl")
    assert [
        (issue["source_file"], issue["raw_record_index"], issue["code"])
        for issue in issues
    ] == [(name, None, "unreadable_source")]


def test_rejects_valid_target_text_at_the_wrong_source_location(tmp_path: Path) -> None:
    members = _members()
    name = f"{DATASET}train.easy.json.gzip"
    answer, empty = map(json.loads, gzip.decompress(members[name]).splitlines())
    answer["from"].reverse()
    answer["end"].reverse()
    members[name] = gzip.compress(_jsonl([answer, empty]))
    archive = _write_archive(tmp_path / "source.zip", members)
    output = tmp_path / "normalized"

    assert _normalize(archive, output) == 1
    assert [
        row["is_unanswerable"] for row in _read_rows(output / "train.easy.jsonl")
    ] == [True]
    issues = _read_rows(output / "validation_errors.jsonl")
    assert len(issues) == 1
    assert issues[0]["code"] == "annotation_mismatch"


def test_pointwise_mode_does_not_validate_generated_padding(tmp_path: Path) -> None:
    members = _members()
    members[ROOT + "relations.json"] = b'{"P39":{"mode":"pointwise"}}'
    archive = _write_archive(tmp_path / "source.zip", members)
    output = tmp_path / "normalized"

    assert _normalize(archive, output) == 1
    issues = _read_rows(output / "validation_errors.jsonl")
    assert len(issues) == 3
    assert all(
        issue["code"] == "missing_annotation" and issue["raw_record_index"] == 2
        for issue in issues
    )
    assert _read_rows(output / "train.hard.jsonl")[0]["gold_answers"] == ["Café"]
