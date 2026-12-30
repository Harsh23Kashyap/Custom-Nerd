"""Export saved chat history (historical_answer.json) as Markdown or CSV.

Standard library only, so it is unit-testable without the backend stack.
Entries use the shape written by main.py / read by /history_recent:
{"timestamp", "session_id", "input_text", "result": {"end_output",
"citations_obj": [...]}}. Malformed entries are skipped, never fatal.
"""

from __future__ import annotations

import csv
import io
from typing import Any, Iterable, List

_SKIP = {"", "not found", "not detected", "none", "null"}


def _clean(value: Any) -> str:
    if value is None:
        return ""
    text = str(value).strip()
    return "" if text.lower() in _SKIP else text


def _citations(result: dict) -> List[dict]:
    raw = result.get("citations_obj") or []
    if not isinstance(raw, list):
        return []
    out = []
    for item in raw:
        if isinstance(item, dict) and _clean(item.get("title")):
            out.append(item)
    return out


def _entries(history: Iterable[Any]) -> List[dict]:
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


def _ref_line(index: int, cite: dict) -> str:
    authors = cite.get("authors") or cite.get("author_name") or cite.get("author")
    if isinstance(authors, list):
        authors = ", ".join(_clean(a) for a in authors if _clean(a))
    parts = [_clean(authors), _clean(cite.get("title"))]
    tail = " ".join(
        p for p in (_clean(cite.get("journal")), _clean(cite.get("date"))) if p
    )
    if tail:
        parts.append(tail)
    line = ". ".join(p for p in parts if p)
    doi = _clean(cite.get("doi"))
    url = _clean(cite.get("url"))
    if doi:
        link = doi if doi.startswith("http") else f"https://doi.org/{doi}"
        line += f" [{link}]({link})"
    elif url:
        line += f" [{url}]({url})"
    return f"{index}. {line}"


def history_to_markdown(history: Iterable[Any]) -> str:
    entries = _entries(history)
    if not entries:
        return "# Saved answers\n\nNo saved answers to export.\n"
    blocks = ["# Saved answers"]
    for entry in entries:
        result = entry["result"]
        question = _clean(entry.get("input_text")) or "Untitled question"
        block = [f"## {question}"]
        stamp = _clean(entry.get("timestamp"))
        if stamp:
            block.append(f"_{stamp}_")
        answer = _clean(result.get("end_output"))
        if answer:
            block.append(answer)
        cites = _citations(result)
        if cites:
            block.append("### References")
            block.extend(_ref_line(i, c) for i, c in enumerate(cites, 1))
        blocks.append("\n\n".join(block))
    return "\n\n---\n\n".join(blocks) + "\n"


def history_to_csv(history: Iterable[Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        ["timestamp", "session_id", "question", "answer", "citation_count"]
    )
    for entry in _entries(history):
        result = entry["result"]
        writer.writerow(
            [
                _clean(entry.get("timestamp")),
                _clean(entry.get("session_id")),
                _clean(entry.get("input_text")),
                _clean(result.get("end_output")),
                len(_citations(result)),
            ]
        )
    return buf.getvalue()
