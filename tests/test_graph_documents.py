import json

import pytest

from tcaqa.data.graph_documents import read_timeqa_catalogue


def test_catalogue_deduplicates_page_ids_across_splits(tmp_path):
    article = {
        "link": "/wiki/Mira",
        "paras": ["Mira (diplomat)", "Mira was a diplomat."],
    }
    first, second = (tmp_path / name for name in ("train.json", "dev.json"))
    first.write_text(json.dumps([article]), encoding="utf-8")
    second.write_text(
        json.dumps(
            [article, {"link": "/wiki/Kai", "paras": ["Kai", "Kai played sports."]}]
        ),
        encoding="utf-8",
    )
    catalogue = read_timeqa_catalogue((first, second))
    assert set(catalogue) == {"/wiki/Mira", "/wiki/Kai"}
    document, subject = catalogue["/wiki/Mira"]
    assert subject == "Mira"
    assert document.text == "Mira (diplomat) Mira was a diplomat."
    paragraph = document.paragraphs[1]
    assert (
        document.text[paragraph["start_char"] : paragraph["end_char"]]
        == "Mira was a diplomat."
    )


def test_catalogue_reports_conflicting_text_for_one_id(tmp_path):
    source = tmp_path / "sample.json"
    source.write_text(
        json.dumps(
            [
                {"link": "/wiki/Mira", "paras": ["Mira", "A"]},
                {"link": "/wiki/Mira", "paras": ["Mira", "B"]},
            ]
        ),
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="multiple TimeQA texts match /wiki/Mira"):
        read_timeqa_catalogue((source,))
