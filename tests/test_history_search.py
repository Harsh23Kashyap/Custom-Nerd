import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "customnerd-backend"))
from history_search import search_history

H = [
 {"timestamp":"2026-12-01T10:00:00","session_id":"s1","input_text":"What is vitamin B12 deficiency?","result":{"end_output":"B12 deficiency causes fatigue.","citations_obj":[{"title":"B12 review"}]}},
 {"timestamp":"2026-12-05T10:00:00","session_id":"s2","input_text":"Iron and fatigue","result":{"end_output":"Iron deficiency also causes fatigue.","citations_obj":[]}},
 {"timestamp":"2026-11-01T10:00:00","session_id":"s1","input_text":"Vitamin D dose","result":{"end_output":"Vitamin D dosing varies.","citations_obj":[{"title":"D"}]}},
 {"bad": True},
]

def test_all_terms_rank_question_hits_first():
    r = search_history(H, "vitamin deficiency")
    assert r["total_matches"] == 1 and r["items"][0]["session_id"] == "s1"
    assert set(r["items"][0]["matched_terms"]) == {"vitamin","deficiency"}

def test_phrase_query():
    r = search_history(H, '"iron deficiency"')
    assert r["total_matches"] == 1 and r["items"][0]["input_text"].startswith("Iron")

def test_cited_only_and_session_filters():
    assert search_history(H, "fatigue", cited_only=True)["total_matches"] == 1
    assert search_history(H, "vitamin", session_id="s1")["total_matches"] == 2

def test_date_range_and_limit():
    r = search_history(H, "vitamin", since="2026-12-01", until="2026-12-31")
    assert r["total_matches"] == 1
    r = search_history(H, "vitamin", limit=1)
    assert r["total_matches"] == 2 and len(r["items"]) == 1

def test_snippet_and_citation_count():
    item = search_history(H, "fatigue")["items"][0]
    assert "fatigue" in item["snippet"].lower() and item["citation_count"] >= 0

def test_empty_query_returns_no_items():
    assert search_history(H, "  ") == {"query":"","total_matches":0,"items":[]}
