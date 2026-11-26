"""Build a temporal graph for the named subject of one English document."""

import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import asdict
from typing import Protocol

from tcaqa.temporal.intervals import ValidityWindows, validity_windows
from tcaqa.temporal.normalization import TemporalMention
from tcaqa.temporal.parser import extract_temporal_expressions, parse_question_time
from tcaqa.verification.evidence import Document, EvidenceSpan, text_key

_RELATIONS = (
    (
        "P39",
        "position held",
        r"(?:served as|held the (?:office|position) of)(?:\s+an?)?",
    ),
    ("P54", "member of sports team", r"played for"),
    ("P108", "employer", r"worked for|was employed by"),
    ("P69", "educated at", r"studied at|was educated at|attended"),
    ("P166", "award received", r"(?:won|received) (?:an?|the) award"),
)
_SENTENCE_GAP = re.compile(r"(?<=[.!?])\s+|\r?\n")
_TIME_MARKER = re.compile(r"(?:in|on|from|between|during)\s", re.IGNORECASE)
_PRONOUN = re.compile(r"(?:he|she)(?=\s)", re.IGNORECASE)
_ROLE_COORDINATION = re.compile(r"\s+and\s+as\s+", re.IGNORECASE)
_SERVED_AS = re.compile(r"\bserved\s+as\b", re.IGNORECASE)
_WORD = r"[^\W_]+(?:[-'’][^\W_]+)*"
_OBJECT = re.compile(rf"{_WORD}(?:\s+(?:{_WORD}|\(\s*{_WORD}\s*\)))*")
_AMBIGUOUS_OBJECT = re.compile(
    r"\b(?:and|or|but|while|when|who|whom|which|where|because|if|except|"
    r"alleged(?:ly)?|reportedly|possibly|perhaps|not|never|"
    r"in|on|from|during|between|until|since|after|before|around)\b",
    re.IGNORECASE,
)
_SCHOOL = re.compile(
    r"\b(?:school|college|university|academy|institute|conservatory|polytechnic)\b",
    re.IGNORECASE,
)
_BIOGRAPHICAL_ROLE = r"(?:politician|diplomat|lawyer|scientist|footballer|athlete)"
type RelationPatterns = list[tuple[str, str, re.Pattern[str]]]
type Fact = tuple[str, str, str, TemporalMention]
type GroundedFact = tuple[Fact, tuple[EvidenceSpan, ...]]


class GraphBuilder(Protocol):
    def __call__(self, document: Document, *, subject: str) -> dict: ...


def graph_validity_windows(interval: Mapping[str, object]) -> ValidityWindows | None:
    """Recover mixed endpoint precision from the same serialized source expression."""
    windows = validity_windows(interval)
    raw = interval.get("raw_text")
    if (
        windows is None
        and interval.get("granularity") == "unknown"
        and isinstance(raw, str)
    ):
        mention = parse_question_time(raw)
        if mention.interval.to_dict() == interval:
            windows = validity_windows(mention)
    return windows


def _sentences(document: Document) -> Iterator[tuple[int, int, str | int | None]]:
    paragraphs = document.paragraphs or (
        {"start_char": 0, "end_char": len(document.text), "paragraph_id": None},
    )
    for paragraph in paragraphs:
        start, stop = paragraph["start_char"], paragraph["end_char"]
        paragraph_id = paragraph["paragraph_id"]
        text = document.text[start:stop]
        first = 0
        for gap in _SENTENCE_GAP.finditer(text):
            yield start + first, start + gap.start(), paragraph_id
            first = gap.end()
        yield start + first, stop, paragraph_id


def _timed_clause(sentence: str) -> tuple[str, TemporalMention] | None:
    mentions = extract_temporal_expressions(sentence)
    if len(mentions) != 1:
        return None
    mention = mentions[0]
    start, end = mention.start_char, mention.end_char
    assert start is not None and end is not None
    interval = mention.interval
    if (
        not _TIME_MARKER.match(interval.raw_text)
        or interval.normalization_status != "normalized"
        or interval.start is None
        or interval.end is None
    ):
        return None
    if start == 0:
        tail = sentence[end:]
        clause = tail.lstrip(" ,\t")
        if len(tail) == len(clause):
            return None
        return clause, mention
    if end == len(sentence) and sentence[start - 1].isspace():
        return sentence[:start].rstrip().removesuffix(",").rstrip(), mention
    return None


def _valid_object(relation: str, value: str) -> bool:
    return (
        _OBJECT.fullmatch(value) is not None
        and not _AMBIGUOUS_OBJECT.search(value)
        and (relation != "P69" or _SCHOOL.search(value) is not None)
    )


def _match_clause(sentence: str, patterns: RelationPatterns) -> Fact | None:
    timed = _timed_clause(sentence)
    if timed is None:
        return None
    clause, mention = timed
    for relation, label, pattern in patterns:
        match = pattern.fullmatch(clause)
        if match is None:
            continue
        value = match["object"]
        if _valid_object(relation, value) and (
            relation != "P166" or mention.interval.operator == "point"
        ):
            return relation, label, value, mention
    return None


def _sentence_facts(
    sentence: str, subject: str, patterns: RelationPatterns
) -> list[Fact]:
    first, *roles = _ROLE_COORDINATION.split(sentence)
    fact = _match_clause(first, patterns)
    if fact is None:
        return []
    facts = [fact]
    if roles and (fact[0] != "P39" or not _SERVED_AS.search(first)):
        return []
    for role in roles:
        continued = _match_clause(f"{subject} served as {role}", patterns)
        if continued is None:
            return []
        facts.append(continued)
    return facts


def _assertions(
    document: Document, subject: str, name: str
) -> Iterator[tuple[str, tuple[EvidenceSpan, ...]]]:
    words = [re.escape(word) for word in subject.split()]
    lead_name = name
    if len(words) == 2:
        lead_name = rf"(?i:{words[0]})(?:\s+[A-Z][^\W\d_]+){{0,3}}\s+(?i:{words[1]})"
    else:
        lead_name = rf"(?i:{lead_name})"
    # Limit pronoun resolution to a direct biographical introduction.
    lead = re.compile(
        rf"{lead_name}(?:\s*\([^()]*\d[^()]*\))?\s+(?:is|was)\s+an?\s+"
        r"(?:(?:former|retired|professional)\s+)?(?:[A-Z][a-z-]*\s+)?"
        rf"{_BIOGRAPHICAL_ROLE}(?:\s+and\s+{_BIOGRAPHICAL_ROLE})?\s*\."
    )
    previous = None
    for first, stop, paragraph_id in _sentences(document):
        span_text = document.text[first:stop]
        original = span_text.strip()
        if not original:
            continue
        start = first + len(span_text) - len(span_text.lstrip())
        current = EvidenceSpan(
            document.document_id, paragraph_id, start, start + len(original), original
        )
        antecedent, previous = previous, current
        if original.endswith("?"):
            continue
        sentence = original.rstrip(".!").rstrip()
        if _PRONOUN.match(sentence):
            if (
                antecedent is None
                or antecedent.paragraph_id != paragraph_id
                or "\n" in document.text[antecedent.end_char : start]
                or not lead.fullmatch(antecedent.text)
            ):
                continue
            yield (
                _PRONOUN.sub(lambda _: subject, sentence, count=1),
                (current, antecedent),
            )
        else:
            yield sentence, (current,)


def build_graph(document: Document, *, subject: str) -> dict:
    """Extract explicit temporal assertions and preserve their exact source slices."""
    subject = " ".join(subject.split())
    if not subject:
        raise ValueError("subject must be nonblank text")
    name = r"\s+".join(re.escape(word) for word in subject.split())
    patterns: RelationPatterns = [
        (
            relation,
            label,
            re.compile(
                rf"{name}\s+(?:{predicates})\s+(?P<object>.+)",
                re.IGNORECASE,
            ),
        )
        for relation, label, predicates in _RELATIONS
    ]
    facts = (
        (fact, spans)
        for sentence, spans in _assertions(document, subject, name)
        for fact in _sentence_facts(sentence, subject, patterns)
    )
    return assemble_graph(document, subject, facts, provenance="rule_extraction")


def assemble_graph(
    document: Document, subject: str, facts: Iterable[GroundedFact], *, provenance: str
) -> dict:
    """Serialize grounded facts with document-local nodes and edges."""
    nodes = []
    targets = {}
    edges = {}
    for (relation, label, value, mention), spans in facts:
        interval = mention.interval
        kind = "validity"
        if interval.start == interval.end and interval.operator != "range":
            kind = "event" if relation == "P166" else "observation"
        object_key = (relation, text_key(value))
        if not nodes:
            nodes.append({"id": "n0", "label": subject})
        if object_key not in targets:
            targets[object_key] = f"n{len(nodes)}"
            nodes.append({"id": targets[object_key], "label": value})
        target = targets[object_key]
        key = (
            target,
            kind,
            interval.operator,
            interval.start,
            interval.end,
            interval.start_inclusive,
            interval.end_inclusive,
        )
        edge = edges.get(key)
        if edge is None:
            edge = {
                "id": f"e{len(edges)}",
                "source": "n0",
                "target": target,
                "relation": relation,
                "relation_label": label,
                "temporal_kind": kind,
                "valid_time": interval.to_dict(),
                "evidence_spans": [],
            }
            edges[key] = edge
        for span in map(asdict, spans):
            if span not in edge["evidence_spans"]:
                edge["evidence_spans"].append(span)
    return {
        "schema_version": 1,
        "document_id": document.document_id,
        "provenance": provenance,
        "subject": subject,
        "status": "BUILT" if edges else "NO_SUPPORTED_TEMPORAL_FACTS",
        "nodes": nodes,
        "edges": list(edges.values()),
    }
