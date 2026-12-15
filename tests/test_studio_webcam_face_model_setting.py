"""PUBCAST_FACE_MODEL: the Studio webcam's optional learned face model (Claude, 2026-12-15, integration run row 4).

Checked by hand the same day with the real MediaPipe Face Landmarker file and a real portrait: with the setting the
capture reported face_backend "landmarker" and 51 face shapes; without it, "geometric". This test checks the setting
itself, without the model file, so it runs anywhere.
"""
from __future__ import annotations

from modules.performance import studio_webcam


def test_no_setting_means_the_geometric_face_reading(monkeypatch):
    monkeypatch.delenv("PUBCAST_FACE_MODEL", raising=False)
    assert studio_webcam.face_model_path() is None


def test_a_missing_file_falls_back_instead_of_failing(monkeypatch, tmp_path):
    monkeypatch.setenv("PUBCAST_FACE_MODEL", str(tmp_path / "nowhere.task"))
    assert studio_webcam.face_model_path() is None


def test_a_real_file_is_passed_to_the_capture(monkeypatch, tmp_path):
    model = tmp_path / "face_landmarker.task"
    model.write_bytes(b"stand-in")
    monkeypatch.setenv("PUBCAST_FACE_MODEL", str(model))
    assert studio_webcam.face_model_path() == str(model)
    seen = {}

    import pytest
    pytest.importorskip("cv2")            # the capture module needs OpenCV, as the Studio webcam itself does
    import modules.mocap_precision as precision
    monkeypatch.setattr(precision, "MocapPrecisionCapture", lambda cfg: seen.setdefault("cfg", cfg))
    studio_webcam.open_capture(0)
    assert seen["cfg"].face_model_path == str(model)
