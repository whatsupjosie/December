"""The mounted monitor, main adapter, authorized desk, and two real host lifespans.

Hardware samples are controlled so this gate also runs on a fully healthy
computer. The monitor, classifier, persistence, delivery, routes and stores
remain production code; this is not proof of physical renderer failure.
"""
from tests.host_lifespan_helpers import run_isolated_host


def test_mounted_epete_preserves_its_open_episode_and_case_provenance_after_host_restart(tmp_path):
    run_isolated_host(r'''
import json
import time
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules.epete_incidents import SOURCE
from modules.pete_enhanced import TwinEngineMetrics
import main

# Inject a reproducible measured CRITICAL state at the hardware boundary only.
# main still constructs and wires the real monitor through its normal factory.
class ObservedRuntime(main.PeteEnhanced):
    async def _collect_twin_engine_metrics(self):
        return TwinEngineMetrics(rust_engine_alive=True, observation_valid=True)

main.PeteEnhanced = ObservedRuntime

owner = {"Authorization": "Bearer " + create_access_token({"sub": "epete-owner-test", "role": "owner"})}
guest = {"Authorization": "Bearer " + create_access_token({"sub": "epete-guest-test", "role": "guest"})}

def reported():
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        pete = main.pete_enhanced
        if pete is not None:
            ref = pete._health_incident.get("incident_ref")
            rows = [item for item in main.jeremy_intake.waiting()
                    if item["incident_source"] == SOURCE and item["incident_ref"] == ref and item["report_id"]]
            if rows and main.jeremy_cases.find("intake", rows[0]["id"]):
                return pete, rows[0]
        time.sleep(.1)
    raise AssertionError("The mounted monitor did not produce and retain an identified severe-runtime observation")

with TestClient(main.app) as client:
    pete, first = reported()
    assert pete.to_jeremy is main._e_pete_to_jeremy
    assert callable(pete.incident_history_exists)
    assert pete.incident_history_exists(SOURCE) is True
    assert pete._health_incidents.path == main.DATA_DIR / "system" / "e_pete_health.db"
    assert client.get("/api/cricket/jeremy", headers=guest).status_code == 403
    response = client.get("/api/cricket/jeremy", headers=owner)
    assert response.status_code == 200, response.text
    visible = next(item for item in response.json()["items"] if item["id"] == first["id"])
    assert visible["incident_ref"] == first["incident_ref"]
    case = main.jeremy_cases.find("intake", first["id"])
    assert case["incident_source"] == SOURCE and case["incident_ref"] == first["incident_ref"]
    assert any(report["ref"] == first["report_id"] for report in case["reports"])
    assert not case["tries"]  # Observing runtime recovery/failure never fabricates a tried repair.

with TestClient(main.app) as client:
    pete, second = reported()
    assert second["incident_ref"] == first["incident_ref"]
    assert second["id"] == first["id"]
    assert second["report_id"] == first["report_id"]
    assert client.get("/api/cricket/jeremy", headers=guest).status_code == 403
    assert main.jeremy_cases.find("intake", second["id"])["incident_ref"] == first["incident_ref"]
    print(json.dumps({"incident_source": SOURCE, "incident_ref": second["incident_ref"],
                      "report_id": second["report_id"], "item_id": second["id"],
                      "two_lifespans": True, "guest_denied": True}))
''', tmp_path)
