import os
import sys

sys.path.insert(
    0, os.path.join(os.path.dirname(__file__), "..", "customnerd-backend")
)

from history_stats import summarize_history  # noqa: E402

HISTORY = [
    {
        "timestamp": "2026-01-05T10:00:00",
        "session_id": "s1",
        "input_text": "What is pooling?",
        "result": {
            "end_output": "Reuse connections.",
            "citations_obj": [
                {"title": "Pooling guide", "url": "https://example.com/pool"},
                {"title": "DB notes", "doi": "10.1/abc"},
            ],
        },
    },
    {
        "timestamp": "2026-01-20T10:00:00",
        "session_id": "s1",
        "input_text": "what is pooling",
        "result": {"end_output": "Again.", "citations_obj": []},
    },
    {
        "timestamp": "2026-02-02T10:00:00",
        "session_id": "s2",
        "input_text": "Caching?",
        "result": {
            "end_output": "Cache it well.",
            "citations_obj": [
                {"title": "Pooling guide", "url": "https://example.com/pool"},
                "Not Found",
            ],
        },
    },
    "malformed",
    {"input_text": "", "result": {}},
]


def test_counts_and_sessions():
    stats = summarize_history(HISTORY)
    assert stats["total_answers"] == 3
    assert stats["sessions"] == 2
    assert stats["first_timestamp"] == "2026-01-05T10:00:00"
    assert stats["last_timestamp"] == "2026-02-02T10:00:00"


def test_by_month_and_duplicates():
    stats = summarize_history(HISTORY)
    assert stats["by_month"] == [
        {"month": "2026-01", "answers": 2},
        {"month": "2026-02", "answers": 1},
    ]
    assert stats["duplicate_questions"] == 1


def test_citation_coverage_and_top_sources():
    stats = summarize_history(HISTORY)
    assert stats["answers_with_citations"] == 2
    assert stats["answers_without_citations"] == 1
    assert stats["total_citations"] == 3
    assert stats["citation_coverage"] == round(2 / 3, 4)
    assert stats["top_sources"][0] == {"source": "example.com", "citations": 2}


def test_empty_history():
    stats = summarize_history([])
    assert stats["total_answers"] == 0
    assert stats["citation_coverage"] == 0.0
    assert stats["by_month"] == []


def test_endpoint_wiring_in_main():
    main = os.path.join(
        os.path.dirname(__file__), "..", "customnerd-backend", "main.py"
    )
    if not os.path.exists(main):
        return
    src = open(main, encoding="utf-8").read()
    assert "/history_stats" in src
    assert "history_stats" in src
