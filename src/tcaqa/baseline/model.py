"""Offline CPU inference for the pinned MiniLM extractive QA checkpoint."""

import hashlib
import platform
from dataclasses import asdict, dataclass
from importlib.metadata import version
from pathlib import Path

from tcaqa.baseline.scoring import EvidenceScore, candidate_key, select_window_span

MODEL_ID = "deepset/minilm-uncased-squad2"
MODEL_REVISION = "934656cdda79824eabf503ed56e15c01ddbdbe3f"
MODEL_FILES = {
    "config.json": "688d980e03e028843d378fb3bf9919dc4b677b24e2a6ef37c97815d5c056151b",
    "model.safetensors": "240478c7251d5e55be35feb47177054b960259b9328af662ea3cee87ce9755a6",
    "special_tokens_map.json": "303df45a03609e4ead04bc3dc1536d0ab19b5358db685b6f3da123d05ec200e3",
    "tokenizer_config.json": "c95bd2738add69376f7b8dea64d917128f949f174daa48910c5d8bf87bad36e2",
    "vocab.txt": "07eced375cec144d27c900241f3e339478dec958f92fddbc551f295c992038a3",
}


@dataclass(frozen=True)
class QASettings:
    max_length: int = 384
    stride: int = 128
    max_answer_tokens: int = 30
    window_batch_size: int = 4
    cpu_threads: int = 4
    seed: int = 17

    def __post_init__(self) -> None:
        if not 1 <= self.max_answer_tokens <= self.stride < self.max_length <= 512:
            raise ValueError("invalid answer, stride, or sequence token budget")
        if min(self.window_batch_size, self.cpu_threads) < 1:
            raise ValueError("window batch size and CPU thread count must be positive")


def verify_model_files(model_dir: Path) -> None:
    for name in ("tokenizer.json", "added_tokens.json"):
        if (model_dir / name).exists():
            raise ValueError(
                f"unexpected tokenizer override {name} in pinned model directory"
            )
    for name, expected in MODEL_FILES.items():
        with (model_dir / name).open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if digest != expected:
            raise ValueError(f"unexpected SHA-256 for pinned model file {name}")


class MiniLM:
    def __init__(self, model_dir: Path, settings: QASettings = QASettings()) -> None:
        try:
            import torch
            from transformers import AutoModelForQuestionAnswering, AutoTokenizer
        except ImportError as error:
            raise ValueError(
                "install the Phase 03 CPU baseline environment from README.md"
            ) from error

        verify_model_files(model_dir)
        self.settings = settings
        self.torch = torch
        torch.set_num_threads(settings.cpu_threads)
        torch.manual_seed(settings.seed)
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(model_dir),
            use_fast=True,
            trust_remote_code=False,
            local_files_only=True,
        )
        if not self.tokenizer.is_fast or self.tokenizer.cls_token_id is None:
            raise ValueError(
                "the QA checkpoint requires a fast tokenizer with a CLS token"
            )
        model, loading = AutoModelForQuestionAnswering.from_pretrained(
            str(model_dir),
            use_safetensors=True,
            trust_remote_code=False,
            local_files_only=True,
            output_loading_info=True,
        )
        unused_pooler = {"bert.pooler.dense.bias", "bert.pooler.dense.weight"}
        if any(
            loading.get(key)
            for key in ("missing_keys", "mismatched_keys", "error_msgs")
        ) or (set(loading["unexpected_keys"]) - unused_pooler):
            raise ValueError("pinned MiniLM weights do not match the QA architecture")
        self.model = model.to("cpu").eval()

    def provenance(self) -> dict:
        return {
            "model_id": MODEL_ID,
            "revision": MODEL_REVISION,
            "model_and_tokenizer_sha256": MODEL_FILES,
            "tokenizer": type(self.tokenizer).__name__,
            "settings": asdict(self.settings),
            "device": "cpu",
            "platform": platform.platform(),
            "python": platform.python_version(),
            "packages": {
                name: version(name)
                for name in (
                    "torch",
                    "transformers",
                    "tokenizers",
                    "safetensors",
                    "numpy",
                )
            },
        }

    def score(self, question: str, context: str) -> EvidenceScore:
        if not question.strip():
            raise ValueError("question must contain text")
        if not context.strip():
            return EvidenceScore(None, None, 0, "NO_CONTEXT_SPAN")
        cfg = self.settings
        question_ids = self.tokenizer(
            question, add_special_tokens=False, verbose=False
        )["input_ids"]
        available = (
            cfg.max_length
            - len(question_ids)
            - self.tokenizer.num_special_tokens_to_add(pair=True)
        )
        if available <= cfg.stride:
            return EvidenceScore(None, None, 0, "QUESTION_TOO_LONG")
        encoded = self.tokenizer(
            question,
            context,
            truncation="only_second",
            max_length=cfg.max_length,
            stride=cfg.stride,
            return_overflowing_tokens=True,
            return_offsets_mapping=True,
            padding="max_length",
        )
        best = None
        null_score = None
        windows = len(encoded["input_ids"])
        with self.torch.inference_mode():
            for first in range(0, windows, cfg.window_batch_size):
                last = min(first + cfg.window_batch_size, windows)
                inputs = {
                    name: self.torch.tensor(encoded[name][first:last], device="cpu")
                    for name in self.tokenizer.model_input_names
                }
                logits = self.model(**inputs)
                starts = logits.start_logits.tolist()
                ends = logits.end_logits.tolist()
                for row, (start, end) in enumerate(
                    zip(starts, ends, strict=True), first
                ):
                    cls = encoded["input_ids"][row].index(self.tokenizer.cls_token_id)
                    window_null = start[cls] + end[cls]
                    null_score = (
                        window_null
                        if null_score is None
                        else min(null_score, window_null)
                    )
                    span = select_window_span(
                        context,
                        encoded.sequence_ids(row),
                        encoded["offset_mapping"][row],
                        start,
                        end,
                        max_answer_tokens=cfg.max_answer_tokens,
                    )
                    if span is not None and (
                        best is None or candidate_key(span) > candidate_key(best)
                    ):
                        best = span
        return EvidenceScore(best, null_score, windows)
