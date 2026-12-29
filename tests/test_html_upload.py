"""HTML upload extraction: saved web articles join the upload pipeline."""
import ast
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "customnerd-backend"
sys.path.insert(0, str(BACKEND))

from html_extract import extract_html  # noqa: E402

PAGE = b"""<!DOCTYPE html>
<html><head>
<title>Sleep &amp; Memory</title>
<meta name="author" content="Ada Lovelace">
<style>.x { color: red; }</style>
<script>track("secret-script-text")</script>
</head><body>
<nav>Home | About | nav-boilerplate</nav>
<article>
<h1>Sleep and memory consolidation</h1>
<p>Adults who slept recalled <b>more</b> word pairs.
See <a href="https://example.org/study">the study record</a>.</p>
<ul><li>400 adults</li><li>Two nights</li></ul>
<table><tr><th>Arm</th><th>n</th></tr>
<tr><td>Sleep</td><td>200</td></tr></table>
<img alt="Recall by arm">
</article>
<aside>Related stories aside-boilerplate</aside>
</body></html>"""


def test_extracts_title_author_and_body_without_boilerplate():
    out = extract_html(PAGE)
    assert out["title"] == "Sleep & Memory"
    assert out["author"] == "Ada Lovelace"
    assert "Sleep and memory consolidation" in out["text"]
    assert "recalled more word pairs" in out["text"]
    assert "the study record (https://example.org/study)" in out["text"]
    assert "- 400 adults" in out["text"]
    assert "Sleep | 200" in out["text"]
    assert "[Image: Recall by arm]" in out["text"]
    assert "secret-script-text" not in out["text"]
    assert "nav-boilerplate" not in out["text"]
    assert "aside-boilerplate" not in out["text"]
    assert "color: red" not in out["text"]


def test_title_falls_back_to_h1_and_charset_is_honoured():
    page = ('<html><head><meta charset="iso-8859-1"></head><body>'
            "<h1>Caf\xe9 study</h1><p>Body text.</p></body></html>"
            ).encode("iso-8859-1")
    out = extract_html(page)
    assert out["title"] == "Café study"
    assert "Body text." in out["text"]


def test_empty_page_yields_empty_text():
    assert extract_html(b"<html><body><script>x()</script></body></html>")["text"] == ""
    assert extract_html(b"")["text"] == ""


def _load_process_pdf_article():
    src = (BACKEND / "helper_functions.py").read_text()
    tree = ast.parse(src)
    node = next(n for n in tree.body
                if isinstance(n, ast.FunctionDef) and n.name == "process_pdf_article")
    seen = {}
    ns = {
        "fitz": None,
        "get_article_type": lambda text: seen.setdefault("typed", text) or "study",
        "generate_content_from_pdf": lambda text, content_type, publication_type=None:
            (seen.__setitem__(content_type, text), f"{content_type}-text")[1],
    }
    exec(compile(ast.Module(body=[node], type_ignores=[]), "helper", "exec"), ns)
    return ns["process_pdf_article"], seen


def test_html_upload_reaches_typing_and_summarisation_with_real_text():
    process, seen = _load_process_pdf_article()
    article = process(
        {"content": PAGE, "filename": "sleep.html", "content_type": "text/html"}, 1)
    assert article["title"] == "Sleep & Memory"
    assert "Sleep and memory consolidation" in seen["typed"]
    assert "Sleep and memory consolidation" in seen["abstract"]


def test_html_by_extension_and_empty_html_skipped():
    process, _ = _load_process_pdf_article()
    article = process(
        {"content": b"<html><body><p>Real body text.</p></body></html>",
         "filename": "paper.HTM", "content_type": "application/octet-stream"}, 2)
    assert article is not None and article["title"] == "paper"
    assert process(
        {"content": b"<html><body><script>x()</script></body></html>",
         "filename": "empty.html", "content_type": "text/html"}, 3) is None
