"""Extract text and core metadata from an uploaded .docx file.

The upload pipeline has always accepted the DOCX content type, but the
extraction itself was a TODO: uploaded Word documents reached article
typing/summarisation with empty text. This module implements it with the
standard library only (a .docx is a zip of XML), so it adds no dependency
and can be unit-tested without the backend stack.

Paragraphs keep document order, table rows become ``cell | cell`` lines,
and title/author come from ``docProps/core.xml`` when present.
"""

from __future__ import annotations

import io
import zipfile
import xml.etree.ElementTree as ET

_W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_DC = "{http://purl.org/dc/elements/1.1/}"
_CP = "{http://schemas.openxmlformats.org/package/2006/metadata/core-properties}"


def _paragraph_text(paragraph) -> str:
    parts = []
    for node in paragraph.iter():
        if node.tag == f"{_W}t":
            parts.append(node.text or "")
        elif node.tag == f"{_W}tab":
            parts.append("\t")
        elif node.tag in (f"{_W}br", f"{_W}cr"):
            parts.append("\n")
    return "".join(parts).strip()


def _table_lines(table) -> list:
    lines = []
    for row in table.findall(f"{_W}tr"):
        cells = []
        for cell in row.findall(f"{_W}tc"):
            text = " ".join(
                filter(None, (_paragraph_text(p) for p in cell.findall(f"{_W}p")))
            )
            cells.append(text)
        if any(cells):
            lines.append(" | ".join(cells))
    return lines


def _core_metadata(archive: zipfile.ZipFile) -> dict:
    metadata = {"title": "", "author": ""}
    try:
        root = ET.fromstring(archive.read("docProps/core.xml"))
    except (KeyError, ET.ParseError):
        return metadata
    for tag, key in ((f"{_DC}title", "title"), (f"{_DC}creator", "author"),
                     (f"{_CP}lastModifiedBy", "author")):
        element = root.find(tag)
        if element is not None and (element.text or "").strip() and not metadata[key]:
            metadata[key] = element.text.strip()
    return metadata


def extract_docx(file_data: bytes) -> dict:
    """Return ``{"text", "title", "author"}`` for raw .docx bytes.

    Raises ``ValueError`` when the bytes are not a readable Word document,
    so callers can skip the upload instead of summarising empty text.
    """
    try:
        archive = zipfile.ZipFile(io.BytesIO(file_data))
        document = ET.fromstring(archive.read("word/document.xml"))
    except (zipfile.BadZipFile, KeyError, ET.ParseError) as exc:
        raise ValueError(f"not a readable .docx file: {exc}") from exc

    body = document.find(f"{_W}body")
    lines = []
    if body is not None:
        for child in body:
            if child.tag == f"{_W}p":
                text = _paragraph_text(child)
                if text:
                    lines.append(text)
            elif child.tag == f"{_W}tbl":
                lines.extend(_table_lines(child))

    result = _core_metadata(archive)
    result["text"] = "\n".join(lines)
    return result
