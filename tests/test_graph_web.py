import json
from threading import Thread
from urllib.error import HTTPError
from urllib.request import Request, urlopen

import pytest

from tcaqa.graph_web import make_server
from tcaqa.verification.evidence import Document


@pytest.fixture
def demo_url():
    text = (
        "Mira served as archivist from 2010 to 2013. "
        "In 2016, Mira won the award Laurel."
    )
    catalogue = {
        "/wiki/Kai": (
            Document("/wiki/Kai", "Kai played for River Club from 2004 to 2008."),
            "Kai",
        )
    }
    with make_server(
        {"sample": (Document("sample", text), "Mira")}, catalogue=catalogue, port=0
    ) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            yield f"http://127.0.0.1:{server.server_port}"
        finally:
            server.shutdown()
            worker.join()


def _post(demo_url, payload):
    request = Request(
        f"{demo_url}/api/graph",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urlopen(request, timeout=3) as response:
        return json.load(response)


def test_demo_serves_browser_assets_and_real_graph_results(demo_url):
    for path, media_type in (
        ("/", "text/html"),
        ("/app.js", "text/javascript"),
        ("/styles.css", "text/css"),
    ):
        with urlopen(f"{demo_url}{path}", timeout=3) as response:
            assert response.headers.get_content_type() == media_type
            assert response.read()
    with urlopen(f"{demo_url}/api/sources", timeout=3) as response:
        [source] = json.load(response)
    graph = _post(demo_url, {"source": source["id"]})
    assert [edge["relation"] for edge in graph["edges"]] == ["P39", "P166"]
    assert graph["reported_years"] == {"e0": [2010, 2013], "e1": [2016, 2016]}
    for edge in graph["edges"]:
        for span in edge["evidence_spans"]:
            assert source["text"][span["start_char"] : span["end_char"]] == span["text"]


def test_custom_text_can_produce_empty_graph(demo_url):
    graph = _post(demo_url, {"subject": "Mira", "text": "Mira was born in 1990."})
    assert graph["edges"] == []
    assert graph["reported_years"] == {}
    assert graph["status"] == "NO_SUPPORTED_TEMPORAL_FACTS"


def test_catalogue_lists_metadata_and_can_build_any_listed_article(demo_url):
    with urlopen(f"{demo_url}/api/articles", timeout=3) as response:
        assert json.load(response) == [{"id": "/wiki/Kai", "subject": "Kai"}]
    with urlopen(f"{demo_url}/api/article?id=%2Fwiki%2FKai", timeout=3) as response:
        article = json.load(response)
        assert article["text"] == "Kai played for River Club from 2004 to 2008."
    graph = _post(demo_url, {"source": article["id"]})
    assert graph["document_id"] == "/wiki/Kai"
    assert [edge["relation"] for edge in graph["edges"]] == ["P54"]


@pytest.mark.parametrize(
    "payload", [{"source": "unknown"}, {"subject": " ", "text": ""}]
)
def test_invalid_input_returns_json_error(demo_url, payload):
    with pytest.raises(HTTPError) as error:
        _post(demo_url, payload)
    assert error.value.code == 400
    with error.value as response:
        assert json.load(response)["error"]
