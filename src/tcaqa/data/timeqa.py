"""Normalize a TimeQA archive and report source validation and split overlap."""

import json
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import asdict, dataclass
from hashlib import file_digest, sha256
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TextIO
from zipfile import ZipFile

from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry
from referencing.exceptions import Unresolvable

from tcaqa.data.loaders import SourceError, SourceFormat, decode_json, read_member
from tcaqa.data.normalize import (
    SCHEMA_VERSION,
    Annotation,
    JsonObject,
    QASource,
    normalize_qa,
    parse_annotation,
    parse_relation_modes,
)

_FAMILIES = ("train", "dev", "test", "human_train", "human_test")
_SOURCES = {
    family: tuple(QASource(family, level) for level in ("easy", "hard"))
    for family in _FAMILIES
}
_SPLIT_KEYS = ("raw_ids", "pages", "groups", "documents", "questions")


def _annotation_filename(family: str) -> str:
    if family.startswith("human_"):
        return f"human_annotated_{family.removeprefix('human_')}.json"
    return f"annotated_{family}.json"


_DATASET_FILENAMES = {_annotation_filename(family) for family in _FAMILIES} | {
    source.filename for pair in _SOURCES.values() for source in pair
}


def _write_line(stream: TextIO, value: object) -> None:
    stream.write(
        json.dumps(value, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
        + "\n"
    )


@dataclass
class _FileCounts:
    kind: str
    format: SourceFormat
    records_seen: int = 0
    records_valid: int = 0
    records_invalid: int = 0
    file_errors: int = 0
    output_file: str | None = None


class _Sources:
    def __init__(self, archive: ZipFile, errors: TextIO) -> None:
        self.archive = archive
        self.errors = errors
        self.files: dict[str, _FileCounts] = {}
        self.members = Counter(archive.namelist())
        folders = {
            folder
            for name in self.members
            for folder, _, leaf in [name.rpartition("/")]
            if folder.rsplit("/", 1)[-1] == "dataset" and leaf in _DATASET_FILENAMES
        }
        if len(folders) != 1:
            raise SourceError(
                "invalid_archive_layout",
                "expected one TimeQA dataset folder in the ZIP",
            )
        self.folder = folders.pop() + "/"

    def records[T](
        self,
        member: str,
        format: SourceFormat,
        kind: str,
        adapt: Callable[[object, int], T],
        output_file: str | None = None,
    ) -> Iterator[T]:
        counts = _FileCounts(kind, format, output_file=output_file)
        self.files[member] = counts
        for row in read_member(self.archive, member, format, self.members[member]):
            if row.index is not None:
                counts.records_seen += 1
            try:
                if row.error is not None:
                    raise row.error
                assert row.index is not None
                value = adapt(row.value, row.index)
            except SourceError as error:
                if row.index is None:
                    counts.file_errors += 1
                else:
                    counts.records_invalid += 1
                raw_id = None
                if isinstance(row.value, dict):
                    raw_id = row.value.get("idx", row.value.get("index"))
                _write_line(
                    self.errors,
                    {
                        "source_file": member,
                        "raw_record_index": row.index,
                        "raw_id": raw_id if isinstance(raw_id, str) else None,
                        "code": error.code,
                        "message": str(error),
                    },
                )
            else:
                counts.records_valid += 1
                yield value

    def totals(self, kind: str) -> dict[str, int]:
        records = [counts for counts in self.files.values() if counts.kind == kind]
        return {
            field: sum(getattr(counts, field) for counts in records)
            for field in (
                "records_seen",
                "records_valid",
                "records_invalid",
                "file_errors",
            )
        }


def _load_annotations(sources: _Sources, family: str) -> dict[str, Annotation]:
    member = sources.folder + _annotation_filename(family)
    annotations: dict[str, Annotation] = {}

    def adapt(value: object, index: int) -> Annotation:
        annotation = parse_annotation(
            value, member, index, human=family.startswith("human_")
        )
        if annotation.group_id in annotations:
            raise SourceError(
                "duplicate_id", "annotation group repeats within this source split"
            )
        return annotation

    for annotation in sources.records(member, "json_array", "annotation", adapt):
        annotations[annotation.group_id] = annotation
    return annotations


def _write_qa_file(
    sources: _Sources,
    source: QASource,
    output: Path,
    annotations: dict[str, Annotation],
    modes: dict[str, str],
    validator: Draft202012Validator,
    split_keys: dict[str, set[str]],
    labels: Counter[str],
) -> None:
    member = sources.folder + source.filename
    output_name = source.stem + ".jsonl"
    format: SourceFormat = "gzip_jsonl" if source.has_offsets else "jsonl"
    seen: set[str] = set()

    def adapt(value: object, index: int) -> JsonObject:
        record = normalize_qa(value, source, member, index, annotations, modes)
        raw_id = record["source_metadata"]["raw_id"]
        if raw_id in seen:
            raise SourceError("duplicate_id", "QA ID repeats within this file")
        try:
            validator.validate(record)
        except ValidationError as error:
            location = ".".join(str(part) for part in error.absolute_path) or "<record>"
            raise SourceError(
                "canonical_schema", f"{location}: {error.message}"
            ) from error
        except Unresolvable as error:
            raise ValueError(
                f"cannot resolve canonical schema reference locally ({error})"
            ) from error
        seen.add(raw_id)
        return record

    with (output / output_name).open("w", encoding="utf-8", newline="\n") as stream:
        for record in sources.records(member, format, "qa", adapt, output_name):
            _write_line(stream, record)
            metadata = record["source_metadata"]
            split_keys["raw_ids"].add(metadata["raw_id"])
            split_keys["pages"].add(record["document"]["document_id"])
            split_keys["groups"].add(metadata["group_id"])
            split_keys["documents"].add(metadata["context_sha256"])
            split_keys["questions"].add(record["question"])
            labels["unanswerable"] += record["is_unanswerable"]
            labels["multi_answer"] += len(record["gold_answers"]) > 1
            labels["answer_spans"] += len(record["answer_spans"])
            labels["generated_hard_negatives"] += metadata["generated_hard_negative"]
            labels["annotation_derived_spans"] += (
                len(record["answer_spans"])
                if metadata["answer_span_source"] == "annotation_offsets"
                else 0
            )


def _split_integrity(splits: dict[str, dict[str, set[str]]]) -> JsonObject:
    overlaps = []
    for left, right in combinations(_FAMILIES, 2):
        shared = {key: splits[left][key] & splits[right][key] for key in _SPLIT_KEYS}
        overlaps.append(
            {
                "left": left,
                "right": right,
                **{key: len(values) for key, values in shared.items()},
                "shared_groups": sorted(shared["groups"]),
            }
        )
    return {
        "source_splits": {
            family: {key: len(values) for key, values in split.items()}
            for family, split in splits.items()
        },
        "overlaps": overlaps,
    }


def _normalize(
    archive: ZipFile, output: Path, validator: Draft202012Validator
) -> JsonObject:
    splits = {family: {key: set() for key in _SPLIT_KEYS} for family in _FAMILIES}
    labels: Counter[str] = Counter(
        unanswerable=0,
        multi_answer=0,
        answer_spans=0,
        generated_hard_negatives=0,
        annotation_derived_spans=0,
    )
    annotation_segments = 0
    with (output / "validation_errors.jsonl").open(
        "w", encoding="utf-8", newline="\n"
    ) as errors:
        sources = _Sources(archive, errors)
        relations_member = sources.folder.removesuffix("dataset/") + "relations.json"
        relation_objects = list(
            sources.records(
                relations_member,
                "json_object",
                "relations",
                lambda value, _: parse_relation_modes(value),
            )
        )
        modes = relation_objects[0] if relation_objects else {}
        for family in _FAMILIES:
            annotations = _load_annotations(sources, family)
            annotation_segments += sum(
                len(annotation.segments) for annotation in annotations.values()
            )
            for source in _SOURCES[family]:
                _write_qa_file(
                    sources,
                    source,
                    output,
                    annotations,
                    modes,
                    validator,
                    splits[family],
                    labels,
                )
            del annotations

    qa = sources.totals("qa")
    qa["records_normalized"] = qa.pop("records_valid")
    return {
        "qa": {**qa, **labels},
        "annotations": {
            **sources.totals("annotation"),
            "segments": annotation_segments,
        },
        "files": {member: asdict(counts) for member, counts in sources.files.items()},
        "issue_count": sum(
            counts.records_invalid + counts.file_errors
            for counts in sources.files.values()
        ),
        "split_integrity": _split_integrity(splits),
    }


def normalize_timeqa(archive_path: Path, output: Path, schema_path: Path) -> JsonObject:
    """Write a deterministic normalization run into a new output directory."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"output already exists ({output})")
    schema_bytes = schema_path.read_bytes()
    schema = decode_json(schema_bytes)
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema, registry=Registry())

    with archive_path.open("rb") as stream:
        archive_hash = file_digest(stream, "sha256").hexdigest()
        stream.seek(0)
        with ZipFile(stream) as archive:
            output.parent.mkdir(parents=True, exist_ok=True)
            with TemporaryDirectory(prefix=".timeqa-", dir=output.parent) as temporary:
                staged = Path(temporary) / "artifacts"
                staged.mkdir()
                report = _normalize(archive, staged, validator)
                report.update(
                    schema_version=SCHEMA_VERSION,
                    preprocessing_version=1,
                    source_archive_sha256=archive_hash,
                    canonical_schema_sha256=sha256(schema_bytes).hexdigest(),
                )
                with (staged / "validation_report.json").open(
                    "w", encoding="utf-8", newline="\n"
                ) as stream_out:
                    json.dump(
                        report,
                        stream_out,
                        ensure_ascii=True,
                        indent=2,
                        sort_keys=True,
                        allow_nan=False,
                    )
                    stream_out.write("\n")
                if output.exists() or output.is_symlink():
                    raise FileExistsError(f"output already exists ({output})")
                staged.rename(output)
    return report
