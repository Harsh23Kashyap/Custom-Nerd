import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "customnerd-backend"))
from clean_query import clean_query


def test_expanded_queries_bare_string_is_one_query():
    assert clean_query(['{"expanded_queries": "one query"}']) == ["one query"]


def test_expanded_queries_non_string_entries_do_not_crash():
    assert clean_query(['{"expanded_queries": [123, " ok "]}']) == ["123", "ok"]


def test_expanded_queries_list_still_works():
    assert clean_query(['{"expanded_queries": [" a ", "b"]}']) == ["a", "b"]
