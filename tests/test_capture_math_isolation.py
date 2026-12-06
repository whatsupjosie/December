"""Isolation checks: no webcam, MediaPipe model, network, or renderer required.

Extract only pure geometry and image-preprocessing code to distinguish
math defects from model installation or device failures.
"""
import ast
import math
from pathlib import Path
from types import SimpleNamespace as NS
from typing import Optional

import numpy as np
import pytest

ROOT = Path(__file__).resolve().parents[1]


def load_symbol(path, class_name, method=None, **deps):
    source = ast.parse((ROOT / path).read_text(encoding="utf-8"))
    node = next(n for n in source.body if isinstance(n, ast.ClassDef) and n.name == class_name)
    if method:
        node = next(n for n in node.body if isinstance(n, ast.FunctionDef) and n.name == method)
    namespace = {"np": np, "math": math, "Optional": Optional, **deps}
    exec(compile(ast.Module(body=[node], type_ignores=[]), path, "exec"), namespace)
    return namespace[method or class_name]


def mesh(changes=None, scale=1, offset=(0, 0)):
    coords = {
        33: (-3, 0), 133: (-1, 0), 263: (3, 0), 362: (1, 0),
        159: (-2, -.2), 145: (-2, .2), 386: (2, -.2), 374: (2, .2),
        1: (0, 2), 13: (0, 3), 14: (0, 3.1), 61: (-1, 3), 291: (1, 3),
        105: (-2, -.6), 334: (2, -.6), 70: (-3, -.6), 300: (3, -.6),
        107: (-1, -.6), 336: (1, -.6),
    }
    coords.update(changes or {})
    return NS(landmark=[NS(x=coords.get(i, (0, 0))[0]*scale+offset[0],
                            y=coords.get(i, (0, 0))[1]*scale+offset[1], z=0.)
                         for i in range(478)])


def test_face_geometry_without_mediapipe():
    cls = load_symbol("modules/mocap_precision.py", "FaceProcessor")
    tracker = cls(calibration_frames=2)
    assert tracker.process(mesh()) == {}
    assert max(tracker.process(mesh()).values()) < 1e-9
    assert max(tracker.process(mesh(scale=.5, offset=(10, 20))).values()) < 1e-9
    wink = mesh({386: (2, 0), 374: (2, 0)})
    smile = mesh({291: (1, 2.5)})
    assert tracker.process(wink)["eyeBlinkLeft"] > .9
    assert tracker.process(wink)["eyeBlinkRight"] == 0
    assert tracker.process(smile)["mouthSmileLeft"] > .9
    assert tracker.process(smile)["mouthSmileRight"] == 0
    first = tracker.process(smile)
    for _ in range(100):
        assert tracker.process(smile) == first
    assert tracker.process(None) == {}


def test_low_light_without_tracker():
    cv2 = pytest.importorskip("cv2")
    cls = load_symbol("modules/mocap_precision.py", "CaptureImageEnhancer", cv2=cv2)
    dark = np.full((64, 64, 3), 35, dtype=np.uint8)
    original = dark.copy()
    enhanced = cls().process(dark)
    assert enhanced.mean() > dark.mean()
    assert np.array_equal(dark, original)
    bright = np.full_like(dark, 160)
    assert np.array_equal(cls().process(bright), bright)


def test_motion_velocity_is_not_camera_translation_or_zoom():
    times = iter([1.0, 1.05, 1.10, 2.0])
    fn = load_symbol("modules/evo/facial_performance.py", "PerformerFacialAnalyzer",
                     "_calc_expression_velocity", time=NS(monotonic=lambda: next(times)))
    actor = NS(_previous_expression=None)
    assert fn(actor, mesh().landmark) is None
    assert fn(actor, mesh(scale=.5, offset=(3, 7)).landmark) == pytest.approx(0, abs=1e-9)
    assert fn(actor, mesh({13: (0, 2.5), 14: (0, 4)}).landmark) > .5
    assert fn(actor, mesh().landmark) is None
