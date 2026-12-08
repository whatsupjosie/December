from pathlib import Path

from modules.cameras import CameraSource, CameraTransport, create_default_cameras
from modules.recording import create_recording_service
from modules.studio_camera_preflight import all_camera_visibility, recording_preflight, studio_readiness
from tests.host_lifespan_helpers import run_isolated_host


def test_default_cameras_are_visible_and_recordable(tmp_path: Path):
    cameras = create_default_cameras()
    recording = create_recording_service(tmp_path, cameras)

    report = all_camera_visibility(cameras)

    assert report["program"] == "wide_shot"
    assert any(item["source_id"] == "wide_shot" and item["visible"] for item in report["cameras"])
    assert recording_preflight(cameras, recording, sources=["wide_shot"], profile_id="broadcast_mp4")["ready"] is True


def test_recording_preflight_blocks_unknown_offline_and_private_policy(tmp_path: Path):
    cameras = create_default_cameras()
    recording = create_recording_service(tmp_path, cameras)
    cameras.register(
        CameraSource(
            source_id="dressing_cam",
            name="Dressing Room",
            location="dressing",
            description="Private room",
            transport=CameraTransport.VIRTUAL,
            endpoint="virtual://dressing_cam",
        )
    )
    cameras.set_status("wide_shot", online=False)

    offline = recording_preflight(cameras, recording, sources=["wide_shot"], profile_id="broadcast_mp4")
    private = recording_preflight(cameras, recording, sources=["dressing_cam"], profile_id="broadcast_mp4")
    missing = recording_preflight(cameras, recording, sources=["missing"], profile_id="broadcast_mp4")

    assert offline["ready"] is False
    assert any(issue["code"] == "source_not_recordable" for issue in offline["issues"])
    assert private["ready"] is False
    assert any(issue["code"] == "privacy_forbidden" for issue in private["issues"])
    assert any(issue["code"] == "unknown_source" for issue in missing["issues"])


def test_studio_readiness_uses_program_camera_and_profiles(tmp_path: Path):
    cameras = create_default_cameras()
    recording = create_recording_service(tmp_path, cameras)

    report = studio_readiness(cameras, recording, audio_status={"buses": {}})

    assert report["ready"] is True
    assert report["program"] == "wide_shot"
    assert report["recording_profiles"] >= 1
    assert report["audio_ready"] is True


def test_mounted_camera_reports_do_not_count_registration_as_a_health_check(tmp_path):
    run_isolated_host(r"""
import os

from fastapi.testclient import TestClient

import main
from modules.auth import create_access_token

os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
token = create_access_token({"sub": "camera-preflight-test", "role": "mod"})
headers = {"Authorization": f"Bearer {token}"}
camera = {"source_id": "camera_fixture", "transport": "file", "endpoint": "file:///fixture.mov"}
visibility = "/api/cameras/camera_fixture/visibility"

def report(client):
    response = client.get(visibility, headers=headers)
    assert response.status_code == 200
    return response.json()

with TestClient(main.app) as client:
    assert client.get(visibility).status_code == 401
    assert client.post("/api/cameras/register", json=camera, headers=headers).status_code == 200
    listed = next(item for item in client.get("/api/cameras", headers=headers).json()["cameras"]
                  if item["source_id"] == camera["source_id"])
    assert listed["status"]["last_health_check_at"] is None
    assert report(client)["warnings"][0]["code"] == "camera_health_unverified"
    assert client.post("/api/switcher/preview/camera_fixture", headers=headers).status_code == 200
    assert client.post("/api/switcher/cut", headers=headers).json()["program"] == "camera_fixture"
    assert report(client)["last_health_check_at"] is None

    main.cameras.set_status(camera["source_id"], notes="metadata only")
    assert report(client)["last_health_check_at"] is None
    main.cameras.set_status(camera["source_id"], online=False)
    checked = report(client)
    assert checked["last_health_check_at"] > 0
    assert checked["online"] is False
    assert all(warning["code"] != "camera_health_unverified" for warning in checked["warnings"])

    replacement = dict(camera, endpoint="file:///replacement.mov")
    assert client.post("/api/cameras/register", json=replacement, headers=headers).status_code == 200
    assert report(client)["last_health_check_at"] is None
    assert report(client)["warnings"][0]["code"] == "camera_health_unverified"
""", tmp_path)
