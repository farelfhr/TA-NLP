"""Reproduce the local, Train/Dev-only Phase 09.2a diagnostic baseline."""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns

from tcaqa.answerability.policy import MarginCalibration
from tcaqa.baseline.scoring import EvidenceScore, SpanCandidate
from tcaqa.benchmark import _CachedScorer, _prediction, _request, model_variants
from tcaqa.benchmark_metrics import quality, ratio
from tcaqa.diagnostic_groups import (
    SOURCES,
    group_sample,
    grouped_manifest,
    read_identities,
)
from tcaqa.pipeline import answer_question
from tcaqa.trace import STAGES

_TRAIN_LIMIT = 64
_ANNOTATION_LIMIT = 32


def _json_field(line: str, key: str):
    """Decode just the named value in a canonical JSONL record."""
    match = re.search(r'(?<!\\)"' + key + r'"\s*:\s*', line)
    if match is None:
        raise ValueError(f"missing canonical field {key}")
    return json.JSONDecoder().raw_decode(line, match.end())[0]


def _runtime_row(line: str, identity: dict) -> dict:
    document = _json_field(line, "document")
    if document["document_id"] != identity["document_id"]:
        raise ValueError("runtime document identity differs from manifest")
    return {
        "example_id": identity["example_id"],
        "question": _json_field(line, "question"),
        "document": document,
    }


def evaluate_row(
    runtime_row: dict,
    load_labels: Callable[[], dict] | None = None,
    *,
    timings: list[float] | None = None,
):
    events = []
    request = {**_request(runtime_row), "request_id": runtime_row["example_id"]}
    start = perf_counter_ns() if timings is not None else None
    report = answer_question(request, trace_sink=events.append)
    if start is not None:
        timings.append((perf_counter_ns() - start) / 1_000_000)
    (trace,) = events
    labels = load_labels() if load_labels is not None else runtime_row
    return trace, report, _quality(report, labels)


def _quality(report: dict, labels: dict) -> dict:
    prediction = _prediction(report)
    expected = tuple(labels["gold_answers"])
    em, f1 = quality(prediction.answers, expected)
    return {
        "normalized_em": int(em),
        "token_f1": f1,
        "gold_answerable": bool(expected),
        "answered": bool(prediction.answers),
        "relation": labels["source_metadata"].get("relation_id") or "UNKNOWN",
    }


def reconcile(trace: dict, text_length: int) -> None:
    """Check independently counted stage units, references, and source bounds."""
    stages = {item["stage"]: item for item in trace["stages"]}
    if tuple(stages) != STAGES or len(trace["stages"]) != len(STAGES):
        raise ValueError("missing, reordered, or duplicate stage")
    refs = {item["candidate_id"]: item for item in trace["candidates"]}
    if len(refs) != len(trace["candidates"]):
        raise ValueError("duplicate candidate ID")
    for candidate in refs.values():
        span, segment = candidate["span"], candidate["segment_span"]
        if not 0 <= span["start"] < span["end"] <= text_length:
            raise ValueError("candidate outside document")
        if (
            segment
            and not 0
            <= segment["start"]
            <= span["start"]
            < span["end"]
            <= segment["end"]
            <= text_length
        ):
            raise ValueError("candidate outside segment")
        if candidate["document_sha256"] != trace["document"]["sha256"]:
            raise ValueError("candidate document hash mismatch")
        if not set(candidate["parent_candidate_ids"]) <= refs.keys():
            raise ValueError("unrecognized parent candidate")
    for stage in stages.values():
        if not set(stage["candidate_refs"]) <= refs.keys():
            raise ValueError("unknown stage reference")
        if stage["status"] != "PASSED" and not stage["reason_codes"]:
            raise ValueError("missing stage disposition reason")
    extraction = stages["assertion_extraction"]
    if extraction["output_count"] + extraction["metadata"].get(
        "unresolved_count", 0
    ) != len(extraction["candidate_refs"]):
        raise ValueError("extraction units do not reconcile")
    match = stages["temporal_matching"]
    if match["input_count"] != sum(match["metadata"].get("outcomes", {}).values()):
        raise ValueError("temporal matching units do not reconcile")
    for attachment in stages["temporal_attachment"]["metadata"].get("attachments", []):
        cue = attachment["cue_span"]
        span = refs[attachment["candidate_id"]]["span"]
        if cue and not span["start"] <= cue["start"] < cue["end"] <= span["end"]:
            raise ValueError("temporal cue outside assertion")
    if stages["candidate_generation"]["output_count"] != len(
        stages["candidate_generation"]["candidate_refs"]
    ):
        raise ValueError("generation units do not reconcile")


def _dump(stream, value):
    stream.write(json.dumps(value, sort_keys=True, allow_nan=False) + "\n")


def _json(path, value):
    path.write_text(
        json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )


def _hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _update(totals, trace, evaluation):
    stages = {step["stage"]: step for step in trace["stages"]}
    counts = totals["totals"]
    counts["rows"] += 1
    counts["normalized_em"] += evaluation["normalized_em"]
    counts["token_f1"] += evaluation["token_f1"]
    counts["gold_answerable"] += evaluation["gold_answerable"]
    counts["correct_answered"] += evaluation["answered"] and evaluation["normalized_em"]
    counts["answered"] += evaluation["answered"]
    final = trace["final"]
    totals["final_reasons"].update(final["reason_codes"])
    totals["primary_reasons"][final["reason_codes"][0]] += 1
    totals["consistency_outcomes"][final["consistency_status"]] += 1
    totals["verifier_consistency_outcomes"][
        stages["consistency"]["metadata"].get("outcome", "NOT_ENTERED")
    ] += 1
    totals["final_temporal_outcomes"][final["temporal_status"]] += 1
    totals["claim_temporal_outcomes"].update(
        stages["temporal_matching"]["metadata"].get("outcomes", {})
    )
    totals["candidate_types"].update(
        item["candidate_type"] for item in trace["candidates"]
    )
    totals["candidate_origins"].update(item["origin"] for item in trace["candidates"])
    totals["attachment_normalization"].update(
        item["normalization_status"]
        for item in stages["temporal_attachment"]["metadata"].get("attachments", [])
    )
    for step in trace["stages"]:
        stage = totals.setdefault(
            step["stage"], {"counts": Counter(), "reasons": Counter()}
        )
        stage["counts"][step["status"]] += 1
        for field in ("entered", "eligible", "input_count", "output_count"):
            stage["counts"][field] += step[field]
        for field in ("invoked", "calibration_invoked", "calibration_vetoed"):
            stage["counts"][field] += step["metadata"].get(field, False)
        stage["reasons"].update(step["reason_codes"])


def _summaries(buckets):
    result = {}
    for domain, buckets_by_key in buckets.items():
        result[domain] = {}
        for label, bucket in buckets_by_key.items():
            count = bucket["totals"]
            rows, answered = count["rows"], count["answered"]
            result[domain][label] = {
                **bucket,
                "em": ratio(count["normalized_em"], rows),
                "token_f1": ratio(count["token_f1"], rows),
                "coverage": ratio(answered, rows),
                "selective_risk": ratio(answered - count["correct_answered"], answered),
            }
    return result


def _group_summary(manifest):
    summary = {}
    for field in ("source_file", "partition"):
        by_key = defaultdict(list)
        for row in manifest:
            by_key[row[field]].append(row)
        summary[field] = {
            key: {
                "rows": len(rows),
                "groups": len({row["component_id"] for row in rows}),
                "documents": len({row["document_id"] for row in rows}),
                "contexts": len({row["context_sha256"] for row in rows}),
            }
            for key, rows in by_key.items()
        }
    overlaps = Counter()
    for row in manifest:
        for field, families in row["direct_shared_keys"].items():
            if row["split"] != "test" and any(
                family.endswith("test") for family in families
            ):
                overlaps[f"{row['source_split']}/{field}"] += 1
    summary["direct_holdout_overlap_rows"] = overlaps
    return summary


def _read_scores(path: Path) -> dict:
    output = {}
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            key = _json_field(line, "example_id")
            if not key.startswith("timeqa:dev:") or key in output:
                raise ValueError("score replay requires unique historical Dev IDs")
            fields = _json_field(line, "evidence_scores")
            candidate = fields.pop("candidate")
            output[key] = (
                EvidenceScore(
                    SpanCandidate(**candidate) if candidate else None, **fields
                ),
                _json_field(line, "partition"),
            )
    return output


def _cached_replay(row, trace, cached, calibration, benchmark_stream, counts):
    scores, partition = cached
    request = {**_request(row), "request_id": row["example_id"]}
    candidate = scores.candidate
    text = request["document"]["text"]
    if candidate and text[candidate.start_char : candidate.end_char] != candidate.text:
        raise ValueError("historical Dev score span does not match canonical source")
    benchmark_events, direct_events = [], []
    variants, _ = model_variants(
        request, scores, calibration.threshold, trace_sink=benchmark_events.append
    )
    model_report = answer_question(
        request,
        scorer=_CachedScorer(scores),
        calibration=calibration,
        trace_sink=direct_events.append,
    )
    (record,), (direct,) = benchmark_events, direct_events
    reconcile(record, len(text))
    reconcile(direct, len(text))
    bench = record["benchmark"]
    if (
        model_report["result"]["decision"] != bench["full_decision"]
        or _prediction(model_report).answers != variants["full"].answers
        or _prediction(model_report).spans != variants["full"].spans
    ):
        raise ValueError("cached Dev benchmark/core answer parity failed")
    for name, value in (
        ("rows", 1),
        ("rules_answers", int(trace["final"]["decision"] == "ANSWER")),
        (
            "scorer_callbacks",
            int(_stage(record, "candidate_scoring")["metadata"].get("invoked", False)),
        ),
        ("external_precomputed_scores", 1),
        (
            "core_calibration_calls",
            int(
                _stage(direct, "answerability")["metadata"].get(
                    "calibration_invoked", False
                )
            ),
        ),
        ("benchmark_margin_eligible", int(bench["margin_gate_eligible"])),
        ("benchmark_margin_vetoed", int(bench["margin_vetoed"])),
        ("standard_answers", int(bool(variants["standard"].answers))),
        ("full_answers", int(bool(variants["full"].answers))),
        (
            "same_reason_codes",
            int(
                record["benchmark"]["full_reason_codes"]
                == direct["final"]["reason_codes"]
            ),
        ),
    ):
        counts[partition][name] += value
    _dump(
        benchmark_stream,
        {
            "benchmark_trace": record,
            "calibrated_core_trace": direct,
            "historical_partition": partition,
        },
    )


def _stage(trace, name):
    return next(item for item in trace["stages"] if item["stage"] == name)


def run(
    data: Path, output: Path, template: Path, scores: Path, calibration_file: Path
) -> None:
    if output.exists():
        raise FileExistsError(f"choose a new diagnostics directory: {output}")
    manifest = grouped_manifest(read_identities(data))
    index = {row["example_id"]: row for row in manifest}
    train = group_sample(manifest, "train_development", _TRAIN_LIMIT)
    annotation = group_sample(manifest, "dev_diagnostic", _ANNOTATION_LIMIT)
    train_ids = {row["example_id"] for row in train}
    sample_ids = {row["example_id"] for row in annotation}
    cached = _read_scores(scores)
    if not cached or any(
        key not in index or index[key]["split"] != "dev" for key in cached
    ):
        raise ValueError("historical scores must refer only to Dev manifest rows")
    calibration = MarginCalibration.from_dev_report(
        json.loads(calibration_file.read_bytes())
    )
    blank = json.loads(template.read_bytes())
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temporary:
        path = Path(temporary) / "results"
        path.mkdir()
        with (
            (path / "group_manifest.jsonl").open(
                "x", encoding="utf-8", newline="\n"
            ) as out,
            (path / "overlap_exclusions.jsonl").open(
                "x", encoding="utf-8", newline="\n"
            ) as excluded,
        ):
            for identity in manifest:
                _dump(out, identity)
                if identity["partition"].startswith("excluded_"):
                    _dump(excluded, identity)
        with (path / "annotation_pilot.jsonl").open(
            "x", encoding="utf-8", newline="\n"
        ) as out:
            for row in annotation:
                _dump(
                    out,
                    {
                        **blank,
                        **{
                            key: row[key]
                            for key in (
                                "example_id",
                                "document_id",
                                "context_sha256",
                                "component_id",
                            )
                        },
                    },
                )
        _json(path / "group_summary.json", _group_summary(manifest))
        _json(
            path / "selection.json",
            {
                "train_ids": sorted(train_ids),
                "annotation_ids": sorted(sample_ids),
                "input_sha256": {name: _hash(data / name) for name, _, _ in SOURCES},
                "scores_sha256": _hash(scores),
                "calibration_sha256": _hash(calibration_file),
            },
        )
        _run_rows(data, path, index, train_ids, cached, calibration)
        path.rename(output)


def _run_rows(data, path, index, train_ids, cached, calibration):
    buckets = defaultdict(lambda: defaultdict(lambda: defaultdict(Counter)))
    timings = defaultdict(list)
    score_counts = defaultdict(Counter)
    replayed = set()
    documents, contexts = defaultdict(set), defaultdict(set)
    public_hashes = defaultdict(hashlib.sha256)
    files = [entry for entry in SOURCES if entry[1] in {"train", "human_train", "dev"}]
    with (
        (path / "trace.jsonl").open("x", encoding="utf-8", newline="\n") as stream,
        (path / "cached_dev_trace.jsonl").open(
            "x", encoding="utf-8", newline="\n"
        ) as benchmark_stream,
    ):
        for filename, family, _ in files:
            with (data / filename).open(encoding="utf-8") as source:
                for line in source:
                    key = _json_field(line, "example_id")
                    if family != "dev" and key not in train_ids:
                        continue
                    identity = index[key]
                    if identity["source_file"] != filename:
                        raise ValueError(
                            "diagnostic identity does not match source filename"
                        )
                    row = _runtime_row(line, identity)
                    text = row["document"]["text"]
                    cohort = (
                        "dev_full_descriptive" if family == "dev" else "train_sample"
                    )
                    trace, report, outcome = evaluate_row(
                        row, lambda: json.loads(line), timings=timings[cohort]
                    )
                    reconcile(trace, len(text))
                    if trace["document"]["sha256"] != identity["context_sha256"]:
                        raise ValueError(
                            "runtime document bytes differ from normalized identity"
                        )
                    public_hashes[cohort].update(
                        json.dumps(report, sort_keys=True, allow_nan=False).encode()
                        + b"\n"
                    )
                    documents[cohort].add(identity["document_id"])
                    contexts[cohort].add(identity["context_sha256"])
                    if key in cached:
                        _cached_replay(
                            row,
                            trace,
                            cached[key],
                            calibration,
                            benchmark_stream,
                            score_counts,
                        )
                        replayed.add(key)
                    operator = _stage(trace, "query_time_parse")["metadata"].get(
                        "operator", "unknown"
                    )
                    taxonomy = next(
                        (
                            step["stage"]
                            for step in trace["stages"]
                            if step["status"] == "FAILED"
                        ),
                        "none",
                    )
                    if trace["final"]["decision"] == "ANSWER":
                        taxonomy = "answered"
                    _dump(stream, trace)
                    for domain, value in (
                        ("overall", "all"),
                        ("source_variant", identity["source_variant"]),
                        ("difficulty", identity["difficulty"]),
                        ("offline_gold_relation", outcome["relation"]),
                        ("runtime_operator", operator),
                        ("partition", identity["partition"]),
                        ("first_failed_stage", taxonomy),
                    ):
                        _update(buckets[f"{cohort}/{domain}"][value], trace, outcome)
    if replayed != cached.keys():
        raise ValueError("some historical Dev score rows were not replayed")
    _json(
        path / "metrics.json",
        {
            "subgroups": _summaries(buckets),
            "corpus": {
                key: {
                    "rows": len(timings[key]),
                    "documents": len(documents[key]),
                    "contexts": len(contexts[key]),
                    "public_report_stream_sha256": public_hashes[key].hexdigest(),
                }
                for key in timings
            },
            "cached_historical_dev": {
                "by_partition": score_counts,
                "frozen_threshold": calibration.threshold,
            },
        },
    )
    _json(
        path / "latency.json",
        {
            key: {
                "rows": len(values),
                **{
                    f"p{p}_ms": sorted(values)[(len(values) * p + 99) // 100 - 1]
                    for p in (50, 95)
                },
            }
            for key, values in timings.items()
        },
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--template", type=Path, required=True)
    parser.add_argument("--dev-scores", type=Path, required=True)
    parser.add_argument("--calibration", type=Path, required=True)
    args = parser.parse_args()
    run(args.data, args.output, args.template, args.dev_scores, args.calibration)


if __name__ == "__main__":
    main()
