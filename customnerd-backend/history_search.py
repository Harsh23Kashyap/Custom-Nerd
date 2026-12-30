"""Keyword search over saved chat history (historical_answer.json).

Standard library only. /history_recent lists the latest answers and
/similar_questions finds questions like a new one; neither answers
"find the answer where I asked about X, in this session, last month,
that actually cited something". This does exact term/phrase search
with filters, ranked so question hits outrank answer-only hits, with
a snippet around the first match. Malformed entries are skipped.
"""

from __future__ import annotations

import re
from typing import Any, Iterable

_SKIP = {"", "not found", "not detected", "none", "null"}


def _clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() in _SKIP else text


def _terms(query: str) -> tuple[list[str], list[str]]:
    """Return (phrases, terms); double-quoted spans are phrases."""
    phrases = [p.strip().lower() for p in re.findall(r'"([^"]+)"', query) if p.strip()]
    rest = re.sub(r'"[^"]*"', " ", query)
    terms = re.findall(r"[a-z0-9]+", rest.lower())
    return phrases, terms


def _snippet(text: str, needles: list[str], width: int = 160) -> str:
    low = text.lower()
    pos = min((low.find(n) for n in needles if low.find(n) >= 0), default=-1)
    if pos < 0:
        return text[:width].strip()
    start = max(0, pos - width // 3)
    end = min(len(text), start + width)
    out = text[start:end].strip()
    return ("..." if start else "") + out + ("..." if end < len(text) else "")


def search_history(
    history: Iterable[Any],
    query: str,
    *,
    limit: int = 20,
    session_id: str | None = None,
    cited_only: bool = False,
    since: str | None = None,
    until: str | None = None,
) -> dict:
    phrases, terms = _terms(query or "")
    needles = phrases + terms
    if not needles:
        return {"query": "", "total_matches": 0, "items": []}
    scored = []
    for entry in history or []:
        if not isinstance(entry, dict):
            continue
        result = entry.get("result") if isinstance(entry.get("result"), dict) else {}
        question = _clean(entry.get("input_text"))
        answer = _clean(result.get("end_output") or result.get("final_output"))
        if not question and not answer:
            continue
        stamp = _clean(entry.get("timestamp"))
        if session_id and _clean(entry.get("session_id")) != session_id:
            continue
        if since and stamp[:10] < since[:10]:
            continue
        if until and stamp[:10] > until[:10]:
            continue
        cites = result.get("citations_obj")
        citation_count = (
            sum(1 for c in cites if isinstance(c, dict) and _clean(c.get("title")))
            if isinstance(cites, list) else 0
        )
        if cited_only and not citation_count:
            continue
        q_low, a_low = question.lower(), answer.lower()
        # Every phrase and term must appear somewhere (question or answer).
        if any(n not in q_low and n not in a_low for n in needles):
            continue
        score = sum(3 if n in q_low else 1 for n in needles)
        score += sum(q_low.count(n) + a_low.count(n) for n in needles) * 0.01
        scored.append((score, stamp, {
            "timestamp": stamp or None,
            "session_id": _clean(entry.get("session_id")) or None,
            "input_text": question,
            "snippet": _snippet(answer or question, needles),
            "matched_terms": needles,
            "citation_count": citation_count,
            "score": round(score, 4),
        }))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    items = [item for _, _, item in scored[: max(0, limit)]]
    return {"query": query, "total_matches": len(scored), "items": items}
