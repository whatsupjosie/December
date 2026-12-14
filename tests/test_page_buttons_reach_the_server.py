"""Buttons that called an address the server did not have, or listened for a name nobody sent:
the base bar's REC light and MARK, the Launch page, the Control Room's bot Delete, the agent list
and the story arc."""
from pathlib import Path

import pytest

STATIC = Path(__file__).resolve().parents[1] / "static"

CALLS = [
    ("basebar.js", "fetch('/api/recording/sessions')", "GET", "/api/recording/sessions"),
    ("basebar.js", "/api/recording/${encodeURIComponent(take.session_id)}/marker", "POST", "/api/recording/{session_id}/marker"),
    ("launch.html", "fetch('/api/recording/start'", "POST", "/api/recording/start"),
    ("launch.html", "/api/recording/${encodeURIComponent(_sessionId)}/stop", "POST", "/api/recording/{session_id}/stop"),
    ("bots.js", "/api/bots/${encodeURIComponent(botId)}`, { method: 'DELETE' }", "DELETE", "/api/bots/{bot_id}"),
]


@pytest.mark.parametrize("page,call,method,route", CALLS)
def test_the_address_a_page_calls_exists(client, page, call, method, route):
    assert call in (STATIC / page).read_text(encoding="utf-8")
    assert any(getattr(r, "path", "") == route and method in (getattr(r, "methods", None) or ())
               for r in client.app.routes)


def test_the_pages_listen_for_what_the_server_sends():
    assert 'CustomEvent("pubcast:ws", {detail: ev})' in (STATIC / "ws.js").read_text(encoding="utf-8")
    server = (STATIC.parent / "modules" / "production_routes.py").read_text(encoding="utf-8")
    for name in ("recording_started", "recording_active", "recording_stopped"):
        assert f'"{name}"' in server
        for page in ("basebar.js", "launch.html"):
            assert f"'{name}'" in (STATIC / page).read_text(encoding="utf-8")


def test_delete_removes_an_added_bot(client):
    bot = {"bot_id": "button_test_bot", "name": "Button Test", "provider": "openai",
           "model": "none", "api_key_env": "UNUSED"}
    assert client.post("/api/bots", json=bot).status_code == 200
    try:
        listed = client.get("/api/agents")
        assert listed.status_code == 200
        assert "Button Test" in [agent["display_name"] for agent in listed.json()["agents"]]
        assert client.delete("/api/bots/button_test_bot").status_code == 200
        assert client.delete("/api/bots/button_test_bot").status_code == 404
        assert "button_test_bot" not in [a["agent_id"] for a in client.get("/api/agents").json()["agents"]]
    finally:
        client.delete("/api/bots/button_test_bot")


def test_the_story_arc_is_not_empty(client):
    beats = client.get("/api/story/beats").json()["beats"]
    assert beats and beats[0]["title"] and beats[0]["summary"]


def test_the_control_room_hears_a_cut():
    page = (STATIC / "control_room.html").read_text(encoding="utf-8", errors="replace")
    server = (STATIC.parent / "modules" / "production_routes.py").read_text(encoding="utf-8")
    for name in ("camera_cut", "camera_switch"):
        assert f'"{name}"' in server and f"case '{name}':" in page
