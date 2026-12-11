"""The full host's /api/choreo/status must report the choreography controller that is running.

main.py starts ChoreographyController but kept it only in a module variable; the status route
(modules/runtime_control_routes.py, mounted through production_routes) looks on app.state, so it
answered "unavailable" while the controller ran. Carried from modules/runtime_compat_bootstrap.py,
which handed the routes the running controller (piece 11, 2026-12-11).
"""
import pytest


def test_choreo_status_reports_the_running_controller(client, main_module):
    if main_module.choreo_controller is None:
        pytest.skip("choreography controller is not available in this environment")
    body = client.get("/api/choreo/status").json()
    assert body.get("status") != "unavailable", body
    assert main_module.app.state.choreo_controller is main_module.choreo_controller
