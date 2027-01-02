"""Is PubCast running on this computer? Asked by the programs that can run on their own.

2i (2i/open_2i.py) and PubPartner (run_pubpartner.py) each run inside PubCast when PubCast is running, and on
their own when it is not (the owner's design of December 10, 2026: identical code, a startup switch that
defers to PubCast, the same sign-in). This module is the one check both use, so they agree on what counts
as PubCast.

PubCast answers ``/api/auth/status`` with its account state. 2i on its own and PubPartner on its own answer
that address too, but mark every answer with their own header, so neither is ever taken for PubCast.
Standard library only: 2i's offline editor imports it with no packages installed.
"""
from __future__ import annotations

import json
import urllib.request

PUBCAST_PORT = 8000  # run_reach.py's default port

# Headers the programs running on their own put on every answer (2i/standalone_host.py, pubpartner_app.py).
STANDALONE_HOST_HEADERS = ("X-2i-Host", "X-PubPartner-Host", "X-BlackBox-Host")


def pubcast_running(port: int = PUBCAST_PORT, timeout: float = 1.5) -> bool:
    """True when PubCast's own host answers on this computer at the given port."""
    url = f"http://127.0.0.1:{port}/api/auth/status"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # loopback, never a proxy
    try:
        with opener.open(urllib.request.Request(url, headers={"Accept": "application/json"}),
                         timeout=timeout) as response:
            if response.status != 200 or any(response.headers.get(name) for name in STANDALONE_HOST_HEADERS):
                return False
            status = json.loads(response.read(65536).decode("utf-8"))
    except (OSError, ValueError):
        return False
    return (isinstance(status, dict) and status.get("ok") is True
            and "auth_enforced" in status and "setup_required" in status)
