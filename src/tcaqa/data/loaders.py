"""Read the TimeQA serializations without extracting archive members."""

import gzip
import json
import zlib
from collections.abc import Iterator
from dataclasses import dataclass
from typing import BinaryIO, Literal, NoReturn
from zipfile import BadZipFile, ZipFile

type SourceFormat = Literal["jsonl", "gzip_jsonl", "json_array", "json_object"]


class SourceError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class SourceRow:
    index: int | None
    value: object = None
    error: SourceError | None = None


def _reject_constant(token: str) -> NoReturn:
    raise ValueError(f"invalid JSON constant {token}")


def decode_json(payload: bytes) -> object:
    try:
        return json.loads(payload.decode("utf-8"), parse_constant=_reject_constant)
    except (ValueError, RecursionError) as error:
        raise SourceError("invalid_json", str(error)) from error


def read_json_lines(stream: BinaryIO) -> Iterator[SourceRow]:
    for index, line in enumerate(stream):
        try:
            value = decode_json(line)
        except SourceError as error:
            yield SourceRow(index, error=error)
        else:
            yield SourceRow(index, value)


def read_gzip_json_lines(stream: BinaryIO) -> Iterator[SourceRow]:
    with gzip.GzipFile(fileobj=stream) as decompressed:
        yield from read_json_lines(decompressed)


def read_json_array(stream: BinaryIO) -> Iterator[SourceRow]:
    records = decode_json(stream.read())
    if not isinstance(records, list):
        raise SourceError("invalid_json_shape", "expected an annotation JSON array")
    for index, value in enumerate(records):
        yield SourceRow(index, value)


def read_member(
    archive: ZipFile, name: str, format: SourceFormat, member_count: int
) -> Iterator[SourceRow]:
    if member_count != 1:
        code = "missing_source" if not member_count else "duplicate_source"
        yield SourceRow(
            None, error=SourceError(code, f"expected one ZIP member named {name}")
        )
        return

    try:
        with archive.open(name) as stream:
            if format == "json_array":
                yield from read_json_array(stream)
            elif format == "gzip_jsonl":
                yield from read_gzip_json_lines(stream)
            elif format == "jsonl":
                yield from read_json_lines(stream)
            else:
                yield SourceRow(0, decode_json(stream.read()))
    except SourceError as error:
        yield SourceRow(None, error=error)
    except (OSError, EOFError, BadZipFile, zlib.error, RuntimeError) as error:
        yield SourceRow(None, error=SourceError("unreadable_source", str(error)))
