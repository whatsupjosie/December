"""Build a portable PubCast source bundle with compiled host and shipped renderers.

Run from a clean Git checkout with python tools/build_pubcast_bundle.py OUTPUT.zip.
Only tracked paths are included. Python packages and local models remain external.
"""
import os
from pathlib import Path
import py_compile
import subprocess
import sys
import tempfile
import zipfile


def build(output):
    root = Path(__file__).resolve().parents[1]
    paths = subprocess.check_output(["git", "ls-files", "-z"], cwd=root).split(b"\0")
    files = sorted(os.fsdecode(p) for p in paths if p)
    for needed in ("main.py", "bin/ws_renderer", "bin/ws_renderer.exe"):
        if needed not in files:
            raise RuntimeError("Missing tracked runtime file " + needed)
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        target = Path(tmp) / "build.zip"
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED, compresslevel=3) as archive:
            for name in files:
                path = root / name
                if path.is_symlink() or path == output or path.name == ".env":
                    raise ValueError("Unsafe build input " + name)
                if path.suffix in {".pyc", ".pyo"}:
                    continue
                archive.write(path, "PubCast/" + name)
                if path.suffix == ".py" and ("/" not in name or name.startswith(
                        ("modules/", "runtime/", "thinking_context/", "companion_support/"))):
                    obj = Path(tmp) / "compiled.pyc"
                    py_compile.compile(str(path), str(obj), name, doraise=True,
                        invalidation_mode=py_compile.PycInvalidationMode.CHECKED_HASH)
                    cache = Path(name).parent / "__pycache__" / (
                        path.stem + "." + sys.implementation.cache_tag + ".pyc")
                    archive.write(obj, "PubCast/" + cache.as_posix())
        target.replace(output)


if __name__ == "__main__":
    build(Path(sys.argv[1]).resolve())
