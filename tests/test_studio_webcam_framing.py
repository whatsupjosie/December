"""Desk framing: the real tracker marks which joints the webcam picture actually shows.

MediaPipe keeps estimating a seated performer's hidden legs, sometimes above the Studio's
confidence floor. These checks run the real Holistic model on a real picture, once full
length and once cropped like a desk webcam, through the same capture loop the Studio uses.
"""
import time
from pathlib import Path

import numpy as np
import pytest

cv2 = pytest.importorskip("cv2")
pytest.importorskip("mediapipe")

ROOT = Path(__file__).resolve().parents[1]
SHEET = ROOT / "assets/avatar/cast/pete/reference/pink_haired_biker_jacket_turnaround_sheet.png"
# The Studio's limbs, as (start joint, end joint): static/studio_live_pose.js LIMBS.
# A joint is named for the bone that ends at it, so Thigh_L is the hip point.
ARM_LIMBS = [(a + s, b + s) for a, b in (("Clavicle", "UpperArm"), ("UpperArm", "LowerArm")) for s in ("_L", "_R")]
LEG_LIMBS = [(a + s, b + s) for a, b in (("Thigh", "Calf"), ("Calf", "Foot"), ("Foot", "Toe")) for s in ("_L", "_R")]
TORSO_LIMBS = [("Pelvis", "Spine_03"), ("Spine_03", "Head")]


def drives(joints, limb):
    """The Studio's rule: both ends inside the picture and at or above the confidence floor."""
    return all(name in joints and joints[name][4] == 1 and joints[name][3] >= .35 for name in limb)



def webcam_picture(bottom):
    """The sheet's front view, from the top of the head down to `bottom`, on a 640x480 frame."""
    figure = cv2.imread(str(SHEET))[0:bottom, 0:210]
    scale = 480 / figure.shape[0]
    figure = cv2.resize(figure, (int(figure.shape[1] * scale), 480))
    frame = np.full((480, 640, 3), 235, np.uint8)
    left = (640 - figure.shape[1]) // 2
    frame[:, left:left + figure.shape[1]] = figure
    return frame


def tracked(monkeypatch, picture, count=60):
    """Every frame the Studio would receive while the camera shows `picture`."""
    class Camera:
        def __init__(self, *_): pass
        def isOpened(self): return True
        def set(self, *_): return True
        def get(self, *_): return 0
        def read(self):
            time.sleep(1 / 24)
            return True, picture.copy()
        def release(self): pass

    monkeypatch.setattr(cv2, "VideoCapture", Camera)
    from modules.performance.studio_webcam import StudioWebcam, open_capture

    received, frames = StudioWebcam(), []

    def receive(frame):
        received._receive(frame)
        frames.append(received._frame["joints"])

    capture = open_capture(0)
    capture.add_frame_callback(receive)
    capture.start()
    try:
        deadline = time.monotonic() + 40
        while len(frames) < count and time.monotonic() < deadline:
            time.sleep(.1)
    finally:
        capture.stop()
    assert len(frames) >= count, "The tracker produced too few frames"
    return frames[10:]  # the face calibrates on the first frames


def test_full_length_picture_drives_every_limb(monkeypatch):
    for joints in tracked(monkeypatch, webcam_picture(900)):
        for limb in TORSO_LIMBS + ARM_LIMBS + LEG_LIMBS:
            assert drives(joints, limb), limb


def test_desk_framing_never_drives_hidden_legs_and_keeps_arms(monkeypatch):
    # Measured on this picture: the old confidence-only rule moved a hidden leg in about
    # half of the frames (171 of 309 over 15 seconds); MediaPipe's guesses come and go.
    for joints in tracked(monkeypatch, webcam_picture(520)):
        for limb in TORSO_LIMBS[1:] + ARM_LIMBS:
            assert drives(joints, limb), limb
        for limb in LEG_LIMBS:
            assert not drives(joints, limb), limb
