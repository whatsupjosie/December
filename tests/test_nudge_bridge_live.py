"""The Nudge Connector Bridge end to end (2026-12-08): a real PubCast server, Josie in a real browser on the walking
page, and an AI coming in through nudge_bridge/connector.py driven by a real MCP client over stdio (as Claude Desktop,
Claude Code, Codex and Gemini's command line run it).

Josie: "all of their text and stuff appears directly in Pubcast as if they are directly in the room ... we could still
transmit them images and just maps of the room and everybody's location in it so they can still interact and do so
actively." And: "we'll have to somehow extend the nudge protocol and call it the nudge connector bridge."
"""
from __future__ import annotations

import asyncio
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

import httpx
import pytest

from modules import auth as auth_module
from tests.test_two_player_world import ROOT, _free_port, _signed_in, tok

sync_api = pytest.importorskip("playwright.sync_api")
mcp = pytest.importorskip("mcp")
SHOTS = os.environ.get("BRIDGE_SHOTS", "")


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("nudge_bridge")
    port = _free_port()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1",
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "warning"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 90
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("PubCast exited during startup:\n" + (data / "host.log").read_text()[-3000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.2)
        else:
            raise AssertionError("PubCast did not come up within 90 s")
        yield base, port, data
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)
        log.close()


def owner(method, base, path, **kw):
    return httpx.request(method, base + path, headers={"Authorization": f"Bearer {tok('josie', 'owner')}"}, timeout=20, **kw)


def hear(ai, words, seconds=20):
    """Listen until `words` come up, as an AI staying in the room would; returns everything heard."""
    heard, deadline = [], time.time() + seconds
    while time.time() < deadline:
        heard.append(ai.text("listen", seconds=max(1, int(deadline - time.time()))))
        if words in heard[-1]:
            return "\n".join(heard)
    raise AssertionError(f"never heard {words!r}; heard: {heard}")


class Mcp:
    """A real MCP client session to the connector, on its own thread and event loop; call() blocks until the tool returns."""

    def __init__(self, command, args, env):
        self.q: "queue.Queue" = queue.Queue()
        self.loop = asyncio.new_event_loop()
        self.ready = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(command, args, env), daemon=True)
        self.thread.start()
        assert self.ready.wait(60), "the connector did not start"

    def _run(self, command, args, env):
        from mcp import ClientSession, StdioServerParameters
        from mcp.client.stdio import stdio_client

        async def main():
            params = StdioServerParameters(command=command, args=args, env=env)
            async with stdio_client(params) as (r, w):
                async with ClientSession(r, w) as s:
                    self.init = await s.initialize()
                    self.tools = [t.name for t in (await s.list_tools()).tools]
                    self.session = s
                    self.ready.set()
                    while True:
                        item = await asyncio.get_running_loop().run_in_executor(None, self.q.get)
                        if item is None:
                            return
                        name, a, out = item
                        try:
                            out.put(await s.call_tool(name, a))
                        except Exception as exc:          # pragma: no cover - surfaced by the caller
                            out.put(exc)
        self.loop.run_until_complete(main())

    def call(self, name, **a):
        out: "queue.Queue" = queue.Queue()
        self.q.put((name, a, out))
        res = out.get(timeout=120)
        if isinstance(res, Exception):
            raise res
        return res

    def text(self, name, **a) -> str:
        return "\n".join(c.text for c in self.call(name, **a).content if c.type == "text")

    def close(self):
        self.q.put(None)
        self.thread.join(15)


def test_an_ai_and_josie_meet_talk_and_jeremy_nudges_the_ai(host):
    base, port, data = host

    # Josie invites an AI on the owner's page route; it gets an account, a one-time key, and the guest list
    invited = owner("POST", base, "/api/bridge/guests", json={"name": "Claude", "model": "Claude"})
    assert invited.status_code == 200, invited.text
    inv = invited.json()
    assert inv["username"] == "claude" and len(inv["key"]) >= 24
    cfg = json.loads(inv["setup"]["claude_desktop"])["mcpServers"]["pubcast"]
    assert cfg["args"][0].endswith(os.path.join("nudge_bridge", "connector.py")) and cfg["env"]["PUBCAST_BRIDGE_KEY"] == inv["key"]
    assert "[mcp_servers.pubcast]" in inv["setup"]["codex"] and "claude mcp add pubcast" in inv["setup"]["claude_code"]
    guests = owner("GET", base, "/api/bridge/guests").json()["guests"]
    assert [(g["username"], g["connected"]) for g in guests] == [("claude", False)]
    assert httpx.post(base + "/api/bridge/guests", json={"name": "X", "model": "Claude"},
                      headers={"Authorization": f"Bearer {tok('vee', 'guest')}"}).status_code == 403

    ai = Mcp(cfg["command"], cfg["args"], dict(os.environ, **cfg["env"]))
    try:
        assert ai.tools == ["enter_pubcast", "look", "say", "walk_to", "listen", "knock", "leave_pubcast"]
        assert "PubCast" in (ai.init.instructions or "")
        with sync_api.sync_playwright() as p:
            try:
                browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
            except Exception as exc:
                pytest.skip(f"no Chromium available: {exc}")
            jctx, josie = _signed_in(browser, "josie", "owner")
            josie.goto(base + "/walk?view=green_room/main")
            josie.wait_for_function("document.documentElement.dataset.ready === '1' && window.PubCastWalk.S.doors && window.PubCastWalk.S.room && window.PubCastWalk.S.room.id === 'green_room'", timeout=40000)

            # the AI comes in; Josie's page shows its figure, and the host's list shows it connected
            assert ai.text("enter_pubcast", room="Green Room") == "You are in Green Room."
            josie.wait_for_function("window.PubCastWalk.S.peers.has('claude')", timeout=20000)
            assert [g["connected"] for g in owner("GET", base, "/api/bridge/guests").json()["guests"]] == [True]
            # the host panel lists it like any walker, so possession, time out, boot and ban all reach it
            sync_api.expect(josie.locator("#hpRoster")).to_contain_text("laude", timeout=15000)
            assert josie.locator("#hpEmpty").is_hidden()

            # it sees the room: words, the painting, and the map with Josie marked
            looked = ai.call("look")
            kinds = [c.type for c in looked.content]
            assert kinds == ["text", "image", "image"], kinds
            words = looked.content[0].text
            assert "You are in Green Room" in words and "josie: about" in words and "Door" not in words.split("Doors:")[0]
            assert "to Writers' Room" in words

            # it speaks: a line in the chat corner of Josie's page (no words over it), and it glows while speaking
            assert ai.text("say", words="Hello, Josie. Claude here, on the bridge.") == "Said."
            sync_api.expect(josie.locator("#roomTalk")).to_contain_text("Hello, Josie. Claude here, on the bridge.", timeout=15000)
            sync_api.expect(josie.locator("#roomTalk .rt.ai")).to_have_count(1)
            assert josie.evaluate("window.PubCastWalk.S.said.has('claude')")
            if SHOTS:
                josie.screenshot(path=str(Path(SHOTS) / "bridge_josie_sees_claude.png"))

            # Josie answers from the say box; the AI hears it when it listens
            josie.locator("#sayText").fill("Hi Claude, welcome to the Green Room.")
            josie.locator("#sayText").press("Enter")
            heard = hear(ai, "josie says: “Hi Claude, welcome to the Green Room.”")
            assert "josie is here." in heard                # what was waiting since it came in, heard first
            sync_api.expect(josie.locator("#roomTalk")).to_contain_text("Hi Claude, welcome", timeout=10000)

            # it walks across the room to the TV (round the sunken couch), then over to her; her page sees it move
            start = josie.evaluate("window.PubCastWalk.S.peers.get('claude').pos")
            assert ai.text("walk_to", place="TV") == "You walk to the spot marked \u201cTV\u201d."
            josie.wait_for_function("(() => { const p = window.PubCastWalk.S.peers.get('claude').pos; return Math.hypot(p[0] - %f, p[1] - %f) > 150; })()" % tuple(start), timeout=10000)
            before = josie.evaluate("window.PubCastWalk.S.peers.get('claude').pos")
            assert ai.text("walk_to", place="josie").startswith("You walk over to josie")
            after = josie.evaluate("window.PubCastWalk.S.peers.get('claude').pos")
            me = josie.evaluate("window.PubCastWalk.S.pos")
            assert after != before
            assert ((after[0] - me[0]) ** 2 + (after[1] - me[1]) ** 2) ** 0.5 < ((before[0] - me[0]) ** 2 + (before[1] - me[1]) ** 2) ** 0.5

            # Jeremy's nudge, through the Nudge Protocol, reaches the AI the next time it listens
            nudged = owner("POST", base, "/api/bridge/nudge", json={"room": "green_room", "hint": "Ask Josie how the manual is going."})
            assert nudged.status_code == 200 and nudged.json()["nudged"] is True, nudged.text
            hear(ai, "Jeremy Cricket nudges you: Ask Josie how the manual is going.", seconds=10)

            # it's all in the room's own record (saved, so the Black Box and Jeremy have it)
            log = (data / "logs" / "greenroom.jsonl")
            lines = [json.loads(x) for x in log.read_text(encoding="utf-8").splitlines()] if log.exists() else []
            assert [(x["user_id"], x["text"]) for x in lines][-2:] == [
                ("claude", "Hello, Josie. Claude here, on the bridge."), ("josie", "Hi Claude, welcome to the Green Room.")]

            # it leaves: gone from Josie's page
            assert ai.text("leave_pubcast") == "You've left PubCast."
            josie.wait_for_function("!window.PubCastWalk.S.peers.has('claude')", timeout=20000)
            assert josie.errors == [], josie.errors
            browser.close()
    finally:
        ai.close()

    # taken off the guest list: its key stops working; nothing is deleted
    assert owner("POST", base, "/api/bridge/guests/claude/revoke").json()["active"] is False
    assert httpx.post(base + "/api/auth/login", json={"username": "claude", "password": inv["key"]}).status_code == 401
    assert [g["active"] for g in owner("GET", base, "/api/bridge/guests").json()["guests"]] == [False]


def walker_lines(page):
    return page.evaluate("[...document.querySelectorAll('#roomTalk .rt')].map(e => e.textContent)")


def test_the_say_box_obeys_mutes_and_chat_bans_and_revoking_ends_a_connected_ai(host):
    """The bridge and the Cricket rules together (2026-12-09 integration): a personal mute keeps that walker's words
    off the listener's page, in a room with its own chat (Green Room) and in one without (Monument Entrance); a chat ban
    refuses the say box without dropping the link; taking an AI off the guest list ends the link it has open."""
    base, port, data = host
    inv = owner("POST", base, "/api/bridge/guests", json={"name": "Gem", "model": "Gemini"}).json()
    cfg = json.loads(inv["setup"]["claude_desktop"])["mcpServers"]["pubcast"]
    ai = Mcp(cfg["command"], cfg["args"], dict(os.environ, **cfg["env"]))
    josie_auth = {"Authorization": f"Bearer {tok('josie', 'owner')}"}
    try:
        with sync_api.sync_playwright() as p:
            try:
                browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader"])
            except Exception as exc:
                pytest.skip(f"no Chromium available: {exc}")
            _, josie = _signed_in(browser, "josie", "owner")
            for room, view, name in (("green_room", "green_room/main", "Green Room"),
                                     ("monument", "monument/day", "Monument Entrance")):
                josie.goto(base + "/walk?view=" + view)
                josie.wait_for_function("document.documentElement.dataset.ready === '1' && window.PubCastWalk.S.doors && "
                                        f"window.PubCastWalk.S.room && window.PubCastWalk.S.room.id === '{room}'", timeout=40000)
                assert ai.text("enter_pubcast", room=name).startswith("You are in"), name
                josie.wait_for_function("window.PubCastWalk.S.peers.has('gem')", timeout=20000)

                # Josie mutes Gem for herself: Gem is still heard by others, but nothing of Gem's reaches her page
                assert httpx.post(base + "/api/speech/mutes", json={"user_id": "gem"}, headers=josie_auth).status_code == 200
                assert ai.text("say", words=f"Muted line in {name}.") == "Said."
                time.sleep(2)
                assert not any("Muted line" in line for line in walker_lines(josie)), walker_lines(josie)
                assert httpx.delete(base + "/api/speech/mutes/gem", headers=josie_auth).status_code == 200
                time.sleep(1.3)                                     # the say box's pace: bursts of three, then 0.8 a second
                assert ai.text("say", words=f"Heard line in {name}.") == "Said."
                sync_api.expect(josie.locator("#roomTalk")).to_contain_text(f"Heard line in {name}.", timeout=15000)

                # a chat ban refuses the say box with the chat's own reason, and the AI is still connected
                assert httpx.post(base + "/api/governance/chat-ban", json={"user_id": "gem", "reason": "testing"},
                                  headers=josie_auth).status_code == 200
                refused = ai.text("say", words="Banned line.")
                assert refused.startswith("Not said.") and "banned from chat" in refused, refused
                assert "You are in" in ai.call("look").content[0].text
                assert httpx.post(base + "/api/governance/chat-unban", json={"user_id": "gem"},
                                  headers=josie_auth).status_code == 200
                assert not any("Banned line" in line for line in walker_lines(josie))

            # taken off the guest list while here: the link it has open is closed, and its page figure goes
            revoked = owner("POST", base, "/api/bridge/guests/gem/revoke").json()
            assert revoked["active"] is False and revoked["disconnected"] >= 1, revoked
            josie.wait_for_function("!window.PubCastWalk.S.peers.has('gem')", timeout=20000)
            told = ai.text("listen", seconds=2)
            assert "no longer invited" in told, told
            assert josie.errors == [], josie.errors
            browser.close()
    finally:
        ai.close()
