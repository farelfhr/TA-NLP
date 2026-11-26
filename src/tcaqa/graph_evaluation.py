"""Measure the graph baseline against official TimeQA Dev annotations."""

import argparse
import json
import sys
from collections import Counter, defaultdict
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path

from tcaqa.data.graph_documents import subject_from_title
from tcaqa.data.loaders import read_json_array
from tcaqa.data.normalize import parse_annotation
from tcaqa.graph import GraphBuilder, build_graph, graph_validity_windows
from tcaqa.graph_models import add_model_options, load_graph_builder
from tcaqa.temporal.intervals import DayWindow, validity_windows
from tcaqa.temporal.normalization import TemporalMention, normalize_fact_interval
from tcaqa.verification.evidence import Document, text_key

type Triple = tuple[str, str, str, str]
type Bounds = tuple[str, str]
type TemporalFact = tuple[Triple, Bounds]


@dataclass(frozen=True)
class References:
    documents: dict[str, tuple[Document, str]]
    scopes: set[tuple[str, str]]
    intervals: dict[Triple, dict[Bounds, DayWindow]]
    unusable_time_reasons: Counter[str]


def _ratio(count: int, total: int) -> float | None:
    return count / total if total else None


def _scores[T](gold: set[T], predicted: set[T]) -> dict:
    matched = len(gold & predicted)
    return {
        "gold": len(gold),
        "predicted": len(predicted),
        "matched": matched,
        "precision": _ratio(matched, len(predicted)),
        "recall": _ratio(matched, len(gold)),
        "f1": _ratio(2 * matched, len(gold) + len(predicted)),
    }


def _period(
    source: TemporalMention | Mapping[str, object],
) -> tuple[Bounds, DayWindow] | None:
    interval = (
        source.interval.to_dict() if isinstance(source, TemporalMention) else source
    )
    start, end = interval.get("start"), interval.get("end")
    if not isinstance(start, str) or not isinstance(end, str):
        return None
    windows = (
        validity_windows(source)
        if isinstance(source, TemporalMention)
        else graph_validity_windows(interval)
    )
    if windows is None:
        return None
    return (start, end), windows.possible


def _load_references(payload: bytes, name: str) -> References:
    documents = {}
    scopes = set()
    intervals: dict[Triple, dict[Bounds, DayWindow]] = defaultdict(dict)
    unusable_time_reasons: Counter[str] = Counter()
    for row in read_json_array(BytesIO(payload)):
        try:
            annotation = parse_annotation(row.value, name, row.index, human=False)
        except ValueError as error:
            raise ValueError(f"{name} record {row.index}: {error}") from error
        data = annotation.document
        page = data["document_id"]
        document = Document(page, data["text"], tuple(data["paragraphs"]))
        subject = subject_from_title(data["title"])
        if documents.setdefault(page, (document, subject)) != (document, subject):
            raise ValueError(f"multiple TimeQA texts match {page}")
        scope = (page, annotation.relation_id)
        if scope in scopes:
            raise ValueError(f"duplicate annotation group: {annotation.group_id}")
        scopes.add(scope)
        for segment in annotation.segments:
            values = {text_key(value) for value in segment.targets if value.strip()}
            if not values:
                continue
            time = normalize_fact_interval(*segment.raw_time["value"])
            period = _period(time)
            if period is None:
                unusable_time_reasons[time.reason_code or "INVALID_INTERVAL"] += 1
            for value in values:
                triple = (page, text_key(subject), annotation.relation_id, value)
                bounds_by_fact = intervals[triple]
                if period is not None:
                    bounds, window = period
                    bounds_by_fact[bounds] = window
    if not documents:
        raise ValueError("TimeQA Dev annotations have no documents")
    return References(documents, scopes, dict(intervals), unusable_time_reasons)


def _assessment(
    in_scope: bool,
    gold: dict[Bounds, DayWindow] | None,
    period: tuple[Bounds, DayWindow] | None,
) -> str:
    if not in_scope:
        return "UNANNOTATED_RELATION"
    if gold is None:
        return "NO_TRIPLE_MATCH"
    if not gold or period is None:
        return "UNRESOLVED"
    bounds, window = period
    if bounds in gold:
        return "EXACT_ENDPOINTS"
    if any(window.intersection(reference) is not None for reference in gold.values()):
        return "OVERLAPPING"
    return "DISJOINT"


def _is_exact_source_slice(span: Mapping[str, object], document: Document) -> bool:
    start, end = span["start_char"], span["end_char"]
    return (
        span["document_id"] == document.document_id
        and type(start) is int
        and type(end) is int
        and 0 <= start < end <= len(document.text)
        and document.text[start:end] == span["text"]
    )


def evaluate_dev(annotations: Path, *, extractor: GraphBuilder = build_graph) -> dict:
    payload = annotations.read_bytes()
    reference = _load_references(payload, annotations.name)
    gold_triples = set(reference.intervals)
    gold_temporal = {
        (triple, bounds)
        for triple, intervals in reference.intervals.items()
        for bounds in intervals
    }
    predicted_triples: set[Triple] = set()
    predicted_temporal: set[TemporalFact] = set()
    documents_with_edges, exact_spans, spans = 0, 0, 0
    extraction_counts: Counter[str] = Counter()
    predictions = []
    for page, (document, subject) in sorted(reference.documents.items()):
        graph = extractor(document, subject=subject)
        extraction_counts.update(graph.get("extraction_diagnostics", {}))
        documents_with_edges += bool(graph["edges"])
        labels = {node["id"]: node["label"] for node in graph["nodes"]}
        for edge in graph["edges"]:
            relation = edge["relation"]
            source, target = labels[edge["source"]], labels[edge["target"]]
            triple = (page, text_key(source), relation, text_key(target))
            in_scope = (page, relation) in reference.scopes
            gold = reference.intervals.get(triple)
            period = _period(edge["valid_time"])
            if in_scope:
                predicted_triples.add(triple)
                if period is not None and (gold is None or gold):
                    predicted_temporal.add((triple, period[0]))
            citations = edge["evidence_spans"]
            checked = sum(_is_exact_source_slice(span, document) for span in citations)
            spans += len(citations)
            exact_spans += checked
            predictions.append(
                {
                    "document_id": page,
                    "subject": source,
                    "relation": relation,
                    "object": target,
                    "valid_time": edge["valid_time"],
                    "assessment": _assessment(in_scope, gold, period),
                    "gold_endpoints": sorted(gold or {}),
                    "evidence_spans": citations,
                    "exact_source_slices": checked,
                }
            )

    matched_triples = gold_triples & predicted_triples
    annotated_relations = {relation for _, relation in reference.scopes}
    matched_relations = {triple[2] for triple in matched_triples}
    assessments = Counter(prediction["assessment"] for prediction in predictions)
    report = {
        "schema_version": 1,
        "split": "dev",
        "extractor": graph["provenance"],
        "source": {"name": annotations.name, "sha256": sha256(payload).hexdigest()},
        "documents": {
            "total": len(reference.documents),
            "with_edges": documents_with_edges,
            "with_matching_triples": len({triple[0] for triple in matched_triples}),
            "edge_coverage": _ratio(documents_with_edges, len(reference.documents)),
        },
        "references": {
            "article_relation_groups": len(reference.scopes),
            "positive_segments_with_unusable_time": sum(
                reference.unusable_time_reasons.values()
            ),
            "unusable_time_reasons": dict(reference.unusable_time_reasons),
        },
        "triples": _scores(gold_triples, predicted_triples),
        "exact_temporal_facts": _scores(gold_temporal, predicted_temporal),
        "gold_relation_types": {
            "annotated": len(annotated_relations),
            "with_positive_facts": len({triple[2] for triple in gold_triples}),
            "matched": len(matched_relations),
            "matched_ids": sorted(matched_relations),
        },
        "edges": {
            "total": len(predictions),
            "outside_annotated_scope": assessments["UNANNOTATED_RELATION"],
            "assessments": dict(assessments),
        },
        "evidence_spans": {"exact_source_slices": exact_spans, "total": spans},
        "triples_by_relation": {
            relation: _scores(
                {triple for triple in gold_triples if triple[2] == relation},
                {triple for triple in predicted_triples if triple[2] == relation},
            )
            for relation in sorted(annotated_relations)
        },
        "predictions": predictions,
    }
    if "extraction_config" in graph:
        report["extraction_config"] = graph["extraction_config"]
        report["extraction_diagnostics"] = dict(extraction_counts)
    return report


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dev-annotations", type=Path, required=True)
    parser.add_argument(
        "--output", type=Path, required=True, help="New JSON report file."
    )
    add_model_options(parser)
    args = parser.parse_args(argv)
    try:
        report = evaluate_dev(args.dev_annotations, extractor=load_graph_builder(args))
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Could not evaluate graph Dev baseline: {error}", file=sys.stderr)
        return 1
    print(
        f"Evaluated {report['documents']['total']} Dev articles. Report: {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
