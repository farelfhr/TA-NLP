"""Measure question time extraction against TimeQA's Dev generator templates."""

import hashlib
import json
import re
from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import asdict, dataclass
from functools import lru_cache
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from tcaqa.temporal.normalization import normalize_fact_interval
from tcaqa.temporal.parser import parse_question_time

_GENERATOR_OPERATORS = {
    "in": "point",
    "from": "range",
    "between": "range",
    "before": "before",
    "after": "after",
}


@dataclass(frozen=True)
class _Span:
    operator: str
    start_char: int
    end_char: int
    raw_text: str


def _reference_builder(relations: dict) -> Callable[[str, str], _Span | None]:
    @lru_cache(maxsize=2048)
    def patterns(group: str) -> tuple[re.Pattern[str], ...]:
        page, relation = group.rsplit("#", 1)
        subject = page.removeprefix("/wiki/").replace("_", " ")
        templates = list(relations.get(relation, {}).get("template", []))
        if relation == "P463":
            templates.append("What organization or association or team did $1 join $2?")
        return tuple(
            re.compile(
                re.escape(template.replace("$1", subject))
                .replace(re.escape("$2"), r"(.+?)")
                .replace(re.escape("$4"), r"(.+?)")
            )
            for template in templates
            if template.count("$2") + template.count("$4") == 1
        )

    def reference(question: str, group: str) -> _Span | None:
        candidates = set()
        for pattern in patterns(group):
            match = pattern.fullmatch(question)
            words = match[1].split(maxsplit=1) if match else []
            if match and words and (operator := _GENERATOR_OPERATORS.get(words[0])):
                candidates.add(_Span(operator, *match.span(1), match[1]))
        return candidates.pop() if len(candidates) == 1 else None

    return reference


def _read_relations(archive: Path, expected_hash: str) -> dict:
    with archive.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != expected_hash:
            raise ValueError(
                "archive SHA-256 differs from the normalized data manifest"
            )
        stream.seek(0)
        with ZipFile(stream) as raw:
            candidates = [
                name
                for name in raw.namelist()
                if name.rsplit("/", 1)[-1] == "relations.json"
            ]
            if len(candidates) != 1:
                raise ValueError("expected one relations.json in the TimeQA archive")
            return json.loads(raw.read(candidates[0]))


def _metrics(counts: Counter[str]) -> dict:
    gold, predicted, matched = (
        counts[key] for key in ("gold", "predicted", "true_positive")
    )
    return {
        "gold": gold,
        "predicted": predicted,
        "true_positive": matched,
        "false_positive": predicted - matched,
        "false_negative": gold - matched,
        "precision": matched / predicted if predicted else None,
        "recall": matched / gold if gold else None,
        "f1": 2 * matched / (predicted + gold) if predicted + gold else None,
    }


def _evaluate(data: Path, reference: Callable[[str, str], _Span | None]) -> dict:
    overall: Counter[str] = Counter()
    operators: dict[str, Counter[str]] = defaultdict(Counter)
    variants: dict[str, dict] = {}
    statuses: Counter[str] = Counter()
    reasons: Counter[str] = Counter()
    fact_statuses: Counter[str] = Counter()
    fact_reasons: Counter[str] = Counter()
    facts: set[tuple[str, int, int]] = set()
    mismatches = []
    for variant in ("easy", "hard"):
        path = data / f"dev.{variant}.jsonl"
        digest = hashlib.sha256()
        counts: Counter[str] = Counter()
        with path.open("rb") as source:
            for line in source:
                digest.update(line)
                row = json.loads(line)
                if (row["split"], row["source_variant"]) != ("dev", variant):
                    raise ValueError(
                        f"expected official Dev {variant} records in {path.name}"
                    )
                counts["rows"] += 1
                question = row["question"]
                metadata = row["source_metadata"]
                annotation = metadata["annotation"]
                raw_time = annotation["raw_time"]
                if raw_time and raw_time["kind"] == "interval":
                    key = (
                        annotation["source_file"],
                        annotation["raw_record_index"],
                        annotation["segment_index"],
                    )
                    if key not in facts:
                        facts.add(key)
                        fact = normalize_fact_interval(*raw_time["value"])
                        fact_statuses[fact.interval.normalization_status] += 1
                        if fact.reason_code:
                            fact_reasons[fact.reason_code] += 1

                gold = reference(question, metadata["group_id"])
                if gold is None:
                    counts["reference_missing"] += 1
                    continue
                mention = parse_question_time(question)
                statuses[mention.interval.normalization_status] += 1
                if mention.reason_code:
                    reasons[mention.reason_code] += 1
                pred = None
                if (
                    mention.interval.operator != "unknown"
                    and mention.start_char is not None
                    and mention.end_char is not None
                ):
                    pred = _Span(
                        mention.interval.operator,
                        mention.start_char,
                        mention.end_char,
                        mention.interval.raw_text,
                    )
                    operators[pred.operator]["predicted"] += 1
                    counts["predicted"] += 1
                counts["gold"] += 1
                operators[gold.operator]["gold"] += 1
                if pred == gold:
                    counts["true_positive"] += 1
                    operators[gold.operator]["true_positive"] += 1
                else:
                    mismatches.append(
                        {
                            "example_id": row["example_id"],
                            "question": question,
                            "reference": asdict(gold),
                            "prediction": mention.to_dict(),
                        }
                    )
        overall.update(counts)
        variants[variant] = {
            **_metrics(counts),
            "rows": counts["rows"],
            "reference_missing": counts["reference_missing"],
            "sha256": digest.hexdigest(),
        }
    return {
        "split": "dev",
        "rows": overall["rows"],
        "reference_missing": overall["reference_missing"],
        "overall": _metrics(overall),
        "by_operator": {
            operator: _metrics(counts) for operator, counts in operators.items()
        },
        "by_variant": variants,
        "question_normalization_status": statuses,
        "question_reason_codes": reasons,
        "fact_annotation_diagnostics": {
            "count": len(facts),
            "status": fact_statuses,
            "reason_codes": fact_reasons,
        },
        "mismatches": mismatches,
    }


def evaluate_dev(data: Path, archive: Path, output: Path) -> dict:
    """Publish a deterministic Dev measurement in a new output directory."""
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"output already exists ({output})")
    manifest = json.loads((data / "validation_report.json").read_bytes())
    if manifest["issue_count"] != 0:
        raise ValueError(
            "temporal evaluation requires a validated TimeQA normalization run"
        )
    archive_hash = manifest["source_archive_sha256"]
    relations = _read_relations(archive, archive_hash)
    report = _evaluate(data, _reference_builder(relations))
    report.update(
        source_archive_sha256=archive_hash,
        data_preprocessing_version=manifest["preprocessing_version"],
        reference="Exact generator template slot and lexical operator; source fact labels are separate",
        implementation_sha256={
            name: hashlib.sha256(
                Path(__file__).with_name(name).read_bytes()
            ).hexdigest()
            for name in ("evaluation.py", "normalization.py", "parser.py")
        },
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".temporal-", dir=output.parent) as temporary:
        staged = Path(temporary) / "artifacts"
        staged.mkdir()
        with (staged / "metrics.json").open(
            "w", encoding="utf-8", newline="\n"
        ) as stream:
            json.dump(report, stream, indent=2, sort_keys=True, allow_nan=False)
            stream.write("\n")
        if output.exists() or output.is_symlink():
            raise FileExistsError(f"output already exists ({output})")
        staged.rename(output)
    return report
