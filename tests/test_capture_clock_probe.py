"""Where a recorded piece sits on the wall clock: modules.capture._ClockProbe and the progress arguments it reads.

After a pause, each piece of a source's sound is placed where it was recorded, from FFmpeg's own progress reports.
Two things broke that with FFmpeg 7.1 and 8.1 (measured in a cloud sandbox on 2026-12-06 and 07, a network
microphone sending MPEG-TS over UDP multicast; tests/test_reconstruction_e2e.py's sound-sync test failed by 0.10 to
0.22 s there and passed with FFmpeg 6.1):

* the start was held at the moment FFmpeg was spawned, though a network packet holds sound recorded before that;
* FFmpeg 8.1 reports every 0.5 s on a timer, too seldom to see the moment just after a packet lands.

The first three tests replay the reports FFmpeg 8.1 gave in that run. The last runs the real FFmpeg on PATH with the
arguments capture passes and counts its reports. The end-to-end proof is tests/test_reconstruction_e2e.py.
"""
import shutil
import subprocess
import time

import pytest

from modules import capture
from modules.capture import _ClockProbe, _MAX_EARLY_SECONDS, _PROGRESS_ARGS

# FFmpeg 8.1, second piece after the pause, 2026-12-07: (wall seconds after spawn, out_time seconds).
SPAWNED = 1000.0
REPORTS_81 = [(2.6988, 2.901333), (3.1990, 3.264), (3.6992, 3.989333), (4.1994, 4.352), (4.6996, 4.714667),
              (5.1998, 5.44), (5.7000, 5.802667), (6.5497, 6.528)]


def test_the_start_can_fall_before_the_spawn_when_the_first_packet_held_earlier_sound():
    probe = _ClockProbe(SPAWNED)
    for wall, out in REPORTS_81:
        probe.observe(SPAWNED + wall, out)
    # 3.6992 - 3.989333: the sound began 0.29 s before FFmpeg was started. Holding it at the spawn moved this
    # piece 0.29 s, and its first piece only 0.18 s, so the sound after the pause came back out of step.
    assert probe.content_start == pytest.approx(SPAWNED - 0.290133, abs=1e-6)
    assert probe.reports == len(REPORTS_81)


def test_a_start_further_back_than_any_packet_is_not_believed():
    probe = _ClockProbe(SPAWNED)
    probe.observe(SPAWNED + 0.5, 0.5 + _MAX_EARLY_SECONDS + 0.2)    # would put the start 1.2 s before the spawn
    assert probe.content_start is None
    probe.observe(SPAWNED + 3.0, 2.9)
    assert probe.content_start == pytest.approx(SPAWNED + 0.1)


def test_reports_before_anything_was_written_say_nothing():
    probe = _ClockProbe(SPAWNED)
    probe.observe(SPAWNED + 2.0, 0.0)
    assert probe.content_start is None and probe.reports == 0


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not available")
def test_ffmpeg_accepts_the_progress_arguments_and_reports_often():
    ffmpeg = capture._ffmpeg_bin()
    cmd = [ffmpeg] + _PROGRESS_ARGS + ["-v", "error", "-nostdin", "-re", "-f", "lavfi", "-i", "sine=f=1000:r=48000",
                                       "-t", "2", "-f", "null", "-"]
    started = time.time()
    run = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    took = time.time() - started
    assert run.returncode == 0, run.stderr
    reports = [line for line in run.stdout.splitlines() if line.startswith("out_time_us=")]
    # 2 s of real-time input at one report every 50 ms is about 40; the old half-second default gave 4 or 5.
    assert len(reports) >= 0.6 * took / capture._PROGRESS_PERIOD, (len(reports), took)


def test_report_distinguishes_drain_time_from_lost_media(tmp_path):
    from types import SimpleNamespace
    from modules.capture import FFmpegCaptureEngine, _CaptureProcess

    out = tmp_path / "sound.wav"
    out.write_bytes(b"timing fixture")
    log = tmp_path / "capture.log"
    engine = FFmpegCaptureEngine.__new__(FFmpegCaptureEngine)
    source = _CaptureProcess(source_id="sound", output_path=out, proc=SimpleNamespace(returncode=0),
                             started_at=100, stopped_at=110, log_path=log)
    log.write_text("Input #0\ntime=00:00:10.00 speed=0.80x\n")
    source.piece_seconds[out.name] = 10
    assert not engine._report_for(source)["warnings"]
    log.write_text("Input #0\ntime=00:00:04.00 speed=1.01x\n")
    source.piece_seconds[out.name] = 4
    report = engine._report_for(source)
    assert report["warnings"] and "shorter" in report["warnings"][0]
