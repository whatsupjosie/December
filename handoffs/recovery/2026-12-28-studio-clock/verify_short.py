"""Repeat only the short WebCodecs acceptance cases in a prepared checkout."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET

from prepare import ROOT, check, plan, require


CASES = [
    "tools/acceptance/test_encoded_scene_clock.py::test_encoded_scene_timing",
    "tests/test_studio25d_capture_browser.py::test_subsecond_sample_clock_take_stops_at_operator_boundary",
    "tests/test_clacker_recording_browser.py::test_recorded_mark_survives_a_blocked_studio_render_thread",
    "tests/test_admitted_guest_recording_browser.py::test_independently_admitted_guests_mix_record_reconnect_and_export",
]


def main():
    require(len(sys.argv) == 1, "Run without arguments in the prepared worktree")
    check(ROOT, plan(), prepared=True)
    temp = Path(tempfile.mkdtemp(prefix="pubcast-encoder-"))
    print(f"Private local test output in {temp}", flush=True)
    result = temp / "short.xml"
    env = dict(os.environ, PUBCAST_DATA_DIR=str(temp / "data"), PYTEST_ADDOPTS="",
               NO_PROXY="localhost,127.0.0.1", no_proxy="localhost,127.0.0.1")
    subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=short", "-rs",
                    "--junitxml", str(result), "--basetemp", str(temp / "artifacts"), *CASES],
                   env=env, cwd=ROOT, check=True)
    rows = ET.parse(result).findall(".//testcase")
    require(len(rows) == 5 and all(row.find("skipped") is None for row in rows),
            "Missing or skipped browser checks. The recorder remains unverified.")
    check(ROOT, plan(), prepared=True)
    print("Five focused cases passed. Endurance and device verification remain separate.")


if __name__ == "__main__":
    main()
