"""PubPartner on its own keeps each account's Jeremy memories apart (December 12, 2026).

Before this date pubpartner_app.py kept one shared Jeremy store per friend, so one account's words reached
another account's replies. These tests drive the real host (pubpartner_app.py) through its live turn route
with two accounts and read what each account's turn hands to the model.
"""
import json
from unittest.mock import AsyncMock

from fastapi.testclient import TestClient

from modules.pubpartner_provider import ProviderResult
import pubpartner_app


def _turn(client, who: str, text: str, session: str, project: str = "pubpartner"):
    return client.post("/api/pubpartner/turns/live", headers={"X-Client-Id": who}, json={
        "message": text, "session_id": session, "friend": "alex", "project_id": project, "room_id": "phone",
        "provider": {"provider": "mock"}, "allow_fallback": False})


def test_one_accounts_words_do_not_reach_another_accounts_turn(tmp_path, monkeypatch):
    monkeypatch.setattr(pubpartner_app, "DATA_DIR", tmp_path)
    monkeypatch.setenv("PUBCAST_ENFORCE_AUTH", "0")
    with TestClient(pubpartner_app.app) as client:
        spine = pubpartner_app.app.state.pubpartner_spine
        assert spine.scoped_memory is True
        assert spine.memory_scope("writer", "alex", "pubpartner", "phone") != \
            spine.memory_scope("reader", "alex", "pubpartner", "phone")
        sent = AsyncMock(return_value=ProviderResult(ok=True, provider="mock", raw_response="I hear you."))
        spine.provider_dispatcher.dispatch = sent

        for i, text in enumerate([
                "Please remember this about me: my late dog was named Biscuit and he loved the beach at Pescadero.",
                "Remember that my dog Biscuit is the reason I write about the sea."]):
            assert _turn(client, "writer", text, f"w{i}").status_code == 200

        asked = "What was my dog called, and where did he love to go?"
        assert _turn(client, "writer", asked, "w9").status_code == 200
        writers_own = json.dumps(sent.call_args, default=str)
        assert _turn(client, "reader", asked, "r1").status_code == 200
        readers = json.dumps(sent.call_args, default=str)

    # The writer still gets their own memories back; the other account gets none of them.
    assert "Biscuit" in writers_own
    assert "Biscuit" not in readers
    assert "Pescadero" not in readers


def test_the_host_asks_the_engine_for_memory_per_account():
    source = (pubpartner_app.ROOT / "pubpartner_app.py").read_text(encoding="utf-8")
    assert 'writing_partner_engine(app, DATA_DIR, host="pubpartner_only", scoped_memory=True)' in source
