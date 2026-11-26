"""Command-line entry point for single-document temporal graph building."""

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from tcaqa.data.graph_documents import read_timeqa_document
from tcaqa.graph_models import add_model_options, load_graph_builder
from tcaqa.verification.evidence import Document


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="tcaqa-build-graph",
        description="Build a temporal graph from one English document.",
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--document", type=Path, help="One local UTF-8 text file.")
    source.add_argument(
        "--timeqa-annotations", type=Path, help="TimeQA annotation JSON."
    )
    parser.add_argument(
        "--document-id", help="TimeQA page ID, such as /wiki/Firuz_Bey."
    )
    parser.add_argument(
        "--subject", help="Explicit subject name for a plain text file."
    )
    add_model_options(parser)
    args = parser.parse_args(argv)
    if args.document is not None and (not args.subject or args.document_id is not None):
        parser.error("--document requires --subject and cannot use --document-id")
    if args.timeqa_annotations is not None and (
        not args.document_id or args.subject is not None
    ):
        parser.error(
            "--timeqa-annotations requires --document-id and uses the page title"
        )

    try:
        if args.document is not None:
            with args.document.open(encoding="utf-8", newline="") as stream:
                document = Document(args.document.name, stream.read())
            subject = args.subject
        else:
            document, subject = read_timeqa_document(
                args.timeqa_annotations, args.document_id
            )
        extractor = load_graph_builder(args)
        graph = extractor(document, subject=subject)
        print(json.dumps(graph, indent=2, allow_nan=False))
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Could not build graph: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
