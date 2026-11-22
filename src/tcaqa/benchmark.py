"""Frozen, offline TimeQA comparisons. Run with python -m tcaqa.benchmark."""

import argparse
import hashlib
import json
import platform
import sys
from collections import Counter, defaultdict
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile

from tcaqa.answerability.policy import MarginCalibration
from tcaqa.baseline.model import MiniLM, verify_model_files
from tcaqa.baseline.scoring import EvidenceScore
from tcaqa.benchmark_fixtures import evaluate_fixtures
from tcaqa.benchmark_metrics import Observation, Prediction, quality, ratio, summarize
from tcaqa.pipeline import answer_question
from tcaqa.temporal.evaluation import _read_relations, _reference_builder
from tcaqa.temporal.intervals import match_intervals
from tcaqa.temporal.parser import parse_question_time
from tcaqa.trace import TraceSink, candidate_id, deliver, reason_codes
from tcaqa.verification.evidence import _sentences

_SEED = 17
_FILES = {
    "test.easy.jsonl": "easy",
    "test.hard.jsonl": "hard",
    "human_test.easy.jsonl": "human_easy",
    "human_test.hard.jsonl": "human_hard",
}
_AUDITED_OVERLAP = ("/wiki/William_Carvalho#P54", "/wiki/Attaphol_Buspakom#P54")
_ABLATIONS = {
    "standard": "Frozen MiniLM margin and top source span.",
    "temporal": "Standard candidate plus a temporal match with the unambiguous time cue in its containing sentence.",
    "full": "Phase 08 MiniLM pipeline with frozen Dev margin veto.",
    "without_temporal_extraction": "Withhold the query interval and retain strict temporal sufficiency.",
    "without_temporal_reasoning": "Retain actual scope, source linkage, margin and consistency findings. Remove the temporal release requirement.",
    "without_consistency": "Retain exact source and temporal match and the Dev margin. Remove consistency and unresolved-assertion vetoes.",
    "without_answerability": "Run the actual full pipeline with the Dev margin veto disabled.",
    "without_evidence_abstention": "Emit the score-approved top span regardless of evidence checks. Equals standard QA for a single scored span.",
    "rules": "Phase 08 rules pipeline over every held-out row.",
    "rules_without_temporal_reasoning": "Rules pipeline with the same temporal release ablation as the neural run.",
    "rules_without_consistency": "Rules pipeline with the same consistency ablation as the neural run.",
}


def _hash(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _write(path: Path, payload: dict) -> None:
    with path.open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def _freeze(data: Path, calibration: Path, model: Path, sample: int) -> dict:
    if sample < 0:
        raise ValueError("sample size must be nonnegative, with zero meaning all rows")
    manifest_path = data / "validation_report.json"
    manifest = json.loads(manifest_path.read_bytes())
    replay = json.loads(calibration.read_bytes())
    policy = MarginCalibration.from_dev_report(replay)
    provenance = replay["provenance"]
    if manifest["issue_count"] or any(
        manifest[key] != value for key, value in provenance["dataset"].items()
    ):
        raise ValueError("Dev calibration and normalized dataset provenance differ")
    for name in ("dev.easy.jsonl", "dev.hard.jsonl"):
        if _hash(data / name) != provenance["dev_files"][name]["sha256"]:
            raise ValueError(f"Dev source hash differs for {name}")
    verify_model_files(model)
    counts = {
        v["output_file"]: v["records_valid"]
        for v in manifest["files"].values()
        if v.get("output_file")
    }
    package = Path(__file__).resolve().parent
    return {
        "kind": "tcaqa_final_benchmark_v1",
        "calibration_sha256": _hash(calibration),
        "threshold": policy.threshold,
        "model": provenance["model"],
        "validation_report_sha256": _hash(manifest_path),
        "dataset": provenance["dataset"],
        "evaluation_files": {
            name: {"variant": variant, "rows": counts[name]}
            for name, variant in _FILES.items()
        },
        "sampling": {
            "model_rows_per_file": sample,
            "seed": _SEED,
            "method": "smallest SHA-256 of seed:raw_id independently per file; ties by canonical ID; zero means all",
        },
        "sensitivity_excluded_groups": list(_AUDITED_OVERLAP),
        "variants": _ABLATIONS,
        "source_sha256": {
            p.relative_to(package).as_posix(): _hash(p)
            for p in sorted(package.rglob("*.py"))
        },
    }


def _read_rows(
    path: Path, split: str, variant: str, expected: int
) -> tuple[list[dict], str]:
    digest = hashlib.sha256()
    rows = []
    ids = set()
    with path.open("rb") as stream:
        for line in stream:
            digest.update(line)
            row = json.loads(line)
            if (row.get("split"), row.get("source_variant")) != (split, variant):
                raise ValueError(f"Expected {split}/{variant} in {path.name}")
            key = row["source_metadata"]["raw_id"]
            gold = row["gold_answers"]
            if (
                key in ids
                or not isinstance(gold, list)
                or row["is_unanswerable"] is not (not gold)
            ):
                raise ValueError(f"Unexpected ID or gold label in {path.name}: {key}")
            ids.add(key)
            rows.append(row)
    if len(rows) != expected:
        raise ValueError(f"{path.name} has {len(rows)} rows, expected {expected}")
    return rows, digest.hexdigest()


def _sample(rows: list[dict], count: int) -> set[str]:
    def key(row: dict) -> tuple[bytes, str]:
        raw_id = row["source_metadata"]["raw_id"]
        return hashlib.sha256(f"{_SEED}:{raw_id}".encode()).digest(), row["example_id"]

    selected = sorted(rows, key=key)[:count] if count else rows
    return {row["example_id"] for row in selected}


def _request(row: dict) -> dict:
    doc = row["document"]
    return {
        "question": row["question"],
        "document": {"document_id": doc["document_id"], "text": doc["text"]},
    }


def _offset(span: dict) -> tuple[int, int]:
    return span["start_char"], span["end_char"]


def _prediction(report: dict) -> Prediction:
    result = report["result"]
    candidates = result["candidate_answers"]
    matched = {value for item in candidates for value in item["evidence_ids"]}
    return Prediction(
        tuple(item["answer"] for item in candidates),
        tuple(
            _offset(record["evidence_spans"][-1])
            for record in report["evidence_records"]
            if record["evidence_id"] in matched
        ),
        tuple(result["reason_codes"]),
    )


def _released_evidence(
    report: dict, *, require_temporal: bool, anchor: tuple[int, int] | None = None
) -> Prediction:
    if not require_temporal and (
        report["consistency_findings"] or report["extraction"]["unresolved_assertions"]
    ):
        return Prediction(reasons=("CONSISTENCY_VETO",))
    findings = {
        finding["evidence_id"]: finding for finding in report["evidence_findings"]
    }
    answers: dict[str, None] = {}
    spans = []
    for record in report["evidence_records"]:
        finding = findings[record["evidence_id"]]
        if finding["evidence_status"] != "SUPPORTED":
            continue
        if require_temporal and finding["temporal"]["status"] != "MATCH":
            continue
        span = record["evidence_spans"][-1]
        if anchor is not None and _offset(span) != anchor:
            continue
        answers[span["text"]] = None
        spans.append(_offset(span))
    return Prediction(
        tuple(answers), tuple(spans), () if answers else ("NO_ELIGIBLE_EVIDENCE",)
    )


def _margin_veto(prediction: Prediction, passes: bool) -> Prediction:
    if prediction.answers and not passes:
        return Prediction(reasons=("QA_MARGIN_BELOW_THRESHOLD",))
    return prediction


def _temporal_candidate(request: dict, span: tuple[int, int]) -> bool:
    text = request["document"]["text"]
    for start, stop in _sentences(text):
        if start <= span[0] < span[1] <= stop:
            query = parse_question_time(request["question"])
            evidence_time = parse_question_time(text[start:stop])
            return match_intervals(query, evidence_time).status == "MATCH"
    return False


class _CachedScorer:
    def __init__(self, scores: EvidenceScore) -> None:
        self.scores = scores

    def score(self, question: str, context: str) -> EvidenceScore:
        return self.scores


def model_variants(
    request: dict,
    scores: EvidenceScore,
    threshold: float,
    *,
    trace_sink: TraceSink | None = None,
) -> tuple[dict[str, Prediction], dict[str, Prediction]]:
    source = scores.candidate
    anchor = (source.start_char, source.end_char) if source is not None else None
    captured = []
    full = answer_question(
        request,
        scorer=_CachedScorer(scores),
        trace_sink=captured.append if trace_sink is not None else None,
    )
    standard = (
        Prediction((source.text,), (anchor,))
        if source and anchor
        else Prediction(reasons=(scores.reason_code or "NO_CONTEXT_SPAN",))
    )
    temporal = (
        standard
        if anchor and _temporal_candidate(request, anchor)
        else Prediction(reasons=("NO_SENTENCE_TIME_MATCH",))
    )
    verified = _prediction(full)
    absent = Prediction(reasons=("QUERY_TIME_EXTRACTION_DISABLED",))
    eligible = {
        "standard": standard,
        "temporal": temporal,
        "full": verified,
        "without_temporal_extraction": absent,
        "without_temporal_reasoning": _released_evidence(
            full, require_temporal=False, anchor=anchor
        )
        if anchor
        else standard,
        "without_consistency": _released_evidence(
            full, require_temporal=True, anchor=anchor
        )
        if anchor
        else standard,
        "without_answerability": verified,
        "without_evidence_abstention": standard,
    }
    variants = {
        name: prediction
        if name == "without_answerability"
        else _margin_veto(prediction, scores.answers_at(threshold))
        for name, prediction in eligible.items()
    }
    if trace_sink is not None and captured:
        prediction = variants["full"]
        trace = captured[0]
        text = request["document"]["text"]
        external = None
        if (
            anchor is not None
            and type(anchor[0]) is int
            and type(anchor[1]) is int
            and 0 <= anchor[0] < anchor[1] <= len(text)
            and source.text == text[anchor[0] : anchor[1]]
        ):
            external = {
                "candidate_id": candidate_id(
                    trace["document"], "TOP_SPAN", "MODEL", *anchor
                ),
                "span": {"start": anchor[0], "end": anchor[1]},
            }
        trace["benchmark"] = {
            "external_score_status": "PRECOMPUTED",
            "external_candidate": external,
            "full_decision": "ANSWER" if prediction.answers else "ABSTAIN",
            "full_reason_codes": reason_codes(prediction.reasons),
            "margin_gate_eligible": bool(verified.answers),
            "margin_vetoed": bool(verified.answers and not prediction.answers),
        }
        deliver(trace_sink, trace)
    return variants, eligible


def _stats(counts: Counter) -> dict:
    hit, gold, pred = (counts[key] for key in ("match", "gold", "predicted"))
    return {
        **dict(counts),
        "match": hit,
        "gold": gold,
        "predicted": pred,
        "precision": ratio(hit, pred),
        "recall": ratio(hit, gold),
        "f1": ratio(2 * hit, gold + pred),
    }


def _groups(
    rows: list[tuple[str, str, str, dict[str, Observation]]], *, curve: bool = False
) -> dict:
    buckets = defaultdict(list)
    for variant, operator, relation, observations in rows:
        for name, observation in observations.items():
            for category, key in (
                ("overall", "all"),
                ("by_variant", variant),
                ("by_operator", operator),
                ("by_relation", relation),
            ):
                buckets[category, key, name].append(observation)
    result = {
        "overall": {},
        "by_variant": {},
        "by_operator": {},
        "by_relation": {},
    }
    for (category, key, name), observations in buckets.items():
        target = result[category]
        if category != "overall":
            target = target.setdefault(key, {})
        target[name] = summarize(
            observations, include_curve=curve and category == "overall"
        )
    return result


def _observations(
    row: dict,
    predictions: dict[str, Prediction],
    *,
    margin: float | None = None,
    eligible: dict[str, Prediction] | None = None,
) -> dict[str, Observation]:
    gold = tuple(row["gold_answers"])
    spans = tuple(_offset(span) for span in row["answer_spans"])
    return {
        name: Observation(
            gold,
            spans,
            prediction,
            margin,
            int(quality(eligible[name].answers, gold)[0])
            if eligible and eligible[name].answers
            else None,
        )
        for name, prediction in predictions.items()
    }


def _paired(rules_by_id: dict) -> dict:
    result = {}
    for variant in ("easy", "hard"):
        official, human = rules_by_id[variant], rules_by_id["human_" + variant]
        ids = sorted(official.keys() & human.keys())
        aligned = [
            key
            for key in ids
            if frozenset(official[key].gold) == frozenset(human[key].gold)
        ]
        result[variant] = {
            "shared_ids": len(ids),
            "same_gold_answer_set": len(aligned),
            "official": summarize([official[key] for key in aligned]),
            "human": summarize([human[key] for key in aligned]),
        }
    return result


def _evaluate(
    data: Path, scorer: MiniLM, reference, config: dict, staged: Path
) -> dict:
    rule_rows, model_rows = [], []
    sources, rules_by_id = {}, {}
    exclusions = []
    extraction = defaultdict(Counter)
    extraction_operators = defaultdict(Counter)
    diagnostics = defaultdict(Counter)
    with (staged / "predictions.jsonl").open(
        "x", encoding="utf-8", newline="\n"
    ) as rows_out:
        for name, spec in config["evaluation_files"].items():
            variant = spec["variant"]
            rules_by_id[variant] = {}
            rows, digest = _read_rows(data / name, "test", variant, spec["rows"])
            selected = _sample(rows, config["sampling"]["model_rows_per_file"])
            sources[name] = {
                "sha256": digest,
                "rows": len(rows),
                "neural_rows": len(selected),
            }
            print(
                f"{name}: {len(rows)} rules, {len(selected)} neural",
                file=sys.stderr,
                flush=True,
            )
            done = 0
            for row in rows:
                example = row["example_id"]
                request = _request(row)
                meta = row["source_metadata"]
                relation = meta["relation_id"]
                full_rules = answer_question(request)
                raw_time = full_rules["query_time"]
                predicted = raw_time["interval"]["operator"]
                gold_time = (
                    reference(request["question"], meta["group_id"])
                    if not variant.startswith("human_")
                    else None
                )
                if not variant.startswith("human_"):
                    counts = extraction[variant]
                    counts["rows"] += 1
                    counts["reference_missing"] += gold_time is None
                    counts["gold"] += gold_time is not None
                    has_prediction = (
                        predicted != "unknown" and raw_time["start_char"] is not None
                    )
                    counts["predicted"] += has_prediction
                    if has_prediction:
                        extraction_operators[predicted]["predicted"] += 1
                    if gold_time is not None:
                        extraction_operators[gold_time.operator]["gold"] += 1
                    exact = gold_time is not None and (
                        predicted,
                        raw_time["start_char"],
                        raw_time["end_char"],
                        raw_time["interval"]["raw_text"],
                    ) == (
                        gold_time.operator,
                        gold_time.start_char,
                        gold_time.end_char,
                        gold_time.raw_text,
                    )
                    if exact:
                        counts["match"] += 1
                        extraction_operators[gold_time.operator]["match"] += 1
                operator = gold_time.operator if gold_time else predicted
                diagnostics[variant][full_rules["result"]["temporal_status"]] += 1
                rules = {
                    "rules": _prediction(full_rules),
                    "rules_without_temporal_reasoning": _released_evidence(
                        full_rules, require_temporal=False
                    ),
                    "rules_without_consistency": _released_evidence(
                        full_rules, require_temporal=True
                    ),
                }
                observed = _observations(row, rules)
                rules_by_id[variant][meta["raw_id"]] = observed["rules"]
                group = variant, operator, relation
                rule_rows.append((*group, observed))
                if meta["group_id"] not in _AUDITED_OVERLAP:
                    exclusions.append(observed["rules"])
                record = {
                    "example_id": example,
                    "variant": variant,
                    "operator": operator,
                    "relation": relation,
                    "gold": row["gold_answers"],
                    "rules": {key: asdict(value) for key, value in rules.items()},
                }
                if example in selected:
                    scores = scorer.score(
                        request["question"], request["document"]["text"]
                    )
                    variants, eligible = model_variants(
                        request, scores, config["threshold"]
                    )
                    model_rows.append(
                        (
                            *group,
                            _observations(
                                row, variants, margin=scores.margin, eligible=eligible
                            ),
                        )
                    )
                    record.update(
                        neural={key: asdict(value) for key, value in variants.items()},
                        null_margin=scores.margin,
                        windows=scores.windows,
                    )
                    done += 1
                    if done % 5 == 0:
                        print(
                            f"{name}: scored {done}/{len(selected)}",
                            file=sys.stderr,
                            flush=True,
                        )
                rows_out.write(
                    json.dumps(record, sort_keys=True, allow_nan=False) + "\n"
                )
    totals = Counter()
    for counts in extraction.values():
        totals.update(counts)
    return {
        "kind": "original_timeqa",
        "sources": sources,
        "runtime": {
            "platform": platform.platform(),
            "python": platform.python_version(),
            "processor": platform.processor(),
        },
        "rules": _groups(rule_rows),
        "neural": _groups(model_rows, curve=True),
        "question_time_extraction": {
            "overall": _stats(totals),
            "by_variant": {
                variant: _stats(counts) for variant, counts in extraction.items()
            },
            "by_operator": {
                operator: _stats(counts)
                for operator, counts in extraction_operators.items()
            },
        },
        "rules_temporal_status_counts": diagnostics,
        "rules_without_audited_overlap_groups": summarize(exclusions),
        "rules_paired_human": _paired(rules_by_id),
    }


def _run(args: argparse.Namespace) -> None:
    if args.output.exists() or args.output.is_symlink():
        raise FileExistsError(f"output already exists ({args.output})")
    config = json.loads(args.frozen.read_bytes())
    sample = config["sampling"]["model_rows_per_file"]
    if config != _freeze(args.data, args.calibration, args.model, sample):
        raise ValueError(
            "frozen configuration differs from local source, data provenance or calibration"
        )
    relations = _read_relations(
        args.archive, config["dataset"]["source_archive_sha256"]
    )
    scorer = MiniLM(args.model)
    actual = scorer.provenance()
    for key in (
        "model_id",
        "revision",
        "model_and_tokenizer_sha256",
        "settings",
        "tokenizer",
        "packages",
        "device",
    ):
        if actual[key] != config["model"][key]:
            raise ValueError(f"local scorer differs from frozen Dev setting {key}")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".phase09-", dir=args.output.parent) as temp:
        staged = Path(temp) / "results"
        staged.mkdir()
        _write(staged / "synthetic.json", evaluate_fixtures())
        result = _evaluate(
            args.data, scorer, _reference_builder(relations), config, staged
        )
        result["frozen_sha256"] = _hash(args.frozen)
        result["predictions_sha256"] = _hash(staged / "predictions.jsonl")
        _write(staged / "metrics.json", result)
        if args.output.exists() or args.output.is_symlink():
            raise FileExistsError(f"output already exists ({args.output})")
        staged.rename(args.output)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="stage", required=True)
    freeze = commands.add_parser(
        "freeze",
        help="Freeze source and Dev configuration before reading held-out rows.",
    )
    run = commands.add_parser(
        "run", help="Evaluate only the frozen held-out input families."
    )
    for command in (freeze, run):
        command.add_argument("--data", type=Path, required=True)
        command.add_argument("--calibration", type=Path, required=True)
        command.add_argument("--model", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)
    freeze.add_argument("--model-rows-per-file", type=int, default=20)
    run.add_argument("--archive", type=Path, required=True)
    run.add_argument("--frozen", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.stage == "freeze":
            _write(
                args.output,
                _freeze(
                    args.data, args.calibration, args.model, args.model_rows_per_file
                ),
            )
        else:
            _run(args)
    except (
        OSError,
        ValueError,
        KeyError,
        TypeError,
        RuntimeError,
        BadZipFile,
    ) as error:
        print(f"Benchmark failed ({error})", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
