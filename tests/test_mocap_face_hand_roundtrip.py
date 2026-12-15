"""Live mocap must not silently discard facial or hand tracking."""
from modules.mocap_integration import MocapFrame


def test_face_and_hands_survive_transport_roundtrip():
    payload = {
        "ts": 1700000000000,
        "rigId": "performer-a",
        "joints": {"hips": {"x": 0, "y": 1, "z": 0}},
        "face": {"jawOpen": 0.75, "eyeBlinkLeft": 0.2},
        "hands": {"left": {"index": [0.1, 0.2, 0.3]}},
    }
    frame = MocapFrame.from_dict(payload)
    assert frame.face == payload["face"]
    assert frame.hands == payload["hands"]
    encoded = frame.to_dict()
    assert encoded["face"] == payload["face"]
    assert encoded["hands"] == payload["hands"]
    assert MocapFrame.from_dict(encoded) == frame


def test_body_only_payload_remains_supported():
    frame = MocapFrame.from_dict({"rigId": "body", "joints": {}})
    assert frame.face is None
    assert frame.hands is None
