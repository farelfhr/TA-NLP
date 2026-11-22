"""Command-line entry point for the TCA-QA foundation."""

import argparse
import json
import logging
import math
from collections.abc import Sequence
from pathlib import Path
from zipfile import BadZipFile

from jsonschema import SchemaError

from tcaqa.answerability.evaluation import evaluate_dev_replay
from tcaqa.answerability.policy import MarginCalibration, decide_answerability
from tcaqa.baseline.evaluation import run_dev_evaluation
from tcaqa.baseline.model import MiniLM
from tcaqa.baseline.scoring import decide
from tcaqa.config import load_config
from tcaqa.data.timeqa import normalize_timeqa
from tcaqa.logging_config import create_logger
from tcaqa.pipeline import answer_question
from tcaqa.temporal.evaluation import evaluate_dev
from tcaqa.temporal.intervals import match_intervals
from tcaqa.temporal.normalization import normalize_fact_interval
from tcaqa.temporal.parser import extract_temporal_expressions, parse_question_time
from tcaqa.trace import write_trace
from tcaqa.verification.consistency import verify_request


def _run_baseline(args: argparse.Namespace, logger: logging.Logger) -> int:
    try:
        if args.command == "baseline-answer":
            if not math.isfinite(args.threshold):
                raise ValueError("baseline threshold must be finite")
            with args.document.open(encoding="utf-8", newline="") as stream:
                document = stream.read()
            model = MiniLM(args.model_dir)
            scores = model.score(args.question, document)
            prediction = decide(scores, args.threshold)
            print(
                json.dumps(
                    {
                        **prediction,
                        "windows": scores.windows,
                        "null_margin": scores.margin,
                    },
                    allow_nan=False,
                )
            )
        else:
            model = MiniLM(args.model_dir)
            metrics = run_dev_evaluation(
                args.data_dir,
                args.output,
                model,
                per_variant=args.per_variant,
                seed=model.settings.seed,
            )
            logger.info(
                "Wrote Dev metrics for %d reporting examples in %s",
                metrics["dev"]["overall"]["count"],
                args.output,
            )
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        logger.error("%s", error)
        return 1
    return 0


def _run_temporal(args: argparse.Namespace, logger: logging.Logger) -> int:
    try:
        if args.command == "temporal-match":
            query = parse_question_time(args.question)
            evidence = normalize_fact_interval(args.evidence_start, args.evidence_end)
            result = match_intervals(query, evidence)
            print(
                json.dumps(
                    {
                        **result.to_dict(),
                        "query": query.to_dict(),
                        "evidence": evidence.to_dict(),
                    },
                    allow_nan=False,
                )
            )
        elif args.command == "temporal-eval-dev":
            report = evaluate_dev(args.data_dir, args.archive, args.output)
            logger.info(
                "Wrote temporal extraction metrics for %d Dev rows in %s",
                report["rows"],
                args.output,
            )
        elif args.question is not None:
            print(
                json.dumps(
                    parse_question_time(args.question).to_dict(), allow_nan=False
                )
            )
        else:
            with args.evidence.open(encoding="utf-8", newline="") as stream:
                expressions = extract_temporal_expressions(stream.read())
            print(
                json.dumps(
                    {"expressions": [item.to_dict() for item in expressions]},
                    allow_nan=False,
                )
            )
    except (OSError, ValueError, BadZipFile, KeyError) as error:
        logger.error("%s", error)
        return 1
    return 0


def _format_answer(report: dict) -> str:
    result = report["result"]
    lines = [result["decision"], result["explanation"]]
    query = report["query_time"]
    if query["start_char"] is not None:
        lines.append(f"Requested time: {query['interval']['raw_text']}")
    lines.append(
        f"Temporal: {result['temporal_status']} | Evidence: {result['evidence_status']} "
        f"| Consistency: {result['consistency_status']}"
    )
    records = {record["evidence_id"]: record for record in report["evidence_records"]}
    for item in result["candidate_answers"]:
        lines.append(f"Answer: {item['answer']}")
        for evidence_id in item["evidence_ids"]:
            record = records[evidence_id]
            span = record["evidence_spans"][0]
            lines.append(
                f"  {span['document_id']}[{span['start_char']}:{span['end_char']}] "
                f"{span['text']}"
            )
    lines.append(f"Reasons: {', '.join(result['reason_codes'])}")
    return "\n".join(lines)


def _run_ask(args: argparse.Namespace, logger: logging.Logger) -> int:
    def save_trace(record: dict) -> None:
        try:
            write_trace(args.trace_output, record)
        except OSError:
            logger.warning("Could not write the local trace sidecar")

    try:
        if args.calibration is not None and args.model_dir is None:
            raise ValueError("--calibration requires --model-dir")
        with args.document.open(encoding="utf-8", newline="") as stream:
            text = stream.read()
        scorer = MiniLM(args.model_dir) if args.model_dir is not None else None
        calibration = None
        if args.calibration is not None:
            dev_report = json.loads(args.calibration.read_bytes())
            calibration = MarginCalibration.from_dev_report(dev_report)
            expected = dev_report["provenance"]["model"]
            actual = scorer.provenance()
            if any(
                key not in expected or expected[key] != actual[key]
                for key in (
                    "model_id",
                    "revision",
                    "model_and_tokenizer_sha256",
                    "tokenizer",
                    "settings",
                    "device",
                    "packages",
                )
            ):
                raise ValueError(
                    "Dev calibration does not match the local model and scoring settings"
                )
        report = answer_question(
            {
                "question": args.question,
                "document": {"document_id": args.document.name, "text": text},
            },
            scorer=scorer,
            calibration=calibration,
            trace_sink=save_trace if args.trace_output is not None else None,
        )
        print(
            _format_answer(report)
            if args.format == "text"
            else json.dumps(report, allow_nan=False)
        )
    except UnicodeDecodeError as error:
        logger.error("Expected a UTF-8 document or calibration file (%s)", error)
        return 1
    except (OSError, ValueError, KeyError, TypeError, RuntimeError) as error:
        logger.error("Could not answer question (%s)", error)
        return 1
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tcaqa",
        description="Temporal Consistency-Aware Question Answering foundation.",
    )
    parser.add_argument(
        "--config", type=Path, metavar="PATH", help="Read settings from a TOML file."
    )
    commands = parser.add_subparsers(dest="command")
    normalize = commands.add_parser(
        "normalize-timeqa", help="Convert a TimeQA ZIP into canonical JSONL."
    )
    normalize.add_argument(
        "--archive", type=Path, required=True, help="Path to the source ZIP."
    )
    normalize.add_argument(
        "--output", type=Path, required=True, help="New directory for outputs."
    )
    normalize.add_argument(
        "--schema",
        type=Path,
        default=Path("schemas/canonical_qa_example.schema.json"),
        help="Path to the local canonical QA schema (default: schemas/canonical_qa_example.schema.json).",
    )
    answer = commands.add_parser(
        "baseline-answer", help="Run extractive QA on one supplied document."
    )
    answer.add_argument(
        "--model-dir", type=Path, required=True, help="Local pinned MiniLM files."
    )
    answer.add_argument(
        "--document", type=Path, required=True, help="UTF-8 document to read."
    )
    answer.add_argument(
        "--question", required=True, help="Question to ask about the document."
    )
    answer.add_argument(
        "--threshold",
        type=float,
        default=0.0,
        help="Null margin threshold (default: 0).",
    )
    evaluate = commands.add_parser(
        "baseline-eval", help="Calibrate and evaluate the baseline on TimeQA Dev."
    )
    evaluate.add_argument(
        "--model-dir", type=Path, required=True, help="Local pinned MiniLM files."
    )
    evaluate.add_argument(
        "--data-dir",
        type=Path,
        required=True,
        help="Validated TimeQA output directory.",
    )
    evaluate.add_argument(
        "--output", type=Path, required=True, help="New directory for Dev artifacts."
    )
    evaluate.add_argument(
        "--per-variant",
        type=int,
        default=32,
        help="Examples per variant per partition (default: 32).",
    )
    temporal = commands.add_parser(
        "temporal-parse", help="Extract and normalize time from a question or evidence."
    )
    temporal_input = temporal.add_mutually_exclusive_group(required=True)
    temporal_input.add_argument(
        "--question", help="Question text with a temporal constraint."
    )
    temporal_input.add_argument(
        "--evidence", type=Path, help="UTF-8 evidence text file."
    )
    temporal_eval = commands.add_parser(
        "temporal-eval-dev", help="Measure extraction on official TimeQA Dev."
    )
    temporal_eval.add_argument(
        "--archive",
        type=Path,
        required=True,
        help="Original TimeQA ZIP for reference templates.",
    )
    temporal_eval.add_argument(
        "--data-dir",
        type=Path,
        required=True,
        help="Validated TimeQA output directory.",
    )
    temporal_eval.add_argument(
        "--output", type=Path, required=True, help="New directory for the Dev report."
    )
    temporal_match = commands.add_parser(
        "temporal-match",
        help="Compare a question time with supplied evidence validity labels.",
    )
    temporal_match.add_argument(
        "--question", required=True, help="Question containing the time constraint."
    )
    temporal_match.add_argument(
        "--evidence-start", help="Source start label, if known."
    )
    temporal_match.add_argument("--evidence-end", help="Source end label, if known.")
    verify = commands.add_parser(
        "verify-evidence",
        help="Verify supplied candidates and check for temporal conflicts.",
    )
    verify.add_argument(
        "--input", type=Path, required=True, help="Single-document verification JSON."
    )
    decide_verified = commands.add_parser(
        "decide-answerability",
        help="Apply the answerability policy to supplied claims.",
    )
    decide_verified.add_argument(
        "--input", type=Path, required=True, help="Single-document verification JSON."
    )
    decide_verified.add_argument(
        "--calibration",
        type=Path,
        help="Phase 07 Dev replay report for the optional null margin.",
    )
    replay = commands.add_parser(
        "answerability-eval-dev",
        help="Calibrate and report from saved TimeQA Dev scores.",
    )
    replay.add_argument(
        "--data-dir", type=Path, required=True, help="Validated TimeQA output."
    )
    replay.add_argument(
        "--baseline-dir",
        type=Path,
        required=True,
        help="Frozen Phase 03 Dev artifacts.",
    )
    replay.add_argument(
        "--output", type=Path, required=True, help="New JSON report file."
    )
    ask = commands.add_parser(
        "ask", help="Ask an English question about one local document."
    )
    ask.add_argument(
        "--document", type=Path, required=True, help="One local UTF-8 text file."
    )
    ask.add_argument(
        "--question", required=True, help="One question with a temporal constraint."
    )
    ask.add_argument(
        "--format", choices=("json", "text"), default="json", help="Output format."
    )
    ask.add_argument("--model-dir", type=Path, help="Optional pinned MiniLM directory.")
    ask.add_argument(
        "--trace-output", type=Path, help="Optional new local JSON trace sidecar."
    )
    ask.add_argument(
        "--calibration", type=Path, help="Optional matching Phase 07 Dev report."
    )
    args = parser.parse_args(argv)

    try:
        config = load_config(args.config)
    except ValueError as error:
        parser.error(str(error))

    logger = create_logger(config.log_level)
    if args.command is None:
        logger.info("Phase 01 foundation is ready")
        return 0
    if args.command == "ask":
        return _run_ask(args, logger)
    if args.command in ("baseline-answer", "baseline-eval"):
        return _run_baseline(args, logger)
    if args.command in ("temporal-parse", "temporal-eval-dev", "temporal-match"):
        return _run_temporal(args, logger)
    if args.command in ("verify-evidence", "decide-answerability"):
        try:
            payload = json.loads(args.input.read_bytes())
            result = verify_request(payload)
            if args.command == "decide-answerability":
                calibration = (
                    MarginCalibration.from_dev_report(
                        json.loads(args.calibration.read_bytes())
                    )
                    if args.calibration is not None
                    else None
                )
                result = decide_answerability(
                    result,
                    calibration=calibration,
                    null_margin=payload.get("null_margin"),
                )
            print(json.dumps(result, allow_nan=False))
        except (OSError, KeyError, TypeError, ValueError) as error:
            logger.error("Invalid verification request (%s)", error)
            return 1
        return 0
    if args.command == "answerability-eval-dev":
        try:
            report = evaluate_dev_replay(args.data_dir, args.baseline_dir)
            content = json.dumps(report, indent=2, sort_keys=True, allow_nan=False)
            with args.output.open("x", encoding="utf-8", newline="\n") as stream:
                stream.write(content + "\n")
        except (OSError, KeyError, TypeError, ValueError) as error:
            logger.error("Invalid Dev replay (%s)", error)
            return 1
        logger.info(
            "Wrote answerability metrics for %d Dev reporting examples in %s",
            report["reporting"]["overall"]["count"],
            args.output,
        )
        return 0

    try:
        report = normalize_timeqa(args.archive, args.output, args.schema)
    except (OSError, ValueError, BadZipFile, SchemaError) as error:
        logger.error("%s", error)
        return 1
    count, issues = report["qa"]["records_normalized"], report["issue_count"]
    if issues:
        logger.error(
            "Wrote %d QA records with %d validation issues in %s",
            count,
            issues,
            args.output,
        )
        return 1
    logger.info("Wrote %d validated QA records in %s", count, args.output)
    return 0
