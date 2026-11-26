"""Load optional local checkpoints for the graph entry points."""

import argparse
from hashlib import file_digest
from pathlib import Path

from tcaqa.baseline.model import MiniLM
from tcaqa.graph import GraphBuilder, build_graph
from tcaqa.graph_hybrid import EntitySpan, HybridGraph


class LocalNER:
    """Group token-classification spans with offsets into the input text."""

    def __init__(self, model_dir: Path) -> None:
        try:
            from transformers import (
                AutoModelForTokenClassification,
                AutoTokenizer,
                pipeline,
            )
        except ImportError as error:
            raise ValueError(
                "install the graph CPU environment from README.md"
            ) from error

        tokenizer = AutoTokenizer.from_pretrained(
            str(model_dir),
            use_fast=True,
            trust_remote_code=False,
            local_files_only=True,
        )
        if not tokenizer.is_fast:
            raise ValueError("NER requires a fast tokenizer with source offsets")
        model, loading = AutoModelForTokenClassification.from_pretrained(
            str(model_dir),
            use_safetensors=True,
            trust_remote_code=False,
            local_files_only=True,
            output_loading_info=True,
        )
        if any(
            loading.get(key)
            for key in ("missing_keys", "mismatched_keys", "error_msgs")
        ):
            raise ValueError("local checkpoint does not match the NER architecture")
        tokenizer.model_max_length = min(
            tokenizer.model_max_length, model.config.max_position_embeddings
        )
        self.extract = pipeline(
            "token-classification",
            model=model.eval(),
            tokenizer=tokenizer,
            device=-1,
            aggregation_strategy="simple",
            stride=32,
        )
        hashes = {}
        for path in sorted(model_dir.iterdir()):
            if path.is_file() and path.suffix in (".json", ".txt", ".safetensors"):
                with path.open("rb") as stream:
                    hashes[path.name] = file_digest(stream, "sha256").hexdigest()
        self.provenance = {"files_sha256": hashes, "device": "cpu", "stride": 32}

    def __call__(self, context: str) -> list[EntitySpan]:
        return [
            EntitySpan(item["start"], item["end"], item["entity_group"])
            for item in self.extract(context)
            if type(item["start"]) is int
            and type(item["end"]) is int
            and 0 <= item["start"] < item["end"] <= len(context)
        ]


def add_model_options(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--minilm-model-dir", type=Path, help="Optional local pinned MiniLM checkpoint."
    )
    parser.add_argument(
        "--ner-model-dir", type=Path, help="Optional local NER checkpoint with MiniLM."
    )
    parser.add_argument(
        "--min-null-margin", type=float, help="MiniLM margin threshold (default: 0)."
    )
    parser.add_argument(
        "--contexts-per-relation",
        type=int,
        help="MiniLM context budget per relation (default: 8).",
    )


def load_graph_builder(args: argparse.Namespace) -> GraphBuilder:
    if args.minilm_model_dir is None:
        if any(
            value is not None
            for value in (
                args.ner_model_dir,
                args.min_null_margin,
                args.contexts_per_relation,
            )
        ):
            raise ValueError("NER and inference options require --minilm-model-dir")
        return build_graph

    scorer = MiniLM(args.minilm_model_dir)
    recognizer = (
        LocalNER(args.ner_model_dir) if args.ner_model_dir is not None else None
    )
    models = {"minilm": scorer.provenance()}
    if recognizer is not None:
        models["ner"] = recognizer.provenance
    return HybridGraph(
        scorer,
        ner=recognizer,
        min_margin=args.min_null_margin if args.min_null_margin is not None else 0.0,
        contexts_per_relation=args.contexts_per_relation
        if args.contexts_per_relation is not None
        else 8,
        models=models,
    )
