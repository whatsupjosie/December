"""One recorded Studio take driven by the real webcam tracker: framing changes, then sideways arm raises.

The performer pictures in tests/fixtures/studio_webcam are the Studio's own Walking Girl, posed
and rendered by render_performer.html (character's own left is +x, she faces +z). PubCast runs
with tests/studio_webcam_fake_camera.py so the host "webcam" shows whichever picture the test
last wrote; MediaPipe, the server routes, the Studio page, the GLB renderer and the recorder are
the real ones.

Desk framing is asserted. So are the sideways results the Studio's body-frame turn and far-arm
rule fixed (2026-12-14): a forward reach stays forward, the hidden far arm is left alone, and the
head no longer bows at the nose. What MediaPipe still gets wrong from the side (a raised arm's
depth) is recorded in phases.json, not asserted.
Set PUBCAST_EVIDENCE_DIR to keep the screenshots, the take and the measurements.
"""
import base64
import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest

pytest.importorskip("mediapipe")
pw = pytest.importorskip("playwright.sync_api")

ROOT = Path(__file__).resolve().parents[1]
PICTURES = ROOT / "tests/fixtures/studio_webcam"
GL_ARGS = ["--no-sandbox", "--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader",
           "--ignore-gpu-blocklist", "--autoplay-policy=no-user-gesture-required"]
TORSO = [("Pelvis", "Spine_03"), ("Spine_03", "Ears")]
ARMS = [(a + s, b + s) for a, b in (("Clavicle", "UpperArm"), ("UpperArm", "LowerArm")) for s in ("_L", "_R")]
LEGS = [(a + s, b + s) for a, b in (("Thigh", "Calf"), ("Calf", "Foot"), ("Foot", "Toe")) for s in ("_L", "_R")]

# What the page measures each phase: which limbs the Studio drove, and, for each upper arm, the
# direction the avatar's arm was given in the avatar's own frame (+x her left, +y up, +z forward).
MEASURE = """limbs => {
  const f = window.__liveFrame, seen = j => j && j[4] === 1 && j[3] >= 0.35;
  if (!f) return null;
  const driven = limbs.filter(([a, b]) => seen(f.joints[a]) && seen(f.joints[b])).map(l => l.join('->'));
  const arm = s => {
    const a = f.joints['Clavicle_' + s], b = f.joints['UpperArm_' + s];
    if (!seen(a) || !seen(b)) return null;
    const d = [b[0] - a[0], a[1] - b[1], a[2] - b[2]], n = Math.hypot(...d);
    return d.map(v => Math.round(v / n * 100) / 100);
  };
  return {driven, upper_arm: {L: arm('L'), R: arm('R')},
          applied: PubCastGLB.liveApplied(document.getElementById('performer').value)};
}"""

# Every frame shown while a pose was held: how often each arm was driven, and its average direction.
HELD = """() => {
  const seen = j => j && j[4] === 1 && j[3] >= 0.35, out = {frames: window.__held.length};
  for (const s of ['L', 'R']) {
    const dirs = window.__held.map(f => {
      const a = f.joints['Clavicle_' + s], b = f.joints['UpperArm_' + s];
      if (!seen(a) || !seen(b)) return null;
      const d = [b[0] - a[0], a[1] - b[1], a[2] - b[2]], n = Math.hypot(...d);
      return d.map(v => v / n);
    }).filter(Boolean);
    const mean = dirs.length ? [0, 1, 2].map(i => Math.round(dirs.reduce((t, d) => t + d[i], 0) / dirs.length * 100) / 100) : null;
    out[s] = {driven: dirs.length, upper_arm: mean};
  }
  return out;
}"""


@pytest.fixture(scope="module")
def server(tmp_path_factory):
    root = tmp_path_factory.mktemp("studio-webcam")
    camera = root / "camera.png"
    shutil.copyfile(PICTURES / "full.png", camera)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {**os.environ, "PUBCAST_DATA_DIR": str(root / "data"), "PUBCAST_ENFORCE_AUTH": "1",
           "PUBCAST_JWT_SECRET": secrets.token_urlsafe(48), "PUBCAST_TEST_CAMERA_FRAME": str(camera),
           "PUBCAST_TEST_CAMERA_FPS": os.environ.get("PUBCAST_TEST_CAMERA_FPS", "8")}
    base = f"http://127.0.0.1:{port}"
    with (root / "server.log").open("w") as log:
        process = subprocess.Popen([sys.executable, str(ROOT / "tests/studio_webcam_fake_camera.py"), "main:app",
                                    "--host", "127.0.0.1", "--port", str(port)],
                                   cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            with httpx.Client(base_url=base, timeout=2, trust_env=False) as api:
                deadline = time.monotonic() + 60
                while True:
                    try:
                        if api.get("/health").status_code == 200:
                            break
                    except httpx.HTTPError:
                        pass
                    if process.poll() is not None or time.monotonic() > deadline:
                        pytest.fail("Backend did not start: " + (root / "server.log").read_text()[-6000:])
                    time.sleep(.2)
                password = secrets.token_urlsafe(24) + "A9!"
                setup = api.post("/api/auth/setup", json={"username": "engineer", "password": password,
                                                         "confirm_password": password})
                assert setup.status_code == 201, setup.text
                yield base, setup.json(), camera
        finally:
            process.terminate()
            try:
                process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()


def show(camera, picture):
    """Atomically swap the picture the stand-in webcam serves."""
    staged = camera.with_suffix(".next.png")
    shutil.copyfile(PICTURES / (picture + ".png"), staged)
    os.replace(staged, camera)


def test_one_take_full_desk_full_then_sideways_arm_raises(server, tmp_path):
    base, auth, camera = server
    evidence = Path(os.environ.get("PUBCAST_EVIDENCE_DIR") or tmp_path)
    evidence.mkdir(parents=True, exist_ok=True)
    with pw.sync_playwright() as p:
        browser = p.chromium.launch(args=GL_ARGS, executable_path=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"))
        context = browser.new_context(viewport={"width": 1440, "height": 1000}, accept_downloads=True)
        context.add_init_script("sessionStorage.setItem('pubcast_token'," + json.dumps(auth["access_token"]) + ");"
                                "sessionStorage.setItem('pubcast_user'," +
                                json.dumps(json.dumps({"username": "engineer", "role": "owner"})) + ");")
        page = context.new_page()
        problems = []
        page.on("pageerror", lambda exc: problems.append(str(exc)))
        page.goto(base + "/static/production25d.html")
        page.wait_for_function("document.documentElement.dataset.production25d === 'ready'")
        page.wait_for_function("""() => { const id = PubCast25DStudio.state().package;
          return !!window.PubCastGLB && PubCast25D.PACKAGES[id].performers.every(p => PubCastGLB.has('p25d-' + id + '-' + p.id)); }""",
                               timeout=60000)
        # Observe (not alter) the frames the Studio hands the renderer.
        page.evaluate("""() => { const set = PubCastGLB.setLiveFrame; window.__held = [];
          PubCastGLB.setLiveFrame = (actor, frame) => { window.__liveFrame = frame; if (frame) window.__held.push(frame);
                                                        return set(actor, frame); }; }""")
        # Two-core test machines with software WebGL write checkpoints far slower than a real
        # computer, and the recorder's safety stop (8 unsaved seconds) ends the take early even
        # with no webcam running. Allow a longer backlog here only; the recorder is otherwise real.
        page.evaluate("""() => { const create = PubCast25DCapture.create;
          PubCast25DCapture.create = options => create({...options, maxPendingChunks: 240,
                                                        maxPendingBytes: 256 * 1024 * 1024}); }""")
        actor = page.evaluate("document.getElementById('performer').value")
        assert page.evaluate("a => PubCastGLB.info(a).label", actor)

        page.click("#studioWebcamToggle")
        page.wait_for_function("studioWebcamStatus.textContent.startsWith('Webcam body live')", timeout=90000)
        page.click("#start")
        page.wait_for_function("switcherLink.textContent==='VIDEO: SHARED SWITCHER'", timeout=60000)
        page.click("#record")
        page.wait_for_function("PubCast25DStudio.state().recording", timeout=30000)
        take_started = time.monotonic()
        page.click("#cut")  # a real Program cut to the anchor close-up, where the webcam performer stands
        page.wait_for_function("PubCast25DStudio.state().program==='anchor'")

        everything = TORSO + ARMS + LEGS
        phases = []

        def phase(picture, settle):
            before = page.evaluate("window.__liveFrame ? window.__liveFrame.sequence : 0")
            show(camera, picture)
            # Wait for frames tracked from the new picture, then for the expected state.
            page.wait_for_function(f"(() => {{ const r = ({MEASURE})({json.dumps(everything)});"
                                   f" return r && window.__liveFrame.sequence >= {before + 6} && ({settle}); }})()",
                                   timeout=60000)
            page.evaluate("window.__held = []")
            time.sleep(2.5)  # hold the pose so the take shows it
            measured = page.evaluate(MEASURE, everything)
            measured["held"] = page.evaluate(HELD)
            page.locator("#program").screenshot(path=str(evidence / f"{len(phases):02d}_{picture}.png"))
            phases.append({"picture": picture, "at_seconds": round(time.monotonic() - take_started, 1),
                           "capture": page.evaluate("captureStatus.textContent"), **measured})
            return measured

        legs = [a + "->" + b for a, b in LEGS]
        arms = [a + "->" + b for a, b in ARMS]
        full = phase("full", "legs.every(l => r.driven.includes(l))".replace("legs", json.dumps(legs)))
        desk = phase("desk", "legs.every(l => !r.driven.includes(l))".replace("legs", json.dumps(legs)))
        back = phase("full", "legs.every(l => r.driven.includes(l))".replace("legs", json.dumps(legs)))
        for picture in ("side_rest", "side_L_up", "side_rest", "side_R_up", "side_rest",
                        "side_L_fwd", "side_rest", "side_R_fwd", "side_rest"):
            phase(picture, "true")

        (evidence / "phases.json").write_text(json.dumps(phases, indent=2))
        assert page.evaluate("PubCast25DStudio.state().recording"), page.evaluate(
            "[captureStatus.textContent, document.getElementById('alert').textContent]")
        page.click("#recordStop")
        page.wait_for_function("!PubCast25DStudio.state().recording", timeout=60000)
        page.wait_for_function("async () => (await PubCast25DStore.list())[0]?.media?.id", timeout=60000)
        saved = page.evaluate("""async () => { const s = (await PubCast25DStore.list())[0], r = await PubCast25DStore.read(s.id);
          const bytes = new Uint8Array(await r.blob.arrayBuffer()); let text = '';
          for (let i = 0; i < bytes.length; i += 32768) text += String.fromCharCode(...bytes.subarray(i, i + 32768));
          return {media: s.media, data: btoa(text)}; }""")
        assert not saved["media"].get("incomplete"), saved["media"]
        take = evidence / "take.webm"
        take.write_bytes(base64.b64decode(saved["data"]))
        page.click("#studioWebcamToggle")
        page.wait_for_function("studioWebcamStatus.textContent.startsWith('Webcam performance stopped')")
        browser.close()

    (evidence / "phases.json").write_text(json.dumps(phases, indent=2))
    # MediaRecorder WebM carries no duration header; the last decoded video timestamp is the take's length.
    stamps = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "frame=pts_time",
                             "-of", "csv=p=0", str(take)], capture_output=True, text=True, check=True).stdout.split()
    duration = max(float(t) for t in stamps if t not in ("", "N/A"))
    for index, held in enumerate(phases):  # the take's own picture of each held pose
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(max(0, held["at_seconds"] - 1)), "-i", str(take),
                        "-frames:v", "1", str(evidence / f"take_{index:02d}_{held['picture']}.png")], check=True)

    # Full body: every limb follows the tracker. Desk: arms and upper body follow, legs do not.
    for limb in legs + arms + ["Spine_03->Ears"]:
        assert limb in full["driven"] and limb in back["driven"], limb
    for limb in arms + ["Spine_03->Ears"]:
        assert limb in desk["driven"], limb
    assert not set(legs) & set(desk["driven"])
    assert full["applied"]["body"] == back["applied"]["body"] > desk["applied"]["body"] > 0
    assert duration > phases[-1]["at_seconds"] - 5
    assert problems == []

    # Sideways (2026-12-14). Directions are what the avatar was given, in her own frame.
    seen_as = {p["picture"]: p["applied"] for p in phases}
    limbs = lambda picture: seen_as[picture]["limbs"]
    assert abs(seen_as["side_rest"]["turnDegrees"]) > 60 and abs(full["applied"]["turnDegrees"]) < 20
    # Right side to the webcam, right arm forward: it goes forward (it used to cross her body) ...
    assert limbs("side_R_fwd")["Clavicle_R->UpperArm_R"][2] > 0.8
    # ... and the hidden left arm, which MediaPipe copies from the right, keeps its animation.
    assert "Clavicle_L->UpperArm_L" not in limbs("side_R_fwd")
    # Left arm forward, seen across the body: forward, not backward as before.
    assert limbs("side_L_fwd")["Clavicle_L->UpperArm_L"][2] > 0.3
    # Head: aimed at the ears, not the nose. It used to bow about 55 degrees facing the
    # webcam and tilt about 45 degrees sideways when she turned.
    for phase_name in ("full", "desk"):
        assert limbs(phase_name)["Spine_03->Ears"][1] > 0.8
    assert abs(limbs("side_rest")["Spine_03->Ears"][0]) < 0.3
