"""Cricket maintenance on the real signed-in host and its Program audio authority."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
from threading import Event, Thread
import time

import pytest

from tests.test_cricket_line_live import sign_in
from tests.test_two_player_world import ROOT, _free_port, api, running_host, tok

OWNER = ("josie", "owner")
REPORTERS = (("robin", "guest"), ("avery", "guest"))
MAINTENANCE = "/api/cricket/maintenance"
METERS = "/api/program-audio/meters"
TEXT = "Private fixture observation from the Cricket line"


def invite(base, user):
    response = api(base, "POST", "/api/pubworld/doors/invite", *OWNER,
                   json={"door": "_place", "user_id": user, "invited": True})
    assert response.status_code == 200, response.text


def incident(base):
    response = api(base, "GET", MAINTENANCE, *OWNER)
    assert response.status_code == 200, response.text
    return response.json()["incidents"][0]


def act(base, row, action, **details):
    return api(base, "POST", MAINTENANCE + "/" + row["id"], *OWNER,
               json={"revision": row["revision"], "action": action, **details})


def report(base, reporter, symptom, scope):
    return api(base, "POST", "/api/cricket/reports", *reporter,
               json={"kind": "maintenance", "maintenance_symptom": symptom, "text": TEXT,
                     "request_id": "r-live-maint-" + symptom, "maintenance_scope": scope})


@contextmanager
def audio_desk(base):
    from websockets.sync.client import connect
    reserved = api(base, "POST", "/api/participant-audio/rooms", *OWNER)
    assert reserved.status_code == 201, reserved.text
    desk = reserved.json()
    path = f'/api/participant-audio/rooms/{desk["room"]}/peers/{desk["peer"]}/media'
    with connect("ws" + base[4:] + path, origin=base,
                 additional_headers={"Authorization": "Bearer " + tok(*OWNER)}) as socket:
        socket.send(json.dumps({"key": desk["key"], "sample_rate": 48000}))
        assert json.loads(socket.recv(timeout=10)) == {"ok": True}
        stop = Event()
        def ping():
            while not stop.wait(4):
                socket.send("ping")
        heartbeat = Thread(target=ping, daemon=True)
        heartbeat.start()
        try:
            yield desk
        finally:
            stop.set()
            heartbeat.join(timeout=5)


def meter_sample(base, desk, *, host, key=None):
    import httpx
    readings = {"rms_dbfs": -31, "peak_dbfs": -24}
    return httpx.post(base + f'/api/participant-audio/rooms/{desk["room"]}/meters',
                      headers={"Authorization": "Bearer " + tok(*OWNER), "X-Audio-Key": key or desk["key"]},
                      json={"program": readings, "channels": {"host": readings} if host else {}}, timeout=10)


def test_correlated_flags_redirect_partial_recovery_and_restart(tmp_path):
    with running_host(tmp_path) as (base, _, _), audio_desk(base) as desk, audio_desk(base) as other_desk:
        scope = desk["maintenance_ref"]
        for reporter in REPORTERS:
            invite(base, reporter[0])
        assert report(base, REPORTERS[0], "restart_renderer", scope).status_code == 400
        assert meter_sample(base, desk, host=True, key=other_desk["key"]).status_code == 404
        assert meter_sample(base, desk, host=True).status_code == 200
        for reporter, symptom in zip(REPORTERS, ("program_meter", "host_meter"), strict=True):
            response = report(base, reporter, symptom, scope)
            assert response.status_code == 200, response.text
            assert response.json()["report"]["maintenance_delivered"]
            assert report(base, reporter, symptom, scope).json()["report"]["id"] == response.json()["report"]["id"]

        opened = incident(base)
        assert opened["scope"] == scope and opened["symptoms"] == ["host_meter", "program_meter"]
        assert len(opened["reports"]) == 2
        assert TEXT not in str(opened) and not any(user in str(opened) for user, _ in REPORTERS)
        assert opened["checkpoints"][0]["actor"] == "jeeves"
        assert api(base, "GET", MAINTENANCE, *REPORTERS[0]).status_code == 403
        assert api(base, "POST", MAINTENANCE + "/" + opened["id"], *REPORTERS[0],
                   json={"revision": opened["revision"], "action": "verify", "actor": "owner"}).status_code == 403
        assert meter_sample(base, other_desk, host=True).status_code == 200
        old = act(base, opened, "verify").json()["incident"]
        assert old["closed"] is None
        assert all("predates" in check["evidence"] for check in old["checkpoints"][0]["observation"].values())

        assert act(base, old, "redirect", target="twin_engine_bridge").status_code == 400
        redirected = act(base, old, "redirect", target="host_resources")
        assert redirected.status_code == 200, redirected.text
        redirected = redirected.json()["incident"]
        assert redirected["target"] == "host_resources"
        assert redirected["checkpoints"][0]["observation"]["host_resources"]["state"] == "observed"
        assert act(base, opened, "verify").status_code == 409

        assert meter_sample(base, desk, host=False).status_code == 200
        partial = act(base, redirected, "verify").json()["incident"]
        assert partial["closed"] is None
        assert partial["checkpoints"][0]["observation"]["program_meter"]["state"] == "working"
        assert partial["checkpoints"][0]["observation"]["host_meter"]["state"] == "failing"

        handed = act(base, partial, "escalate")
        assert handed.status_code == 200, handed.text
        handed = handed.json()["incident"]
        assert handed["escalation"] == "escalated"
        intake_id = handed["checkpoints"][0]["observation"]["intake"]
        items = api(base, "GET", "/api/cricket/jeremy", *OWNER).json()["items"]
        assert "maintenance_verification" not in next(item for item in items if item["id"] == intake_id)
        assert act(base, handed, "escalate").status_code == 400
        assert handed["closed"] is None

        assert meter_sample(base, desk, host=True).status_code == 200
        verified = act(base, handed, "verify")
        assert verified.status_code == 200, verified.text
        verified = verified.json()["incident"]
        assert verified["closed"] is not None
        assert all(fact["state"] == "working" for fact in verified["checkpoints"][0]["observation"].values())
        assert act(base, handed, "verify").status_code == 409
        items = api(base, "GET", "/api/cricket/jeremy", *OWNER).json()["items"]
        from_case = next(item for item in items if item["id"] == intake_id)
        proof = from_case["maintenance_verification"]
        assert proof["incident_id"] == verified["id"] and proof["verified_at"] == verified["closed"]
        assert [symptom["key"] for symptom in proof["symptoms"]] == ["host_meter", "program_meter"]
        assert from_case["status"] == "waiting" and not from_case["tried"]
        assert scope not in str(proof) and TEXT not in str(proof)
        assert all("maintenance_verification" not in item for item in items if item["id"] != intake_id)
        assert api(base, "GET", "/api/cricket/jeremy", *REPORTERS[0]).status_code == 403
        host_line = api(base, "GET", "/api/chat/rooms/hostline?limit=50", *OWNER)
        assert host_line.status_code == 200, host_line.text
        assert TEXT not in host_line.text and scope not in host_line.text
        assert all(fact["evidence"] not in host_line.text for fact in proof["symptoms"])

    with running_host(tmp_path) as (base, _, _):
        current = incident(base)
        assert current["id"] == opened["id"] and current["closed"] == verified["closed"]
        intake = api(base, "GET", "/api/cricket/jeremy", *OWNER)
        assert intake.status_code == 200, intake.text
        item = next(item for item in intake.json()["items"] if item["id"] == intake_id)
        assert item["incident_ref"] == current["id"]
        assert TEXT not in str(item)
        assert item["maintenance_verification"] == proof

        linked = api(base, "POST", f"/api/cricket/jeremy/{item['id']}/incident", *OWNER,
                     json={"incident_source": "owner", "incident_ref": "other-occurrence",
                           "reason": "The case concerns a different occurrence", "revision": item["revision"]})
        assert linked.status_code == 200, linked.text
        assert "maintenance_verification" not in linked.json()["item"]


def test_native_bridge_receipts_close_only_native_incidents(tmp_path, monkeypatch):
    from websockets.sync.client import connect

    binary = ROOT / "bin" / ("ws_renderer.exe" if os.name == "nt" else "ws_renderer")
    port = _free_port()
    url = f"ws://127.0.0.1:{port}"
    token = secrets.token_hex(32)
    monkeypatch.setenv("PUBCAST_ENABLE_RUST_CAMERA_CONTROL", "1")
    monkeypatch.setenv("PUBCAST_AUTO_START_RUST_RENDERER", "0")
    monkeypatch.setenv("PUBCAST_RUST_CAMERA_CONTROL_URL", url)
    monkeypatch.setenv("PUBCAST_CAMERA_CONTROL_TOKEN", token)

    @contextmanager
    def renderer(peer_token=token):
        env = dict(os.environ, PUBCAST_WS_PORT=str(port), PUBCAST_WS_BIND="127.0.0.1",
                   PUBCAST_VIDEO_PORT="0", PUBCAST_CAMERA_CONTROL_TOKEN=peer_token)
        path = tmp_path / "renderer.log"
        with path.open("w", encoding="utf-8") as log, subprocess.Popen(
            [str(binary)], env=env, stdout=log, stderr=subprocess.STDOUT,
        ) as process:
            try:
                deadline = time.monotonic() + 30
                while time.monotonic() < deadline:
                    assert process.poll() is None, path.read_text(encoding="utf-8")
                    try:
                        with connect(url, open_timeout=0.5, close_timeout=0.5):
                            break
                    except OSError:
                        time.sleep(0.05)
                else:
                    pytest.fail(path.read_text(encoding="utf-8"))
                yield
            finally:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()

    with running_host(tmp_path) as (base, _, _):
        for reporter, symptom in zip(REPORTERS, ("bridge_native", "bridge_fallback"), strict=True):
            invite(base, reporter[0])
            response = report(base, reporter, symptom, "")
            assert response.status_code == 200, response.text

        def lookup(dependency):
            response = api(base, "GET", MAINTENANCE, *OWNER)
            assert response.status_code == 200, response.text
            return next(row for row in response.json()["incidents"] if row["dependency"] == dependency)

        def check(row, action, states):
            response = act(base, row, action)
            assert response.status_code == 200, response.text
            row = response.json()["incident"]
            evidence = row["checkpoints"][0]["observation"]
            assert {key: value["state"] for key, value in evidence.items()} == states
            assert token not in str(evidence)
            return row

        native = lookup("native_renderer_bridge")
        legacy = lookup("twin_engine_bridge")
        assert native["closed"] is None and legacy["closed"] is None
        with renderer(secrets.token_hex(32)):
            native = check(native, "verify", {"bridge_native": "failing"})
            assert native["closed"] is None
            assert "refused" in native["checkpoints"][0]["observation"]["bridge_native"]["evidence"]
        with renderer():
            native = check(native, "diagnose", {"bridge_native": "working"})
            assert native["closed"] is None
            legacy = check(legacy, "verify", {"bridge_fallback": "unverified"})
            assert legacy["closed"] is None

        native = check(native, "verify", {"bridge_native": "failing"})
        assert native["closed"] is None
        with renderer():
            native = check(native, "verify", {"bridge_native": "working"})
            assert native["closed"] is not None
        assert lookup("twin_engine_bridge")["closed"] is None


def test_browser_flags_and_verifies_the_scoped_audio_incident(tmp_path):
    sync_api = pytest.importorskip("playwright.sync_api")
    executable = shutil.which("chromium")
    with running_host(tmp_path) as (base, _, _), sync_api.sync_playwright() as p:
        invite(base, REPORTERS[0][0])
        if executable is None and not Path(p.chromium.executable_path).exists():
            pytest.skip("Chromium is not installed")
        with p.chromium.launch(executable_path=executable) as browser, audio_desk(base) as desk:
            guest_ctx, owner_ctx = browser.new_context(), browser.new_context()
            sign_in(guest_ctx, *REPORTERS[0])
            sign_in(owner_ctx, *OWNER)
            guest, owner = guest_ctx.new_page(), owner_ctx.new_page()
            guest.goto(base + "/walk")
            owner.goto(base + "/host-line")
            guest.locator("#cricketBtn").click(timeout=20000)
            guest.get_by_role("button", name="Flag a system problem").click()
            guest.get_by_label("System symptom").select_option("host_meter")
            guest.get_by_label("Audio desk maintenance code").fill(desk["maintenance_ref"])
            guest.locator("#cricketWords").fill(TEXT)
            guest.get_by_role("button", name="Send privately").click()
            sync_api.expect(guest.locator("#cricketReceipt")).to_contain_text("flagged Jeeves")
            sync_api.expect(guest.locator("#jeremyBtn")).to_be_hidden()
            owner.locator("#jeremyBtn").click(timeout=20000)
            owner.locator("#jeremyMaintenance summary").first.click()
            card = owner.locator("#jeremyMaintenance .cr-card")
            sync_api.expect(card).to_contain_text("Host audio meter is missing or stale")
            assert TEXT not in card.inner_text()
            verify = card.get_by_role("button", name="Verify original symptoms")
            verify.click()
            card.get_by_text("Investigation history").click()
            sync_api.expect(card).to_contain_text("No Host meter sample")
            card.get_by_role("button", name="Send to Jeremy").click()
            sync_api.expect(card).to_contain_text("Sent to Jeremy")
            case = owner.locator("#cricketJeremy .cr-card").filter(has_text="maintenance incident")
            sync_api.expect(case).to_be_visible()
            sync_api.expect(case.get_by_text("Maintenance recovery verified")).to_have_count(0)
            assert meter_sample(base, desk, host=True).status_code == 200
            verify.click()
            sync_api.expect(card).to_contain_text("Verified closed")
            sync_api.expect(case.get_by_text("Maintenance recovery verified")).to_be_visible()
            sync_api.expect(case).to_contain_text("Host meter sample from this desk")
            assert TEXT not in case.inner_text()


def test_studio_publishes_real_program_and_host_meter_readings_for_its_desk(tmp_path):
    sync_api = pytest.importorskip("playwright.sync_api")
    executable = shutil.which("chromium")
    with running_host(tmp_path) as (base, _, _), sync_api.sync_playwright() as p:
        if executable is None and not Path(p.chromium.executable_path).exists():
            pytest.skip("Chromium is not installed")
        with p.chromium.launch(
                executable_path=executable, args=["--use-fake-device-for-media-stream",
                                                  "--use-fake-ui-for-media-stream", "--use-gl=angle",
                                                  "--use-angle=swiftshader", "--enable-unsafe-swiftshader"]) as browser:
            context = browser.new_context(permissions=["microphone"])
            sign_in(context, *OWNER)
            studio = context.new_page()
            notifications = []
            studio.on("pageerror", lambda exc: notifications.append(str(exc)))
            studio.on("response", lambda res: notifications.append(
                f"{res.status} {res.request.method} {res.url.rsplit('/', 1)[-1]}") if
                res.url.endswith(("/meters", "/startup")) else None)
            studio.goto(base + "/static/production25d.html")
            studio.wait_for_function("document.documentElement.dataset.production25d === 'ready'", timeout=45000)
            studio.locator("#start").click(timeout=45000)
            studio.locator("#audioOpen").click(timeout=45000)
            code = studio.get_by_label("Audio desk maintenance code")
            sync_api.expect(code).not_to_have_value("", timeout=20000)
            assert report(base, OWNER, "host_meter", code.input_value()).status_code == 200
            original = incident(base)
            assert original["closed"] is None
            studio.locator("#mic").press("Space")
            sync_api.expect(studio.locator("#mic")).to_be_checked()
            try:
                with studio.expect_response(
                        lambda res: res.url.endswith("/meters") and res.ok and res.request.method == "POST" and
                        res.request.post_data_json.get("channels", {}).get("host", {}).get("rms_dbfs", -120) > -110,
                        timeout=25000) as receipt:
                    studio.locator("#checkMic").press("Enter")
            except sync_api.TimeoutError as error:
                state = studio.evaluate("""() => ({
                    status: document.querySelector('#checkMicStatus').textContent,
                    alert: document.querySelector('#alert').textContent,
                    deskStatus: document.querySelector('#participantAudioStatus').textContent,
                    context: PubcastProgramAudio.context.state, inputs: [...PubcastProgramAudio.inputs.keys()],
                    session: Boolean(PubCast25DStudio.state().session), desk: !PubCastAudioDesk.closed,
                    host: PubCastAudioDesk.host,
                })""")
                pytest.fail(f"Studio did not publish host meter: {state}, {notifications[-25:]}, {error}")
            assert receipt.value.request.post_data_json["program"]["rms_dbfs"] > -110
            assert act(base, original, "verify").json()["incident"]["closed"] is not None
