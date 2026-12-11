"""Chat flood limit at the doors people type through (added 2026-12-11).

Carried from the per-user tier of modules/wired/rate_limiter.py onto the live
SlidingWindowLimiter. Bots and system posts (post_chat_message) are not counted.
"""
import asyncio
import json
from pathlib import Path

from modules import hub as hub_module
from modules.hub import CHAT_FLOOD_LIMIT, Hub


class _Socket:
    def __init__(self):
        self.sent = []

    async def send_text(self, text):
        self.sent.append(json.loads(text))


def _hub(tmp_path: Path, role: str = "guest"):
    hub = Hub(tmp_path)
    ws = _Socket()
    hub._ws_meta[id(ws)] = {"uid": "viewer-1", "username": "viewer-1", "role": role,
                            "room": "main", "authenticated": True, "dm_peer": None}
    hub.rooms["main"] = set()
    return hub, ws


def _send(hub, ws, n):
    async def run():
        for i in range(n):
            await hub.handle_message(ws, "main", json.dumps({"type": "chat", "text": f"hello {i}"}))
    asyncio.run(run())


def _logged(hub, tmp_path):
    path = hub._log_path("main")
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []


def test_a_viewer_who_floods_is_held_after_the_limit(tmp_path, monkeypatch):
    monkeypatch.setattr(hub_module, "auth_enforced", lambda: True)
    hub, ws = _hub(tmp_path)
    _send(hub, ws, CHAT_FLOOD_LIMIT + 5)
    errors = [m["payload"]["msg"] for m in ws.sent if m.get("type") == "error"]
    assert len(errors) == 5
    assert errors[0].startswith("You're sending messages too fast. Try again in ")
    assert len(_logged(hub, tmp_path)) == CHAT_FLOOD_LIMIT


def test_owner_and_mod_are_not_held(tmp_path, monkeypatch):
    monkeypatch.setattr(hub_module, "auth_enforced", lambda: True)
    for role in ("owner", "mod", "security"):
        hub, ws = _hub(tmp_path / role, role=role)
        _send(hub, ws, CHAT_FLOOD_LIMIT + 5)
        assert not [m for m in ws.sent if m.get("type") == "error"], role


def test_bot_and_system_posts_are_not_counted(tmp_path):
    hub, ws = _hub(tmp_path)
    async def run():
        for i in range(CHAT_FLOOD_LIMIT + 5):
            await hub.post_chat_message("main", "viewer-1", f"system {i}", notify_ai=False)
    asyncio.run(run())
    assert hub.chat_flood_refusal("viewer-1", "guest") == ""


def test_one_person_flooding_does_not_hold_another(tmp_path):
    hub, _ = _hub(tmp_path)
    for _ in range(CHAT_FLOOD_LIMIT):
        assert hub.chat_flood_refusal("a", "guest") == ""
    assert hub.chat_flood_refusal("a", "guest") != ""
    assert hub.chat_flood_refusal("b", "guest") == ""
