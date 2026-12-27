"""Lesson qualifications survive storage or fail before any change is saved.

All records and tokens are synthetic. The HTTP checks exercise the real router,
authentication dependency, spine and disk store in a disposable app; they do not
claim browser acceptance or language-model understanding.
"""

import asyncio
import json

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from modules.auth import create_access_token
from modules.pubpartner_core import PubPartnerSpine
from modules.pubpartner_relationship import RelationshipEngine
from modules.smollm_prompt import render_chat


USER = "synthetic-qualification-owner"
FRIEND = "alex"
TEXT = "Ask before travel jokes"
OVERSIZED = ["Ordinary context. " * 15 + "Never joke about the recent accident."]
TOO_MANY = [f"Keep qualification {index}." for index in range(21)]


def _snapshot(root):
    return {str(path.relative_to(root)): path.read_bytes()
            for path in root.rglob("*") if path.is_file()}


def _add(engine, exceptions):
    return engine.add_lesson(
        user_id=USER, friend_id=FRIEND, text=TEXT, kind="boundary",
        status="confirmed", exceptions=exceptions, evidence_ids=["synthetic-review"],
    )["lesson"]


@pytest.mark.parametrize("exceptions, message", [
    (OVERSIZED, "240"),
    (TOO_MANY, "20"),
])
def test_new_lesson_rejects_qualification_loss_before_creating_pair(tmp_path, exceptions, message):
    engine = RelationshipEngine(tmp_path)
    before_paths = set(engine.root.rglob("*"))
    with pytest.raises(ValueError, match=message):
        _add(engine, exceptions)
    assert set(engine.root.rglob("*")) == before_paths


@pytest.mark.parametrize("exceptions, message", [
    (OVERSIZED, "240"),
    (TOO_MANY, "20"),
])
def test_duplicate_add_rejects_overflow_without_updating_existing_lesson(tmp_path, exceptions, message):
    engine = RelationshipEngine(tmp_path)
    original = _add(engine, ["Ask in this conversation."])
    before = _snapshot(engine.root)
    with pytest.raises(ValueError, match=message):
        _add(engine, exceptions)
    assert _snapshot(engine.root) == before
    assert RelationshipEngine(tmp_path).list_lessons(
        user_id=USER, friend_id=FRIEND,
    )["lessons"] == [original]


@pytest.mark.parametrize("original_exceptions", [[], ["Ask in this conversation."]])
def test_duplicate_add_requires_explicit_update_for_changed_qualifications(tmp_path, original_exceptions):
    engine = RelationshipEngine(tmp_path)
    original = engine.add_lesson(
        user_id=USER, friend_id=FRIEND, text=TEXT, kind="boundary",
        status="provisional", confidence=0.25, exceptions=original_exceptions,
        evidence_ids=["synthetic-original"],
    )["lesson"]
    before = _snapshot(engine.root)
    with pytest.raises(ValueError, match="update the existing lesson"):
        engine.add_lesson(
            user_id=USER, friend_id=FRIEND, text=TEXT, kind="boundary",
            status="confirmed", confidence=0.95,
            exceptions=["Only after an explicit invitation in this conversation."],
            evidence_ids=["synthetic-new-review"],
        )
    assert _snapshot(engine.root) == before
    # Reopen from disk: evidence, confidence, status, timestamps and version all
    # remain as they were before the rejected attempt.
    assert RelationshipEngine(tmp_path).list_lessons(
        user_id=USER, friend_id=FRIEND,
    )["lessons"] == [original]


@pytest.mark.parametrize("exception_args", [
    {},
    {"exceptions": None},
    {"exceptions": []},
    {"exceptions": ["  "]},
    {"exceptions": ["Ask in this conversation."]},
])
def test_duplicate_add_keeps_qualifications_when_unspecified_empty_or_identical(tmp_path, exception_args):
    engine = RelationshipEngine(tmp_path)
    original = engine.add_lesson(
        user_id=USER, friend_id=FRIEND, text=TEXT, kind="boundary",
        status="provisional", confidence=0.25,
        exceptions=["Ask in this conversation."], evidence_ids=["synthetic-original"],
    )["lesson"]
    result = engine.add_lesson(
        user_id=USER, friend_id=FRIEND, text=TEXT, kind="boundary",
        status="confirmed", confidence=0.95, evidence_ids=["synthetic-new-review"],
        **exception_args,
    )
    assert result["ok"] and result["created"] is False
    lesson = result["lesson"]
    assert lesson["lesson_id"] == original["lesson_id"]
    assert lesson["exceptions"] == original["exceptions"]
    assert lesson["version"] == original["version"] + 1
    assert lesson["evidence_ids"] == ["synthetic-original", "synthetic-new-review"]
    assert lesson["confidence"] == 0.95 and lesson["status"] == "confirmed"
    assert RelationshipEngine(tmp_path).list_lessons(
        user_id=USER, friend_id=FRIEND,
    )["lessons"] == [lesson]


@pytest.mark.parametrize("exceptions, message", [
    (OVERSIZED, "240"),
    (TOO_MANY, "20"),
])
def test_update_rejects_overflow_without_changing_text_or_version(tmp_path, exceptions, message):
    engine = RelationshipEngine(tmp_path)
    original = _add(engine, ["Ask in this conversation."])
    before = _snapshot(engine.root)
    with pytest.raises(ValueError, match=message):
        engine.update_lesson(
            user_id=USER, friend_id=FRIEND, lesson_id=original["lesson_id"],
            patch={"text": "A changed preference", "exceptions": exceptions},
        )
    assert _snapshot(engine.root) == before
    assert RelationshipEngine(tmp_path).list_lessons(
        user_id=USER, friend_id=FRIEND,
    )["lessons"] == [original]


def test_update_rejects_overflow_before_creating_unknown_pair(tmp_path):
    engine = RelationshipEngine(tmp_path)
    before_paths = set(engine.root.rglob("*"))
    with pytest.raises(ValueError, match="240"):
        engine.update_lesson(
            user_id=USER, friend_id=FRIEND, lesson_id="unknown-lesson",
            patch={"exceptions": OVERSIZED},
        )
    assert set(engine.root.rglob("*")) == before_paths


def test_exact_limit_qualifications_survive_restart_update_and_prompt_delivery(tmp_path):
    # Preserve punctuation, whitespace and the final condition at the limit.
    ending = "\nUnless the person invites it.  "
    longest = "Q" * (240 - len(ending)) + ending
    exceptions = [f"Qualification {index}." for index in range(19)] + [longest]
    engine = RelationshipEngine(tmp_path)
    original = _add(engine, iter(exceptions))
    assert original["exceptions"] == exceptions
    revised = engine.update_lesson(
        user_id=USER, friend_id=FRIEND, lesson_id=original["lesson_id"],
        patch={"exceptions": list(reversed(exceptions))},
    )["lesson"]
    assert revised["exceptions"] == list(reversed(exceptions))
    assert revised["version"] == original["version"] + 1

    spine = PubPartnerSpine(tmp_path, scoped_memory=True)
    turn = asyncio.run(spine.build_turn_packet(
        user_id=USER, session_id="qualification-restart", project_id="synthetic-project",
        friend={"friend_id": FRIEND, "display_name": "Alex"},
        message="Help with the travel plan. No jokes today.", room_id="pubpartner",
        provider={"provider": "mock"},
    ))
    delivered = next(row for row in turn["fcp1"]["guide"]
                     if row.get("id") == original["lesson_id"])
    assert delivered["exceptions"] == revised["exceptions"]
    for profile in ("full", "compact"):
        _, system, _, _ = render_chat(turn, profile=profile)
        # The JSON packet escapes the newline while preserving the full value.
        assert json.dumps(longest, ensure_ascii=False) in system


@pytest.fixture
def routed_spine(tmp_path, monkeypatch):
    from modules import pubpartner_routes

    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "1")
    app = FastAPI()
    app.state.pubpartner_spine = PubPartnerSpine(tmp_path, scoped_memory=True)
    app.include_router(pubpartner_routes.router)
    token = create_access_token({"sub": USER, "role": "guest"})
    with TestClient(app, headers={"Authorization": "Bearer " + token}) as client:
        yield client, app.state.pubpartner_spine


@pytest.mark.parametrize("exceptions, message", [
    (OVERSIZED, "240"),
    (TOO_MANY, "20"),
])
@pytest.mark.parametrize("operation", ["create", "update"])
def test_http_routes_report_overflow_as_failure_without_saved_changes(
    routed_spine, exceptions, message, operation,
):
    client, spine = routed_spine
    original = _add(spine.relationship, ["Ask in this conversation."])
    before = _snapshot(spine.relationship.root)
    if operation == "create":
        response = client.post("/api/pubpartner/relationship/lessons", json={
            "friend_id": FRIEND, "text": "Another preference", "exceptions": exceptions,
        })
    else:
        response = client.patch(
            f"/api/pubpartner/relationship/lessons/{original['lesson_id']}",
            json={"friend_id": FRIEND, "text": "A changed preference", "exceptions": exceptions},
        )
    assert response.status_code == 400, response.text
    assert message in response.json()["detail"]
    assert response.json().get("ok") is not True
    assert _snapshot(spine.relationship.root) == before
    assert spine.relationship.list_lessons(user_id=USER, friend_id=FRIEND)["lessons"] == [original]


def test_http_duplicate_changed_qualifications_fail_and_explicit_update_applies(routed_spine):
    client, spine = routed_spine
    creation = {
        "friend_id": FRIEND, "text": TEXT, "kind": "boundary",
        "status": "provisional", "confidence": 0.25,
        "exceptions": ["Ask in this conversation."], "evidence_ids": ["synthetic-original"],
    }
    response = client.post("/api/pubpartner/relationship/lessons", json=creation)
    assert response.status_code == 200, response.text
    original = response.json()["lesson"]
    before = _snapshot(spine.relationship.root)
    changed = ["Only after an explicit invitation in this conversation."]
    response = client.post("/api/pubpartner/relationship/lessons", json={
        **creation, "exceptions": changed, "status": "confirmed", "confidence": 0.95,
        "evidence_ids": ["synthetic-new-review"],
    })
    assert response.status_code == 400, response.text
    assert "update the existing lesson" in response.json()["detail"]
    assert response.json().get("ok") is not True
    assert _snapshot(spine.relationship.root) == before
    assert spine.relationship.list_lessons(user_id=USER, friend_id=FRIEND)["lessons"] == [original]

    response = client.patch(
        f"/api/pubpartner/relationship/lessons/{original['lesson_id']}",
        json={"friend_id": FRIEND, "exceptions": changed},
    )
    assert response.status_code == 200, response.text
    revised = response.json()["lesson"]
    assert revised["exceptions"] == changed
    assert revised["version"] == original["version"] + 1
    assert revised["evidence_ids"] == original["evidence_ids"]
    assert revised["confidence"] == original["confidence"]
    assert revised["status"] == original["status"]
    assert RelationshipEngine(spine.data_dir).list_lessons(
        user_id=USER, friend_id=FRIEND,
    )["lessons"] == [revised]
