"""Label-free identity projection and component-level TimeQA partitioning."""

import json
import re
from collections import defaultdict
from pathlib import Path

from tcaqa.trace import digest

FAMILIES = ("train", "human_train", "dev", "test", "human_test")
SOURCES = tuple(
    (f"{family}.{difficulty}.jsonl", family, difficulty)
    for family in FAMILIES
    for difficulty in ("easy", "hard")
)
KEYS = (
    "example_id",
    "document_id",
    "raw_id",
    "group_id",
    "context_sha256",
    "source_split",
    "source_variant",
    "split",
)
_IDENTITY = re.compile(
    rb'(?<!\\)"('
    + b"|".join(key.encode() for key in KEYS)
    + rb')"\s*:\s*("(?:[^"\\]|\\.)*")'
)
_LINK_KEYS = ("document_id", "context_sha256", "group_id", "pair_id")
_SEED = "phase09.2a-17"


def project_identity(line: bytes) -> dict:
    """Decode only named identity tokens from a canonical TimeQA JSONL row."""
    output = {}
    for match in _IDENTITY.finditer(line):
        key = match[1].decode("ascii")
        if key in output:
            raise ValueError("ambiguous canonical identity projection")
        output[key] = json.loads(match[2])
    if output.keys() != set(KEYS) or not all(output.values()):
        raise ValueError("incomplete canonical identity projection")
    if not re.fullmatch("[0-9a-f]{64}", output["context_sha256"]):
        raise ValueError("invalid canonical context hash")
    output["pair_id"] = output["raw_id"]
    return output


def read_identities(data: Path) -> list[dict]:
    identities = []
    for filename, family, difficulty in SOURCES:
        variant = f"human_{difficulty}" if family.startswith("human_") else difficulty
        with (data / filename).open("rb") as stream:
            for line in stream:
                row = project_identity(line)
                if (row["source_split"], row["source_variant"], row["split"]) != (
                    family,
                    variant,
                    family.removeprefix("human_"),
                ):
                    raise ValueError(f"identity does not match source {filename}")
                identities.append(
                    {**row, "source_file": filename, "difficulty": difficulty}
                )
    return identities


def rank(value: str) -> str:
    return digest(_SEED, value)


def grouped_manifest(identities: list[dict]) -> list[dict]:
    rows = sorted(identities, key=lambda row: row["example_id"])
    ids = [row["example_id"] for row in rows]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate canonical example ID")
    parent = list(range(len(rows)))

    def root(index: int) -> int:
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    first = {}
    split_by_key = defaultdict(set)
    for index, row in enumerate(rows):
        for key in _LINK_KEYS:
            value = (key, row[key])
            left, right = root(first.setdefault(value, index)), root(index)
            if left != right:
                parent[max(left, right)] = min(left, right)
            split_by_key[value].add(row["source_split"])

    groups = defaultdict(list)
    for index, row in enumerate(rows):
        groups[root(index)].append(row)
    components = {
        "group-" + digest([row["example_id"] for row in group]): group
        for group in groups.values()
    }
    dev = sorted(
        (
            key
            for key, group in components.items()
            if {row["split"] for row in group} == {"dev"}
        ),
        key=rank,
    )
    reporting_cutoff = len(dev) * 3 // 5
    calibration_cutoff = len(dev) * 4 // 5
    clean_partitions = {
        key: "dev_diagnostic"
        if index < reporting_cutoff
        else "dev_reporting"
        if index < calibration_cutoff
        else "dev_calibration"
        for index, key in enumerate(dev)
    }

    output = []
    for key, group in components.items():
        families = sorted({row["source_split"] for row in group})
        splits = {row["split"] for row in group}
        for row in group:
            if row["split"] == "test":
                partition = "heldout_identity_only"
            elif "test" in splits:
                partition = "excluded_holdout_overlap"
            elif row["split"] == "train":
                partition = "train_development"
            elif "train" in splits:
                partition = "excluded_train_overlap"
            else:
                partition = clean_partitions[key]
            output.append(
                {
                    **row,
                    "component_id": key,
                    "component_source_splits": families,
                    "partition": partition,
                    "direct_shared_keys": {
                        field: sorted(split_by_key[field, row[field]])
                        for field in _LINK_KEYS
                        if len(split_by_key[field, row[field]]) > 1
                    },
                }
            )
    return sorted(output, key=lambda row: row["example_id"])


def group_sample(manifest: list[dict], partition: str, limit: int) -> list[dict]:
    """Pick at most one deterministic row per group."""
    representatives = {}
    for row in sorted(manifest, key=lambda item: rank(item["example_id"])):
        if row["partition"] == partition:
            representatives.setdefault(row["component_id"], row)
    return sorted(representatives.values(), key=lambda row: rank(row["component_id"]))[
        :limit
    ]
