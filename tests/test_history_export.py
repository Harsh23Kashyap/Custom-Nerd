import csv
import io
import os
import sys

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "customnerd-backend"),
)

from history_export import history_to_csv, history_to_markdown  # noqa: E402

ENTRIES = [
    {
        "timestamp": "2026-12-01T10:00:00Z",
        "session_id": "s1",
        "input_text": "Does vitamin D help?",
        "result": {
            "end_output": "Yes, modestly [1].",
            "citations_obj": [
                {
                    "title": "Vitamin D trial",
                    "author_name": "Smith, J.",
                    "journal": "BMJ",
                    "date": "2024",
                    "doi": "10.1000/xyz",
                },
                "Not Found",
            ],
        },
    },
    {
        "timestamp": "2026-12-02T10:00:00Z",
        "session_id": "s2",
        "input_text": "Second, question?",
        "result": {"end_output": "Answer two.", "citations_obj": []},
    },
    {"timestamp": "bad", "result": "not-a-dict"},
    "junk",
]


def test_markdown_has_questions_answers_and_refs():
    md = history_to_markdown(ENTRIES)
    assert "Does vitamin D help?" in md
    assert "Yes, modestly [1]." in md
    assert "Smith, J." in md and "Vitamin D trial" in md
    assert "https://doi.org/10.1000/xyz" in md
    assert "Not Found" not in md
    assert "Second, question?" in md


def test_markdown_empty_history():
    assert "No saved answers" in history_to_markdown([])


def test_csv_rows_and_quoting():
    rows = list(csv.DictReader(io.StringIO(history_to_csv(ENTRIES))))
    assert len(rows) == 2
    assert rows[0]["question"] == "Does vitamin D help?"
    assert rows[0]["citation_count"] == "1"
    assert rows[1]["question"] == "Second, question?"


def test_endpoint_wiring_in_main():
    main = os.path.join(
        os.path.dirname(__file__), "..", "customnerd-backend", "main.py"
    )
    if not os.path.exists(main):
        return  # module-only checkout in some test layouts
    src = open(main, encoding="utf-8").read()
    assert "/export_history" in src
    assert "history_export" in src
