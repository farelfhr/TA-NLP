import json
from pathlib import Path

import pytest

from tcaqa.graph import build_graph
from tcaqa.graph_cli import main
from tcaqa.verification.evidence import Document


def test_graph_preserves_distinct_periods_events_and_source_offsets():
    text = (
        "Míra Cole served as an archivist from 2010 to 2013.\r\n"
        "From May 2015 to June 2018, Míra Cole served as a curator. "
        "In 2016, Míra Cole won the award Laurel. "
        "Míra Cole served as an archivist from 2020 to 2022."
    )
    document = Document("biography", text)
    graph = build_graph(document, subject="Míra Cole")

    assert graph == build_graph(document, subject="Míra Cole")
    labels = {node["id"]: node["label"] for node in graph["nodes"]}
    edges = graph["edges"]
    assert [
        (
            labels[edge["target"]],
            edge["relation"],
            edge["temporal_kind"],
            edge["valid_time"]["start"],
            edge["valid_time"]["end"],
        )
        for edge in edges
    ] == [
        ("archivist", "P39", "validity", "2010", "2013"),
        ("curator", "P39", "validity", "2015-05", "2018-06"),
        ("Laurel", "P166", "event", "2016", "2016"),
        ("archivist", "P39", "validity", "2020", "2022"),
    ]
    assert edges[0]["target"] == edges[3]["target"]
    assert len({edge["id"] for edge in edges}) == 4
    for edge in edges:
        assert labels[edge["source"]] == "Míra Cole"
        for span in edge["evidence_spans"]:
            assert span["document_id"] == "biography"
            assert text[span["start_char"] : span["end_char"]] == span["text"]


def test_time_is_temporal_only_when_linked_to_the_assertion():
    text = (
        "Mira did not serve as archivist in 2011. "
        "In 2012, Lee served as archivist. "
        "Mira served as archivist in 2013 and in 2014. "
        "Mira served as archivist from 2015. "
        "Mira served as archivist in 2016? "
        "Mira served as archivist in 2017."
    )
    (edge,) = build_graph(Document("doc", text), subject="Mira")["edges"]
    assert edge["temporal_kind"] == "observation"
    assert edge["valid_time"]["start"] == "2017"


def test_links_coordinated_roles_to_the_immediately_named_subject():
    lead = "Mira Jane Cole (born 1990) is a former Canadian politician and diplomat."
    roles = (
        "She served as councillor from 2011 to 2014 "
        "and as ambassador from 2015 to 2018."
    )
    text = f"{lead} {roles} Lee Jones retired. She served as chair from 2020 to 2022."
    graph = build_graph(Document("doc", text), subject="Mira Cole")

    assert [node["label"] for node in graph["nodes"]] == [
        "Mira Cole",
        "councillor",
        "ambassador",
    ]
    assert [edge["valid_time"]["start"] for edge in graph["edges"]] == ["2011", "2015"]
    for edge in graph["edges"]:
        assert [span["text"] for span in edge["evidence_spans"]] == [roles, lead]


def test_pronoun_does_not_cross_paragraphs_or_inherit_missing_time():
    lead = "Mira Cole is a diplomat."
    roles = "She served as councillor from 2011 to 2014 and as ambassador."
    separate = f"{lead}\n{roles}"
    same = f"{lead} {roles}"
    for text in (separate, same):
        assert build_graph(Document("doc", text), subject="Mira Cole")["edges"] == []


def test_pronoun_in_a_sentence_with_an_ambiguous_antecedent_is_skipped():
    text = "Mira Cole is a colleague of the new director. She served as chair in 2012."
    assert build_graph(Document("doc", text), subject="Mira Cole")["edges"] == []


@pytest.mark.parametrize(
    ("assertion", "relation"),
    [
        ("Mira played for River Club from 2001 to 2005.", "P54"),
        ("Mira worked for River Trust from 2001 to 2005.", "P108"),
        ("Mira studied at River College from 2001 to 2005.", "P69"),
    ],
)
def test_relation_patterns(assertion, relation):
    (edge,) = build_graph(Document("doc", assertion), subject="Mira")["edges"]
    assert edge["relation"] == relation


def test_cli_builds_from_timeqa_text_and_ignores_annotations(tmp_path, capsys):
    path = tmp_path / "annotated_dev.json"
    path.write_text(
        json.dumps(
            [
                {
                    "link": "/wiki/Mira",
                    "paras": ["Mira", "Mira served as archivist from 2010 to 2013 ."],
                    "type": "P54",
                    "questions": [["2099", "2100"], [{"answer": "Invented"}]],
                }
            ]
        ),
        encoding="utf-8",
    )
    assert main(["--timeqa-annotations", str(path), "--document-id", "/wiki/Mira"]) == 0
    graph = json.loads(capsys.readouterr().out)
    assert graph["document_id"] == "/wiki/Mira"
    (edge,) = graph["edges"]
    assert edge["relation"] == "P39"
    assert edge["valid_time"]["start"] == "2010"
    assert edge["evidence_spans"][0]["paragraph_id"] == 1
    assert edge["evidence_spans"][0]["start_char"] == len("Mira ")
    assert "Invented" not in json.dumps(graph)


def test_empty_output_is_an_explicit_result(tmp_path: Path, capsys):
    path = tmp_path / "document.txt"
    path.write_text("Mira was born in 1990.", encoding="utf-8")
    assert main(["--document", str(path), "--subject", "Mira"]) == 0
    graph = json.loads(capsys.readouterr().out)
    assert graph["nodes"] == graph["edges"] == []
    assert graph["status"] == "NO_SUPPORTED_TEMPORAL_FACTS"
