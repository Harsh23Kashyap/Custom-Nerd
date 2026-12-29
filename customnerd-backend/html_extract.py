"""Extract readable text and metadata from an uploaded HTML file.

Saved web articles (a journal page, a preprint landing page, a blog post)
are a natural upload for a research assistant, but the upload pipeline
only accepted PDF/DOCX content types, so HTML was skipped as unsupported.
This module implements extraction with the standard library only, so it
adds no dependency and can be unit-tested without the backend stack.

Scripts, styles and page furniture (nav, aside, forms) are dropped;
headings, paragraphs and list items keep their line structure, table
rows become ``cell | cell`` lines, links keep their target
(``text (https://...)``) so provenance survives into the summary
pipeline, and images contribute their alt text. Title comes from
``<title>`` or the first ``<h1>``; author from the usual meta tags.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

_SKIP = {"script", "style", "noscript", "svg", "iframe", "nav", "aside",
         "form", "button", "select", "textarea", "input", "head"}
_BLOCK = {"p", "div", "section", "article", "main", "header", "footer",
          "h1", "h2", "h3", "h4", "h5", "h6", "blockquote", "pre",
          "ul", "ol", "table", "figure", "figcaption", "hr", "br"}
_CHARSET = re.compile(rb"""charset\s*=\s*["']?\s*([A-Za-z0-9._-]+)""", re.I)


def _decode(data) -> str:
    if isinstance(data, str):
        return data
    match = _CHARSET.search(data[:4096])
    for encoding in ([match.group(1).decode("ascii", "ignore")] if match else []) + ["utf-8-sig"]:
        try:
            return data.decode(encoding)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", "replace")


class _Extractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.lines: list[str] = []
        self._buf: list[str] = []
        self._skip_depth = 0
        self._in_title = False
        self._in_h1 = False
        self.title = ""
        self.first_h1 = ""
        self.author = ""
        self._link_href = None
        self._link_start = 0
        self._row: list[str] | None = None
        self._cell: list[str] | None = None

    # -- helpers ---------------------------------------------------------
    def _flush(self):
        text = " ".join("".join(self._buf).split())
        self._buf = []
        if text:
            self.lines.append(text)

    def _emit(self, text):
        if self._cell is not None:
            self._cell.append(text)
        else:
            self._buf.append(text)

    # -- parser events ---------------------------------------------------
    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta" and not self.author:
            name = (attrs.get("name") or attrs.get("property") or "").lower()
            if name in ("author", "article:author", "citation_author"):
                self.author = (attrs.get("content") or "").strip()
            return
        if tag == "title":
            self._in_title = True
            return
        if tag in _SKIP:
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "h1":
            self._in_h1 = True
        if tag == "li":
            self._flush()
            self._buf.append("- ")
        elif tag == "tr":
            self._flush()
            self._row = []
        elif tag in ("td", "th"):
            self._cell = []
        elif tag == "a":
            href = (attrs.get("href") or "").strip()
            if href.startswith(("http://", "https://")):
                self._link_href = href
                self._link_start = len("".join(self._buf))
        elif tag == "img":
            alt = " ".join((attrs.get("alt") or "").split())
            if alt:
                self._emit(f" [Image: {alt}] ")
        elif tag in _BLOCK:
            self._flush()

    def handle_endtag(self, tag):
        if tag == "title":
            self._in_title = False
            return
        if tag in _SKIP:
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth:
            return
        if tag == "h1":
            self._in_h1 = False
        if tag in ("td", "th") and self._cell is not None:
            if self._row is not None:
                self._row.append(" ".join("".join(self._cell).split()))
            self._cell = None
        elif tag == "tr" and self._row is not None:
            if any(self._row):
                self.lines.append(" | ".join(self._row))
            self._row = None
        elif tag == "a" and self._link_href:
            link_text = "".join(self._buf)[self._link_start:].strip()
            if link_text and link_text != self._link_href:
                self._emit(f" ({self._link_href})")
            self._link_href = None
        elif tag == "li" or tag in _BLOCK:
            self._flush()

    def handle_data(self, data):
        if self._in_title:
            self.title += data
            return
        if self._skip_depth:
            return
        if self._in_h1 and not self.first_h1:
            self.first_h1 = " ".join(data.split())
        self._emit(data)


def extract_html(file_data) -> dict:
    """Return ``{"text", "title", "author"}`` for raw HTML bytes or str.

    Text is empty when the page carries no readable body, so callers can
    skip the upload instead of summarising nothing.
    """
    parser = _Extractor()
    parser.feed(_decode(file_data))
    parser.close()
    parser._flush()
    lines = []
    for line in parser.lines:
        if not lines or lines[-1] != line:  # drop consecutive repeats
            lines.append(line)
    return {
        "text": "\n".join(lines),
        "title": " ".join(parser.title.split()) or parser.first_h1,
        "author": parser.author,
    }
