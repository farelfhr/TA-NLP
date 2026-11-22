"""Ground supplied claim hypotheses in exact, affirmative document assertions."""

import re
import unicodedata
from collections.abc import Callable, Iterator, Mapping
from dataclasses import asdict, dataclass, replace
from typing import Literal

from tcaqa.temporal.normalization import TemporalMention
from tcaqa.temporal.parser import parse_question_time

type Provenance = Literal[
    "dataset_annotation", "model_extraction", "rule_extraction", "manual_annotation"
]
type RelationMode = Literal["pointwise", "accumulate", "unknown"]
type EvidenceStatus = Literal["SUPPORTED", "UNSUPPORTED", "AMBIGUOUS", "UNKNOWN"]

_PREDICATES = {
    "P39": ("served as", "held the office of", "held the position of"),
    "P54": ("played for",),
    "P108": ("worked for", "was employed by"),
    "P166": ("won the award", "received the award"),
}
_NEGATED_PREDICATES = {
    "P39": ("did not serve as", "never served as", "did not hold the position of"),
    "P54": ("did not play for", "never played for"),
    "P108": ("did not work for", "never worked for", "was not employed by"),
    "P166": ("did not win the award", "did not receive the award"),
}
_ABBREVIATION = re.compile(r"\b(?:mr|mrs|ms|dr|prof|sr|jr|st|[a-z])\.$", re.IGNORECASE)
_ASSERTION_BREAK = re.compile(r"[;!?]|\.(?=\s|$)")
_SENTENCE_GAP = re.compile(r"(?<=[.!?])\s+")
_TIME_MARKER = re.compile(r"^(?:in|on|during|between|from)\b", re.IGNORECASE)
_HEDGED_VALUE = re.compile(
    r"\b(?:not|never|alleged(?:ly)?|possibly|perhaps|reportedly|purportedly|or)\b",
    re.IGNORECASE,
)
_COMPOUND_VALUE = re.compile(
    r"\b(?:and|but|while|when|although|though|who|whom|which|where|because|"
    r"said|stated|claimed|formerly|later|previously|also|except|instead|if|"
    r"in|on|at|from|during|since|until|before|after|between|around|near|with)\b",
    re.IGNORECASE,
)
_INDEFINITE_VALUE = re.compile(
    r"^(?:no\b|nobody$|nothing$|none$|someone$|somebody$|unknown$|a$|an$|the$)",
    re.IGNORECASE,
)
_WORD = r"[^\W_]+(?:[-'’][^\W_]+)*"
_VALUE = re.compile(rf"{_WORD}(?:\s+{_WORD})*")


def _text(value: object, name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} must be a nonblank string")
    return value


def text_key(text: str) -> str:
    return " ".join(unicodedata.normalize("NFC", text).casefold().split())


@dataclass(frozen=True)
class Document:
    document_id: str
    text: str
    paragraphs: tuple[Mapping[str, object], ...] = ()

    def __post_init__(self) -> None:
        _text(self.document_id, "document_id")
        _text(self.text, "document text")
        if not all(isinstance(item, Mapping) for item in self.paragraphs):
            raise ValueError("document paragraphs must be objects")


@dataclass(frozen=True)
class EvidenceSpan:
    document_id: str
    paragraph_id: str | int | None
    start_char: int
    end_char: int
    text: str

    def __post_init__(self) -> None:
        _text(self.document_id, "span document_id")
        _text(self.text, "span text")
        if self.paragraph_id is not None and type(self.paragraph_id) not in (str, int):
            raise ValueError("span paragraph_id must be a string, integer or null")
        if any(type(x) is not int or x < 0 for x in (self.start_char, self.end_char)):
            raise ValueError("span offsets must be nonnegative integers")


@dataclass(frozen=True)
class EvidenceClaim:
    evidence_id: str
    subject: str
    relation: str
    object: str
    span: EvidenceSpan
    object_id: str | None = None
    provenance: Provenance = "manual_annotation"
    relation_mode: RelationMode = "unknown"
    source_example_id: str | None = None

    def __post_init__(self) -> None:
        for field in ("evidence_id", "subject", "relation", "object"):
            _text(getattr(self, field), field)
        if not isinstance(self.span, EvidenceSpan):
            raise ValueError("claim span must be an EvidenceSpan")
        for field in ("object_id", "source_example_id"):
            if (value := getattr(self, field)) is not None:
                _text(value, field)
        if self.provenance not in (
            "dataset_annotation",
            "model_extraction",
            "rule_extraction",
            "manual_annotation",
        ):
            raise ValueError("unknown evidence provenance")
        if self.relation_mode not in ("pointwise", "accumulate", "unknown"):
            raise ValueError("unknown source relation mode")


@dataclass(frozen=True)
class TemporalEvidenceRecord:
    claim: EvidenceClaim
    valid_time: TemporalMention
    evidence_spans: tuple[EvidenceSpan, ...]

    def to_dict(self) -> dict:
        claim = self.claim
        return {
            "evidence_id": claim.evidence_id,
            "subject": claim.subject,
            "relation": claim.relation,
            "object": claim.object,
            "valid_time": self.valid_time.interval.to_dict(),
            "evidence_spans": [asdict(span) for span in self.evidence_spans],
            "provenance": claim.provenance,
            "source_example_id": claim.source_example_id,
            "relation_mode": claim.relation_mode,
        }


@dataclass(frozen=True)
class EvidenceCheck:
    record: TemporalEvidenceRecord
    status: EvidenceStatus
    reason_code: str
    explanation: str


def _paragraph_contains(document: Document, span: EvidenceSpan) -> bool:
    if span.paragraph_id is None:
        return True
    paragraphs = [
        row
        for row in document.paragraphs
        if type(row.get("paragraph_id")) is type(span.paragraph_id)
        and row["paragraph_id"] == span.paragraph_id
    ]
    if len(paragraphs) != 1:
        return False
    row = paragraphs[0]
    first, last, text = (row.get(key) for key in ("start_char", "end_char", "text"))
    if first is None and last is None and isinstance(text, str) and text:
        first = document.text.find(text)
        if first < 0 or document.text.find(text, first + 1) != -1:
            return False
        last = first + len(text)
    return (
        type(first) is int
        and type(last) is int
        and 0 <= first <= span.start_char < span.end_char <= last <= len(document.text)
        and (text is None or text == document.text[first:last])
    )


def _complete_assertion(document: Document, span: EvidenceSpan) -> bool:
    if (
        span.start_char
        and not document.text[span.start_char - 1].isspace()
        and not span.text[0].isspace()
    ):
        return False
    previous = document.text[: span.start_char].rstrip()
    following = document.text[span.end_char :]
    if previous and (previous[-1] not in ".!?" or _ABBREVIATION.search(previous)):
        return False
    if span.text.rstrip().endswith("."):
        return not following or following[0].isspace()
    suffix = following.lstrip()
    return not suffix or (
        suffix.startswith(".") and (len(suffix) == 1 or suffix[1].isspace())
    )


def _literal_words(text: str) -> str:
    return r"\s+".join(re.escape(word) for word in text.split())


def _statement_prefix(statement: str, time: TemporalMention) -> str | None:
    if time.start_char is None:
        prefix = statement.rstrip().removesuffix(".")
    else:
        if statement[time.end_char :].strip() not in ("", "."):
            return None
        prefix = statement[: time.start_char]
    if (
        _ASSERTION_BREAK.search(prefix)
        or time.reason_code == "MULTIPLE_TEMPORAL_EXPRESSIONS"
    ):
        return None
    return prefix


def _object_span(claim: EvidenceClaim, time: TemporalMention) -> EvidenceSpan | None:
    prefix = _statement_prefix(claim.span.text, time)
    if prefix is None or _HEDGED_VALUE.search(claim.object):
        return None
    for predicate in _PREDICATES.get(claim.relation.strip().upper(), ()):
        pattern = (
            rf"\s*{_literal_words(claim.subject)}\s+{_literal_words(predicate)}\s+"
            rf"(?:an?\s+|the\s+)?(?P<value>{_literal_words(claim.object)})\s*"
        )
        match = re.fullmatch(pattern, prefix, flags=re.IGNORECASE)
        if match:
            start, end = match.span("value")
            return EvidenceSpan(
                claim.span.document_id,
                claim.span.paragraph_id,
                claim.span.start_char + start,
                claim.span.start_char + end,
                match["value"],
            )
    return None


def _sentences(text: str) -> Iterator[tuple[int, int]]:
    first = 0
    for gap in _SENTENCE_GAP.finditer(text):
        yield first, gap.start()
        first = gap.end()
    yield first, len(text)


def extract_literal_claims(
    document: Document,
    *,
    subject: str,
    relation: str,
    segment_observer: Callable[[int, int], None] | None = None,
) -> tuple[list[EvidenceClaim], list[EvidenceSpan]]:
    """Propose claims using a document with resolved paragraph offsets."""
    positive = "|".join(_literal_words(p) for p in _PREDICATES[relation])
    negative = "|".join(_literal_words(p) for p in _NEGATED_PREDICATES[relation])
    onset = re.compile(
        rf"{_literal_words(subject)}\s+(?:(?P<positive>{positive})|{negative})\b",
        re.IGNORECASE,
    )
    claims: list[EvidenceClaim] = []
    unresolved: list[EvidenceSpan] = []
    for first, stop in _sentences(document.text):
        if segment_observer is not None:
            segment_observer(first, stop)
        sentence = document.text[first:stop]
        statement = sentence.strip()
        match = onset.match(statement)
        if match is None:
            continue
        start = first + len(sentence) - len(sentence.lstrip())
        stop = start + len(statement)
        overlapping = [
            item
            for item in document.paragraphs
            if item["start_char"] < stop and start < item["end_char"]
        ]
        paragraph_id = next(
            (
                item["paragraph_id"]
                for item in overlapping
                if item["start_char"] <= start and stop <= item["end_char"]
            ),
            None,
        )
        span = EvidenceSpan(document.document_id, paragraph_id, start, stop, statement)
        time = parse_question_time(statement)
        prefix = _statement_prefix(statement, time)
        value = prefix[match.end() :].strip() if prefix is not None else ""
        if relation == "P39":
            value = re.sub(r"^(?:an?|the)\s+", "", value, flags=re.IGNORECASE)
        if (
            not match["positive"]
            or not _complete_assertion(document, span)
            or (overlapping and paragraph_id is None)
            or time.reason_code == "NEGATED_TEMPORAL_EXPRESSION"
            or _VALUE.fullmatch(value) is None
            or _COMPOUND_VALUE.search(value)
            or _HEDGED_VALUE.search(value)
            or _INDEFINITE_VALUE.search(value)
        ):
            unresolved.append(span)
            continue
        claims.append(
            EvidenceClaim(
                f"assertion-{start}-{stop}",
                subject,
                relation,
                value,
                span,
                provenance="rule_extraction",
            )
        )
    return claims, unresolved


def build_evidence_record(document: Document, claim: EvidenceClaim) -> EvidenceCheck:
    """Build a candidate record and assess its provenance and literal fact linkage."""
    span = claim.span
    unknown_time = parse_question_time("")
    ungrounded = TemporalEvidenceRecord(claim, unknown_time, (span,))
    if span.document_id != document.document_id:
        return EvidenceCheck(
            ungrounded,
            "UNSUPPORTED",
            "WRONG_DOCUMENT",
            "The span names a different document.",
        )
    if not span.start_char < span.end_char <= len(document.text):
        return EvidenceCheck(
            ungrounded,
            "UNSUPPORTED",
            "INVALID_SOURCE_OFFSETS",
            "The span is outside the supplied document.",
        )
    if document.text[span.start_char : span.end_char] != span.text:
        return EvidenceCheck(
            ungrounded,
            "UNSUPPORTED",
            "SOURCE_TEXT_MISMATCH",
            "The quoted text differs from the source slice.",
        )
    if not _paragraph_contains(document, span):
        return EvidenceCheck(
            ungrounded,
            "UNSUPPORTED",
            "PARAGRAPH_MISMATCH",
            "The span cannot be located in the named paragraph.",
        )
    if not _complete_assertion(document, span):
        return EvidenceCheck(
            ungrounded,
            "AMBIGUOUS",
            "INCOMPLETE_ASSERTION",
            "The source slice does not delimit a complete assertion.",
        )
    time = parse_question_time(span.text)
    answer_span = _object_span(claim, time)
    if answer_span is None:
        return EvidenceCheck(
            ungrounded,
            "AMBIGUOUS",
            "FACT_LINK_UNVERIFIED",
            "The assertion does not establish the supplied subject, relation and object together.",
        )
    if time.interval.is_open_start or time.interval.is_open_end:
        time = replace(
            time,
            interval=replace(time.interval, normalization_status="unresolved"),
            reason_code="OPEN_EVIDENCE_SCOPE_UNRESOLVED",
        )
    elif time.interval.normalization_status == "normalized" and not _TIME_MARKER.match(
        time.interval.raw_text
    ):
        time = replace(
            time,
            interval=replace(time.interval, normalization_status="unresolved"),
            reason_code="BARE_EVIDENCE_DATE_UNRESOLVED",
        )
    if time.start_char is not None and time.end_char is not None:
        time = replace(
            time,
            start_char=span.start_char + time.start_char,
            end_char=span.start_char + time.end_char,
        )
    record = TemporalEvidenceRecord(claim, time, (span, answer_span))
    return EvidenceCheck(
        record,
        "SUPPORTED",
        "FACT_LINK_VERIFIED",
        "The exact assertion links the subject, relation and object.",
    )
