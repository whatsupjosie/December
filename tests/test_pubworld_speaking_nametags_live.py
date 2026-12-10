"""Speaking marks, talking gestures, AI voices and name tags in Pub World (2026-12-09), on a real running PubCast with
sign-in required, two real Chromium pages and an AI coming in through the Nudge Connector Bridge (a real MCP client).

Josie: "I'd like the avatars to gesture, possibly have like ... little lines above their head that kind of glow when they
speak ... But I don't want the full body of text written on the screen over the characters ... That'll screw up video
capture." And: "everybody should obviously have a name tag that sticks to their avatar that you can toggle on and off,
that is set up that the name tags never record ... whether or not they are AI, what their user handle is, and if they
want to, they can put their real name." Her answers: tags on or off are "your decision ... yours being off doesn't
affect whether mine are on and neither should affect the recording"; the real name goes "under their handle if they
would like to."

"Never in the picture" is checked directly: every page here records each string drawn into any canvas, and no name,
real name or spoken line may ever be among them.
"""
from __future__ import annotations

import json
import os
import time

import httpx
import pytest

from tests.test_nudge_bridge_live import Mcp, hear, host, owner  # noqa: F401  (host is the running-server fixture)
from tests.test_two_player_world import _signed_in, tok

sync_api = pytest.importorskip("playwright.sync_api")
SHOTS = os.environ.get("NAMETAG_SHOTS", "")

DRAWN = """(() => {
  window.__drawn = [];
  for (const proto of [CanvasRenderingContext2D.prototype, OffscreenCanvasRenderingContext2D.prototype]) {
    for (const name of ['fillText', 'strokeText']) {
      const real = proto[name];
      proto[name] = function (text, ...rest) { if (window.__drawn.length < 50000) window.__drawn.push(String(text)); return real.call(this, text, ...rest); };
    }
  }
})();"""


def walk_in(page, base, view="green_room/main", room="green_room"):
    page.goto(base + "/walk?view=" + view)
    page.wait_for_function("document.documentElement.dataset.ready === '1' && window.PubCastWalk.S.doors && "
                           f"window.PubCastWalk.S.room && window.PubCastWalk.S.room.id === '{room}'", timeout=40000)


def tags(page):
    """What the layer above the picture shows right now: who -> {handle, ai, real_name, tag shown, speaking, box}."""
    return page.evaluate("""() => Object.fromEntries([...document.querySelectorAll('#figLayer .fig')].map(el => {
      const nt = el.querySelector('.nt'), r = el.getBoundingClientRect();
      return [el.dataset.who, {handle: el.querySelector('.h').firstChild ? el.querySelector('.h').firstChild.textContent : '',
        ai: !!el.querySelector('.h .ai'), real_name: el.querySelector('.rn').textContent, shown: !el.hidden && !nt.hidden,
        speaking: el.classList.contains('speaking') && !el.hidden, top: r.top}];
    }))""")


def test_speaking_glow_voices_and_name_tags_never_drawn_into_the_picture(host):
    base, port, data = host
    assert owner("POST", base, "/api/pubworld/doors/invite",
                 json={"door": "_place", "user_id": "vee", "invited": True}).status_code == 200
    vee_auth = {"Authorization": f"Bearer {tok('vee', 'guest')}"}
    # Vee adds her real name and chooses to show it; Josie adds one but keeps it hidden
    put = httpx.put(base + "/api/pubworld/nametag", json={"real_name": "  Veronica   Test ", "show_real_name": True}, headers=vee_auth)
    assert put.status_code == 200 and put.json()["real_name"] == "Veronica Test" and put.json()["show_real_name"] is True
    assert owner("PUT", base, "/api/pubworld/nametag", json={"real_name": "Josie Private", "show_real_name": False}).status_code == 200
    assert httpx.put(base + "/api/pubworld/nametag", json={"real_name": "x"}).status_code in (401, 403)

    inv = owner("POST", base, "/api/bridge/guests", json={"name": "Sage", "model": "Claude"}).json()
    cfg = json.loads(inv["setup"]["claude_desktop"])["mcpServers"]["pubcast"]
    ai = Mcp(cfg["command"], cfg["args"], dict(os.environ, **cfg["env"]))
    try:
        with sync_api.sync_playwright() as p:
            try:
                browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
                                                  "--autoplay-policy=no-user-gesture-required"])
            except Exception as exc:
                pytest.skip(f"no Chromium available: {exc}")
            jctx, josie = _signed_in(browser, "josie", "owner")
            vctx, vee = _signed_in(browser, "vee", "guest")
            for ctx in (jctx, vctx):
                ctx.add_init_script(DRAWN)
            walk_in(josie, base)
            walk_in(vee, base)
            josie.click("#glbDemoWalkingGirl")                   # Josie walks as Walking Girl, who has a Talking clip
            josie.wait_for_function("window.PubCastGLB && window.PubCastGLB.has(window.PubCastWalk.S.char)", timeout=60000)
            assert ai.text("enter_pubcast", room="Green Room").startswith("You are in")
            josie.wait_for_function("window.PubCastWalk.S.peers.has('vee') && window.PubCastWalk.S.peers.has('sage')", timeout=20000)

            # Name tags are on by default and pinned over each person: handle, the AI mark, a real name only if shown
            josie.wait_for_function("document.querySelector('#figLayer .fig[data-who=\"sage\"]') && "
                                    "document.querySelector('#figLayer .fig[data-who=\"vee\"] .rn').textContent", timeout=15000)
            seen = tags(josie)
            assert seen["vee"]["shown"] and seen["vee"]["real_name"] == "Veronica Test" and not seen["vee"]["ai"]
            assert seen["sage"]["shown"] and seen["sage"]["ai"] and seen["sage"]["handle"] == "Sage" and seen["sage"]["real_name"] == ""
            assert seen["me"]["shown"] and seen["me"]["handle"] == "josie" and seen["me"]["real_name"] == ""   # hers is hidden
            vee.wait_for_function("document.querySelector('#figLayer .fig[data-who=\"josie\"]')", timeout=15000)
            assert tags(vee)["josie"]["real_name"] == ""                                                    # nobody else gets it

            # Vee hides her real name from her own page's panel: Josie's page loses it straight away
            vee.fill("#tagReal", "Veronica Test"); vee.uncheck("#tagShow"); vee.click("#tagSave")
            sync_api.expect(vee.locator("#tagStatus")).to_contain_text("Only your handle shows", timeout=10000)
            josie.wait_for_function("document.querySelector('#figLayer .fig[data-who=\"vee\"] .rn').textContent === ''", timeout=8000)
            vee.check("#tagShow"); vee.click("#tagSave")
            josie.wait_for_function("document.querySelector('#figLayer .fig[data-who=\"vee\"] .rn').textContent === 'Veronica Test'", timeout=8000)

            # Josie turns hers off: her screen only; Vee's stay on, and it is remembered on Josie's computer
            josie.click("#tagsBtn")
            assert not any(t["shown"] for t in tags(josie).values())
            if SHOTS:
                josie.screenshot(path=os.path.join(SHOTS, "2_tags_off_on_josies_screen.png"))
                vee.screenshot(path=os.path.join(SHOTS, "3_vee_still_has_hers_on.png"))
            assert tags(vee)["josie"]["shown"]
            assert josie.evaluate("localStorage.getItem('pubcast.walk.nametags')") == "0"
            josie.click("#tagsBtn")
            assert all(t["shown"] for t in tags(josie).values())

            # The AI speaks: a glow over it (no words over it), its words in the chat corner, and its voice out loud
            played = josie.evaluate("window.PubCastWalk.voice.played")
            assert ai.text("say", words="Hello everyone, Sage here.") == "Said."
            sync_api.expect(josie.locator("#roomTalk")).to_contain_text("Hello everyone, Sage here.", timeout=15000)
            josie.wait_for_function("document.querySelector('#figLayer .fig[data-who=\"sage\"]').classList.contains('speaking')", timeout=15000)
            glow_above_tag = josie.evaluate("""(() => { const f = document.querySelector('#figLayer .fig[data-who="sage"]');
              return f.querySelector('.spk').getBoundingClientRect().bottom <= f.querySelector('.nt').getBoundingClientRect().top + 1; })()""")
            assert glow_above_tag
            if SHOTS:
                josie.screenshot(path=os.path.join(SHOTS, "1_sage_speaking_tags_on.png"))
            tts = httpx.get(base + "/api/tts/status", headers={"Authorization": f"Bearer {tok('josie', 'owner')}"}).json()
            if tts.get("available"):
                for page in (josie, vee):                    # both hear the same line, made once by the host
                    page.wait_for_function(f"window.PubCastWalk.voice.played > {played}", timeout=60000)
            josie.wait_for_function("!document.querySelector('#figLayer .fig[data-who=\"sage\"]').classList.contains('speaking')", timeout=60000)

            # Josie speaks from the chat box: Vee sees the glow over her; Josie's Walking Girl plays her Talking clip
            josie.locator("#sayText").fill("Hi Sage, welcome in.")
            josie.locator("#sayText").press("Enter")
            vee.wait_for_function("document.querySelector('#figLayer .fig[data-who=\"josie\"]').classList.contains('speaking')", timeout=15000)
            josie.wait_for_function("window.PubCastWalk.S.talking.has(window.PubCastWalk.S.char)", timeout=15000)
            hear(ai, "josie says: “Hi Sage, welcome in.”")

            # Speaking instead of typing: without speech-to-text installed, the page says so and nothing is sent
            stt = httpx.get(base + "/api/stt/status", headers={"Authorization": f"Bearer {tok('josie', 'owner')}"}).json()
            if not stt.get("available"):
                josie.click("#sayMic")
                sync_api.expect(josie.locator("#toast")).to_contain_text("Speech-to-text isn’t installed", timeout=10000)
                assert josie.locator("#sayMic").get_attribute("aria-pressed") == "false"

            # Nothing about anyone was ever drawn into the picture: no handle, no real name, no spoken line
            for page in (josie, vee):
                drawn = " | ".join(page.evaluate("window.__drawn"))
                for words in ("Veronica Test", "Josie Private", "Sage", "Hello everyone", "Hi Sage", "vee", "josie"):
                    assert words not in drawn, (words, drawn[:400])
            assert josie.errors == [] and vee.errors == [], (josie.errors, vee.errors)
            browser.close()
    finally:
        ai.close()


def test_speaking_into_the_mic_puts_your_words_in_the_box_and_the_ai_hears_them(host, tmp_path):
    """The microphone turned into text by PubCast's own speech-to-text (faster-whisper, model on disk). Runs when the
    host has a recognition model (PUBCAST_STT_MODEL_PATH); Chromium's fake microphone plays a spoken sentence."""
    base, port, data = host
    stt = httpx.get(base + "/api/stt/status", headers={"Authorization": f"Bearer {tok('josie', 'owner')}"}).json()
    if not stt.get("available"):
        pytest.skip("no speech-to-text model on this host: " + str(stt.get("reason")))
    import shutil
    import subprocess
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is needed to make the spoken test sentence")
    wav = tmp_path / "hello.wav"
    made = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i",
                           "flite=text='Hello Sage. Can you hear me?':voice=slt", "-af", "apad=pad_dur=2",
                           "-ar", "48000", "-ac", "1", str(wav)], capture_output=True)
    if made.returncode:
        pytest.skip("this ffmpeg has no flite voice to make the test sentence")
    inv = owner("POST", base, "/api/bridge/guests", json={"name": "Ivy", "model": "Claude"}).json()
    cfg = json.loads(inv["setup"]["claude_desktop"])["mcpServers"]["pubcast"]
    ai = Mcp(cfg["command"], cfg["args"], dict(os.environ, **cfg["env"]))
    try:
        with sync_api.sync_playwright() as p:
            browser = p.chromium.launch(args=["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader",
                                              "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
                                              f"--use-file-for-fake-audio-capture={wav}"])
            ctx, josie = _signed_in(browser, "josie", "owner")
            ctx.grant_permissions(["microphone"], origin=base)
            walk_in(josie, base)
            assert ai.text("enter_pubcast", room="Green Room").startswith("You are in")
            josie.click("#sayMic")
            josie.wait_for_function("document.getElementById('sayMic').getAttribute('aria-pressed') === 'true'", timeout=10000)
            time.sleep(4)
            josie.click("#sayMic")
            # what was said is put in the box for Josie to check; nothing is sent until she presses Enter
            josie.wait_for_function("/hello/i.test(document.getElementById('sayText').value)", timeout=90000)
            heard_so_far = ai.text("listen", seconds=1)
            assert "Hello" not in heard_so_far.split("josie says", 1)[-1]
            josie.locator("#sayText").press("Enter")
            hear(ai, "josie says: “Hello")
            assert josie.errors == [], josie.errors
            browser.close()
    finally:
        ai.close()
