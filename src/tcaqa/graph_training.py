"""Prepare document-disjoint TimeQA Train examples and temporal review samples."""

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Sequence
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from tcaqa.data.graph_documents import read_timeqa_catalogue, subject_from_title
from tcaqa.data.loaders import read_json_array
from tcaqa.data.normalize import parse_annotation
from tcaqa.temporal.normalization import TemporalMention, normalize_fact_interval
from tcaqa.temporal.parser import extract_temporal_expressions

_SENTENCE_GAP = re.compile(r"(?<=[.!?])\s+|\r?\n")
_MATCHED_CUE = "SINGLE_MATCHING_DATE_CUE"


def _sentence(text: str, paragraph: dict, span: dict) -> tuple[int, int]:
    start, end = paragraph["start_char"], paragraph["end_char"]
    first, stop = start, end
    for gap in _SENTENCE_GAP.finditer(text, start, end):
        if gap.end() <= span["start_char"]:
            first = gap.end()
        elif gap.start() >= span["end_char"]:
            stop = gap.start()
            break
    return first, stop


def _alignment(
    gold: TemporalMention, context: str, object_start: int, object_end: int
) -> tuple[str, list[dict]]:
    mentions = [
        mention
        for mention in extract_temporal_expressions(context)
        if mention.end_char <= object_start or object_end <= mention.start_char
    ]
    dates = [mention.to_dict() for mention in mentions]
    if gold.interval.normalization_status != "normalized":
        return "UNRESOLVED_ANNOTATED_TIME", dates
    if not mentions:
        return "NO_DATE_IN_OBJECT_SENTENCE", dates
    if len(mentions) > 1:
        return "MULTIPLE_DATE_CUES", dates
    interval = mentions[0].interval
    if (
        interval.normalization_status != "normalized"
        or interval.start is None
        or interval.end is None
    ):
        return "UNRESOLVED_TEXT_TIME", dates
    if (interval.start, interval.end) == (gold.interval.start, gold.interval.end):
        return _MATCHED_CUE, dates
    return "DIFFERENT_ENDPOINTS", dates


def _digest(text: str) -> str:
    return sha256(text.encode("utf-8")).hexdigest()


def _select_review(examples: list[dict]) -> list[dict]:
    counts: Counter[str] = Counter()
    reviews = []
    seen = set()
    for example in sorted(examples, key=lambda item: _digest(item["example_id"])):
        reason, document_id = example["time_alignment"], example["document_id"]
        if reason == _MATCHED_CUE or counts[reason] >= 2 or document_id in seen:
            continue
        counts[reason] += 1
        seen.add(document_id)
        reviews.append(example)
    return reviews


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        for row in rows:
            stream.write(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n")


def prepare_training(train: Path, dev: Path, test: Path, output: Path) -> dict:
    holdout = read_timeqa_catalogue((dev, test))
    held_texts = {_digest(document.text) for document, _ in holdout.values()}
    raw_train = train.read_bytes()
    excluded = set()
    eligible = set()
    examples = []
    seen = set()
    for row in read_json_array(BytesIO(raw_train)):
        annotation = parse_annotation(row.value, train.name, row.index, human=False)
        document = annotation.document
        page = document["document_id"]
        if page in holdout or annotation.context_sha256 in held_texts:
            excluded.add(page)
            continue
        eligible.add(page)
        text = document["text"]
        subject = subject_from_title(document["title"])
        for ordinal, segment in enumerate(annotation.segments):
            if not segment.spans:
                continue
            bounds = segment.raw_time["value"]
            gold = normalize_fact_interval(*bounds)
            for span in segment.spans:
                start, stop = span["start_char"], span["end_char"]
                example_id = f"{annotation.group_id}#{ordinal}@{start}:{stop}"
                if example_id in seen:
                    continue
                seen.add(example_id)
                paragraph = document["paragraphs"][span["paragraph_id"]]
                context_start, context_end = _sentence(text, paragraph, span)
                context = text[context_start:context_end]
                alignment, mentions = _alignment(
                    gold, context, start - context_start, stop - context_start
                )
                examples.append(
                    {
                        "example_id": example_id,
                        "document_id": page,
                        "subject": subject,
                        "relation": annotation.relation_id,
                        "object": span["text"],
                        "paragraph_id": span["paragraph_id"],
                        "context": context,
                        "context_start_char": context_start,
                        "object_start_char": start,
                        "object_end_char": stop,
                        "annotated_endpoints": bounds,
                        "time_alignment": alignment,
                        "date_cues": mentions,
                    }
                )
    if not examples:
        raise ValueError("no eligible positive TimeQA Train examples")

    review = _select_review(examples)
    report = {
        "schema_version": 1,
        "train_sha256": sha256(raw_train).hexdigest(),
        "holdout_identity_count": len(holdout),
        "excluded_train_articles": len(excluded),
        "eligible_train_articles": len(eligible),
        "examples": len(examples),
        "relation_types": len({item["relation"] for item in examples}),
        "time_alignment": dict(Counter(item["time_alignment"] for item in examples)),
        "manual_review_examples": len(review),
    }
    output.mkdir(parents=True, exist_ok=False)
    _write_jsonl(output / "examples.jsonl", examples)
    _write_jsonl(output / "manual_review.jsonl", review)
    (output / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    for split in ("train", "dev", "test"):
        parser.add_argument(f"--{split}-annotations", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, required=True, help="New output directory."
    )
    args = parser.parse_args(argv)
    try:
        report = prepare_training(
            args.train_annotations,
            args.dev_annotations,
            args.test_annotations,
            args.output,
        )
    except (OSError, ValueError) as error:
        print(f"Could not prepare TimeQA Train: {error}", file=sys.stderr)
        return 1
    print(f"Prepared {report['examples']} positive Train examples in {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
