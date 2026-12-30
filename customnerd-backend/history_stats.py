"""Summary statistics over saved chat history (historical_answer.json).

Standard library only, so it is unit-testable without the backend stack.
Entries use the shape read by /history_recent: {"timestamp", "session_id",
"input_text", "result": {"end_output", "citations_obj": [...]}}.
Malformed entries are skipped, never fatal. Complements /history_recent,
/similar_questions and the history export: this answers "how much have I
asked, how well cited is it, and where do the citations come from".
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any, Iterable
from urllib.parse import urlparse

_SKIP = {"", "not found", "not detected", "none", "null"}


def _clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() in _SKIP else text


def _entries(history: Iterable[Any]) -> list[dict]:
    out = []
    for entry in history or []:
        if not isinstance(entry, dict):
            continue
        result = entry.get("result")
        if not isinstance(result, dict):
            continue
        if not _clean(entry.get("input_text")) and not _clean(
            result.get("end_output")
        ):
            continue
        out.append(entry)
    return out


def _citations(result: dict) -> list[dict]:
    raw = result.get("citations_obj") or []
    if not isinstance(raw, list):
        return []
    return [c for c in raw if isinstance(c, dict) and _clean(c.get("title"))]


def _source(cite: dict) -> str:
    url = _clean(cite.get("url"))
    if url:
        host = urlparse(url if "://" in url else f"https://{url}").netloc
        if host:
            return host.lower().removeprefix("www.")
    if _clean(cite.get("doi")):
        return "doi.org"
    journal = _clean(cite.get("journal"))
    return journal or "unknown"


def _norm_question(text: str) -> str:
    return re.sub(r"[^a-z0-9 ]+", " ", text.lower()).split()


def summarize_history(history: Iterable[Any], *, top_sources: int = 10) -> dict:
    entries = _entries(history)
    total = len(entries)
    sessions = {
        _clean(e.get("session_id")) for e in entries if _clean(e.get("session_id"))
    }
    stamps = sorted(
        _clean(e.get("timestamp")) for e in entries if _clean(e.get("timestamp"))
    )
    by_month = Counter(s[:7] for s in stamps if len(s) >= 7 and s[4] == "-")
    questions = Counter(
        " ".join(_norm_question(_clean(e.get("input_text"))))
        for e in entries
        if _clean(e.get("input_text"))
    )
    duplicates = sum(count - 1 for count in questions.values() if count > 1)

    with_cites = 0
    total_cites = 0
    sources: Counter = Counter()
    answer_chars = []
    for entry in entries:
        result = entry["result"]
        cites = _citations(result)
        if cites:
            with_cites += 1
        total_cites += len(cites)
        sources.update(_source(c) for c in cites)
        answer = _clean(result.get("end_output"))
        if answer:
            answer_chars.append(len(answer))

    return {
        "total_answers": total,
        "sessions": len(sessions),
        "first_timestamp": stamps[0] if stamps else None,
        "last_timestamp": stamps[-1] if stamps else None,
        "by_month": [
            {"month": month, "answers": by_month[month]}
            for month in sorted(by_month)
        ],
        "duplicate_questions": duplicates,
        "answers_with_citations": with_cites,
        "answers_without_citations": total - with_cites,
        "total_citations": total_cites,
        "citation_coverage": round(with_cites / total, 4) if total else 0.0,
        "average_citations_per_answer": (
            round(total_cites / total, 4) if total else 0.0
        ),
        "average_answer_chars": (
            round(sum(answer_chars) / len(answer_chars), 1) if answer_chars else 0.0
        ),
        "top_sources": [
            {"source": source, "citations": count}
            for source, count in sources.most_common(max(0, top_sources))
        ],
    }
