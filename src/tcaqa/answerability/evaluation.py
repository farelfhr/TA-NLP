"""Calibrate and evaluate the QA signal by replaying pinned TimeQA Dev scores."""

import hashlib
import json
import math
from collections.abc import Sequence
from pathlib import Path

from tcaqa.baseline.evaluation import select_dev_sample
from tcaqa.baseline.metrics import LabeledScore, calibrate_threshold, summarize
from tcaqa.baseline.scoring import EvidenceScore, SpanCandidate

_KIND = "tcaqa_dev_margin_replay_v1"
_VARIANTS = ("easy", "hard")
_PARTITIONS = ("calibration", "reporting")
_DATASET_KEYS = (
    "schema_version",
    "preprocessing_version",
    "source_archive_sha256",
    "canonical_schema_sha256",
)


def _load_scores(
    data_dir: Path, baseline_dir: Path
) -> tuple[dict, dict[str, list[LabeledScore]]]:
    frozen_bytes = (baseline_dir / "frozen_config.json").read_bytes()
    scores_bytes = (baseline_dir / "predictions.jsonl").read_bytes()
    frozen = json.loads(frozen_bytes)
    manifest = json.loads((data_dir / "validation_report.json").read_bytes())
    dataset = {key: manifest.get(key) for key in _DATASET_KEYS}
    settings = frozen["calibration"]
    if settings["split"] != "dev" or manifest["issue_count"] != 0:
        raise ValueError("replay requires frozen scores from validated TimeQA Dev data")
    if dataset != frozen["dataset"]:
        raise ValueError("Dev dataset provenance differs from the frozen baseline")
    sample = select_dev_sample(
        data_dir,
        seed=settings["seed"],
        per_variant=settings["examples_per_variant_per_partition"],
    )
    if (
        sample.source_files != frozen["dev_files"]
        or [row.example_id for row in sample.calibration] != settings["example_ids"]
    ):
        raise ValueError(
            "Dev file hashes or calibration IDs differ from the frozen baseline"
        )

    expected = {
        row.example_id: (part, row)
        for part in _PARTITIONS
        for row in getattr(sample, part)
    }
    groups: dict[str, list[LabeledScore]] = {part: [] for part in _PARTITIONS}
    for line in scores_bytes.splitlines():
        artifact = json.loads(line)
        example_id = artifact["example_id"]
        original = expected.pop(example_id, None)
        if original is None:
            raise ValueError(f"Unexpected or duplicate Dev prediction ID: {example_id}")
        part, row = original
        if (
            artifact["partition"] != part
            or artifact["source_variant"] != row.variant
            or artifact["gold_answers"] != list(row.gold_answers)
            or artifact["gold_spans"] != [list(span) for span in row.gold_spans]
        ):
            raise ValueError(f"Dev prediction metadata differs for {example_id}")

        raw_score = artifact["evidence_scores"]
        span = None
        if raw_score["candidate"] is not None:
            span = SpanCandidate(**raw_score["candidate"])
            if (
                type(span.start_char) is not int
                or type(span.end_char) is not int
                or not 0 <= span.start_char < span.end_char <= len(row.document)
                or row.document[span.start_char : span.end_char] != span.text
                or not _finite_score(span.score)
            ):
                raise ValueError(f"Dev top span is invalid for {example_id}")
        null = raw_score["null_score"]
        if null is not None and not _finite_score(null):
            raise ValueError(f"Dev null score is invalid for {example_id}")
        evidence = EvidenceScore(
            span, null, raw_score["windows"], raw_score["reason_code"]
        )
        margin = evidence.margin
        saved_margin = artifact["null_margin"]
        if (
            margin != saved_margin
            or (margin is not None and not _finite_score(margin))
            or (saved_margin is not None and not _finite_score(saved_margin))
        ):
            raise ValueError(f"Dev null margin differs for {example_id}")
        groups[part].append(
            LabeledScore(
                example_id, row.variant, row.gold_answers, evidence, row.gold_spans
            )
        )
    if expected:
        raise ValueError(f"Missing {len(expected)} expected Dev predictions")
    return {
        "dataset": dataset,
        "dev_files": sample.source_files,
        "sampling": settings,
        "model": frozen["model"],
        "baseline_implementation_sha256": frozen["implementation_sha256"],
        "frozen_config_sha256": hashlib.sha256(frozen_bytes).hexdigest(),
        "predictions_sha256": hashlib.sha256(scores_bytes).hexdigest(),
        "documents_by_partition": {
            part: len({row.document_id for row in getattr(sample, part)})
            for part in _PARTITIONS
        },
    }, groups


def _finite_score(value: object) -> bool:
    return type(value) in (int, float) and -math.inf < value < math.inf


def _bin(rows: Sequence[LabeledScore]) -> dict:
    answerable = sum(bool(row.gold_answers) for row in rows)
    return {
        "count": len(rows),
        "answerable": answerable,
        "answerable_fraction": answerable / len(rows) if rows else None,
    }


def _risk_coverage(rows: Sequence[LabeledScore]) -> list[dict]:
    margins = sorted(
        {margin for row in rows if (margin := row.evidence.margin) is not None},
        reverse=True,
    )
    thresholds = [margins[0] if margins else 0.0]
    thresholds.extend(math.nextafter(margin, -math.inf) for margin in margins)
    curve = []
    for threshold in thresholds:
        point = summarize(rows, threshold)
        curve.append(
            {
                "threshold": threshold,
                "answered": point["answerability"]["tp"] + point["answerability"]["fp"],
                "coverage": point["coverage"],
                "selective_risk": point["selective_risk"],
            }
        )
    return curve


def evaluate_dev_replay(data_dir: Path, baseline_dir: Path) -> dict:
    """Select a threshold on Dev calibration and measure the score-only replay."""
    provenance, groups = _load_scores(data_dir, baseline_dir)
    calibration = groups["calibration"]
    reporting = groups["reporting"]
    threshold = calibrate_threshold(calibration)
    bins: dict[str, list[LabeledScore]] = {
        "above": [],
        "at_or_below": [],
        "missing": [],
    }
    for row in calibration:
        if row.evidence.margin is None:
            bins["missing"].append(row)
        else:
            label = "above" if row.evidence.answers_at(threshold) else "at_or_below"
            bins[label].append(row)

    return {
        "kind": _KIND,
        "split": "dev",
        "scope": "Saved top-span scores only. The reporting replay has no verifier hypotheses.",
        "provenance": {
            **provenance,
            "implementation_sha256": {
                name: hashlib.sha256(
                    Path(__file__).with_name(name).read_bytes()
                ).hexdigest()
                for name in ("evaluation.py", "policy.py")
            },
        },
        "labels": "Gold answerable means a nonempty canonical gold answer array. The checked is_unanswerable flag is its inverse.",
        "calibration": {
            "threshold": threshold,
            "decision_rule": "null_margin > threshold",
            "objective": "balanced answerability accuracy; then answer F1; then closest to zero; then larger threshold",
            "bins": {name: _bin(rows) for name, rows in bins.items()},
            "metrics": summarize(calibration, threshold),
        },
        "reporting": {
            "overall": summarize(reporting, threshold),
            "by_variant": {
                variant: summarize(
                    [row for row in reporting if row.variant == variant], threshold
                )
                for variant in _VARIANTS
            },
            "risk_coverage": _risk_coverage(reporting),
            "coverage_basis": "answered / all reporting rows",
            "selective_risk_basis": "answered without normalized exact match / answered, null when none are answered",
        },
    }
