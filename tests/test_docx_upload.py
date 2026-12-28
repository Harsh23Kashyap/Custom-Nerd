"""DOCX upload extraction (previously a TODO yielding empty text)."""
import ast
import io
import sys
import zipfile
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "customnerd-backend"
sys.path.insert(0, str(BACKEND))

from docx_extract import extract_docx  # noqa: E402

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_docx(paragraphs, title="", author="", table=None):
    body = "".join(
        f"<w:p><w:r><w:t xml:space=\"preserve\">{p}</w:t></w:r></w:p>"
        for p in paragraphs
    )
    if table:
        rows = "".join(
            "<w:tr>" + "".join(
                f"<w:tc><w:p><w:r><w:t>{c}</w:t></w:r></w:p></w:tc>" for c in row
            ) + "</w:tr>" for row in table
        )
        body += f"<w:tbl>{rows}</w:tbl>"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml",
                   f'<?xml version="1.0"?><w:document {NS}><w:body>{body}</w:body></w:document>')
        z.writestr("docProps/core.xml",
                   '<?xml version="1.0"?>'
                   '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
                   'xmlns:dc="http://purl.org/dc/elements/1.1/">'
                   f"<dc:title>{title}</dc:title><dc:creator>{author}</dc:creator>"
                   "</cp:coreProperties>")
    return buf.getvalue()


def test_extracts_paragraphs_tables_and_metadata():
    data = make_docx(
        ["Vitamin D and bone health", "A randomised trial of 400 adults."],
        title="Vitamin D Trial", author="Ada Lovelace",
        table=[["Arm", "n"], ["Treatment", "200"]],
    )
    out = extract_docx(data)
    assert out["title"] == "Vitamin D Trial"
    assert out["author"] == "Ada Lovelace"
    assert "Vitamin D and bone health" in out["text"]
    assert "randomised trial" in out["text"]
    assert "Treatment | 200" in out["text"]


def test_corrupt_docx_raises_value_error():
    try:
        extract_docx(b"not a zip")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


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


def test_docx_upload_reaches_typing_and_summarisation_with_real_text():
    process, seen = _load_process_pdf_article()
    data = make_docx(["Sleep and memory consolidation in adults."],
                     title="Sleep Study")
    article = process(
        {"content": data, "filename": "sleep.docx",
         "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
        1,
    )
    assert article["title"] == "Sleep Study"
    assert "Sleep and memory" in seen["typed"]
    assert "Sleep and memory" in seen["abstract"]
    assert article["abstract"] == "abstract-text"


def test_docx_by_extension_and_corrupt_docx_skipped():
    process, _ = _load_process_pdf_article()
    data = make_docx(["Real body text."])
    article = process({"content": data, "filename": "paper.DOCX",
                       "content_type": "application/octet-stream"}, 2)
    assert article is not None and article["title"] == "paper"
    assert process({"content": b"junk", "filename": "bad.docx",
                    "content_type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"}, 3) is None
