"""2i on its own, with the same sign-in and the same manuscript store PubCast uses.

open_2i.py starts this host when PubCast is not running. It is built from the very
modules main.py mounts for 2i (modules/auth_routes.py, modules/userdb.py,
modules/writers_room.py) and points them at the same data folder PubCast uses
(run_reach.py's reach_userdata by default). So an account made here signs in inside
PubCast, an account made in PubCast signs in here, and a manuscript saved here is in
PubCast's 2i under the same account, and the other way round.

It serves the same editor page main.py serves at /2i. Nothing in the editor is
different between the two; only the host around it is smaller.
"""
from __future__ import annotations

import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Iterable, Mapping

APP = Path(__file__).resolve().parent
ROOT = APP.parent
STATIC = ROOT / "static"
# run_reach.py's default data folder. Using the same one is what makes the accounts match.
DEFAULT_DATA_DIR = ROOT / "reach_userdata"
# The header this host puts on every answer, so open_2i.py never mistakes a running
# standalone 2i for PubCast.
HOST_HEADER = "X-2i-Host"
HOST_NAME = "2i-standalone"
# main.py's BodySizeLimitMiddleware: 3 MB for a 2i document save, 1 MB for anything else.
DOCUMENT_BODY_LIMIT = 3 * 1024 * 1024
DEFAULT_BODY_LIMIT = 1_048_576


def persistent_secret(path: Path) -> str:
    """The signing secret PubCast keeps in <data>/secure/jwt_secret.txt.

    Same file, same format and same steps as run_pubpartner._persistent_secret, which
    run_reach.py uses. A token signed by one is accepted by the other only because both
    read this one file (tests/test_2i_standalone_host.py checks they agree).
    """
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
    if not value:
        raise RuntimeError(f"Empty JWT secret file: {path}")
    return value


def configure_environment(data_dir: Path) -> None:
    """Set what run_reach.py sets, before modules.auth and modules.userdb are imported.

    Both read these at import time: the secret, and the folder that holds users.db.
    """
    data_dir.mkdir(parents=True, exist_ok=True)
    os.environ["PUBCAST_DATA_DIR"] = str(data_dir)
    os.environ["PUBCAST_ENFORCE_AUTH"] = "1"
    os.environ.setdefault("PUBCAST_JWT_SECRET", persistent_secret(data_dir / "secure" / "jwt_secret.txt"))


def _serve(root: Path, name: str, content_types: Mapping[str, str]):
    from fastapi.responses import FileResponse, Response

    try:
        asset = (root / name).resolve()
        if not asset.is_relative_to(root.resolve()) or not asset.is_file():
            return Response(status_code=404)
    except (OSError, ValueError):
        return Response(status_code=404)
    # Fixed types, as open_2i.py does, so a Windows registry entry cannot change them.
    return FileResponse(asset, media_type=content_types.get(asset.suffix),
                        headers={"X-Content-Type-Options": "nosniff"})


def create_app(data_dir: Path, port: int, static_files: Iterable[str], content_types: Mapping[str, str]):
    """The standalone 2i host. configure_environment(data_dir) must have run first."""
    if os.environ.get("PUBCAST_DATA_DIR") != str(data_dir):
        raise RuntimeError("configure_environment(data_dir) must run before create_app")

    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse, RedirectResponse, Response

    import modules.auth as auth_module
    from modules import auth_routes, userdb
    from modules.writers_room import create_writers_room_router

    allowed_static = frozenset(static_files)
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @asynccontextmanager
    async def lifespan(_app):
        # The same three steps main.py runs at startup (its step 3a).
        await userdb.init_db()
        await userdb.create_owner_if_not_exists()
        auth_routes.set_auth_instance(auth_module)
        yield

    app = FastAPI(title="2i", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        # Loopback only, like open_2i.py: another site's name pointed at this computer is refused.
        if request.headers.get("host", "") not in allowed_hosts:
            return Response(status_code=403, headers={HOST_HEADER: HOST_NAME})
        path = request.url.path
        limit = DOCUMENT_BODY_LIMIT if path.startswith("/api/writers-room/documents/") else DEFAULT_BODY_LIMIT
        try:
            too_large = int(request.headers.get("content-length") or 0) > limit
        except ValueError:
            too_large = True
        if too_large:
            return JSONResponse({"detail": f"Request body too large (max {limit // (1024 * 1024)}MB)"},
                                status_code=413, headers={HOST_HEADER: HOST_NAME})
        response = await call_next(request)
        response.headers[HOST_HEADER] = HOST_NAME
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    app.include_router(auth_routes.router)
    app.include_router(create_writers_room_router(data_dir))

    editor = APP / "writers-room-v22.html"
    page_types = {".html": "text/html; charset=utf-8"}

    @app.get("/", include_in_schema=False)
    async def home():
        return RedirectResponse("/2i")

    # The addresses main.py serves the editor at, so links and bookmarks work in both.
    @app.get("/2i", include_in_schema=False)
    @app.get("/2i-v22", include_in_schema=False)
    @app.get("/writers-room", include_in_schema=False)
    async def writers_room_page():
        return _serve(APP, editor.name, page_types)

    # The no-account editor open_2i.py serves offline stays reachable here too.
    @app.get("/standalone", include_in_schema=False)
    async def offline_page():
        return _serve(APP, editor.name, page_types)

    @app.get("/typewriter-console", include_in_schema=False)
    async def typewriter_console():
        return _serve(STATIC, "typewriter_console.html", page_types)

    @app.get("/2i-assets/{name:path}", include_in_schema=False)
    async def assets(name: str):
        return _serve(APP / "2i-assets", name, content_types)

    @app.get("/static/{name:path}", include_in_schema=False)
    async def static(name: str):
        if name not in allowed_static:
            return Response(status_code=404)
        return _serve(STATIC, name, content_types)

    @app.get("/api/2i/host", include_in_schema=False)
    async def host_identity():
        return {"ok": True, "host": HOST_NAME, "data_dir": str(data_dir)}

    return app
