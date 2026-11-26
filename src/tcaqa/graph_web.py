"""Serve the single-document graph demonstration on the loopback interface."""

import argparse
import json
import math
import sys
from collections.abc import Mapping, Sequence
from datetime import date
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.resources import files
from pathlib import Path
from urllib.parse import parse_qs

from tcaqa.data.graph_documents import read_timeqa_catalogue
from tcaqa.graph import GraphBuilder, build_graph, graph_validity_windows
from tcaqa.graph_models import add_model_options, load_graph_builder
from tcaqa.verification.evidence import Document

type DemoSource = tuple[Document, str]
_MAX_REQUEST_BYTES = 512 * 1024
_ASSETS = {
    "/": ("index.html", "text/html"),
    "/app.js": ("app.js", "text/javascript"),
    "/styles.css": ("styles.css", "text/css"),
}


def _graph_for(
    payload: object, sources: Mapping[str, DemoSource], extractor: GraphBuilder
) -> dict:
    if not isinstance(payload, dict):
        raise ValueError("Masukan harus berupa objek JSON.")
    if payload.keys() == {"source"} and isinstance(payload["source"], str):
        if payload["source"] not in sources:
            raise ValueError("Contoh artikel tidak tersedia.")
        document, subject = sources[payload["source"]]
    elif payload.keys() == {"text", "subject"} and all(
        isinstance(value, str) and value.strip() for value in payload.values()
    ):
        document = Document("teks-pengguna", payload["text"])
        subject = payload["subject"]
    else:
        raise ValueError("Isi nama subjek dan teks artikel berbahasa Inggris.")

    graph = extractor(document, subject=subject)
    reported_years = {}
    for edge in graph["edges"]:
        windows = graph_validity_windows(edge["valid_time"])
        if windows is None:
            continue
        first, stop = windows.possible.start_day, windows.possible.end_day_exclusive
        if math.isfinite(first) and math.isfinite(stop):
            reported_years[edge["id"]] = [
                date.fromordinal(int(first)).year,
                date.fromordinal(int(stop) - 1).year,
            ]
    graph["reported_years"] = reported_years
    return graph


def make_server(
    sources: Mapping[str, DemoSource],
    *,
    catalogue: Mapping[str, DemoSource] | None = None,
    port: int = 8765,
    extractor: GraphBuilder = build_graph,
) -> ThreadingHTTPServer:
    assets = files("tcaqa").joinpath("web_assets")
    pages = {
        path: (assets.joinpath(name).read_bytes(), media_type)
        for path, (name, media_type) in _ASSETS.items()
    }
    source_data = [
        {
            "id": key,
            "document_id": document.document_id,
            "subject": title,
            "text": document.text,
        }
        for key, (document, title) in sources.items()
    ]
    articles = dict(catalogue or {})
    inputs = {**articles, **sources}
    article_index = [
        {"id": key, "subject": subject}
        for key, (_, subject) in sorted(
            articles.items(), key=lambda item: (item[1][1].casefold(), item[0])
        )
    ]

    class Handler(BaseHTTPRequestHandler):
        def _send(self, status: HTTPStatus, body: bytes, media_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", f"{media_type}; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header(
                "Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'"
            )
            self.end_headers()
            self.wfile.write(body)

        def _json(self, status: HTTPStatus, data: object) -> None:
            self._send(
                status, json.dumps(data, allow_nan=False).encode(), "application/json"
            )

        def _valid_host(self) -> bool:
            port_number = self.server.server_port
            allowed = (f"127.0.0.1:{port_number}", f"localhost:{port_number}")
            if self.headers.get("Host") in allowed:
                return True
            self._json(HTTPStatus.BAD_REQUEST, {"error": "Gunakan alamat demo lokal."})
            return False

        def do_GET(self) -> None:
            if not self._valid_host():
                return
            if self.path == "/api/sources":
                self._json(HTTPStatus.OK, source_data)
            elif self.path == "/api/articles":
                self._json(HTTPStatus.OK, article_index)
            elif self.path.startswith("/api/article?"):
                ids = parse_qs(self.path.partition("?")[2]).get("id", [])
                if len(ids) != 1 or ids[0] not in articles:
                    self._json(
                        HTTPStatus.NOT_FOUND, {"error": "Artikel tidak ditemukan."}
                    )
                    return
                document, subject = articles[ids[0]]
                self._json(
                    HTTPStatus.OK,
                    {
                        "id": document.document_id,
                        "subject": subject,
                        "text": document.text,
                    },
                )
            elif self.path in pages:
                body, media_type = pages[self.path]
                self._send(HTTPStatus.OK, body, media_type)
            else:
                self._json(HTTPStatus.NOT_FOUND, {"error": "Halaman tidak ditemukan."})

        def do_POST(self) -> None:
            if not self._valid_host():
                return
            if self.path != "/api/graph":
                self._json(HTTPStatus.NOT_FOUND, {"error": "Halaman tidak ditemukan."})
                return
            if self.headers.get_content_type() != "application/json":
                self._json(
                    HTTPStatus.UNSUPPORTED_MEDIA_TYPE, {"error": "Kirim masukan JSON."}
                )
                return
            try:
                length = int(self.headers.get("Content-Length", "0"))
                if not 0 < length <= _MAX_REQUEST_BYTES:
                    raise ValueError("Ukuran masukan harus antara 1 byte dan 512 KiB.")
                request = json.loads(self.rfile.read(length))
                graph = _graph_for(request, inputs, extractor)
            except (ValueError, RecursionError) as error:
                self._json(HTTPStatus.BAD_REQUEST, {"error": str(error)})
                return
            except RuntimeError as error:
                self.log_error("Graph inference failed: %s", error)
                self._json(
                    HTTPStatus.INTERNAL_SERVER_ERROR,
                    {"error": "Ekstraksi graf gagal dijalankan."},
                )
                return
            self._json(HTTPStatus.OK, graph)

    return ThreadingHTTPServer(("127.0.0.1", port), Handler)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument(
        "--timeqa-annotations",
        type=Path,
        help="Optional local TimeQA Dev annotation file for the Richard Court example.",
    )
    add_model_options(parser)
    args = parser.parse_args(argv)
    if not 0 <= args.port <= 65535:
        parser.error("--port must be between 0 and 65535")

    sources = {}
    raw = Path("data/raw")
    default_files = [
        raw / f"timeqa-annotated-{split}.json" for split in ("train", "dev", "test")
    ]
    sample = Path("examples/temporal-qa.txt")
    try:
        paths = [path for path in default_files if path.is_file()]
        if args.timeqa_annotations is not None:
            paths = [path for path in paths if path != default_files[1]]
            paths.append(args.timeqa_annotations)
        catalogue = read_timeqa_catalogue(paths)
        if "/wiki/Richard_Court" in catalogue:
            sources["timeqa"] = catalogue["/wiki/Richard_Court"]
        if sample.is_file():
            sources["sample"] = (
                Document(sample.name, sample.read_text(encoding="utf-8")),
                "Mira",
            )
        extractor = load_graph_builder(args)
        with make_server(
            sources, catalogue=catalogue, port=args.port, extractor=extractor
        ) as server:
            print(
                f"Demo graf tersedia di http://127.0.0.1:{server.server_port}/ ({len(catalogue)} artikel TimeQA)",
                flush=True,
            )
            server.serve_forever()
    except KeyboardInterrupt:
        return 0
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Gagal membuka demo graf: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
