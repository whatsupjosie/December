"""Real-path check for participant-audio-generation-fix (integration run, Phase B row 1).

Starts the real host (uvicorn main:app, sign-in enforced) from the given tree, opens the
real director page (production25d.html) and the real participant page
(participant_audio.html) in Chromium, and clicks the page's own buttons:
CONNECT MICROPHONE, DISCONNECT, CONNECT MICROPHONE again with a new microphone.
Then it fires the retired microphone's late "ended" event and reports whether the
replacement connection survived, as seen by both the participant and the director.

Only the microphone itself is replaced (an oscillator per getUserMedia call), and the
stale "ended" event is fired by hand with dispatchEvent: a physical unplug is not
possible here. Everything else (sign-in, rooms, socket relay, Web Audio) is real.

usage: python3 real_path_row1.py <tree> <label>   -> prints one JSON line
"""
import json
import os
import secrets
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from playwright.sync_api import sync_playwright

TREE = Path(sys.argv[1]).resolve()
LABEL = sys.argv[2]
GL_ARGS = ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
           "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required"]

NEW_MIC_PER_CALL = """() => {
  window.mics = [];
  navigator.mediaDevices.getUserMedia = async () => {
    const ctx = new AudioContext(), osc = ctx.createOscillator(), gain = ctx.createGain(),
          dest = ctx.createMediaStreamDestination();
    osc.frequency.value = 440 + 220 * window.mics.length; gain.gain.value = .12;
    osc.connect(gain); gain.connect(dest); osc.start(); await ctx.resume();
    window.mics.push(dest.stream);
    return dest.stream;
  };
}"""


def snapshot(director, guest):
    return {
        "guest_closed": guest.evaluate("PubCastAudioContribution.closed"),
        "guest_on_newest_mic": guest.evaluate(
            "PubCastAudioContribution.stream === mics[mics.length-1]"),
        "guest_status": guest.inner_text("#status"),
        "director_peers": director.evaluate("PubCastAudioDesk.peers.size"),
    }


def main():
    data = Path(tempfile.mkdtemp(prefix="row1-" + LABEL + "-"))
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "PUBCAST_DATA_DIR": str(data / "data"), "PUBCAST_ENFORCE_AUTH": "1",
           "PUBCAST_JWT_SECRET": secrets.token_urlsafe(48)}
    base = f"http://127.0.0.1:{port}"
    log = (data / "server.log").open("w")
    host = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1",
                             "--port", str(port)], cwd=TREE, env=env, stdout=log, stderr=subprocess.STDOUT)
    result = {"label": LABEL, "tree": str(TREE),
              "commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=TREE, capture_output=True,
                                       text=True).stdout.strip()}
    try:
        with httpx.Client(base_url=base, timeout=2, trust_env=False) as api:
            deadline = time.monotonic() + 40
            while True:
                try:
                    if api.get("/health").status_code == 200:
                        break
                except httpx.HTTPError:
                    pass
                if host.poll() is not None or time.monotonic() > deadline:
                    raise SystemExit("host did not start: " + (data / "server.log").read_text()[-3000:])
                time.sleep(.1)
            password = secrets.token_urlsafe(24) + "A9!"
            auth = api.post("/api/auth/setup", json={"username": "engineer", "password": password,
                                                     "confirm_password": password}).json()
        token = json.dumps(auth["access_token"])
        with sync_playwright() as p:
            browser = p.chromium.launch(args=GL_ARGS)
            dctx = browser.new_context(viewport={"width": 1440, "height": 1000})
            dctx.add_init_script("sessionStorage.setItem('pubcast_token'," + token + ");"
                                 "sessionStorage.setItem('pubcast_user'," +
                                 json.dumps(json.dumps({"username": "engineer", "role": "owner"})) + ");")
            director = dctx.new_page()
            problems = []
            director.on("pageerror", lambda e: problems.append("director: " + str(e)))
            director.goto(base + "/static/production25d.html")
            director.wait_for_function("document.documentElement.dataset.production25d === 'ready'", timeout=60000)
            director.wait_for_function("""() => { const id = PubCast25DStudio.state().package;
              return !!window.PubCastGLB && PubCast25D.PACKAGES[id].performers.every(
                p => PubCastGLB.has('p25d-' + id + '-' + p.id)); }""", timeout=60000)
            director.click("#start"); director.click("#audioOpen")
            director.wait_for_function("audioInvite.value.includes('room=')", timeout=30000)
            room = director.evaluate("PubCastAudioDesk.reservation.room")

            gctx = browser.new_context()
            gctx.add_init_script("sessionStorage.setItem('pubcast_token'," + token + ");")
            guest = gctx.new_page()
            guest.on("pageerror", lambda e: problems.append("guest: " + str(e)))
            guest.goto(base + "/static/participant_audio.html?room=" + room)
            guest.evaluate(NEW_MIC_PER_CALL)
            connected = "document.getElementById('status').textContent.startsWith('Microphone connected')"

            guest.check("#consent"); guest.click("#connect")
            guest.wait_for_function(connected, timeout=30000)
            director.wait_for_function("PubCastAudioDesk.peers.size === 1", timeout=30000)
            result["1_first_connect"] = snapshot(director, guest)

            guest.click("#leave")
            guest.wait_for_function("PubCastAudioContribution.closed", timeout=15000)
            director.wait_for_function("PubCastAudioDesk.peers.size === 0", timeout=30000)
            result["2_after_disconnect"] = snapshot(director, guest)

            guest.click("#connect")
            guest.wait_for_function(connected + " && mics.length === 2", timeout=30000)
            director.wait_for_function("PubCastAudioDesk.peers.size === 1", timeout=30000)
            result["3_reconnected_new_mic"] = snapshot(director, guest)

            guest.evaluate("mics[0].getAudioTracks()[0].dispatchEvent(new Event('ended'))")
            time.sleep(3)
            result["4_after_old_mic_ended"] = snapshot(director, guest)

            guest.evaluate("mics[1].getAudioTracks()[0].dispatchEvent(new Event('ended'))")
            try:
                guest.wait_for_function("PubCastAudioContribution.closed", timeout=10000)
                director.wait_for_function("PubCastAudioDesk.peers.size === 0", timeout=30000)
            except Exception as exc:  # report, don't hide
                result["5_wait_error"] = str(exc).splitlines()[0]
            result["5_after_current_mic_ended"] = snapshot(director, guest)
            result["page_errors"] = problems
            browser.close()
        s4 = result["4_after_old_mic_ended"]; s5 = result["5_after_current_mic_ended"]
        result["replacement_survived_stale_event"] = (not s4["guest_closed"] and s4["guest_on_newest_mic"]
                                                      and s4["director_peers"] == 1)
        result["current_mic_end_still_disconnects"] = s5["guest_closed"] and s5["director_peers"] == 0
    finally:
        host.terminate()
        try:
            host.wait(10)
        except subprocess.TimeoutExpired:
            host.kill()
        log.close()
    print(json.dumps(result))


if __name__ == "__main__":
    main()
