import json

from tcaqa.graph_training import prepare_training


def _train_record(page, paragraph, bounds):
    object_text = "archivist"
    start = paragraph.index(object_text)
    return {
        "index": f"{page}#P39",
        "type": "P39",
        "link": page,
        "paras": ["Mira", paragraph],
        "questions": [
            [
                bounds,
                [
                    {
                        "para": 1,
                        "from": start,
                        "end": start + len(object_text),
                        "answer": object_text,
                    }
                ],
            ]
        ],
    }


def _write(tmp_path, name, rows):
    path = tmp_path / name
    path.write_text(json.dumps(rows), encoding="utf-8")
    return path


def test_preparation_excludes_overlap_by_page_id_and_text_and_keeps_offsets(tmp_path):
    rows = [
        _train_record(
            "/wiki/Mira",
            "Before working abroad, Mira served as archivist from 2010 to 2013.",
            ["2010", "2013"],
        ),
        _train_record(
            "/wiki/Shared_ID",
            "Mira served as archivist from 2020 to 2022.",
            ["2020", "2022"],
        ),
        _train_record(
            "/wiki/Shared_Text",
            "Mira served as archivist from 1990 to 1995.",
            ["1990", "1995"],
        ),
    ]
    train = _write(tmp_path, "train.json", rows)
    dev = _write(
        tmp_path,
        "dev.json",
        [{"link": "/wiki/Shared_ID", "paras": ["Different title", "Different text."]}],
    )
    test = _write(
        tmp_path, "test.json", [{"link": "/wiki/Other", "paras": rows[2]["paras"]}]
    )

    output = tmp_path / "prepared"
    report = prepare_training(train, dev, test, output)
    assert report["excluded_train_articles"] == 2
    assert report["eligible_train_articles"] == 1
    [record] = [
        json.loads(line)
        for line in (output / "examples.jsonl").read_text(encoding="utf-8").splitlines()
    ]
    assert record["document_id"] == "/wiki/Mira"
    assert record["time_alignment"] == "SINGLE_MATCHING_DATE_CUE"
    offset = record["object_start_char"] - record["context_start_char"]
    assert record["context"][offset : offset + len(record["object"])] == "archivist"


def test_preparation_collects_examples_for_manual_date_review(tmp_path):
    rows = [
        _train_record(
            "/wiki/No_Time",
            "Mira served as archivist. The biography was written in 2020.",
            ["2010", "2013"],
        ),
        _train_record(
            "/wiki/Different",
            "Mira served as archivist from 2010 to 2013.",
            ["May 2010", "2012"],
        ),
        _train_record(
            "/wiki/Multiple",
            "In 2009, after leaving Paris, Mira served as archivist from 2010 to 2013.",
            ["2010", "2013"],
        ),
    ]
    train = _write(tmp_path, "train.json", rows)
    dev = _write(tmp_path, "dev.json", [])
    test = _write(tmp_path, "test.json", [])

    report = prepare_training(train, dev, test, tmp_path / "prepared")
    assert report["time_alignment"] == {
        "NO_DATE_IN_OBJECT_SENTENCE": 1,
        "DIFFERENT_ENDPOINTS": 1,
        "MULTIPLE_DATE_CUES": 1,
    }
    review = (tmp_path / "prepared" / "manual_review.jsonl").read_text(encoding="utf-8")
    assert len(review.splitlines()) == 3
