"""The anonymous voxel preview must refuse an oversized request before it builds anything (written 2026-12-06).

POST /api/voxel/block-kit/preview needs no sign-in. The builders made every block first and counted afterwards, so one
request for a 5,000 x 5,000 stage floor grew the server by gigabytes, and a hollow prism of 100,000 per side looped
for good on the thread that serves every other request. Each case runs in a child process with a 1.5 GB memory
ceiling and a time limit, so on the old code it fails by running out of memory or time instead of taking pytest down.
"""
from __future__ import annotations

import json
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

ROOT = str(Path(__file__).resolve().parents[1])

RUNNER = textwrap.dedent("""
    import resource, sys, json
    resource.setrlimit(resource.RLIMIT_AS, (1536 * 1024 * 1024,) * 2)
    sys.path.insert(0, %r)
    from modules.voxel_block_preview import preview_voxel_asset, VoxelBlockPreviewError
    kind, params = json.loads(sys.stdin.read())
    try:
        out = preview_voxel_asset(kind, params)
        print("OK", len(out.get("blocks") or out.get("voxel_set", {}).get("blocks", [])) or "built")
    except VoxelBlockPreviewError as exc:
        print("REFUSED", exc)
    except MemoryError:
        print("MEMORY")
""")


def run(kind, params, seconds=30):
    done = subprocess.run([sys.executable, "-c", RUNNER % ROOT], input=json.dumps([kind, params]),
                          capture_output=True, text=True, timeout=seconds)
    return done.stdout.strip(), done.stderr[-200:]


@pytest.mark.parametrize("kind,params", [
    ("stage_floor", {"width": 5000, "depth": 5000}),
    ("stage_floor", {"width": 10 ** 9, "depth": 10 ** 9, "subdivision": 4}),
    ("flat_wall", {"length": 10 ** 8, "height": 10 ** 8}),
    ("backdrop_panel", {"width": 10 ** 8, "height": 10 ** 8}),
    ("doorway_wall", {"width": 10 ** 7, "height": 10 ** 7}),
    ("guide_grid", {"width": 100000, "depth": 100000}),
    ("guide_grid", {"width": 10 ** 7, "depth": 10 ** 7, "every_blocks": 10 ** 6}),
    ("rectangular_prism", {"size": [100000, 100000, 100000], "shell": True}),
])
def test_oversized_preview_is_refused_before_building(kind, params):
    out, err = run(kind, params)
    assert out.startswith("REFUSED"), (kind, params, out, err)


@pytest.mark.parametrize("kind,params", [
    ("stage_floor", {"width": 100, "depth": 100}),
    ("rectangular_prism", {"size": [40, 40, 40], "shell": True}),
    ("flat_wall", {"length": 60, "height": 30}),
    ("guide_grid", {"width": 40, "depth": 40, "every_blocks": 2}),
    ("stage_floor", {"width": 1e999, "depth": 4}),       # infinity reads as "not a usable number": the default is used
])
def test_ordinary_previews_still_build(kind, params):
    out, err = run(kind, json.loads(json.dumps(params)))
    assert out.startswith("OK"), (kind, params, out, err)
