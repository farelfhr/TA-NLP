import json
import re

from tcaqa.baseline.scoring import EvidenceScore, SpanCandidate
from tcaqa.graph import build_graph
from tcaqa.graph_evaluation import evaluate_dev
from tcaqa.graph_hybrid import EntitySpan, HybridGraph
from tcaqa.verification.evidence import Document


class Scorer:
    def __init__(self):
        self.calls = []

    def score(self, question, context):
        self.calls.append((question, context))
        for answer in (
            "River Club",
            "Coastal FC",
            "Cedar University",
            "archivist",
            "curator",
        ):
            found = re.search(re.escape(answer), context)
            if found:
                return EvidenceScore(SpanCandidate(*found.span(), answer, 3.0), 0.0, 1)
        return EvidenceScore(None, 0.0, 1)


def test_hybrid_emits_multiple_dated_objects_with_exact_source_spans():
    text = (
        "Mira played football for River Club from 2010 to 2013.\n"
        "From May 2014 to 2018, Mira played football for Coastal FC. "
        "Mira held the post of archivist in 2020."
    )
    document = Document("article", text)
    scorer = Scorer()
    graph = HybridGraph(scorer)(document, subject="Mira")
    assert graph["provenance"] == "minilm_extraction"
    assert build_graph(document, subject="Mira")["edges"] == []
    assert [edge["relation"] for edge in graph["edges"]] == ["P54", "P54", "P39"]
    assert [node["label"] for node in graph["nodes"]] == [
        "Mira",
        "River Club",
        "Coastal FC",
        "archivist",
    ]
    assert [edge["valid_time"]["start"] for edge in graph["edges"]] == [
        "2010",
        "2014-05",
        "2020",
    ]
    for edge in graph["edges"]:
        for span in edge["evidence_spans"]:
            assert text[span["start_char"] : span["end_char"]] == span["text"]
    assert [question for question, _ in scorer.calls].count(
        "Which team did Mira play for?"
    ) == 2


def test_ner_prioritizes_a_window_without_excluding_unlabeled_roles():
    document = Document(
        "article",
        "Mira played football for River Club from 2010 to 2013. "
        "Mira played football for Coastal FC from 2014 to 2018. "
        "Mira held the post of archivist in 2020.",
    )

    def ner(context):
        if "Coastal FC" in context:
            start = context.index("Coastal FC")
            return [EntitySpan(start, start + len("Coastal FC"), "ORG")]
        return []

    scorer = Scorer()
    graph = HybridGraph(scorer, ner=ner, contexts_per_relation=1)(
        document, subject="Mira"
    )
    assert graph["provenance"] == "ner_minilm_extraction"
    assert [node["label"] for node in graph["nodes"]] == [
        "Mira",
        "Coastal FC",
        "archivist",
    ]
    assert len(scorer.calls) == 2
    assert graph["extraction_diagnostics"] == {
        "candidate_contexts": 3,
        "ner_priority_contexts": 1,
        "scored_contexts": 2,
        "accepted_contexts": 2,
    }


def test_applies_the_subject_to_each_coordinated_role_and_its_own_dates():
    lead = "Mira Cole is a former politician."
    statement = (
        "She served as archivist from 2010 to 2013 and as curator from 2015 to 2018."
    )
    graph = HybridGraph(Scorer())(
        Document("article", f"{lead} {statement}"), subject="Mira Cole"
    )
    assert [node["label"] for node in graph["nodes"]] == [
        "Mira Cole",
        "archivist",
        "curator",
    ]
    assert [edge["valid_time"]["start"] for edge in graph["edges"]] == ["2010", "2015"]
    for edge in graph["edges"]:
        assert [span["text"] for span in edge["evidence_spans"]] == [statement, lead]


def test_ambiguous_claims_and_misaligned_model_candidates_are_rejected():
    class BadScorer(Scorer):
        def score(self, question, context):
            self.calls.append((question, context))
            return EvidenceScore(SpanCandidate(0, 4, "Mira", 3.0), 0.0, 1)

    scorer = BadScorer()
    text = (
        "Mira did not play for River Club from 2010 to 2013. "
        "Mira played for River Club from 2010 to 2013 and in 2015. "
        "Mira played for River Club, which moved from 2010 to 2013. "
        "Mira played for Coastal FC from 2014 to 2018."
    )
    graph = HybridGraph(scorer)(Document("article", text), subject="Mira")
    assert graph["status"] == "NO_SUPPORTED_TEMPORAL_FACTS"
    assert len(scorer.calls) == 1


def test_keeps_the_complete_cited_role_when_minilm_selects_its_head():
    class RoleScorer(Scorer):
        def score(self, question, context):
            role = "archivist"
            start = context.index(role)
            return EvidenceScore(
                SpanCandidate(start, start + len(role), role, 3.0), 0.0, 1
            )

    text = "Mira held the post of archivist of the Northern District from 2010 to 2013."
    graph = HybridGraph(RoleScorer())(Document("article", text), subject="Mira")
    assert graph["nodes"][1]["label"] == "archivist of the Northern District"
    assert graph["edges"][0]["evidence_spans"][0]["text"] == text


def test_dev_records_extractor_configuration_and_uses_article_text(tmp_path):
    text = "Mira played football for River Club from 2010 to 2013."
    start = text.index("River Club")
    path = tmp_path / "annotated_dev.json"
    path.write_text(
        json.dumps(
            [
                {
                    "index": "/wiki/Mira#P54",
                    "type": "P54",
                    "link": "/wiki/Mira",
                    "paras": ["Mira", text],
                    "questions": [
                        [
                            ["2010", "2013"],
                            [
                                {
                                    "para": 1,
                                    "from": start,
                                    "end": start + 10,
                                    "answer": "River Club",
                                }
                            ],
                        ]
                    ],
                }
            ]
        ),
        encoding="utf-8",
    )
    scorer = Scorer()
    report = evaluate_dev(path, extractor=HybridGraph(scorer, contexts_per_relation=3))
    assert report["extractor"] == "minilm_extraction"
    assert report["extraction_config"]["contexts_per_relation"] == 3
    assert report["exact_temporal_facts"]["matched"] == 1
    assert scorer.calls == [("Which team did Mira play for?", text)]
