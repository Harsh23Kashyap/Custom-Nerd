"""clean_text must not corrupt real non-ASCII text (helper_functions is too
heavy to import here, so extract the function from source and run it)."""
import ast
import html
import json
import re
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "customnerd-backend"


def _clean_text():
    tree = ast.parse((BACKEND / "helper_functions.py").read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "clean_text")
    ns = {"re": re, "html": html, "json": json}
    exec(compile(ast.Module(body=[fn], type_ignores=[]), "helper_functions.py", "exec"), ns)
    return ns["clean_text"]


def test_non_ascii_text_survives():
    clean = _clean_text()
    assert clean("café au lait, 5 µmol of β-carotene — naïve") == \
        "café au lait, 5 µmol of β-carotene — naïve"


def test_literal_escapes_still_decoded():
    clean = _clean_text()
    assert clean(r"line one\nline two") == "line one\nline two"
    assert clean(r"caf\u00e9") == "café"
