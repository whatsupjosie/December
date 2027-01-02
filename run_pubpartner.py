#!/usr/bin/env python3
"""Canonical PubPartner local launcher.

Inside PubCast or on its own (the owner's design of December 10, 2026: identical code, a startup switch
that defers to PubCast, the same sign-in):
* PubCast is running on this computer: PubPartner opens inside it, at PubCast's own /pubpartner, and
  nothing else starts.
* PubCast is not running: PubPartner starts its own host (pubpartner_app.py) on the same data folder
  PubCast uses (reach_userdata beside this folder, run_reach.py's default) with the same signing secret
  (secure/jwt_secret.txt), so one account and one sign-in work in both.

Secure defaults:
* binds to loopback unless --allow-network is explicit;
* enables authentication unless --unsafe-no-auth is explicit;
* creates a persistent signing secret without printing it;
* runs preflight before boot;
* opens the browser only after the HTTP server responds.
"""
from __future__ import annotations

import argparse
import os
import secrets
import socket
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

_LOOPBACK = {"127.0.0.1", "localhost", "::1"}
# PubPartner on its own has its own port, so it never sits on PubCast's (8000). 2i on its own uses 28742.
OWN_PORT = 28744


def _persistent_secret(path: Path) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        value = secrets.token_urlsafe(64)
        try:
            with path.open("x", encoding="utf-8") as handle:
                handle.write(value)
                handle.flush()
                os.fsync(handle.fileno())
        except FileExistsError:
            pass
        try:
            path.chmod(0o600)
        except OSError:
            pass
    value = path.read_text(encoding="utf-8").strip()
    if len(value) < 48:
        raise RuntimeError(f"Signing secret at {path} is invalid or truncated")
    return value


def _open_when_ready(url: str, *, timeout: float = 45.0) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.75) as response:  # noqa: S310 - fixed local URL
                if response.status < 500:
                    webbrowser.open(url)
                    return
        except Exception:
            time.sleep(0.25)


def serve_program(app, *, host: str, port: int, browser_url: str | None) -> int:
    """Open the browser only after this Uvicorn server owns its listener."""
    import uvicorn

    class ProgramServer(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started and browser_url:
                threading.Thread(target=webbrowser.open, args=(browser_url,), daemon=True).start()

    server = ProgramServer(uvicorn.Config(app, host=host, port=port, reload=False))
    server.run()
    return 0 if server.started else 1


def main(*, program: str = "PubPartner", page: str = "/pubpartner") -> int:
    parser = argparse.ArgumentParser(description=f"Run {program} with the PubPartner friend layer")
    parser.add_argument("--host", default=os.environ.get("PUBPARTNER_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PUBPARTNER_PORT", str(OWN_PORT))),
                        help=f"port for PubPartner on its own (default {OWN_PORT}; PubCast keeps 8000)")
    parser.add_argument("--pubcast-port", type=int, default=None,
                        help="where to look for a running PubCast (default 8000, run_reach.py's port)")
    parser.add_argument("--data-dir", default=os.environ.get("PUBPARTNER_DATA_DIR") or os.environ.get("PUBCAST_DATA_DIR"),
                        help="the data folder (default: reach_userdata beside this folder, the folder PubCast uses)")
    parser.add_argument("--preflight", action="store_true", help="run diagnostics and exit")
    parser.add_argument("--no-browser", action="store_true", help="do not open the browser")
    parser.add_argument("--unsafe-no-auth", action="store_true", help="development only: disable route authentication")
    parser.add_argument("--allow-network", action="store_true", help="explicitly allow a non-loopback bind")
    args = parser.parse_args()

    if args.port < 1 or args.port > 65535:
        parser.error("--port must be between 1 and 65535")
    if args.host not in _LOOPBACK and not args.allow_network:
        parser.error("Non-loopback binding requires --allow-network")

    root = Path(__file__).resolve().parent
    default_folder = root / "reach_userdata"
    data_dir = Path(args.data_dir or default_folder).expanduser().resolve()
    os.chdir(root)

    if not args.preflight:
        # The startup switch: PubCast running means PubPartner opens inside it, with PubCast's sign-in.
        if str(root) not in sys.path:
            sys.path.insert(0, str(root))
        from modules.pubcast_presence import PUBCAST_PORT, pubcast_running

        pubcast_port = args.pubcast_port or PUBCAST_PORT
        if pubcast_port != args.port and pubcast_running(pubcast_port):
            inside = f"http://127.0.0.1:{pubcast_port}{page}"
            print(f"PubCast is running, so {program} is opening inside it: {inside}", flush=True)
            print("Your PubCast sign-in and PubPartner's memories there are used. This window can be closed.", flush=True)
            if not args.no_browser:
                webbrowser.open(inside)
            return 0

    earlier = root / "data" / "users.db"
    if not args.data_dir and earlier.is_file():
        # Before December 12, 2026 PubPartner on its own kept its accounts in the data folder inside this one.
        # Nothing there is moved or changed; this only says where it is.
        print(f"Accounts PubPartner kept on its own before December 12, 2026 are still in {earlier.parent}. "
              f"To open them, start with --data-dir {earlier.parent}", flush=True)
    # Publish the selected folder before modules resolve their storage paths.
    # Preflight, the standalone app and shared PubCast modules must agree.
    os.environ["PUBPARTNER_DATA_DIR"] = str(data_dir)
    os.environ["PUBCAST_DATA_DIR"] = str(data_dir)
    os.environ["PUBCAST_ENFORCE_AUTH"] = "0" if args.unsafe_no_auth else "1"
    os.environ.setdefault("PUBPARTNER_ONLY", "1")

    browser_host = "127.0.0.1" if args.host in {"0.0.0.0", "::"} else args.host
    local_origin = f"http://{browser_host}:{args.port}"
    os.environ.setdefault("PUBCAST_ALLOWED_ORIGINS", local_origin)
    # The same signing secret, in the same place, as PubCast (run_reach.py) and 2i on its own, so a sign-in
    # made in one is good in the others on this data folder.
    os.environ.setdefault("PUBCAST_JWT_SECRET", _persistent_secret(data_dir / "secure" / "jwt_secret.txt"))

    from modules.pubpartner_preflight import run_preflight, write_report

    report = run_preflight(data_dir=data_dir, app_root=root, host=args.host, port=args.port)
    report_path = data_dir / "pubpartner" / "preflight_latest.json"
    write_report(report, report_path)
    print(report["human_summary"])
    print(f"\nReport: {report_path}")
    print(f"Security: {'RELAXED DEVELOPMENT' if args.unsafe_no_auth else 'AUTHENTICATED LOCAL OWNER MODE'}")

    if args.preflight:
        return 0 if report.get("ok") else 2
    if not report.get("ok"):
        print("\nPreflight found blocking issues. Fix them or run --preflight for details.", file=sys.stderr)
        return 2

    url = f"{local_origin}{page}"
    print(f"\n{program} is open at {url} (on its own; PubCast is not running).", flush=True)
    print(f"Accounts and memories: {data_dir}", flush=True)
    return serve_program("pubpartner_app:app", host=args.host, port=args.port,
                         browser_url=None if args.no_browser else url)


if __name__ == "__main__":
    raise SystemExit(main())
