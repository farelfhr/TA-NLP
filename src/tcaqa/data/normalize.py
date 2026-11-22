"""Validate TimeQA annotations and adapt QA rows to canonical records."""

import re
from dataclasses import dataclass
from hashlib import sha256
from typing import Any

from tcaqa.data.loaders import SourceError

SCHEMA_VERSION = 1
_RELATION = re.compile(r"P[0-9]+")
_ORDINAL = re.compile(r"0|[1-9][0-9]*")

type JsonObject = dict[str, Any]


@dataclass(frozen=True)
class QASource:
    family: str
    difficulty: str

    @property
    def split(self) -> str:
        return self.family.removeprefix("human_")

    @property
    def has_offsets(self) -> bool:
        return self.split == "train"

    @property
    def variant(self) -> str:
        return (
            f"human_{self.difficulty}"
            if self.family.startswith("human_")
            else self.difficulty
        )

    @property
    def stem(self) -> str:
        return f"{self.family}.{self.difficulty}"

    @property
    def filename(self) -> str:
        return self.stem + (".json.gzip" if self.has_offsets else ".json")


@dataclass(frozen=True)
class AnnotationSegment:
    raw_time: JsonObject
    targets: list[str]
    locations: list[dict[str, int]]
    spans: list[JsonObject]


@dataclass(frozen=True)
class Annotation:
    group_id: str
    relation_id: str
    document: JsonObject
    context_sha256: str
    segments: list[AnnotationSegment]
    source_file: str
    record_index: int
    success_flag: bool | None


def _object(value: object, field: str) -> JsonObject:
    if not isinstance(value, dict):
        raise SourceError("invalid_field", f"{field} must be an object")
    return value


def _text(row: JsonObject, field: str) -> str:
    value = row.get(field)
    if not isinstance(value, str) or not value.strip():
        raise SourceError("invalid_field", f"{field} must be a nonblank string")
    return value


def _targets(raw: object) -> list[str]:
    if (
        not isinstance(raw, list)
        or not raw
        or not all(isinstance(target, str) for target in raw)
        or (raw != [""] and not all(target.strip() for target in raw))
    ):
        raise SourceError(
            "invalid_targets", 'expected [""] or a list of nonblank strings'
        )
    return raw


def _validate_span(text: str, start: object, end: object, target: str) -> None:
    if type(start) is not int or type(end) is not int:
        raise SourceError("invalid_offsets", "span offsets must be integers")
    if target == "":
        if (start, end) != (0, 0):
            raise SourceError(
                "invalid_offsets", "empty targets require the 0:0 sentinel"
            )
    elif not 0 <= start < end <= len(text) or text[start:end] != target:
        raise SourceError(
            "invalid_offsets", "span does not exactly match its source text"
        )


def _segment(
    entry: object, paragraphs: list[str], offsets: list[JsonObject], human: bool
) -> AnnotationSegment:
    if not isinstance(entry, list) or len(entry) != 2:
        raise SourceError(
            "invalid_field", "annotation segment must contain time and answers"
        )
    time, answers = entry
    if human and isinstance(time, str) and time.strip():
        raw_time = {"kind": "human_question", "value": time}
    elif (
        not human
        and isinstance(time, list)
        and len(time) == 2
        and all(isinstance(endpoint, str) for endpoint in time)
    ):
        raw_time = {
            "kind": "interval",
            "value": time,
            "normalization_status": "unresolved",
        }
    else:
        raise SourceError("invalid_field", "invalid annotation time field")
    if not isinstance(answers, list):
        raise SourceError("invalid_field", "annotation answers must be an array")

    objects = [_object(answer, "annotation answer") for answer in answers]
    targets = _targets([answer.get("answer") for answer in objects])
    locations, spans = [], []
    for answer, target in zip(objects, targets, strict=True):
        paragraph, start, end = (answer.get(key) for key in ("para", "from", "end"))
        if type(paragraph) is not int or not 0 <= paragraph < len(paragraphs):
            raise SourceError(
                "invalid_offsets", "annotation para is outside the source paragraphs"
            )
        _validate_span(paragraphs[paragraph], start, end, target)
        locations.append({"para": paragraph, "from": start, "end": end})
        if target:
            offset = offsets[paragraph]["start_char"]
            spans.append(
                {
                    "start_char": offset + start,
                    "end_char": offset + end,
                    "text": target,
                    "paragraph_id": paragraph,
                }
            )
    return AnnotationSegment(raw_time, targets, locations, spans)


def parse_annotation(
    value: object, file: str, index: int, *, human: bool
) -> Annotation:
    row = _object(value, "annotation")
    group_id, relation, page = (
        _text(row, field) for field in ("index", "type", "link")
    )
    if (
        not _RELATION.fullmatch(relation)
        or not page.startswith("/wiki/")
        or len(page) <= len("/wiki/")
        or group_id != f"{page}#{relation}"
    ):
        raise SourceError(
            "invalid_id", "annotation index does not match its page and relation"
        )
    success_flag = row.get("succ")
    if "succ" in row and type(success_flag) is not bool:
        raise SourceError("invalid_field", "annotation succ must be a boolean")

    paragraphs = row.get("paras")
    if (
        not isinstance(paragraphs, list)
        or not paragraphs
        or not all(isinstance(text, str) for text in paragraphs)
    ):
        raise SourceError(
            "invalid_field", "annotation paras must contain source strings"
        )
    context = " ".join(paragraphs)
    if not context.strip():
        raise SourceError("invalid_field", "annotation context must be nonblank")
    try:
        context_hash = sha256(context.encode("utf-8")).hexdigest()
    except UnicodeEncodeError as error:
        raise SourceError(
            "invalid_field", "annotation context contains invalid Unicode"
        ) from error

    offsets, start = [], 0
    for paragraph_id, text in enumerate(paragraphs):
        end = start + len(text)
        offsets.append(
            {"paragraph_id": paragraph_id, "start_char": start, "end_char": end}
        )
        start = end + 1

    questions = row.get("questions")
    if not isinstance(questions, list) or not questions:
        raise SourceError("invalid_field", "annotation questions must contain segments")
    segments = []
    for segment_index, entry in enumerate(questions):
        try:
            segments.append(_segment(entry, paragraphs, offsets, human))
        except SourceError as error:
            raise SourceError(
                error.code, f"segment {segment_index} ({error})"
            ) from error
    document = {
        "document_id": page,
        "title": paragraphs[0],
        "text": context,
        "paragraphs": offsets,
    }
    return Annotation(
        group_id, relation, document, context_hash, segments, file, index, success_flag
    )


def parse_relation_modes(value: object) -> dict[str, str]:
    relations = _object(value, "relations")
    modes = {}
    for relation, value in relations.items():
        mode = _object(value, "relation metadata").get("mode")
        if not _RELATION.fullmatch(relation) or mode not in (
            "accumulate",
            "pointwise",
            "n/a",
        ):
            raise SourceError(
                "invalid_field", f"invalid generation mode for {relation}"
            )
        modes[relation] = mode
    return modes


def normalize_qa(
    value: object,
    source: QASource,
    file: str,
    index: int,
    annotations: dict[str, Annotation],
    modes: dict[str, str],
) -> JsonObject:
    row = _object(value, "QA record")
    raw_id = _text(row, "idx")
    group_id, _, ordinal_text = raw_id.rpartition("#")
    if not group_id or not _ORDINAL.fullmatch(ordinal_text):
        raise SourceError("invalid_id", "QA ID must end in a segment ordinal")
    try:
        ordinal = int(ordinal_text)
    except ValueError as error:
        raise SourceError("invalid_id", "QA segment ordinal is too large") from error
    question = _text(row, "question")
    context = _text(row, "context")
    targets = _targets(row.get("targets"))
    is_unanswerable = targets == [""]
    chunks = row.get("paragraphs")
    if not isinstance(chunks, list) or any(
        not isinstance(chunk, dict)
        or not all(isinstance(chunk.get(field), str) for field in ("title", "text"))
        for chunk in chunks
    ):
        raise SourceError(
            "invalid_field", "paragraphs must contain title and text strings"
        )

    offsets = _qa_offsets(row, context, targets, source.has_offsets)
    annotation = annotations.get(group_id)
    if annotation is None:
        raise SourceError(
            "missing_annotation",
            "page and relation group is absent in this source split",
        )
    if context != annotation.document["text"]:
        raise SourceError(
            "annotation_mismatch", "QA context differs from its source annotation"
        )

    mode = modes.get(annotation.relation_id)
    generated_negative = ordinal >= len(annotation.segments)
    segment = None
    if generated_negative:
        if not (
            source.variant == "hard"
            and is_unanswerable
            and mode == "accumulate"
            and ordinal < 3
        ):
            raise SourceError(
                "missing_annotation", "QA segment is absent in this source split"
            )
    else:
        segment = annotation.segments[ordinal]
        if targets != segment.targets:
            raise SourceError(
                "annotation_mismatch", "QA targets differ from their source annotation"
            )

    spans = segment.spans if segment else []
    if (
        offsets is not None
        and spans
        and list(zip(offsets["from"], offsets["end"], strict=True))
        != [(span["start_char"], span["end_char"]) for span in spans]
    ):
        raise SourceError(
            "annotation_mismatch", "QA offsets differ from their source annotation"
        )

    source_annotation = {
        "source_file": annotation.source_file,
        "raw_record_index": annotation.record_index,
        "segment_index": ordinal if segment else None,
        "raw_time": segment.raw_time if segment else None,
        "answer_locations": segment.locations if segment else [],
        "raw_success_flag": annotation.success_flag,
    }
    span_source = "none"
    if spans:
        span_source = "qa_offsets" if offsets is not None else "annotation_offsets"
    return {
        "example_id": f"timeqa:{source.split}:{source.variant}:{raw_id}",
        "split": source.split,
        "source_variant": source.variant,
        "question": question,
        "document": annotation.document,
        "gold_answers": [] if is_unanswerable else list(dict.fromkeys(targets)),
        "is_unanswerable": is_unanswerable,
        "answer_spans": spans,
        "source_metadata": {
            "schema_version": SCHEMA_VERSION,
            "source_file": file,
            "raw_record_index": index,
            "raw_id": raw_id,
            "raw_target_value": targets,
            "raw_offsets": offsets,
            "raw_paragraph_count": len(chunks),
            "source_split": source.family,
            "group_id": group_id,
            "relation_id": annotation.relation_id,
            "relation_mode": mode,
            "context_sha256": annotation.context_sha256,
            "generated_hard_negative": generated_negative,
            "answer_span_source": span_source,
            "annotation": source_annotation,
        },
    }


def _qa_offsets(
    row: JsonObject, context: str, targets: list[str], has_offsets: bool
) -> dict[str, list[int]] | None:
    if not has_offsets:
        if "from" in row or "end" in row:
            raise SourceError(
                "invalid_offsets", "offset arrays are only defined for TimeQA Train"
            )
        return None
    starts, ends = row.get("from"), row.get("end")
    if (
        not isinstance(starts, list)
        or not isinstance(ends, list)
        or len(starts) != len(targets)
        or len(ends) != len(targets)
    ):
        raise SourceError(
            "invalid_offsets", "from and end must align with the raw targets"
        )
    for start, end, target in zip(starts, ends, targets, strict=True):
        _validate_span(context, start, end, target)
    return {"from": starts, "end": ends}
