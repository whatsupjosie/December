"""A camera's address in the public lists, on the real host (uvicorn main:app, sign-in required).

Written 2026-12-06 in the every-system debugging pass. GET /api/cameras and GET /api/switcher/state answer with no
sign-in and printed each camera's address exactly as registered: the password inside rtsp://user:password@host/...,
a token in the query, the network address, and for a file camera the folder on the host (a Windows account name).
"""
from __future__ import annotations

import httpx

from modules.cameras import public_endpoint
from tests.test_positions_live import seed_owner  # noqa: F401
from tests.test_two_player_world import api, host, tok  # noqa: F401  (host is the running-server fixture)

SECRET_URL = "rtsp://admin:hunter2@192.168.1.50:554/stream1?token=abc123"


def test_the_public_camera_lists_never_show_a_password_token_or_folder(host):
    base, port, data = host
    seed_owner(data)
    assert api(base, "POST", "/api/cameras/register", "josie", "owner",
               json={"source_id": "door_cam", "transport": "rtsp", "endpoint": SECRET_URL}).status_code == 200
    assert api(base, "POST", "/api/cameras/register", "josie", "owner",
               json={"source_id": "clip_cam", "transport": "file", "endpoint": "C:\\Users\\SomeAccount\\Videos\\take1.mp4"}).status_code == 200
    for path in ("/api/cameras", "/api/switcher/state"):
        text = httpx.get(base + path, timeout=15).text
        assert "door_cam" in text and "clip_cam" in text, path
        for secret in ("hunter2", "abc123", "admin:", "SomeAccount", "Users\\\\"):
            assert secret not in text, (path, secret)
        assert "rtsp://192.168.1.50:554/stream1" in text and "take1.mp4" in text, path


def test_public_endpoint_keeps_what_pages_need_and_hides_the_rest():
    cases = [(SECRET_URL, "rtsp", "rtsp://192.168.1.50:554/stream1"), ("virtual://wide_shot", "virtual", "virtual://wide_shot"),
             ("rust://rust_cam_1", "voxel_3d", "rust://rust_cam_1"), ("avfoundation:0", "webcam", "avfoundation:0"),
             ("/home/pat/clips/a.mp4", "file", "a.mp4"), ("rtsp://u:p@[::1]:99/x", "rtsp", "rtsp://[::1]:99/x"),
             ("rtsp://u:p@h:notaport/x", "rtsp", "(address hidden)"), ("", "virtual", "")]
    for endpoint, transport, expected in cases:
        assert public_endpoint(endpoint, transport) == expected, (endpoint, public_endpoint(endpoint, transport))


def test_camera_registration_refuses_numbers_that_would_break_the_public_list_for_everyone(host):
    # Before the fix one registration with a position of NaN made GET /api/cameras answer 500 for every visitor
    # ("Out of range float values are not JSON compliant"), because the list is built from what was stored.
    base, port, data = host
    seed_owner(data)
    register = lambda body: httpx.post(base + "/api/cameras/register", content=body, timeout=15,
                                       headers={"Authorization": "Bearer " + tok("josie", "owner"), "Content-Type": "application/json"})
    for body in ('{"source_id":"nan1","position":[NaN,0,0]}', '{"source_id":"inf1","fov":Infinity}', '{"source_id":"big1","position":[1e308,0,0]}',
                 '{"source_id":"str1","position":["nan",0,0]}', '{"source_id":"bool1","position":[true,0,0]}', '{"source_id":"rot1","rotation":[0,NaN,0]}',
                 '{"source_id":"a\\u0000b"}', '{"source_id":"<script>x</script>"}', '{"source_id":"has space"}', '{"source_id":"../x"}'):
        got = register(body)
        assert got.status_code == 400, (body, got.status_code, got.text)
    listed = httpx.get(base + "/api/cameras", timeout=15)
    assert listed.status_code == 200, listed.text
    good = register('{"source_id":"door_cam-2.v1:b","position":[1,2,3],"rotation":[0,90,0],"fov":70}')
    assert good.status_code == 200, good.text
    assert httpx.get(base + "/api/cameras", timeout=15).status_code == 200
