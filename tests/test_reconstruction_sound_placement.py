"""Where each recorded piece of a take's sound goes in a reconstruction: modules.reconstruction.sound_placement.

A network microphone sends sound in packets, so the first packet a capture receives holds sound recorded a little
before FFmpeg was started (modules.capture._ClockProbe keeps that start, up to one second early). The first piece can
then begin before the take did, and a piece after a pause can begin while the take was still paused. That head is
sound from outside the take: it is cut off and the rest stays on the moment it was recorded. Moving the whole piece
later instead put the sound after a pause 0.14 to 0.19 s out of step (FFmpeg 8.1, cloud sandbox, 2026-12-07; the
numbers below are that run's, rounded so the beeps fall exactly 1 s apart).

Each test checks the property that matters: a beep heard at wall time W plays at the take time of W.
The end-to-end proof is tests/test_reconstruction_e2e.py::test_sound_stays_in_sync_across_the_pause.
"""
from pathlib import Path

import pytest

from modules.reconstruction import ShowTimeline, SoundTrack, sound_placement

ORIGIN = 1000.0
PAUSE = (6.62, 8.12)          # show time: paused 6.62 s into the take, back 1.5 s later


def timeline(pauses=(PAUSE,)):
    return ShowTimeline(header={"utc_origin": ORIGIN}, end_t=14.0, pauses=list(pauses), cuts=[], stage_t=[], stages=[],
                        gestures=[], complete=True)


def track(*pieces):
    return SoundTrack(Path("sound_beep_mic.wav"), [{"piece": n, "start": start, "media_seconds": media}
                                                   for n, (start, media) in enumerate(pieces, 1)], "beep_mic")


def played_at(placed, joined_t):
    """Take time at which the sample at joined_t of the joined file plays, or None when it is not used."""
    for p in placed:
        if p["from"] <= joined_t < p["from"] + p["length"]:
            return p["at"] + (joined_t - p["from"])
    return None


def test_sound_from_before_the_take_and_during_the_pause_is_cut_and_the_rest_stays_in_step():
    tl = timeline()
    # Piece 1 began 0.142 s before the take; piece 2 began 0.282 s before the take came back from the pause.
    first, second = (ORIGIN - 0.142, 6.528), (ORIGIN + PAUSE[1] - 0.282, 6.1653)
    placed, note = sound_placement(track(first, second), tl)
    assert note is None and len(placed) == 2
    assert placed[0] == {"from": 0.142, "length": 6.386, "at": 0.0, "ended_early": False, "head_cut": 0.142}
    assert placed[1] == {"from": pytest.approx(6.81), "length": pytest.approx(5.8833), "at": pytest.approx(6.62),
                         "ended_early": False, "head_cut": pytest.approx(0.282)}
    # The beeper beeps at the start of every second of its own clock: wall ORIGIN + 0.066 + k.
    for k in list(range(0, 6)) + list(range(9, 14)):
        wall = ORIGIN + 0.066 + k
        piece_start, piece_offset = (first[0], 0.0) if k < 7 else (second[0], first[1])
        joined_t = piece_offset + (wall - piece_start)
        assert played_at(placed, joined_t) == pytest.approx(tl.take_time(wall - ORIGIN), abs=1e-6), k
    # The beep at wall 8.066 was recorded while the take was paused: it is not in the reconstruction.
    assert played_at(placed, first[1] + (ORIGIN + 8.066 - second[0])) is None


def test_a_piece_that_began_inside_the_take_is_placed_as_before():
    placed, note = sound_placement(track((ORIGIN + 0.05, 6.5), (ORIGIN + PAUSE[1] + 0.04, 5.0)), timeline())
    assert note is None
    assert placed == [{"from": 0.0, "length": 6.5, "at": 0.05, "ended_early": False},
                      {"from": 6.5, "length": 5.0, "at": pytest.approx(PAUSE[0] + 0.04), "ended_early": False}]


def test_a_piece_holding_only_sound_from_the_pause_is_left_out_and_the_next_still_lines_up():
    # Paused again 0.2 s after coming back; that short piece ends before the take resumed.
    tl = timeline([PAUSE, (8.32, 10.0)])
    pieces = ((ORIGIN + 0.01, 6.6), (ORIGIN + PAUSE[1] - 0.3, 0.25), (ORIGIN + 10.0 - 0.1, 3.0))
    placed, note = sound_placement(track(*pieces), tl)
    assert [p["from"] for p in placed] == [0.0, pytest.approx(6.85 + 0.1)]
    assert placed[1]["at"] == pytest.approx(tl.take_time(10.0)) and placed[1]["length"] == pytest.approx(2.9)
    assert note and "piece 2" in note


def test_an_older_take_without_piece_timing_starts_at_the_take_start():
    placed, note = sound_placement(SoundTrack(Path("old.wav"), [], "mic"), timeline())
    assert placed == [{"from": 0.0, "length": None, "at": 0.0}] and "older take" in note


def test_long_take_excludes_pause_audio_and_preserves_microphone_gaps():
    tl = timeline([(3600, 3602), (7200, 7201)])
    tl.end_t = 7300
    placed, _ = sound_placement(track((ORIGIN + 3599, 5), (ORIGIN + 7199, 3)), tl)
    assert played_at(placed, 1.5) is None
    assert played_at(placed, 3) == 3600
    assert played_at(placed, 5) == 7197
    assert played_at(placed, 6.5) is None
    assert played_at(placed, 7) == 7198
    assert [p["length"] for p in placed] == [1, 2, 1, 1]


def test_mixed_audio_excludes_paused_samples_and_keeps_gap(tmp_path):
    import array
    import subprocess
    import wave
    from modules.reconstruction import _mix_command

    tl = timeline([(1, 2)])
    tl.end_t = 4
    audio = track((ORIGIN, 2.5), (ORIGIN + 3, 1))
    audio.path = tmp_path / "mic.wav"
    with wave.open(str(audio.path), "wb") as wav:
        wav.setparams((2, 2, 48000, 0, "NONE", "NONE"))
        for value, count in [(2000, 48000), (28000, 48000), (4000, 24000), (6000, 48000)]:
            wav.writeframes(array.array("h", [value, value]) * count)
    cmd = ["ffmpeg", "-v", "error"]
    _mix_command(cmd, [audio], tl, tl.duration, first_input=0)
    samples = array.array("h", subprocess.check_output(cmd + ["-ac", "2", "-c:a", "pcm_s16le", "-f", "s16le", "-"]))
    assert len(samples) == 288000
    assert samples[::2] == samples[1::2]
    samples = samples[::2]
    assert [samples[i] for i in (12000, 60000, 84000, 108000)] == [2000, 4000, 0, 6000]
