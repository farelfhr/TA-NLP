"""Select, score, and report document-disjoint calibration and reporting samples from Dev."""

import hashlib
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Protocol

from tcaqa.baseline.metrics import (
    LabeledScore,
    answer_scores,
    calibrate_threshold,
    summarize,
)
from tcaqa.baseline.scoring import EvidenceScore, decide

_VARIANTS = ("easy", "hard")
_PARTITIONS = ("calibration", "reporting")


class Scorer(Protocol):
    def score(self, question: str, context: str) -> EvidenceScore: ...

    def provenance(self) -> dict: ...


@dataclass(frozen=True)
class _Example:
    example_id: str
    document_id: str
    variant: str
    question: str
    document: str
    gold_answers: tuple[str, ...]
    gold_spans: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class DevSample:
    calibration: list[_Example]
    reporting: list[_Example]
    source_files: dict[str, dict]


def select_dev_sample(data_dir: Path, *, seed: int, per_variant: int) -> DevSample:
    if not 1 <= per_variant:
        raise ValueError("examples per variant must be positive")
    groups: dict[str, list[_Example]] = {part: [] for part in _PARTITIONS}
    files = {}
    seen_ids: set[str] = set()
    for variant in _VARIANTS:
        name = f"dev.{variant}.jsonl"
        digest = hashlib.sha256()
        ranked: dict[str, list[tuple[bytes, int]]] = {part: [] for part in _PARTITIONS}
        with (data_dir / name).open("rb") as stream:
            offset = 0
            for line in stream:
                digest.update(line)
                record = json.loads(line)
                if (
                    record.get("split") != "dev"
                    or record.get("source_variant") != variant
                ):
                    raise ValueError(f"Expected official Dev {variant} rows in {name}")
                example_id = record["example_id"]
                if example_id in seen_ids:
                    raise ValueError(f"Duplicate Dev example ID {example_id}")
                seen_ids.add(example_id)
                document_id = record["document"]["document_id"]
                key = hashlib.sha256(
                    f"{seed}:document:{document_id}".encode()
                ).digest()[0]
                rank = hashlib.sha256(f"{seed}:example:{example_id}".encode()).digest()
                ranked[_PARTITIONS[key % 2]].append((rank, offset))
                offset += len(line)

            for part in _PARTITIONS:
                if len(ranked[part]) < per_variant:
                    raise ValueError(
                        f"Dev {variant} {part} has fewer than {per_variant} rows"
                    )
                for _, position in sorted(ranked[part])[:per_variant]:
                    stream.seek(position)
                    record = json.loads(stream.readline())
                    gold = record["gold_answers"]
                    if (
                        not isinstance(gold, list)
                        or any(
                            not isinstance(value, str) or not value for value in gold
                        )
                        or record["is_unanswerable"] is not (not gold)
                    ):
                        raise ValueError(
                            f"Invalid answer labels in Dev example {record['example_id']}"
                        )
                    groups[part].append(
                        _Example(
                            record["example_id"],
                            record["document"]["document_id"],
                            variant,
                            record["question"],
                            record["document"]["text"],
                            tuple(gold),
                            tuple(
                                (span["start_char"], span["end_char"])
                                for span in record["answer_spans"]
                            ),
                        )
                    )
        files[name] = {
            "sha256": digest.hexdigest(),
            "eligible_by_partition": {part: len(ranked[part]) for part in _PARTITIONS},
        }
    return DevSample(groups["calibration"], groups["reporting"], files)


def _score(examples: list[_Example], scorer: Scorer) -> list[LabeledScore]:
    return [
        LabeledScore(
            row.example_id,
            row.variant,
            row.gold_answers,
            scorer.score(row.question, row.document),
            row.gold_spans,
        )
        for row in examples
    ]


def _brief(rows: list[LabeledScore], threshold: float) -> dict:
    return {
        "overall": summarize(rows, threshold),
        "by_variant": {
            variant: summarize(
                [row for row in rows if row.variant == variant], threshold
            )
            for variant in _VARIANTS
        },
        "windows": sum(row.evidence.windows for row in rows),
        "examples_using_multiple_windows": sum(
            row.evidence.windows > 1 for row in rows
        ),
    }


def _write_json(path: Path, payload: dict) -> None:
    with path.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(payload, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def run_dev_evaluation(
    data_dir: Path,
    output: Path,
    scorer: Scorer,
    *,
    per_variant: int = 32,
    seed: int = 17,
) -> dict:
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"output already exists ({output})")
    manifest = json.loads(
        (data_dir / "validation_report.json").read_text(encoding="utf-8")
    )
    if manifest["issue_count"] != 0:
        raise ValueError("Dev evaluation requires a validated TimeQA normalization run")
    sample = select_dev_sample(data_dir, seed=seed, per_variant=per_variant)
    calibration = _score(sample.calibration, scorer)
    threshold = calibrate_threshold(calibration)
    source_code = {
        name: hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
        for name in ("evaluation.py", "metrics.py", "model.py", "scoring.py")
    }
    frozen = {
        "model": scorer.provenance(),
        "implementation_sha256": source_code,
        "null_margin_threshold": threshold,
        "dataset": {
            key: manifest.get(key)
            for key in (
                "schema_version",
                "preprocessing_version",
                "source_archive_sha256",
                "canonical_schema_sha256",
            )
        },
        "dev_files": sample.source_files,
        "calibration": {
            "split": "dev",
            "objective": "balanced answerability accuracy; then answer F1; then closest to zero; then larger threshold",
            "seed": seed,
            "examples_per_variant_per_partition": per_variant,
            "partition_by": "seeded SHA-256 of document ID parity",
            "selection": "lowest seeded SHA-256 ranks for example IDs by variant and partition",
            "example_ids": [row.example_id for row in calibration],
        },
    }
    reporting = _score(sample.reporting, scorer)
    metrics = {
        "split": "dev",
        "null_margin_threshold": threshold,
        "calibration": _brief(calibration, threshold),
        "dev": _brief(reporting, threshold),
    }

    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".baseline-", dir=output.parent) as temporary:
        staged = Path(temporary) / "artifacts"
        staged.mkdir()
        _write_json(staged / "frozen_config.json", frozen)
        _write_json(staged / "metrics.json", metrics)
        with (staged / "predictions.jsonl").open(
            "w", encoding="utf-8", newline="\n"
        ) as stream:
            for part, rows in zip(_PARTITIONS, (calibration, reporting), strict=True):
                for row in rows:
                    prediction = decide(row.evidence, threshold)
                    em, f1 = answer_scores(prediction["answer"], row.gold_answers)
                    artifact = {
                        "example_id": row.example_id,
                        "partition": part,
                        "source_variant": row.variant,
                        "gold_answers": row.gold_answers,
                        "gold_spans": row.gold_spans,
                        "prediction": prediction,
                        "evidence_scores": asdict(row.evidence),
                        "null_margin": row.evidence.margin,
                        "em": em,
                        "f1": f1,
                    }
                    stream.write(
                        json.dumps(artifact, sort_keys=True, allow_nan=False) + "\n"
                    )
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"output already exists ({output})")
        staged.rename(output)
    return metrics
