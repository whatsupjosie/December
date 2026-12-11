"""2i on its own, with the same sign-in and the same manuscript store PubCast uses.

open_2i.py starts this host when PubCast is not running. It is built from the very
modules main.py mounts for 2i (modules/auth_routes.py, modules/userdb.py,
modules/writers_room.py) and points them at the same data folder PubCast uses
(run_reach.py's reach_userdata by default). So an account made here signs in inside
PubCast, an account made in PubCast signs in here, and a manuscript saved here is in
PubCast's 2i under the same account, and the other way round.

It serves the same editor page main.py serves at /2i, and the same routes main.py
mounts for what that page calls: sign-in, manuscript saving, the notes panel
(modules/manuscript_intelligence.py), file open/convert/export
(modules/foresight_file_formats.py), the file workspace (modules/foresight_workspace.py)
and dictation/read-aloud (modules/speech_routes.py). Nothing in the editor is different
between the two; only the host around it is smaller.

2i Chat and its Chat Archive work here too, from the same modules main.py mounts
(modules/hub.py, modules/chat_rooms.py, modules/conversation_routes.py, and the personal
mute and chat-ban list in modules/speech_limits.py), on the same data folder. So the world
room, direct messages and their archive are the same rooms and the same files whether 2i
runs alone or inside PubCast; only one of the two holds the folder at a time
(modules/data_folder_lock.py).

The writing partner is here too: the voice that answers in 2i's partner chat, with Alex and
Jeremy each handing it their pitch, started from modules/pubpartner_engine.py, the same code
PubPartner's own host starts, on the same data folder. So Alex, Jeremy, the user's AI choice,
the account's saved keys (<data>/byok) and the host keys PubCast's guest avatars use
(ANTHROPIC_API_KEY, OPENAI_API_KEY and the rest in modules/provider_capabilities.py) are the
same here and in PubCast, and the paces in modules/writing_pace.py apply in both.
What stays PubCast's alone: the studio's program audio feed.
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


def needs_pubcast_page(title: str, what: str, use: str) -> str:
    """A short page for an editor button whose part lives in PubCast, shown when 2i runs on its own."""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title}</title></head>
<body style="font-family:system-ui,sans-serif;max-width:36em;margin:3em auto;padding:0 1em;line-height:1.5">
<h1>{title}</h1>
<p>{what}
2i is running on its own right now, so it isn't here.</p>
<p>To use {use}, start PubCast, then open 2i again. It will open inside PubCast, with {use}.</p>
<p><a href="/2i">Back to 2i</a></p>
</body></html>
"""


# The pages 2i Chat and its archive load, beyond what the editor already loads.
CHAT_STATIC_FILES = frozenset({
    "twoi_chat.html", "twoi_chat_archive.html", "twoi_chat_archive.js",
    "world_chat.css", "world_chat_widget.js", "reach_auth.js", "speech_client.js",
})


def chat_unavailable_page(missing: str) -> str:
    """What 2i Chat shows on its own if a package it needs is not installed (the editor still works)."""
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>2i · Chat</title></head>
<body style="font-family:system-ui,sans-serif;max-width:36em;margin:3em auto;padding:0 1em;line-height:1.5">
<h1>2i · Chat</h1>
<p>2i Chat needs a Python package that is not installed on this computer ({missing}).</p>
<p>To add it, run this in PowerShell from the PubCast folder, then open 2i again:</p>
<pre>py -m pip install -r 2i\\requirements-2i.txt</pre>
<p><a href="/2i">Back to 2i</a></p>
</body></html>
"""

# What "Run Python" opens for a .py file in the workspace (static/foresight_files.js).
SHELL_NEEDS_PUBCAST = needs_pubcast_page(
    "Run Python", "Run Python runs your script in PubCast's Foresight shell.", "Run Python")

# main.py's BodySizeLimitMiddleware, for the routes 2i uses: 3 MB for a 2i document save,
# 44 MB for a file 2i opens, converts or keeps in its workspace, a bounded recording for
# dictation, and 1 MB for anything else.
DOCUMENT_BODY_LIMIT = 3 * 1024 * 1024
DEFAULT_BODY_LIMIT = 1_048_576
LARGE_BODY_LIMITS = (
    ("/api/foresight/workspace/file", 44 * 1024 * 1024),
    ("/api/foresight/files/", 44 * 1024 * 1024),
    ("/api/writers-room/documents/", DOCUMENT_BODY_LIMIT),
    ("/api/stt/transcribe", 8 * 1024 * 1024 + 64 * 1024),
)


def body_limit(path: str) -> int:
    """The same rule as main.py's BodySizeLimitMiddleware.limit_for, for 2i's routes."""
    for prefix, limit in LARGE_BODY_LIMITS:
        if path == prefix or (prefix.endswith("/") and path.startswith(prefix)):
            return limit
    return DEFAULT_BODY_LIMIT


def speech_engines(data_dir: Path):
    """Dictation and read-aloud engines, set up the way main.py's lifespan sets them up.

    Configured, never loaded or downloaded here: the Whisper model and voices load only
    when someone uses them, and a missing optional package leaves that engine at None,
    which /api/stt/status and /api/tts/status report with the install line, as in PubCast.
    """
    stt = tts = None
    try:
        from modules.stt_engine import STTEngine
        stt = STTEngine(model_size=os.getenv("PUBCAST_STT_MODEL", "tiny.en"),
                        device=os.getenv("PUBCAST_STT_DEVICE", "auto"),
                        compute_type=os.getenv("PUBCAST_STT_COMPUTE", "auto"),
                        data_dir=data_dir)
    except Exception:  # noqa: BLE001  (main.py logs and carries on the same way)
        stt = None
    try:
        from modules.tts_engine import TTSEngine
        tts = TTSEngine(data_dir=data_dir)
    except Exception:  # noqa: BLE001
        tts = None
    return stt, tts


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


class LoopbackWebSocketGuard:
    """Refuse a WebSocket whose Host is not this computer's loopback address and port."""

    def __init__(self, app, allowed_hosts):
        self.app, self.allowed_hosts = app, frozenset(allowed_hosts)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "websocket":
            host = dict(scope.get("headers") or ()).get(b"host", b"").decode("latin-1")
            if host not in self.allowed_hosts:
                await send({"type": "websocket.close", "code": 1008})
                return
        await self.app(scope, receive, send)


def mount_chat(app, data_dir: Path) -> str:
    """Mount 2i Chat, its archive and the personal mute list, as main.py does. '' when mounted.

    Returns the missing package's name instead when one is not installed, so the editor keeps
    working and the Chat page can say what to install.
    """
    try:
        from modules.chat_rooms import create_chat_router, install_chat_websocket
        from modules.conversation_routes import create_conversation_router
        from modules.governance import GovernanceEngine
        from modules.hub import Hub
        from modules.mute_routes import create_mute_router
        from modules.route_security import current_identity
        from modules.speech_limits import SpeechLimits
    except ImportError as error:
        return error.name or str(error)
    hub = Hub(data_dir)
    # The same chat bans and personal mutes main.py checks (its step 7), from the same files.
    governance = GovernanceEngine(data_dir)
    speech = SpeechLimits(data_dir / "speech_limits.db", audit=governance._audit)  # noqa: SLF001
    hub.muted_check = governance.is_muted
    hub.chat_ban_check = speech.chat_banned
    hub.hides_chat = speech.hides
    app.state.hub = hub
    app.include_router(create_chat_router(hub, current_identity))
    install_chat_websocket(app, hub, current_identity)
    app.include_router(create_conversation_router(data_dir, lambda: hub, lambda: None))
    app.include_router(create_mute_router(speech))
    return ""


def writing_partner_missing() -> str:
    """The package 2i's writing partner needs and does not have, or '' when all are installed.

    Checked without starting anything; the engine itself starts in the host's lifespan.
    """
    try:
        import cryptography  # noqa: F401  (the key store, modules/byok_manager.py)
        from modules import pubpartner_engine, pubpartner_routes  # noqa: F401
    except ImportError as error:
        return error.name or str(error)
    return ""


def mount_writing_partner_unavailable(app, missing: str) -> None:
    """What the partner chat and Generate next answer when a package is missing: the install line."""
    from fastapi.responses import JSONResponse

    detail = (f"2i's writing partner needs a Python package that is not installed on this computer "
              f"({missing}). To add it, run this in PowerShell from the PubCast folder, then open 2i "
              f"again: py -m pip install -r 2i\\requirements-2i.txt")

    @app.api_route("/api/pubpartner/turns/live", methods=["POST"], include_in_schema=False)
    @app.api_route("/api/pubpartner/providers/status", methods=["GET"], include_in_schema=False)
    @app.api_route("/api/pubpartner/profiles/friend", methods=["GET"], include_in_schema=False)
    async def partner_unavailable():
        return JSONResponse({"ok": False, "detail": detail}, status_code=503)


def create_app(data_dir: Path, port: int, static_files: Iterable[str], content_types: Mapping[str, str]):
    """The standalone 2i host. configure_environment(data_dir) must have run first."""
    if os.environ.get("PUBCAST_DATA_DIR") != str(data_dir):
        raise RuntimeError("configure_environment(data_dir) must run before create_app")

    from fastapi import FastAPI, Request
    from fastapi.responses import JSONResponse, RedirectResponse, Response

    import modules.auth as auth_module
    from modules import auth_routes, userdb
    from modules.foresight_file_formats import create_file_format_router
    from modules.foresight_workspace import create_workspace_router
    from modules.manuscript_intelligence import make_router as create_manuscript_intelligence_router
    from modules.speech_routes import create_speech_router
    from modules.writers_room import create_writers_room_router

    allowed_static = frozenset(static_files) | CHAT_STATIC_FILES
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    partner_missing = writing_partner_missing()

    @asynccontextmanager
    async def lifespan(_app):
        # The same three steps main.py runs at startup (its step 3a).
        await userdb.init_db()
        await userdb.create_owner_if_not_exists()
        auth_routes.set_auth_instance(auth_module)
        if partner_missing:
            yield
            return
        # The writing partner: Alex, Jeremy, the spine and the keys, as PubPartner's host starts them.
        from modules.pubpartner_engine import writing_partner_engine
        # Jeremy keeps each writer's memories apart (per account, manuscript and room), the same as
        # PubCast's own host (main.py), which shares this data folder.
        async with writing_partner_engine(_app, data_dir, host="2i_only", scoped_memory=True) as engine:
            _app.state.pubpartner_spine = engine.spine
            _app.state.alex_bridge = engine.alex_bridge
            _app.state.pubpartner_vessel = engine.vessel
            _app.state.cricket_keeper = engine.cricket
            _app.state.memory_status = engine.memory["status"]
            if engine.byok is not None:
                _app.state.byok_manager = engine.byok
            yield

    app = FastAPI(title="2i", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    # The http guard below does not see WebSockets, so chat's live connection gets the same
    # loopback-only rule here (pure ASGI, so it runs before the socket is accepted).
    app.add_middleware(LoopbackWebSocketGuard, allowed_hosts=allowed_hosts)

    @app.middleware("http")
    async def guard(request: Request, call_next):
        # Loopback only, like open_2i.py: another site's name pointed at this computer is refused.
        if request.headers.get("host", "") not in allowed_hosts:
            return Response(status_code=403, headers={HOST_HEADER: HOST_NAME})
        limit = body_limit(request.url.path)
        refusal = {"detail": f"Request body too large (max {limit // (1024 * 1024)}MB)"}
        try:
            too_large = int(request.headers.get("content-length") or 0) > limit
        except ValueError:
            too_large = True
        if too_large:
            return JSONResponse(refusal, status_code=413, headers={HOST_HEADER: HOST_NAME})
        # A body sent without a length is counted as it arrives, as main.py does.
        received = 0
        original_receive = request._receive  # noqa: SLF001

        async def counted_receive():
            nonlocal received
            message = await original_receive()
            if message.get("type") == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    return {"type": "http.request", "body": b"", "more_body": False}
            return message

        request._receive = counted_receive  # noqa: SLF001
        response = await call_next(request)
        if received > limit:
            return JSONResponse(refusal, status_code=413, headers={HOST_HEADER: HOST_NAME})
        response.headers[HOST_HEADER] = HOST_NAME
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        return response

    app.include_router(auth_routes.router)
    app.include_router(create_writers_room_router(data_dir))
    # The rest of what the editor calls, from the same modules main.py mounts, on the same
    # data folder: the notes panel (characters, places, continuity questions, voice), files
    # opened, converted and exported, the private file workspace, and dictation/read-aloud.
    # Generation from the notes panel goes through the writing partner started in lifespan
    # above; without it (a package missing) it answers 503 and the editor falls back to the
    # writer's own chosen AI, as it already does.
    app.include_router(create_manuscript_intelligence_router(data_dir))
    app.include_router(create_file_format_router())
    app.include_router(create_workspace_router(data_dir))
    stt_engine, tts_engine = speech_engines(data_dir)
    app.include_router(create_speech_router(lambda: stt_engine, lambda: tts_engine, data_dir))
    chat_missing = mount_chat(app, data_dir)
    if partner_missing:
        mount_writing_partner_unavailable(app, partner_missing)
    else:
        # /api/pubpartner/*: the partner chat's live turns, the partners' names, the model check and
        # the account's saved keys. Each request reaches this host's own engine (app.state above).
        from modules import pubpartner_routes
        app.include_router(pubpartner_routes.router)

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

    # The editor's Chat button opens /2i/chat: the same page main.py serves there, on the same
    # world room. Its Chat Archive is /2i/chat/archive, as in main.py.
    @app.get("/2i/chat", include_in_schema=False)
    async def chat_page():
        if chat_missing:
            return Response(chat_unavailable_page(chat_missing), media_type="text/html; charset=utf-8",
                            headers={"Cache-Control": "no-store"})
        return _serve(STATIC, "twoi_chat.html", page_types)

    @app.get("/2i/chat/archive", include_in_schema=False)
    async def chat_archive_page():
        if chat_missing:
            return Response(chat_unavailable_page(chat_missing), media_type="text/html; charset=utf-8",
                            headers={"Cache-Control": "no-store"})
        return _serve(STATIC, "twoi_chat_archive.html", page_types)

    # Chat and the archive send someone who is not signed in to /login (static/reach_auth.js).
    # On its own, signing in happens in the editor's own account box, so /login leads there.
    @app.get("/login", include_in_schema=False)
    async def login():
        return RedirectResponse("/2i")

    @app.get("/typewriter-console", include_in_schema=False)
    async def typewriter_console():
        return _serve(STATIC, "typewriter_console.html", page_types)

    @app.get("/2i-assets/{name:path}", include_in_schema=False)
    async def assets(name: str):
        return _serve(APP / "2i-assets", name, content_types)

    @app.get("/static/{name:path}", include_in_schema=False)
    async def static(name: str):
        if name == "foresight_shell.html":
            # "Run Python" for a .py workspace file opens this; the shell is PubCast's.
            return Response(SHELL_NEEDS_PUBCAST, media_type="text/html; charset=utf-8",
                            headers={"Cache-Control": "no-store"})
        if name not in allowed_static:
            return Response(status_code=404)
        return _serve(STATIC, name, content_types)

    @app.get("/api/2i/host", include_in_schema=False)
    async def host_identity():
        return {"ok": True, "host": HOST_NAME, "data_dir": str(data_dir)}

    return app
