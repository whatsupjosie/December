"""Small hand-made ODF documents must not be able to take the server's memory (written 2026-12-06).

Found on the real host: a spreadsheet of a few hundred bytes with one row repeated -1,000,000,000 times and the next
repeated +1,000,000,000 times got past the 200,000-cell limit (the two cancelled out) and the host was killed by the
operating system (out of memory). A 'number-columns-repeated' of 0 let one row be repeated 300 million times the same
way, and a text:s spacing run of 300 million built a 300 MB string before the size check. The test runs the converter in
a child process with a 1.5 GB memory ceiling, so on the old code it fails with a memory error instead of crashing pytest.
"""
from __future__ import annotations

import io
import json
import subprocess
import sys
import textwrap
import zipfile

import pytest

NS = ('xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
      'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0" '
      'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
      'xmlns:draw="urn:oasis:names:tc:opendocument:xmlns:drawing:1.0"')


def _odf(content: str) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        z.writestr("content.xml", content)
    return out.getvalue()


def _sheet(rows: str) -> bytes:
    return _odf(f'<office:document-content {NS}><office:body><office:spreadsheet><table:table table:name="S">{rows}'
                f'</table:table></office:spreadsheet></office:body></office:document-content>')


def _slide(paragraph: str) -> bytes:
    return _odf(f'<office:document-content {NS}><office:body><office:presentation><draw:page>{paragraph}'
                f'</draw:page></office:presentation></office:body></office:document-content>')


CELL = '<table:table-cell><text:p>x</text:p></table:table-cell>'
BOMBS = {
    "negative_then_huge_rows": ("a.ods", _sheet(
        f'<table:table-row table:number-rows-repeated="-1000000000">{CELL}</table:table-row>'
        f'<table:table-row table:number-rows-repeated="1000000000">{CELL}</table:table-row>')),
    "zero_width_repeated_row": ("a.ods", _sheet(
        '<table:table-row table:number-rows-repeated="300000000"><table:table-cell '
        'table:number-columns-repeated="0"><text:p>x</text:p></table:table-cell></table:table-row>')),
    "huge_space_run": ("a.odp", _slide('<text:p>x<text:s text:c="900000000"/>y</text:p>')),
}

RUNNER = textwrap.dedent("""
    import resource, sys, json, base64
    resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024,) * 2)
    sys.path.insert(0, %r)
    from modules.foresight_file_formats import convert
    name, data = json.loads(sys.stdin.read())
    try:
        convert(name, base64.b64decode(data))
        print("CONVERTED")
    except ValueError as exc:
        print("REFUSED", exc)
    except MemoryError:
        print("MEMORY")
""")


@pytest.mark.parametrize("case", sorted(BOMBS))
def test_hand_made_repeat_counts_are_refused_not_expanded(case):
    import base64
    from pathlib import Path
    name, raw = BOMBS[case]
    root = str(Path(__file__).resolve().parents[1])
    done = subprocess.run([sys.executable, "-c", RUNNER % root], input=json.dumps([name, base64.b64encode(raw).decode()]),
                          capture_output=True, text=True, timeout=120)
    assert done.stdout.startswith("REFUSED"), (case, done.stdout, done.stderr[-300:])


def test_ordinary_repeats_still_convert():
    from modules.foresight_file_formats import convert
    raw = _sheet('<table:table-row table:number-rows-repeated="3"><table:table-cell table:number-columns-repeated="2">'
                 '<text:p>x</text:p></table:table-cell></table:table-row>')
    assert convert("a.ods", raw)["text"].count("x\tx") == 3
