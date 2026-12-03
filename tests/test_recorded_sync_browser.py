"""Restore pre-dec slate recording and timeline on December’s mounted Studio."""
import json
import subprocess

from tests.test_production25d_browser import production_browser, production_server, studio


def test_studio_slate_take_opens_stems_and_renders(studio, production_server, tmp_path):
    page, context = studio
    base, owner, client = production_server
    assert "/static/production25d.html" in page.url
    page.locator("#pubcast-slate-open:not([hidden])").click()
    page.locator("[data-action=standby]").click()
    page.wait_for_function("document.querySelector('[data-phase]').textContent.includes('ROLL CALL')")
    page.locator("[data-action=record-take]").click()
    page.locator("#pubcast-stop-take:not([hidden])").wait_for()
    page.evaluate("""() => {
      const audio = window.PubcastProgramAudio, context = audio.ensureContext();
      const wave = context.createOscillator(), level = context.createGain();
      wave.frequency.value = 440; level.gain.value = .025;
      wave.connect(level).connect(audio.buses.get('music').gain);
      wave.start(); wave.stop(context.currentTime + 2);
    }""")
    # Drop camera paints across the old fixed marker window while leaving the
    # audio clock and encoder running. The first later paint must carry the mark.
    page.evaluate("""() => {
      const proto = window.PubCastTakeRecorder.prototype;
      const mark = proto.markClap, draw = proto.draw;
      proto.markClap = function (at) {
        mark.call(this, at);
        this.testDropPaintUntil = at + 0.2;
      };
      proto.draw = function () {
        if (this.active && this.testDropPaintUntil && this.context.currentTime >= this.cueAt &&
            this.context.currentTime < this.testDropPaintUntil) {
          this.frame = requestAnimationFrame(() => this.draw());
          return;
        }
        draw.call(this);
      };
    }""")
    page.locator("[data-action=clap]").click()
    page.wait_for_selector(".clacker.closed")
    page.locator("[data-action=hide]").click()
    page.wait_for_function("window.__recorderChunks >= 2")
    page.locator("#pubcast-stop-take").click()
    link = page.get_by_role("link", name="Open take timeline", exact=True)
    link.wait_for(timeout=90000)
    take = page.evaluate("window.PubCastSlate.getTakeResult()")
    assert take["status"] == "verified_recorded_cue", take
    auth = {"Authorization": "Bearer " + owner["access_token"]}
    root = take["original_url"].rsplit("/", 1)[0]
    manifest = client.get(root + "/stems", headers=auth).json()
    assert manifest["shared_sample_clock"] and len(manifest["tracks"]) == 8
    original = client.get(root + "/original", headers=auth)
    assert original.status_code == 200
    link.click()
    page.wait_for_function("document.querySelectorAll('.track').length === 8")
    assert not page.get_by_role("checkbox", name="Enable Sync Reference").is_checked()
    music = page.locator(".track").filter(has=page.get_by_text("Music", exact=True))
    music.get_by_role("button", name="+5 ms", exact=True).click()
    page.get_by_role("checkbox", name="Enable Music", exact=True).uncheck()
    page.locator("#save").click()
    page.wait_for_function("document.getElementById('status').textContent.includes('decisions saved')")
    decisions = client.get(root + "/edits", headers=auth).json()
    assert decisions["sections"]["0"]["music"] == .005
    assert "music" not in decisions["enabled_tracks"]
    page.reload()
    page.wait_for_function("!document.getElementById('save').disabled")
    assert not page.get_by_role("checkbox", name="Enable Music", exact=True).is_checked()
    assert music.get_by_text("5 ms", exact=True).is_visible()
    with page.expect_download(timeout=90000) as final:
        page.locator("#render").click()
    path = tmp_path / "final.mp4"
    final.value.save_as(path)
    report = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-show_streams", "-of", "json", str(path)]))
    assert {s["codec_type"] for s in report["streams"]} == {"video", "audio"}
    assert client.get(root + "/original", headers=auth).content == original.content
    assert not page.problems
