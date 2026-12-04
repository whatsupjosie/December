"""The Director Switcher reads actual mocap transport state from the host."""
import json
import socket

from tests.test_production25d_browser import production_browser, production_server


def test_director_switcher_reports_received_joint_coverage(production_server, production_browser):
    base, owner, client = production_server
    auth = {"Authorization": "Bearer " + owner["access_token"]}
    context = production_browser.new_context()
    context.add_init_script("sessionStorage.setItem('pubcast_token', " + json.dumps(owner["access_token"]) + ");")
    try:
        page = context.new_page()
        page.goto(base + "/director-switcher")
        card = page.locator("#truthMocap")
        card.get_by_text("Idle", exact=True).wait_for()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as reserved:
            reserved.bind(("127.0.0.1", 0))
            port = reserved.getsockname()[1]
        started = client.post("/api/mocap/start", headers=auth, json={"source_url": f"udp://127.0.0.1:{port}"})
        assert started.status_code == 200, started.text
        page.evaluate("refreshTruth()")
        card.get_by_text("Connected", exact=True).wait_for()
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sender:
            frame = {"joints": {name: {"x": 0, "y": 0, "z": 0} for name in ("hips", "left_elbow", "extra")}}
            sender.sendto(json.dumps(frame).encode(), ("127.0.0.1", port))
        page.wait_for_function("""async () => {
          await refreshTruth();
          return document.querySelector('#truthMocap .truth-value').textContent === 'Receiving';
        }""")
        card.get_by_text("2 mapped · 1 unmapped", exact=False).wait_for()
        assert "Avatar sink unavailable" in card.inner_text()
        assert "Render sink unavailable" in card.inner_text()
        assert client.post("/api/mocap/stop", headers=auth).status_code == 200
        page.evaluate("refreshTruth()")
        card.get_by_text("Idle", exact=True).wait_for()
    finally:
        client.post("/api/mocap/stop", headers=auth)
        context.close()
