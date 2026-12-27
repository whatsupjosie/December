"""Real-file attempt preservation, frozen Cut retries and restart recovery."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError
import json
from pathlib import Path
from threading import Barrier, Event

import pytest

from modules import voxel_studio as voxel
from modules.voxel_studio import SceneObjectInstance, VoxelStudio


@pytest.fixture
def capture(tmp_path):
    studio = VoxelStudio(tmp_path)
    scene = studio.create_scene("rehearsal")
    scene.live_instances.append(SceneObjectInstance(
        instance_id="chair", object_id="chair-source", world_position=(1, 2, 3), tags=["original"],
    ))
    studio.slate("director")
    return studio, scene


def scene_directory(tmp_path, scene):
    return tmp_path / "scenes" / scene.scene_id


def read_record(tmp_path, scene, recording_id):
    return json.loads((scene_directory(tmp_path, scene) / "takes" / recording_id / "record.json").read_text())


def test_distinct_attempts_survive_reset_and_restart(capture, tmp_path):
    studio, scene = capture
    directory = scene_directory(tmp_path, scene)
    baseline = (directory / "slate_1.json").read_bytes()
    studio.action()
    scene.log_event("first_performance", text="keep first")
    first = studio.cut()
    first_files = {name: (directory / name).read_bytes() for name in ("cut_1.json", "journey_1.json")}

    studio.reset_to_take_1()
    studio.action()
    scene.log_event("second_performance", text="keep second")
    second = studio.cut()
    second_record = read_record(tmp_path, scene, second["recording_id"])
    second_files = {name: (directory / name).read_bytes() for name in second_record["exports"].values()}

    reopened = VoxelStudio(tmp_path)
    restored = reopened.load_scene(scene.scene_id)
    reopened.action()
    restored.log_event("third_performance", text="keep third")
    third = reopened.cut()

    assert len({first["recording_id"], second["recording_id"], third["recording_id"]}) == 3
    # Local storage identity is independent of the director's unchanged label.
    assert {first["take"], second["take"], third["take"]} == {1}
    assert len(reopened.list_takes()) == 3
    for name, original in {**first_files, **second_files}.items():
        assert (directory / name).read_bytes() == original
    assert (directory / "slate_1.json").read_bytes() == baseline
    for index, summary in enumerate((first, second, third), start=1):
        record = reopened.get_take(summary["recording_id"])
        assert record["phase"] == "complete"
        assert [e["event_type"] for e in record["journey"]] == [
            "action", ("first", "second", "third")[index - 1] + "_performance", "cut",
        ]


@pytest.mark.parametrize("blocked_export", ["journey", "cut"])
def test_real_filesystem_failure_recovers_same_frozen_cut_after_restart(capture, tmp_path, blocked_export):
    studio, scene = capture
    studio.action()
    rid = scene.recording_id
    scene.log_event("performance", nested={"chosen": [1, 2, 3]})
    scene.fragments["chair"] = [{"position": [1, 2, 3]}]
    destination = scene_directory(tmp_path, scene) / f"{blocked_export}_1.json"
    destination.mkdir()  # Actual destination failure, not a replacement writer.

    with pytest.raises(OSError):
        studio.cut()

    frozen = read_record(tmp_path, scene, rid)
    assert frozen["phase"] == "finalizing"
    assert not scene.is_action and not scene.is_cut and scene.cut_pending
    assert studio.status()["active_scene"]["cut_pending"] is True
    with pytest.raises(RuntimeError, match="persistence"):
        studio.action()
    with pytest.raises(RuntimeError, match="persistence"):
        scene.log_event("after_cut")

    # Mutable public state and caller views cannot redirect the pending result.
    scene.live_instances[0].tags.append("late mutation")
    scene.fragments["chair"][0]["position"][0] = 999
    scene.journey[1].payload["nested"]["chosen"][0] = 999
    restored_studio = VoxelStudio(tmp_path)
    restored = restored_studio.load_scene(scene.scene_id)
    assert restored.cut_pending and restored.recording_id == rid
    assert restored.live_instances[0].tags == ["original"]
    destination.rmdir()

    recovered = restored_studio.cut()
    committed = read_record(tmp_path, scene, rid)
    assert recovered == frozen["cut"]
    assert committed == {**frozen, "phase": "complete"}
    assert restored.is_cut and not restored.cut_pending
    assert sum(e["event_type"] == "cut" for e in committed["journey"]) == 1
    for kind in ("journey", "cut"):
        assert json.loads((scene_directory(tmp_path, scene) / committed["exports"][kind]).read_text()) == committed[kind]


@pytest.mark.parametrize("fail_phase", ["finalizing", "complete"])
def test_record_publication_failure_remains_retryable(capture, tmp_path, monkeypatch, fail_phase):
    studio, scene = capture
    studio.action()
    rid = scene.recording_id
    scene.log_event("performance")
    real_write = voxel.write_json

    def fail_record(path, payload):
        if path.name == "record.json" and payload["phase"] == fail_phase:
            raise OSError("injected record publication failure")
        return real_write(path, payload)

    with monkeypatch.context() as fault:
        fault.setattr(voxel, "write_json", fail_record)
        with pytest.raises(OSError, match="record publication"):
            studio.cut()
    frozen = json.loads(scene._take_record_json)
    assert frozen["phase"] == "finalizing" and scene.cut_state is None
    assert not scene.is_cut
    on_disk = read_record(tmp_path, scene, rid)
    assert on_disk["phase"] == ("recording" if fail_phase == "finalizing" else "finalizing")
    if fail_phase == "complete":
        studio = VoxelStudio(tmp_path)
        studio.load_scene(scene.scene_id)

    result = studio.cut()
    assert result == frozen["cut"]
    assert read_record(tmp_path, scene, rid) == {**frozen, "phase": "complete"}


def test_successful_commit_followed_by_lost_acknowledgement_recovers(capture, tmp_path, monkeypatch):
    studio, scene = capture
    studio.action()
    real_write = voxel.write_json

    def lose_ack(path, payload):
        real_write(path, payload)
        if path.name == "record.json" and payload["phase"] == "complete":
            raise OSError("acknowledgement lost after durable commit")

    with monkeypatch.context() as fault:
        fault.setattr(voxel, "write_json", lose_ack)
        with pytest.raises(OSError, match="acknowledgement"):
            studio.cut()
    before = read_record(tmp_path, scene, scene.recording_id)
    assert before["phase"] == "complete" and scene.cut_pending

    def no_more_writes(*args):
        raise AssertionError("A committed recording must not be rewritten on acknowledgement retry")

    monkeypatch.setattr(voxel, "write_json", no_more_writes)
    assert studio.cut() == before["cut"]
    assert scene.is_cut and not scene.cut_pending


def test_repeated_cut_is_idempotent_and_all_returned_views_are_detached(capture, tmp_path, monkeypatch):
    studio, scene = capture
    studio.action()
    scene.fragments["chair"] = [{"velocity": [1, 2, 3]}]
    scene.log_event("performance", nested={"amount": [5]})
    result = studio.cut()
    rid = result["recording_id"]
    original = read_record(tmp_path, scene, rid)
    record_path = scene_directory(tmp_path, scene) / "takes" / rid / "record.json"
    original_bytes = record_path.read_bytes()
    result["recording_id"] = "wrong_recording"
    result["instances"][0]["tags"].append("caller")
    result["fragments"]["chair"][0]["velocity"][0] = 99
    scene.cut_state["take"] = 999
    scene.cut_state["fragments"]["chair"][0]["velocity"][0] = 77
    exported = studio.get_take(rid)
    exported["journey"][1]["payload"]["nested"]["amount"][0] = 9

    def no_clock():
        raise AssertionError("Idempotent Cut must not recalculate time")

    monkeypatch.setattr(voxel.time, "time", no_clock)
    assert studio.cut() == original["cut"]
    assert record_path.read_bytes() == original_bytes
    assert scene.fragments["chair"][0]["velocity"] == [1, 2, 3]
    assert scene.live_instances[0].tags == ["original"]


def test_action_after_cut_starts_a_clean_attempt_without_reusing_history(capture):
    studio, scene = capture
    studio.action()
    scene.log_event("first")
    first = studio.cut()
    studio.action()
    assert scene.is_action and not scene.is_cut and scene.cut_state is None
    assert [event.event_type for event in scene.journey] == ["action"]
    scene.log_event("second")
    second = studio.cut()
    assert second["recording_id"] != first["recording_id"]
    assert [event["event_type"] for event in studio.get_take(first["recording_id"])["journey"]] == ["action", "first", "cut"]


def test_reset_cannot_discard_failed_finalization(capture, tmp_path):
    studio, scene = capture
    studio.action()
    scene.live_instances[0].world_position = (5, 6, 7)
    blocked = scene_directory(tmp_path, scene) / "cut_1.json"
    blocked.mkdir()
    with pytest.raises(OSError):
        studio.reset_to_take_1()
    rid = scene.recording_id
    frozen = read_record(tmp_path, scene, rid)
    assert scene.cut_pending and scene.live_instances[0].world_position == (5, 6, 7)
    blocked.rmdir()
    studio.reset_to_take_1()
    assert scene.recording_id is None and not scene.cut_pending
    assert scene.live_instances[0].world_position == (1, 2, 3)
    assert read_record(tmp_path, scene, rid) == {**frozen, "phase": "complete"}


def test_unloading_a_rolling_scene_preserves_it_first(capture):
    studio, scene = capture
    studio.action()
    rid = scene.recording_id
    scene.log_event("preserve before unload")
    replacement = studio.create_scene("another scene")
    assert replacement is studio.current_scene and replacement is not scene
    record = studio.get_take(rid, scene.scene_id)
    assert record["phase"] == "complete"
    assert record["journey"][1]["event_type"] == "preserve before unload"


def test_legacy_take_files_are_preserved_byte_for_byte(capture, tmp_path):
    studio, scene = capture
    directory = scene_directory(tmp_path, scene)
    original_cut = b'{"take":1,"legacy":"keep exact bytes"}\n'
    original_journey = b'[{"legacy":"keep this too"}]\n'
    (directory / "cut_1.json").write_bytes(original_cut)
    (directory / "journey_1.json").write_bytes(original_journey)
    reloaded = VoxelStudio(tmp_path)
    reloaded.load_scene(scene.scene_id)
    reloaded.action()
    saved = reloaded.cut()
    record = reloaded.get_take(saved["recording_id"])
    assert record["exports"]["cut"] != "cut_1.json"
    assert record["exports"]["journey"] != "journey_1.json"
    assert (directory / "cut_1.json").read_bytes() == original_cut
    assert (directory / "journey_1.json").read_bytes() == original_journey


def test_upstream_recording_identity_and_take_label_are_preserved(capture):
    studio, scene = capture
    studio.action(recording_id="production_recording_123", take="03B")
    result = studio.cut()
    assert result["recording_id"] == "production_recording_123"
    assert result["take"] == "03B" and result["baseline_take"] == 1
    assert scene.slate.take == 1
    with pytest.raises(FileExistsError):
        studio.action(recording_id="production_recording_123", take="04")
    assert studio.get_take("production_recording_123")["cut"] == result


def test_two_scene_owners_preserve_distinct_attempts_concurrently(capture, tmp_path):
    original, scene = capture
    second = VoxelStudio(tmp_path)
    second.load_scene(scene.scene_id)
    barrier = Barrier(2)

    def perform(studio):
        barrier.wait(timeout=5)
        studio.action()
        studio.current_scene.log_event("performance", recording=studio.current_scene.recording_id)
        return studio.cut()

    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(perform, owner) for owner in (original, second)]
        results = [future.result(timeout=10) for future in futures]
    assert results[0]["recording_id"] != results[1]["recording_id"]
    records = original.list_takes()
    assert len(records) == 2 and all(record["phase"] == "complete" for record in records)
    assert len({record["exports"]["cut"] for record in records}) == 2
    assert len({record["exports"]["journey"] for record in records}) == 2
    for record in records:
        directory = scene_directory(tmp_path, scene)
        assert json.loads((directory / record["exports"]["cut"]).read_text()) == record["cut"]
        assert json.loads((directory / record["exports"]["journey"]).read_text()) == record["journey"]


def test_two_recovery_owners_finish_the_same_frozen_attempt(capture, tmp_path):
    original, scene = capture
    original.action()
    scene.log_event("performance", preserve="one frozen payload")
    blocked = scene_directory(tmp_path, scene) / "cut_1.json"
    blocked.mkdir()
    with pytest.raises(OSError):
        original.cut()
    frozen = original.get_take(scene.recording_id)
    owners = [VoxelStudio(tmp_path), VoxelStudio(tmp_path)]
    for owner in owners:
        owner.load_scene(scene.scene_id, recording_id=scene.recording_id)
    blocked.rmdir()
    barrier = Barrier(2)

    def finish(owner):
        barrier.wait(timeout=5)
        return owner.cut()

    with ThreadPoolExecutor(max_workers=2) as workers:
        futures = [workers.submit(finish, owner) for owner in owners]
        summaries = [future.result(timeout=10) for future in futures]
    assert summaries == [frozen["cut"], frozen["cut"]]
    assert original.get_take(scene.recording_id) == {**frozen, "phase": "complete"}
    for kind in ("journey", "cut"):
        assert json.loads((scene_directory(tmp_path, scene) / frozen["exports"][kind]).read_text()) == frozen[kind]


def test_overlapping_slate_calls_keep_one_identical_disk_and_memory_baseline(tmp_path, monkeypatch):
    studio = VoxelStudio(tmp_path)
    scene = studio.create_scene("overlapping publication")
    first_write, release_first = Event(), Event()
    second_started = Event()
    real_write = voxel.write_json

    def held_first_write(path, payload):
        if path.name == "slate_1.json" and payload["director"] == "first":
            first_write.set()
            assert release_first.wait(timeout=5)
        real_write(path, payload)

    def publish(director):
        if director == "second":
            second_started.set()
        try:
            return studio.slate(director)
        except RuntimeError as error:
            return error

    monkeypatch.setattr(voxel, "write_json", held_first_write)
    with ThreadPoolExecutor(max_workers=2) as workers:
        first = workers.submit(publish, "first")
        assert first_write.wait(timeout=5)
        second = workers.submit(publish, "second")
        assert second_started.wait(timeout=5)
        try:
            # A serialized loser stays pending until the winner publishes.
            second.result(timeout=0.2)
        except TimeoutError:
            pass
        finally:
            release_first.set()
        results = [future.result(timeout=5) for future in (first, second)]

    assert sum(isinstance(result, RuntimeError) for result in results) == 1
    saved = json.loads((scene_directory(tmp_path, scene) / "slate_1.json").read_text())
    assert saved == scene._published_slate().to_dict()
    studio.action()
    completed = studio.cut()
    restarted = VoxelStudio(tmp_path)
    assert restarted.load_scene(scene.scene_id, recording_id=completed["recording_id"]).is_cut


def test_completed_take_can_be_reopened_and_cut_retried(capture, tmp_path):
    studio, scene = capture
    studio.action()
    scene.live_instances[0].world_position = (9, 8, 7)
    saved = studio.cut()
    reopened = VoxelStudio(tmp_path)
    restored = reopened.load_scene(scene.scene_id, recording_id=saved["recording_id"])
    assert restored.is_cut and restored.live_instances[0].world_position == (9, 8, 7)
    assert reopened.cut() == saved


def test_multiple_pending_takes_require_explicit_identity(capture, tmp_path):
    first, scene = capture
    second = VoxelStudio(tmp_path)
    second.load_scene(scene.scene_id)
    pending = []
    for owner in (first, second):
        owner.action()
        record = owner.get_take(owner.current_scene.recording_id)
        path = scene_directory(tmp_path, scene) / record["exports"]["cut"]
        path.mkdir()
        with pytest.raises(OSError):
            owner.cut()
        pending.append((record["recording_id"], path))
    reopened = VoxelStudio(tmp_path)
    keep = reopened.create_scene("keep current on ambiguous recovery")
    with pytest.raises(RuntimeError, match="Several Cuts"):
        reopened.load_scene(scene.scene_id)
    assert reopened.current_scene is keep
    for rid, path in pending:
        reopened.load_scene(scene.scene_id, recording_id=rid)
        path.rmdir()
        assert reopened.cut()["recording_id"] == rid


@pytest.mark.parametrize("invalid", ["../outside", "a/b", "", "short"])
def test_invalid_recording_identity_cannot_escape_or_start(capture, invalid):
    studio, scene = capture
    with pytest.raises(ValueError, match="recording ID"):
        studio.action(recording_id=invalid)
    assert not scene.is_action and scene.recording_id is None


def test_changed_start_record_is_not_overwritten(capture, tmp_path):
    studio, scene = capture
    studio.action()
    path = scene_directory(tmp_path, scene) / "takes" / scene.recording_id / "record.json"
    changed = json.loads(path.read_text())
    changed["take"] = "another owner's edit"
    path.write_text(json.dumps(changed))
    before = path.read_bytes()
    with pytest.raises(RuntimeError, match="changed"):
        studio.cut()
    assert path.read_bytes() == before
    assert scene.cut_pending and not scene.is_cut


def test_nonserializable_cut_does_not_claim_to_have_stopped(capture):
    studio, scene = capture
    studio.action()
    scene.fragments["bad"] = [{"value": float("nan")}]
    with pytest.raises(ValueError):
        studio.cut()
    assert scene.is_action and not scene.cut_pending and not scene.is_cut
    scene.fragments.clear()
    saved = studio.cut()
    assert saved["fragments"] == {}


def test_invalid_serializable_journey_cannot_publish_an_unreadable_take(capture, tmp_path):
    studio, scene = capture
    studio.action()
    path = scene_directory(tmp_path, scene) / "takes" / scene.recording_id / "record.json"
    original = path.read_bytes()
    scene.journey[0].event_type = None

    with pytest.raises(ValueError, match="journey"):
        studio.cut()

    assert scene.is_action and not scene.cut_pending and not scene.is_cut
    assert path.read_bytes() == original
    assert not (scene_directory(tmp_path, scene) / "cut_1.json").exists()
    scene.journey[0].event_type = "action"
    saved = studio.cut()
    assert studio.get_take(saved["recording_id"])["phase"] == "complete"


def test_event_racing_with_cut_is_recorded_or_explicitly_refused(capture, monkeypatch):
    studio, scene = capture
    studio.action()
    freezing, release = Event(), Event()
    real_dumps = json.dumps

    def held_freeze(value, *args, **kwargs):
        if (isinstance(value, dict) and value.get("schema") == "pubcast.voxel-take.v1"
                and value.get("phase") == "finalizing" and not freezing.is_set()):
            freezing.set()
            assert release.wait(timeout=5)
        return real_dumps(value, *args, **kwargs)

    def append_event():
        try:
            return scene.log_event("raced_with_cut", preserve="accepted fact")
        except RuntimeError as error:
            return error

    monkeypatch.setattr(json, "dumps", held_freeze)
    with ThreadPoolExecutor(max_workers=2) as workers:
        finishing = workers.submit(studio.cut)
        assert freezing.wait(timeout=5)
        logging = workers.submit(append_event)
        try:
            logging.result(timeout=0.2)
        except TimeoutError:
            pass
        finally:
            release.set()
        cut = finishing.result(timeout=5)
        event = logging.result(timeout=5)

    saved = studio.get_take(cut["recording_id"])
    if not isinstance(event, RuntimeError):
        assert event.event_id in {item["event_id"] for item in saved["journey"]}, "An accepted event was lost at Cut"
    assert scene.journey[-1].event_type == "cut"


def test_completed_cut_refuses_new_events_until_reset_or_action(capture):
    studio, scene = capture
    # Setup facts before Action remain supported, as does setup after a reset.
    scene.log_event("setup")
    studio.action()
    cut = studio.cut()
    with pytest.raises(RuntimeError, match="Cut"):
        scene.log_event("after_completed_cut")
    assert len(scene.journey) == cut["event_count"]
    studio.reset_to_take_1()
    assert scene.log_event("new_setup").event_type == "new_setup"
    studio.action()
    assert scene.log_event("next_performance").event_type == "next_performance"


def test_pending_cut_refuses_scene_events_without_mutating_fragments(capture, tmp_path):
    studio, scene = capture
    studio.save_object(voxel.VoxelObject(object_id="chair-source", name="setup prop"))
    studio.action()
    (scene_directory(tmp_path, scene) / "cut_1.json").mkdir()
    with pytest.raises(OSError):
        studio.cut()
    with pytest.raises(RuntimeError, match="persistence"):
        studio.detonate("chair")
    assert scene.fragments == {}


def test_failed_action_write_can_retry_the_same_upstream_id(capture, monkeypatch):
    studio, scene = capture
    real_write = voxel.write_json

    def fail_start(path, payload):
        if path.name == "record.json":
            raise OSError("recording start could not be written")
        real_write(path, payload)

    with monkeypatch.context() as fault:
        fault.setattr(voxel, "write_json", fail_start)
        with pytest.raises(OSError, match="start"):
            studio.action(recording_id="production_retry_123")
    assert not scene.is_action and scene.recording_id is None
    studio.action(recording_id="production_retry_123")
    assert studio.cut()["recording_id"] == "production_retry_123"


def test_failed_export_reservation_does_not_strand_the_recording_id(capture, monkeypatch):
    studio, scene = capture
    real_mkdir = Path.mkdir

    def fail_legacy_reservation(path, *args, **kwargs):
        if path.name == ".legacy_take_1":
            raise OSError("storage failed while reserving compatibility exports")
        return real_mkdir(path, *args, **kwargs)

    with monkeypatch.context() as fault:
        fault.setattr(Path, "mkdir", fail_legacy_reservation)
        with pytest.raises(OSError, match="reserving"):
            studio.action(recording_id="upstream_reservation_retry")
    assert not scene.is_action and scene.recording_id is None
    studio.action(recording_id="upstream_reservation_retry")
    assert studio.cut()["recording_id"] == "upstream_reservation_retry"


def test_invalid_pending_record_does_not_replace_current_scene(capture, tmp_path):
    studio, scene = capture
    studio.action()
    rid = scene.recording_id
    (scene_directory(tmp_path, scene) / "cut_1.json").mkdir()
    with pytest.raises(OSError):
        studio.cut()
    path = scene_directory(tmp_path, scene) / "takes" / rid / "record.json"
    saved = json.loads(path.read_text())
    saved["exports"]["cut"] = "../../outside.json"
    path.write_text(json.dumps(saved))

    reopened = VoxelStudio(tmp_path)
    current = reopened.create_scene("keep this")
    with pytest.raises(ValueError, match="export path"):
        reopened.load_scene(scene.scene_id)
    assert reopened.current_scene is current
