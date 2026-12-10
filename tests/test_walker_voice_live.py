"""Live voice on the walking page, end to end (2026-12-09): a real running PubCast with sign-in required, real Chromium
pages with (fake) microphones, the real voice relay, and the host's real mutes and doors.

Josie, 2026-12-09: people talk "either over the mic, either live chat over the mic using their audio, or the chat
box". Her mute rule, 2026-12-08: "them muting somebody on their computer does not mute them for everyone else ...
if the owner does it, or someone the owner is given authority to, that may ... mute that individual for everyone."

Josie's browser has a microphone that says a sentence over and over (made with ffmpeg's flite voice); Vee's and Sam's
share a browser whose microphone is silent. When the host has a speech-to-text model (PUBCAST_STT_MODEL_PATH), what
Vee's page actually played is turned back into words, so the sound itself is checked, not just that bytes moved.
"""
from __future__ import annotations

import base64
import shutil
import subprocess
import time

import httpx
import pytest

from tests.test_nudge_bridge_live import host, owner  # noqa: F401  (host is the running-server fixture)
from tests.test_pubworld_speaking_nametags_live import walk_in
from tests.test_two_player_world import _signed_in, tok

sync_api = pytest.importorskip("playwright.sync_api")

SENTENCE = "Hello Vee. Can you hear me? This is Josie talking."

# Record what the voices output of a page plays for `seconds`, as a 16-bit WAV (base64).
RECORD = """async seconds => {
  const v = window.PubCastWalk.talk.voice, ctx = v.ctx, tap = ctx.createScriptProcessor(4096, 1, 1), parts = [];
  tap.onaudioprocess = e => parts.push(new Float32Array(e.inputBuffer.getChannelData(0)));
  v.out.connect(tap); tap.connect(ctx.destination);
  await new Promise(r => setTimeout(r, seconds * 1000));
  v.out.disconnect(tap); tap.disconnect();
  const n = parts.reduce((t, p) => t + p.length, 0), rate = ctx.sampleRate, buf = new ArrayBuffer(44 + n * 2), d = new DataView(buf);
  const w = (o, s) => [...s].forEach((c, i) => d.setUint8(o + i, c.charCodeAt(0)));
  w(0, 'RIFF'); d.setUint32(4, 36 + n * 2, true); w(8, 'WAVEfmt '); d.setUint32(16, 16, true); d.setUint16(20, 1, true);
  d.setUint16(22, 1, true); d.setUint32(24, rate, true); d.setUint32(28, rate * 2, true); d.setUint16(32, 2, true);
  d.setUint16(34, 16, true); w(36, 'data'); d.setUint32(40, n * 2, true);
  let o = 44, peak = 0;
  for (const p of parts) for (const x of p) { peak = Math.max(peak, Math.abs(x)); d.setInt16(o, Math.max(-1, Math.min(1, x)) * 32767, true); o += 2; }
  let bin = ''; const bytes = new Uint8Array(buf);
  for (let i = 0; i < bytes.length; i += 32768) bin += String.fromCharCode(...bytes.subarray(i, i + 32768));
  return {wav: btoa(bin), peak, seconds: n / rate};
}"""


def heard(page, who):
    return page.evaluate(f"(window.PubCastWalk.talk.voice && window.PubCastWalk.talk.voice.heardFrom.get('{who}')) || 0")


def hears_more(page, who, seconds=6):
    """True when `page` hears `who` during the next `seconds` (their sentence repeats every few seconds)."""
    before = heard(page, who)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if heard(page, who) > before:
            return True
        time.sleep(.25)
    return False


def voice_on(page):
    page.click("#voiceBtn")
    page.wait_for_function("window.PubCastWalk.talk.voice && /Voice on|Listening only/.test(document.getElementById('voiceStatus').textContent)",
                           timeout=20000)


def test_people_in_a_room_talk_live_with_personal_and_owner_mutes_and_push_to_talk(host, tmp_path):
    base, port, data = host
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg is needed to make the test microphones")
    speech, silence = tmp_path / "josie.wav", tmp_path / "silence.wav"
    made = subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"flite=text='{SENTENCE}':voice=slt",
                           "-af", "apad=pad_dur=1.5", "-ar", "48000", "-ac", "1", str(speech)], capture_output=True)
    if made.returncode:
        pytest.skip("this ffmpeg has no flite voice to make the test sentence")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", "3", str(silence)], check=True)
    for who in ("vee", "sam"):
        assert owner("POST", base, "/api/pubworld/doors/invite", json={"door": "_place", "user_id": who, "invited": True}).status_code == 200
    stt = httpx.get(base + "/api/stt/status", headers={"Authorization": f"Bearer {tok('josie', 'owner')}"}).json()
    args = ["--no-sandbox", "--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--autoplay-policy=no-user-gesture-required",
            "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream"]
    with sync_api.sync_playwright() as p:
        try:
            josie_browser = p.chromium.launch(args=args + [f"--use-file-for-fake-audio-capture={speech}"])
            others = p.chromium.launch(args=args + [f"--use-file-for-fake-audio-capture={silence}"])
        except Exception as exc:
            pytest.skip(f"no Chromium available: {exc}")
        jctx, josie = _signed_in(josie_browser, "josie", "owner")
        vctx, vee = _signed_in(others, "vee", "guest")
        sctx, sam = _signed_in(others, "sam", "guest")
        for ctx in (jctx, vctx, sctx):
            ctx.grant_permissions(["microphone"], origin=base)
        for page in (josie, vee, sam):
            walk_in(page, base)
        for page in (josie, vee, sam):
            voice_on(page)
        josie.wait_for_function("/2 people here can hear you/.test(document.getElementById('voiceStatus').textContent)", timeout=20000)

        # Vee and Sam hear Josie live, and Josie glows on their pages while she talks
        assert hears_more(vee, "josie") and hears_more(sam, "josie")
        vee.wait_for_function("document.querySelector('#figLayer .fig[data-who=\"josie\"]').classList.contains('speaking')", timeout=10000)
        assert josie.evaluate("window.PubCastWalk.talk.voice.sent") > 0
        assert heard(josie, "vee") == 0 and heard(josie, "sam") == 0      # silent microphones send nothing (the voice gate)

        # what Vee's page actually plays is Josie's sentence
        played = vee.evaluate(RECORD, 7)
        assert played["peak"] > 0.05, played["peak"]
        if stt.get("available"):
            r = httpx.post(base + "/api/stt/transcribe", content=base64.b64decode(played["wav"]),
                           headers={"Authorization": f"Bearer {tok('vee', 'guest')}", "Content-Type": "audio/wav"}, timeout=120)
            assert r.status_code == 200, r.text
            words = r.json()["text"].lower()
            print("VEE HEARD:", words, "peak", round(played["peak"], 3), "seconds", round(played["seconds"], 1))
            assert "hear me" in words or "josie" in words or "hello" in words, words

        # Vee mutes Josie for herself: Vee stops hearing her; Sam still does
        vee_auth = {"Authorization": f"Bearer {tok('vee', 'guest')}"}
        assert httpx.post(base + "/api/speech/mutes", json={"user_id": "josie"}, headers=vee_auth).status_code == 200
        time.sleep(1)
        assert not hears_more(vee, "josie") and hears_more(sam, "josie")
        assert httpx.delete(base + "/api/speech/mutes/josie", headers=vee_auth).status_code == 200
        assert hears_more(vee, "josie")

        # the owner mutes Josie for everyone: nobody hears her, and her page says so
        mute = owner("POST", base, "/api/governance/mute", json={"user_id": "josie"})
        assert mute.status_code == 200, mute.text
        josie.wait_for_function("document.getElementById('voiceBtn').classList.contains('refused')", timeout=15000)
        assert "Nobody hears your voice" in josie.locator("#voiceStatus").text_content()
        time.sleep(1)
        assert not hears_more(vee, "josie") and not hears_more(sam, "josie")
        assert owner("POST", base, "/api/governance/unmute", json={"user_id": "josie"}).status_code == 200
        assert hears_more(sam, "josie", 10)
        josie.wait_for_function("!document.getElementById('voiceBtn').classList.contains('refused')", timeout=15000)

        # Sam walks out to the Monument: out of the room, out of earshot
        walk_in(sam, base, "monument/day", "monument")
        time.sleep(1)
        assert not hears_more(sam, "josie")
        assert hears_more(vee, "josie")

        # push to talk: nothing goes out until Josie holds the button
        josie.check("#voicePtt")
        assert josie.locator("#voiceTalk").is_visible()
        time.sleep(1)
        assert not hears_more(vee, "josie", 4)
        josie.dispatch_event("#voiceTalk", "pointerdown")
        assert hears_more(vee, "josie")
        josie.dispatch_event("#voiceTalk", "pointerup")
        time.sleep(1)
        assert not hears_more(vee, "josie", 4)

        # turning voice off ends it cleanly
        josie.click("#voiceBtn")
        assert josie.evaluate("window.PubCastWalk.talk.voice") is None
        for page in (josie, vee, sam):
            assert page.errors == [], page.errors
        josie_browser.close()
        others.close()
