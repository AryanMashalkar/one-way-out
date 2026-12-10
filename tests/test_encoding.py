"""Text files must be read and written as UTF-8 on every OS.

On Windows the default is cp1252, so a bare write_text() of a string containing
"→" raised UnicodeEncodeError after truncating results/paradise.md to empty.
"""
import ast
import pathlib

PKG = pathlib.Path(__file__).resolve().parents[1] / "onewayout"


def _bad_calls(tree):
    for n in ast.walk(tree):
        if not isinstance(n, ast.Call) or any(k.arg == "encoding" for k in n.keywords):
            continue
        f = n.func
        name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
        if name in ("read_text", "write_text"):
            yield n
        elif name == "open":
            mode = next((a.value for a in n.args[1:2] if isinstance(a, ast.Constant)), None)
            mode = mode or next((k.value.value for k in n.keywords if k.arg == "mode"), "r")
            if "b" not in mode and not (isinstance(f, ast.Attribute) and f.value.id == "urllib"):
                yield n


def test_text_io_names_an_encoding():
    bad = [f"{p.name}:{n.lineno}" for p in sorted(PKG.glob("*.py"))
           for n in _bad_calls(ast.parse(p.read_text(encoding="utf-8")))]
    assert not bad, f"add encoding='utf-8' at: {bad}"
