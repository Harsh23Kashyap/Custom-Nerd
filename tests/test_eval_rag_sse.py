"""_parse_sse_stream must yield a final event with no trailing blank line.

Extracted from source: importing eval_rag needs requests, which the test
environment may not have.
"""
import ast
from pathlib import Path

SRC = Path(__file__).resolve().parent.parent / "customnerd-backend" / "eval_rag.py"


def _parser():
    tree = ast.parse(SRC.read_text())
    fn = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == "_parse_sse_stream")
    ns = {}
    exec(compile(ast.Module([fn], []), str(SRC), "exec"), ns)
    return ns["_parse_sse_stream"]


class _Response:
    def __init__(self, lines):
        self._lines = lines

    def iter_lines(self, decode_unicode=True):
        return iter(self._lines)


def test_final_event_without_trailing_blank_line_is_yielded():
    parse = _parser()
    assert list(parse(_Response(['data: {"end_output": 1}']))) == [("message", '{"end_output": 1}')]


def test_blank_line_separated_events_still_parse():
    parse = _parser()
    lines = ["event: update", "data: one", "", "data: two", ""]
    assert list(parse(_Response(lines))) == [("update", "one"), ("message", "two")]
