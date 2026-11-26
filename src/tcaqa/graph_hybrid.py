"""Extract MiniLM object spans from grounded temporal clauses."""

import math
import re
from collections import Counter, defaultdict
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass

from tcaqa.graph import (
    _ROLE_COORDINATION,
    _SERVED_AS,
    GroundedFact,
    _assertions,
    _timed_clause,
    _valid_object,
    assemble_graph,
)
from tcaqa.pipeline import SpanScorer
from tcaqa.temporal.normalization import TemporalMention
from tcaqa.verification.evidence import Document, EvidenceSpan


@dataclass(frozen=True)
class EntitySpan:
    start_char: int
    end_char: int
    label: str


@dataclass(frozen=True)
class _Relation:
    id: str
    label: str
    question: str
    pattern: re.Pattern[str]
    entity_types: frozenset[str]


def _relation(id_: str, label: str, question: str, cues: str, types: str) -> _Relation:
    pattern = re.compile(rf"(?:{cues})\s+(?P<object>.+)", re.IGNORECASE)
    return _Relation(id_, label, question, pattern, frozenset(types.split()))


_RELATIONS = (
    _relation(
        "P39",
        "position held",
        "Which position did {subject} hold?",
        r"(?:served as|held the (?:office|position|post) of)(?:\s+an?)?",
        "MISC ORG",
    ),
    _relation(
        "P54",
        "member of sports team",
        "Which team did {subject} play for?",
        r"played(?: football| soccer| basketball| baseball| rugby| hockey)? for|was a player for",
        "ORG",
    ),
    _relation(
        "P108",
        "employer",
        "Which employer did {subject} work for?",
        r"worked for|was employed (?:by|at)|was a staff member (?:at|of)",
        "ORG",
    ),
    _relation(
        "P69",
        "educated at",
        "Which school did {subject} attend?",
        r"studied at|was educated at|attended|enrolled at|went to",
        "ORG LOC",
    ),
)
_ROLE_COMPLEMENT = re.compile(r"\s+(?:of|for)\s+\S", re.IGNORECASE)


@dataclass(frozen=True)
class _Context:
    relation: _Relation
    spans: tuple[EvidenceSpan, ...]
    date: TemporalMention
    object_start: int
    object_end: int
    fragment_start: int = 0
    fragment_end: int | None = None

    @property
    def sentence(self) -> EvidenceSpan:
        return self.spans[0]

    @property
    def text(self) -> str:
        return self.sentence.text[self.fragment_start : self.fragment_end]

    def has_relevant_entity(self, entities: Sequence[EntitySpan]) -> bool:
        return any(
            entity.label in self.relation.entity_types
            and self.object_start
            <= entity.start_char
            < entity.end_char
            <= self.object_end
            for entity in entities
        )


def _clause_context(
    sentence: str,
    spans: tuple[EvidenceSpan, ...],
    subject_pattern: re.Pattern[str],
    *,
    fragment_end: int | None = None,
) -> _Context | None:
    timed = _timed_clause(sentence)
    if timed is None:
        return None
    clause, date = timed
    subject = subject_pattern.match(clause)
    if subject is None:
        return None
    clause_start = len(sentence) - len(clause) if date.start_char == 0 else 0
    body_offset = clause_start + subject.end()
    for relation in _RELATIONS:
        match = relation.pattern.fullmatch(clause[subject.end() :])
        if match is not None and _valid_object(relation.id, match["object"]):
            start, end = match.span("object")
            return _Context(
                relation,
                spans,
                date,
                body_offset + start,
                body_offset + end,
                fragment_end=fragment_end,
            )
    return None


def _coordinated_roles(
    sentence: str,
    spans: tuple[EvidenceSpan, ...],
    subject_pattern: re.Pattern[str],
    joints: list[re.Match[str]],
) -> list[_Context]:
    first = sentence[: joints[0].start()]
    primary = _clause_context(first, spans, subject_pattern, fragment_end=len(first))
    if primary is None or primary.relation.id != "P39" or not _SERVED_AS.search(first):
        return []
    contexts = [primary]
    ends = [joint.start() for joint in joints[1:]] + [len(sentence)]
    for joint, end in zip(joints, ends, strict=True):
        fragment = sentence[joint.end() : end]
        timed = _timed_clause(fragment)
        if timed is None:
            return []
        value, date = timed
        if not _valid_object("P39", value):
            return []
        start = len(fragment) - len(value) if date.start_char == 0 else 0
        contexts.append(
            _Context(
                primary.relation,
                spans,
                date,
                start,
                start + len(value),
                joint.end(),
                end,
            )
        )
    return contexts


def _contexts(document: Document, subject: str) -> Iterator[_Context]:
    name = r"\s+".join(re.escape(word) for word in subject.split())
    named = re.compile(rf"{name}\s+", re.IGNORECASE)
    resolved = re.compile(rf"(?:{name}|he|she)\s+", re.IGNORECASE)
    for _, spans in _assertions(document, subject, name):
        sentence = spans[0].text.rstrip(".!").rstrip()
        pattern = resolved if len(spans) > 1 else named
        joints = list(_ROLE_COORDINATION.finditer(sentence))
        if joints:
            yield from _coordinated_roles(sentence, spans, pattern, joints)
            continue
        context = _clause_context(sentence, spans, pattern)
        if context is not None:
            yield context


@dataclass(frozen=True)
class HybridGraph:
    """Use NER to prioritize contexts and MiniLM to propose supported object spans."""

    scorer: SpanScorer
    ner: Callable[[str], Sequence[EntitySpan]] | None = None
    min_margin: float = 0.0
    contexts_per_relation: int = 8
    models: dict | None = None

    def __post_init__(self) -> None:
        if not math.isfinite(self.min_margin) or self.contexts_per_relation < 1:
            raise ValueError(
                "graph inference requires a finite margin and a positive context budget"
            )

    def _ranked_contexts(
        self, document: Document, subject: str, counts: Counter[str]
    ) -> list[_Context]:
        groups: dict[str, list[tuple[bool, _Context]]] = defaultdict(list)
        for context in _contexts(document, subject):
            counts["candidate_contexts"] += 1
            prioritized = self.ner is not None and context.has_relevant_entity(
                self.ner(context.text)
            )
            counts["ner_priority_contexts"] += int(prioritized)
            groups[context.relation.id].append((prioritized, context))
        selected = [
            context
            for group in groups.values()
            for _, context in sorted(group, key=lambda item: not item[0])[
                : self.contexts_per_relation
            ]
        ]
        return sorted(
            selected,
            key=lambda context: (context.sentence.start_char, context.fragment_start),
        )

    def _facts(
        self, document: Document, subject: str, counts: Counter[str]
    ) -> Iterator[GroundedFact]:
        for context in self._ranked_contexts(document, subject, counts):
            source = context.sentence
            relation = context.relation
            result = self.scorer.score(
                relation.question.format(subject=subject), context.text
            )
            counts["scored_contexts"] += 1
            candidate = result.candidate
            margin = result.margin
            if (
                candidate is None
                or margin is None
                or not math.isfinite(margin)
                or margin <= self.min_margin
            ):
                counts["rejected_by_margin"] += 1
                continue
            start, end = candidate.start_char, candidate.end_char
            offset = source.start_char + context.fragment_start
            exact_slice = (
                start == context.object_start
                and start < end <= context.object_end
                and document.text[offset + start : offset + end] == candidate.text
            )
            complete_role = relation.id == "P39" and _ROLE_COMPLEMENT.match(
                context.text[end : context.object_end]
            )
            if not exact_slice or (end != context.object_end and not complete_role):
                counts["rejected_by_grounding"] += 1
                continue
            counts["accepted_contexts"] += 1
            value = context.text[context.object_start : context.object_end]
            yield (
                (relation.id, relation.label, value, context.date),
                context.spans,
            )

    def __call__(self, document: Document, *, subject: str) -> dict:
        subject = " ".join(subject.split())
        if not subject:
            raise ValueError("subject must be nonblank text")
        provenance = (
            "minilm_extraction" if self.ner is None else "ner_minilm_extraction"
        )
        counts: Counter[str] = Counter()
        graph = assemble_graph(
            document,
            subject,
            self._facts(document, subject, counts),
            provenance=provenance,
        )
        graph["extraction_diagnostics"] = dict(counts)
        graph["extraction_config"] = {
            "min_margin": self.min_margin,
            "contexts_per_relation": self.contexts_per_relation,
            "relations": [relation.id for relation in _RELATIONS],
            "models": self.models or {},
        }
        return graph
