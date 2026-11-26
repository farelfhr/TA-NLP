"""Read TimeQA document text and provenance for graph extraction."""

import re
from collections.abc import Sequence
from pathlib import Path

from tcaqa.data.loaders import read_json_array
from tcaqa.verification.evidence import Document


def subject_from_title(title: str) -> str:
    return re.sub(r"\s*\([^()]*\)\s*$", "", title).strip()


def _assemble(document_id: str, paragraphs: list[str]) -> tuple[Document, str]:
    spans = []
    start = 0
    for paragraph_id, text in enumerate(paragraphs):
        end = start + len(text)
        spans.append(
            {"paragraph_id": paragraph_id, "start_char": start, "end_char": end}
        )
        start = end + 1
    subject = subject_from_title(paragraphs[0])
    return Document(document_id, " ".join(paragraphs), tuple(spans)), subject


def read_timeqa_catalogue(
    paths: Sequence[Path], *, only: str | None = None
) -> dict[str, tuple[Document, str]]:
    """Group exact article texts across releases using only page IDs and paragraphs."""
    paragraphs_by_id: dict[str, list[str]] = {}
    for path in paths:
        with path.open("rb") as stream:
            for row in read_json_array(stream):
                if not isinstance(row.value, dict):
                    raise ValueError(
                        f"{path.name} record {row.index}: expected an object"
                    )
                document_id = row.value.get("link")
                if only is not None and document_id != only:
                    continue
                paragraphs = row.value.get("paras")
                if (
                    not isinstance(document_id, str)
                    or not document_id.startswith("/wiki/")
                    or not isinstance(paragraphs, list)
                    or not paragraphs
                    or not all(isinstance(text, str) for text in paragraphs)
                    or not subject_from_title(paragraphs[0])
                ):
                    raise ValueError(
                        f"{path.name} record {row.index}: invalid TimeQA article"
                    )
                if paragraphs_by_id.setdefault(document_id, paragraphs) != paragraphs:
                    raise ValueError(f"multiple TimeQA texts match {document_id}")
    return {
        page: _assemble(page, paragraphs)
        for page, paragraphs in paragraphs_by_id.items()
    }


def read_timeqa_document(path: Path, document_id: str) -> tuple[Document, str]:
    catalogue = read_timeqa_catalogue((path,), only=document_id)
    if document_id not in catalogue:
        raise ValueError(f"TimeQA document not found: {document_id}")
    return catalogue[document_id]
