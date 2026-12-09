"""Controlled connection-latency diagnostic using the unchanged multicamera bounds.

Run from the PubCast checkout with its test environment. This delays only the
second camera's real FFmpeg launch on resume. Renderer, clock, output frames and
all acceptance assertions remain real. A nonzero exit is an observed regression,
not a claimed success. Each output directory is disposable test data.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--delay-seconds", type=float, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if not 0 <= args.delay_seconds <= 2:
        parser.error("delay must be from zero to two seconds")
    args.output.mkdir(parents=True, exist_ok=True)
    sys.path.insert(0, str(Path.cwd()))
    import pytest
    from modules.capture import FFmpegCaptureEngine

    original = FFmpegCaptureEngine._spawn
    observations = []

    async def delayed(self, command, source_id, path):
        delay = args.delay_seconds if source_id == "rust_cam_2" and ".part002." in path.name else 0.0
        item = {"source_id": source_id, "file": path.name, "requested_unix": time.time(),
                "injected_launch_delay_seconds": delay}
        observations.append(item)
        if delay:
            await asyncio.sleep(delay)
        item["launch_requested_unix"] = time.time()
        result = await original(self, command, source_id, path)
        item["launch_returned_unix"] = time.time()
        return result

    FFmpegCaptureEngine._spawn = delayed
    try:
        result = pytest.main([
            "-q", "-rs",
            "tests/test_native_video_recording.py::test_two_rust_cameras_record_in_step_and_pause_through_the_studio_capture_engine",
            "--basetemp=" + str(args.output / "work"),
            "--junitxml=" + str(args.output / "result.xml"),
        ])
    finally:
        FFmpegCaptureEngine._spawn = original
        (args.output / "launch-observations.json").write_text(json.dumps(observations, indent=2) + "\n")
    return int(result)


if __name__ == "__main__":
    raise SystemExit(main())
