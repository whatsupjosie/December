"""Regression tests for webcam capture fidelity."""
from types import SimpleNamespace as NS
import pytest
from modules.mocap_integration import MocapFrame


def test_face_and_hands_roundtrip():
    payload = {"ts": 123, "rigId": "actor", "joints": {},
               "face": {"eyeBlinkLeft": .8}, "hands": {"left": {"index": .4}}}
    frame = MocapFrame.from_dict(payload)
    assert frame.to_dict()["face"] == payload["face"]
    assert frame.to_dict()["hands"] == payload["hands"]
    assert "face" not in MocapFrame.from_dict({"joints": {}}).to_dict()


def test_independent_face_channels_and_fixed_calibration():
    pytest.importorskip("cv2")
    pytest.importorskip("mediapipe")
    from modules.mocap_precision import FaceProcessor
    coords = {
        33: (-3, 0), 133: (-1, 0), 263: (3, 0), 362: (1, 0),
        159: (-2, -.2), 145: (-2, .2), 386: (2, -.2), 374: (2, .2),
        1: (0, 2), 13: (0, 3), 14: (0, 3.1), 61: (-1, 3), 291: (1, 3),
        105: (-2, -.6), 334: (2, -.6), 70: (-3, -.6), 300: (3, -.6),
        107: (-1, -.6), 336: (1, -.6),
    }
    def mesh(changes=None, scale=1):
        points = dict(coords)
        points.update(changes or {})
        return NS(landmark=[NS(x=points.get(i, (0, 0))[0] * scale,
                               y=points.get(i, (0, 0))[1] * scale, z=0.)
                            for i in range(478)])
    proc = FaceProcessor(calibration_frames=2)
    assert proc.process(mesh()) == {}
    assert max(proc.process(mesh()).values()) < 1e-8
    assert max(proc.process(mesh(scale=.5)).values()) < 1e-8
    expression = mesh({386: (2, 0), 374: (2, 0), 291: (1, 2.5)})
    first = proc.process(expression)
    assert first["eyeBlinkLeft"] > .9
    assert first["eyeBlinkRight"] == 0
    assert first["mouthSmileLeft"] > .9
    assert first["mouthSmileRight"] == 0
    for _ in range(100):
        assert proc.process(expression) == first
    assert proc.process(None) == {}
    proc.reset()
    assert proc.baseline is None


def test_low_light_enhancement_preserves_original():
    pytest.importorskip("mediapipe")
    np = pytest.importorskip("numpy")
    pytest.importorskip("cv2")
    from modules.mocap_precision import CaptureImageEnhancer
    dark = np.full((64, 64, 3), 35, dtype=np.uint8)
    before = dark.copy()
    result = CaptureImageEnhancer().process(dark)
    assert np.array_equal(dark, before)
    assert result.shape == dark.shape and result.dtype == dark.dtype
    assert result.mean() > dark.mean()
    bright = np.full_like(dark, 160)
    assert np.array_equal(CaptureImageEnhancer().process(bright), bright)
