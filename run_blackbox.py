#!/usr/bin/env python3
"""Run the existing Black Box witness as a separate local operator process."""

from __future__ import annotations

import argparse
import os
from contextlib import asynccontextmanager
from pathlib import Path

from run_pubpartner import _persistent_secret, serve_program

ROOT = Path(__file__).resolve().parent
OWN_PORT = 28746


def create_app(data_dir: Path):
    from fastapi import FastAPI
    from fastapi.middleware.trustedhost import TrustedHostMiddleware
    from fastapi.responses import FileResponse, RedirectResponse

    from modules import auth, auth_routes, data_folder_lock, userdb
    from modules.blackbox_routes import create_blackbox_router
    from modules.blackbox_runtime import create_blackbox_witness

    @asynccontextmanager
    async def lifespan(app):
        lock = data_folder_lock.acquire(data_dir, program="Black Box operator")
        try:
            userdb._DB_PATH = data_dir / "users.db"
            await userdb.init_db()
            await userdb.create_owner_if_not_exists()
            app.state.check_owner_session = userdb.check_owner_session
            auth_routes.set_auth_instance(auth)
            witness = getattr(app.state, "witness", None)
            if witness is None:
                witness = create_blackbox_witness(data_dir)
                app.include_router(create_blackbox_router(witness))
                app.state.witness = witness
            else:
                witness.reopen()
            try:
                yield
            finally:
                witness.close()
        finally:
            lock.release()

    app = FastAPI(title="Black Box operator", lifespan=lifespan, docs_url=None,
                  redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
    app.include_router(auth_routes.router)

    @app.middleware("http")
    async def mark_blackbox_host(request, call_next):
        response = await call_next(request)
        response.headers["X-BlackBox-Host"] = "blackbox-standalone"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/")
    async def operator():
        return FileResponse(ROOT / "blackbox_recorder" / "operator.html")

    @app.get("/login")
    async def login():
        # The operator page includes the sign-in form for this local host.
        return RedirectResponse("/")

    @app.get("/static/reach_auth.js")
    async def shared_auth_script():
        return FileResponse(ROOT / "static" / "reach_auth.js")

    return app


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=OWN_PORT)
    parser.add_argument("--data-dir", default=os.environ.get("PUBCAST_DATA_DIR") or ROOT / "reach_userdata")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    data_dir = Path(args.data_dir).expanduser().resolve()
    os.environ["PUBCAST_DATA_DIR"] = str(data_dir)
    os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
    if not os.environ.get("PUBCAST_JWT_SECRET"):
        os.environ["PUBCAST_JWT_SECRET"] = _persistent_secret(data_dir / "secure" / "jwt_secret.txt")

    url = f"http://127.0.0.1:{args.port}/"
    print(f"Black Box operator for {data_dir} at {url}", flush=True)
    return serve_program(create_app(data_dir), host="127.0.0.1", port=args.port,
                         browser_url=None if args.no_browser else url)


if __name__ == "__main__":
    raise SystemExit(main())
