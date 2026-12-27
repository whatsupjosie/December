"""Selective Influence keeps one recorded stage and one durable Back to One baseline."""
from __future__ import annotations

from copy import deepcopy

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError

from modules.auth import create_access_token
from modules.performance_capture import (
    BackToOneCommand,
    BaselineCommand,
    PerformanceAuthority,
    PerformanceFrame,
    create_performance_router,
)
from modules.reconstruction import ShowTimeline, _serve_path, _source_asset_manifest
from modules.recording_modes import SHOW_DATA_FILE, ShowDataRecorder


def scene():
    profile = {
        "enabled": True, "face_gain": 0.0, "hair_gain": 1.0,
        "face_limit_m": 0.003, "hair_limit_m": 0.12,
        "body_enabled": True, "mass_kg": 70.0, "drag_area_m2": 0.7,
        "drag_coefficient": 1.0, "ground_friction": 0.6, "body_limit_m": 5.0,
    }
    response = {
        "version": 1, "scene_time_s": 2.0,
        "hair_offset_m": [0.08, 0.0, 0.0], "hair_velocity_mps": [0.1, 0.0, 0.0],
        "face_offset_m": [0.0, 0.0, 0.0], "body_offset_m": [0.0, 0.0, 0.0],
        "body_velocity_mps": [0.0, 0.0, 0.0], "body_force_n": [51.45, 0.0, 0.0],
        "support_force_n": 686.4655, "body_limited": False,
    }
    return {
        "package": "late_night",
        "performers": [
            {"id": "p1", "slot": "host", "avatar": "female", "position": [0.31, 0.82],
             "influence": deepcopy(profile), "response": deepcopy(response)},
            {"id": "p2", "slot": "guest", "avatar": "male", "position": [0.69, 0.82],
             "influence": deepcopy(profile), "response": deepcopy(response)},
        ],
        "influence": {"version": 1, "enabled": True, "wind_mps": [10.0, 0.0, 0.0],
                      "air_density_kg_m3": 1.225, "gravity_mps2": 9.80665, "scene_time_s": 2.0},
        "voxelProp": {"prop_id": "prp_test", "x": 0.5, "y": 0.7, "size": 0.2, "angle": 0.0,
                      "blocks": [{"x": 0, "y": 0, "z": 0, "color": "#eeeeee"}]},
        "lowerText": "Opening",
    }


def publish(authority, stage, **tokens):
    return authority.publish([PerformanceFrame.model_validate({**stage, **tokens})], actor="director")


def tokens(authority):
    state = authority.state()
    return {"expected_generation": state["generation"], "expected_revision": state["revision"]}


def save(authority):
    return authority.save_baseline(BaselineCommand(**tokens(authority)), actor="director")


def reset(authority, scope="selected", **selection):
    return authority.back_to_one(BackToOneCommand(scope=scope, **tokens(authority), **selection), actor="director")


def authority(tmp_path, **kwargs):
    return PerformanceAuthority(storage_path=tmp_path / "baseline.json", **kwargs)


@pytest.mark.parametrize("edit", [
    lambda s: s["influence"].update(wind_mps=[0.0, 1.0, 0.0]),
    lambda s: s["influence"].update(wind_mps=[80.0, 0.0, 80.0]),
    lambda s: s["influence"].update(wind_mps=[float("nan"), 0.0, 0.0]),
    lambda s: s["influence"].update(scene_time_s=-1.0),
    lambda s: s["performers"][0]["influence"].update(mass_kg=0.5),
    lambda s: s["performers"][0]["influence"].update(face_gain=6.0),
    lambda s: s["performers"][0]["response"].update(hair_offset_m=[0.13, 0.0, 0.0]),
    lambda s: s["performers"][0]["response"].update(face_offset_m=[0.01, 0.0, 0.0]),
    lambda s: s["performers"][0]["response"].update(body_offset_m=[6.0, 0.0, 0.0]),
    lambda s: s["performers"][0]["response"].update(body_force_n=[0.0, 1.0, 0.0]),
    lambda s: s["performers"][0]["response"].update(support_force_n=float("inf")),
    lambda s: s["performers"][0].pop("influence"),
])
def test_invalid_or_unsupported_response_never_enters_a_stage(edit):
    stage = scene()
    edit(stage)
    with pytest.raises(ValidationError):
        PerformanceFrame.model_validate(stage)


def test_supported_fast_body_response_preserves_full_physical_force():
    stage = scene()
    stage["influence"].update(wind_mps=[-100.0, 0.0, 0.0], air_density_kg_m3=10.0,
                              gravity_mps2=100.0)
    performer = stage["performers"][0]
    performer["influence"].update(mass_kg=500.0, drag_area_m2=5.0, drag_coefficient=3.0,
                                   ground_friction=2.0, body_limit_m=20.0)
    # The existing accepted speed, density, drag area and friction bounds can
    # produce this force on one supported step without any force clamping.
    dt = 1e-6
    force = -(75.0 * 2100.0 ** 2 / (1.0 + 75.0 / 500.0 * 2100.0 * dt) + 100_000.0)
    performer["response"].update(body_force_n=[force, 0.0, 0.0], support_force_n=50_000.0,
                                  body_velocity_mps=[2000.0 + force / 500.0 * dt, 0.0, 0.0])

    accepted = PerformanceFrame.model_validate(stage)

    assert accepted.performers[0].response.body_force_n == [force, 0.0, 0.0]
    for excessive in ([1_000_000_001.0, 0.0, 0.0], [800_000_000.0, 0.0, 800_000_000.0]):
        performer["response"]["body_force_n"] = excessive
        with pytest.raises(ValidationError):
            PerformanceFrame.model_validate(stage)


def test_selected_reset_restores_only_selected_actor_and_preserves_earlier_recorded_frames(tmp_path):
    recorded = []
    auth = authority(tmp_path, record=lambda kind, data, **kw: recorded.append((kind, data)) or 1)
    publish(auth, scene())
    saved = save(auth)
    baseline = deepcopy(saved["stage"])
    changed = deepcopy(baseline)
    changed["performers"][0]["position"][0] = 0.4
    changed["performers"][0]["influence"]["face_gain"] = 2.0
    changed["performers"][1]["position"][0] = 0.8
    changed["voxelProp"]["x"] = 0.6
    changed["influence"]["wind_mps"] = [20.0, 0.0, 0.0]
    changed["lowerText"] = "Keep this graphic"
    publish(auth, changed, **tokens(auth))
    earlier = deepcopy(recorded)
    result = reset(auth, performer_ids=["p1"])
    assert result["stage"]["performers"][0] == baseline["performers"][0]
    assert result["stage"]["performers"][1] == changed["performers"][1]
    assert result["stage"]["voxelProp"] == changed["voxelProp"]
    assert result["stage"]["influence"] == changed["influence"]
    assert result["stage"]["lowerText"] == "Keep this graphic"
    assert recorded[:-1] == earlier
    assert recorded[-1][0] == "performance.frame"
    assert recorded[-1][1]["stage"] == result["stage"]
    assert result["generation"] == saved["generation"] + 1


def test_prop_and_shared_environment_are_explicit_selection_then_all_restores_scene(tmp_path):
    auth = authority(tmp_path)
    publish(auth, scene())
    baseline = save(auth)["stage"]
    changed = deepcopy(baseline)
    changed["performers"][0]["position"] = [0.5, 0.5]
    changed["voxelProp"]["x"] = 0.8
    changed["influence"]["wind_mps"] = [0.0, 0.0, 22.0]
    changed["lowerText"] = "Remain until reset all"
    publish(auth, changed, **tokens(auth))
    partial = reset(auth, reset_prop=True, reset_environment=True)["stage"]
    assert partial["voxelProp"] == baseline["voxelProp"]
    assert partial["influence"] == baseline["influence"]
    assert partial["performers"] == changed["performers"]
    assert partial["lowerText"] == changed["lowerText"]
    assert reset(auth, scope="all")["stage"] == baseline


@pytest.mark.parametrize("reset_environment", [False, True])
def test_selected_saved_response_can_return_after_live_influence_was_removed(tmp_path, reset_environment):
    recorded = []
    auth = authority(tmp_path, record=lambda kind, data, **kw: recorded.append(data) or 1)
    publish(auth, scene())
    baseline = save(auth)["stage"]
    changed = deepcopy(baseline)
    changed.pop("influence")
    for performer in changed["performers"]:
        performer.pop("influence")
        performer.pop("response")
    changed["performers"][1]["position"][0] = 0.8
    publish(auth, changed, **tokens(auth))

    result = reset(auth, performer_ids=["p1"], reset_environment=reset_environment)

    assert result["stage"]["performers"][0] == baseline["performers"][0]
    assert result["stage"]["performers"][1] == changed["performers"][1]
    if reset_environment:
        assert result["stage"]["influence"] == baseline["influence"]
    else:
        # Restoring one actor must not turn the old shared wind back on.
        assert result["stage"]["influence"]["enabled"] is False
        assert result["stage"]["influence"]["wind_mps"] == [0.0, 0.0, 0.0]
    assert PerformanceFrame.model_validate(result["stage"]).stage() == result["stage"]
    assert recorded[-1]["stage"] == result["stage"]


@pytest.mark.parametrize("scope", ["selected", "all"])
def test_reset_preserves_asserted_blackout_in_stage_and_recording(tmp_path, scope):
    recorded = []
    auth = authority(tmp_path, record=lambda kind, data, **kw: recorded.append(data) or 1)
    publish(auth, scene())
    baseline = save(auth)["stage"]
    changed = deepcopy(baseline)
    changed["blackout"] = True
    changed["performers"][0]["position"][0] = 0.6
    publish(auth, changed, **tokens(auth))

    selection = {"performer_ids": ["p1"]} if scope == "selected" else {}
    restored = reset(auth, scope=scope, **selection)["stage"]

    assert restored["blackout"] is True
    assert restored["performers"][0] == baseline["performers"][0]
    assert auth.snapshot()[1]["stage"]["blackout"] is True
    assert recorded[-1]["stage"] == restored
    # An explicit later blackout change is still honored by the same owner.
    restored["blackout"] = False
    publish(auth, restored, **tokens(auth))
    assert reset(auth, scope="all")["stage"]["blackout"] is False


def test_baseline_and_command_epoch_survive_restart_without_replacing_take_files(tmp_path):
    take = tmp_path / "take.json"
    take.write_text('{"original":true}\n')
    auth = authority(tmp_path)
    publish(auth, scene())
    first = save(auth)
    loaded = authority(tmp_path)
    assert loaded.state()["baseline"]["available"] is True
    assert loaded.state()["generation"] == first["generation"]
    changed = deepcopy(first["stage"])
    changed["performers"][0]["position"][0] = 0.9
    publish(loaded, changed, **tokens(loaded))
    assert reset(loaded, scope="all")["stage"] == first["stage"]
    assert take.read_text() == '{"original":true}\n'


def test_stale_frames_and_commands_are_rejected_atomically_after_reset(tmp_path):
    kept = []
    auth = authority(tmp_path, record=lambda k, d, **kw: kept.append(d) or 1)
    publish(auth, scene())
    save(auth)
    stale = tokens(auth)
    reset(auth, scope="all")
    before, count = auth.state(), len(kept)
    with pytest.raises(HTTPException) as error:
        publish(auth, scene(), **stale)
    assert error.value.status_code == 409
    with pytest.raises(HTTPException):
        publish(auth, scene())
    with pytest.raises(HTTPException):
        auth.save_baseline(BaselineCommand(**stale), actor="director")
    current = PerformanceFrame.model_validate({**scene(), **tokens(auth)})
    old = PerformanceFrame.model_validate({**scene(), **stale})
    with pytest.raises(HTTPException):
        auth.publish([current, old], actor="director")
    assert auth.state()["sequence"] == before["sequence"]
    assert auth.state()["stage"] == before["stage"]
    assert len(kept) == count
    assert publish(auth, scene(), **tokens(auth))["ok"] is True


def test_missing_baseline_wrong_package_and_missing_selection_are_clear(tmp_path):
    auth = authority(tmp_path)
    publish(auth, scene())
    with pytest.raises(HTTPException, match="baseline"):
        reset(auth, scope="all")
    save(auth)
    with pytest.raises(ValidationError):
        BackToOneCommand(scope="selected", **tokens(auth))
    with pytest.raises(HTTPException, match="unknown"):
        reset(auth, performer_ids=["absent"])
    changed = scene()
    changed["package"] = "news"
    publish(auth, changed, **tokens(auth))
    with pytest.raises(HTTPException, match="package"):
        reset(auth, scope="all")


def test_failed_baseline_or_reset_write_is_retryable_without_changing_live_state(tmp_path, monkeypatch):
    import modules.performance_capture as capture
    auth = authority(tmp_path)
    publish(auth, scene())
    before = auth.state()
    original = capture.write_json

    def fail(*args, **kwargs):
        raise OSError("disk full")

    monkeypatch.setattr(capture, "write_json", fail)
    with pytest.raises(HTTPException) as error:
        save(auth)
    assert error.value.status_code == 503
    assert auth.state()["generation"] == before["generation"]
    assert not auth.state()["baseline"]["available"]
    monkeypatch.setattr(capture, "write_json", original)
    save(auth)
    changed = scene()
    changed["performers"][0]["position"][0] = 0.9
    publish(auth, changed, **tokens(auth))
    before = auth.state()
    stored = (tmp_path / "baseline.json").read_bytes()
    monkeypatch.setattr(capture, "write_json", fail)
    with pytest.raises(HTTPException):
        reset(auth, scope="all")
    assert auth.state()["stage"] == before["stage"]
    assert auth.state()["generation"] == before["generation"]
    assert auth.state()["sequence"] == before["sequence"]
    assert (tmp_path / "baseline.json").read_bytes() == stored
    monkeypatch.setattr(capture, "write_json", original)
    assert reset(auth, scope="all")["stage"]["performers"][0]["position"][0] == 0.31


def test_a_second_authority_cannot_replace_another_saved_baseline(tmp_path):
    first, stale = authority(tmp_path), authority(tmp_path)
    publish(first, scene())
    changed = scene()
    changed["performers"][0]["position"][0] = 0.9
    publish(stale, changed)
    save(first)
    persisted = (tmp_path / "baseline.json").read_bytes()
    with pytest.raises(HTTPException) as error:
        save(stale)
    assert error.value.status_code == 409
    assert "another stage owner" in str(error.value.detail).lower()
    assert (tmp_path / "baseline.json").read_bytes() == persisted
    assert stale.state()["generation"] == 0
    assert reset(first, scope="all")["stage"]["performers"][0]["position"][0] == 0.31


def test_corrupt_saved_baseline_is_reported_and_preserved(tmp_path):
    path = tmp_path / "baseline.json"
    path.write_text("{not valid JSON\n")
    auth = authority(tmp_path)
    assert auth.state()["storage_error"]
    publish(auth, scene())
    with pytest.raises(HTTPException) as error:
        save(auth)
    assert error.value.status_code == 503
    assert path.read_text() == "{not valid JSON\n"


def test_state_snapshots_recorder_and_reset_results_are_detached(tmp_path):
    def corrupt_record(kind, data, **kwargs):
        data["stage"]["performers"][0]["position"][0] = 0.99
        return 1
    auth = authority(tmp_path, record=corrupt_record)
    publish(auth, scene())
    assert auth.state()["stage"]["performers"][0]["position"][0] == 0.31
    result = save(auth)
    result["stage"]["performers"][0]["position"][0] = 0.98
    snapshot = auth.snapshot()
    snapshot[1]["stage"]["performers"][0]["position"][0] = 0.97
    auth.state()["stage"]["performers"][0]["position"][0] = 0.96
    assert reset(auth, scope="all")["stage"]["performers"][0]["position"][0] == 0.31


def test_recorded_responses_survive_show_timeline_without_recomputing_physics(tmp_path):
    path = tmp_path / SHOW_DATA_FILE
    exact = PerformanceFrame.model_validate(scene()).stage()
    recorder = ShowDataRecorder(path, {"session_id": "s"})
    recorder.open()
    auth = authority(tmp_path, record=lambda kind, data, **kw: int(recorder.record(kind, data, **kw)))
    publish(auth, scene())
    recorder.close()
    timeline = ShowTimeline.read(path)
    assert timeline.stage_at(3.0) == exact
    assert timeline.stage_at(3.0)["performers"][0]["response"]["hair_offset_m"] == [0.08, 0.0, 0.0]


def test_pete_uses_the_original_allowed_asset_and_other_asset_paths_stay_blocked():
    stage = scene()
    pete = "/assets/pete_avatar_pubcast_v56.glb"
    stage["performers"][0]["avatar_url"] = pete
    assert PerformanceFrame.model_validate(stage).performers[0].avatar_url == pete
    original = _serve_path(pete)
    assert original is not None and original.name == "pete_avatar_pubcast_v56.glb"
    manifest = _source_asset_manifest([stage])
    assert manifest[pete]["bytes"] == original.stat().st_size
    assert len(manifest[pete]["sha256"]) == 64
    for path in ("/assets/secret.glb", "/assets/../main.py", "/assets/%2e%2e/main.py",
                 "/assets/pete_avatar_pubcast_v56.glb/../main.py"):
        stage["performers"][0]["avatar_url"] = path
        with pytest.raises(ValidationError):
            PerformanceFrame.model_validate(stage)
        assert _serve_path(path) is None


def headers(user="director", role="mod"):
    return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": role})}


def test_real_control_routes_require_login_and_obey_current_director_authorizer(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    auth = authority(tmp_path)
    publish(auth, scene())

    def authorize(identity):
        return identity["user_id"] in {"director", "delegate"}

    app = FastAPI()
    app.include_router(create_performance_router(auth, authorize_control=authorize))
    client = TestClient(app)
    assert client.post("/api/performance/baseline", json=tokens(auth)).status_code == 401
    assert client.post("/api/performance/baseline", headers=headers("other", "owner"), json=tokens(auth)).status_code == 403
    saved = client.post("/api/performance/baseline", headers=headers(), json=tokens(auth))
    assert saved.status_code == 200, saved.text
    result = client.post("/api/performance/back-to-one", headers=headers("delegate", "viewer"),
                         json={"scope": "selected", "performer_ids": ["p1"], **tokens(auth)})
    assert result.status_code == 200, result.text
    assert result.json()["stage"]["performers"][0]["influence"]["face_gain"] == 0.0
    assert client.get("/api/performance/state", headers=headers("delegate", "viewer")).status_code == 200
    stage = {**scene(), **tokens(auth)}
    assert client.put("/api/performance/frame", headers=headers("delegate", "viewer"), json=stage).status_code == 200
    assert client.put("/api/performance/frame", headers=headers("other", "owner"), json=stage).status_code == 403
