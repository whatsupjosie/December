"""Every Python source in the build parses.

Carried from the root tool codex_ast_check.py, which checked files named on
the command line. That tool read files as plain UTF-8, so it wrongly failed
the 20 Iteration Wallet files that start with a byte-order mark. Here each
file is read as bytes, the way Python itself reads source, and the whole
build is checked on every run. tests/horizon_ref_*.py are legacy references
that are deliberately not collected, so they are left out.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "node_modules", "__pycache__", ".venv", "venv", "data", "target"}


def _sources():
    for path in sorted(ROOT.rglob("*.py")):
        rel = path.relative_to(ROOT)
        if SKIP_DIRS.intersection(rel.parts[:-1]):
            continue
        if rel.parts[0] == "tests" and rel.name.startswith("horizon_ref_"):
            continue
        yield path, rel


def test_every_python_source_parses():
    failures = []
    count = 0
    for path, rel in _sources():
        count += 1
        try:
            ast.parse(path.read_bytes(), filename=str(rel))
        except SyntaxError as exc:
            failures.append(f"{rel}:{exc.lineno}: {exc.msg}")
    assert count > 500, f"only {count} sources found under {ROOT}"
    assert not failures, "\n".join(failures)


def test_a_broken_source_is_caught(tmp_path):
    bad = tmp_path / "bad.py"
    bad.write_text("def broken(:\n    pass\n", encoding="utf-8")
    try:
        ast.parse(bad.read_bytes(), filename=str(bad))
    except SyntaxError:
        return
    raise AssertionError("a syntax error was not caught")


def test_a_byte_order_mark_is_accepted(tmp_path):
    ok = tmp_path / "bom.py"
    ok.write_bytes(b"\xef\xbb\xbfx = 1\n")
    ast.parse(ok.read_bytes(), filename=str(ok))
