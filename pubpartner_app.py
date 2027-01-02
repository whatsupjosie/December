"""Canonical PubPartner application entry point.

This boots the persistent friend layer plus the minimum control plane required
for Alex, Jeremy, Pub Manager, Governance, authentication, and provider
interchangeability to work together. Heavy PubCast studio systems (camera,
renderer, recording, voxel, e-PETE) remain off unless the full ``main.py`` app
is deliberately launched.
"""
from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from modules import alex_routes, auth as auth_module
from modules import auth_routes, dressing_room_security as dr_security
from modules import pubpartner_routes, userdb
from modules.alex_core import AlexCore
from modules.governance_routes import create_governance_router
from modules.pub_manager_authority import (
    create_pub_manager_authority_router,
    create_pub_manager_control_router,
)
from modules.hub import Hub
from modules.chat_rooms import create_chat_router, install_chat_websocket
from modules.conversation_routes import create_conversation_router
from modules.route_security import current_identity
from modules.writers_room import create_writers_room_router
from modules.manuscript_intelligence import make_router as create_manuscript_intelligence_router
from modules.pubpartner_cartridges import create_pubpartner_cartridge_router
from modules.avatar_imports import create_avatar_import_router
from modules.pubpartner_engine import writing_partner_engine
from modules import data_folder_lock

logger = logging.getLogger("pubpartner.app")
ROOT = Path(__file__).resolve().parent
STATIC_DIR = ROOT / "static"
# 2i (the Writer's Room) is a separate program. A PubPartner-only build may not include it.
TWOI_DIR = ROOT / "2i"
DATA_DIR = Path(
    os.environ.get("PUBPARTNER_DATA_DIR")
    or os.environ.get("PUBCAST_DATA_DIR")
    or ROOT / "data"
).expanduser().resolve()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Hold the data folder for this process, then start the friend layer.

    The hold comes first, before anything is written: a second PubPartner or PubCast window on the same
    folder stops here with a plain message instead of forking the memory records
    (modules/data_folder_lock.py). It is let go when this host stops, and by the operating system if the
    process dies.
    """
    hold = data_folder_lock.acquire(DATA_DIR, program="PubPartner (pubpartner_app.py)")
    app.state.data_folder_lock = hold
    try:
        async with _run_friend_layer(app):
            yield
    finally:
        hold.release()


@asynccontextmanager
async def _run_friend_layer(app: FastAPI):
    """Start the friend layer and its non-negotiable authority path.

    Alex, Jeremy, the spine, the memory self-check and the guest-avatar keys start in
    modules/pubpartner_engine.py, the same code 2i on its own starts (2i/standalone_host.py).
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    # userdb resolves its path at import time; keep it aligned when tests or an
    # embedding host replace DATA_DIR before startup.
    userdb._DB_PATH = DATA_DIR / "users.db"
    await userdb.init_db()
    await userdb.create_owner_if_not_exists()
    app.state.check_owner_session = userdb.check_owner_session
    auth_routes.set_auth_instance(auth_module)

    spine_holder: dict[str, Any] = {}
    # Jeremy keeps each account's memories apart (per account, project and room), as PubCast's host and
    # 2i on its own do. Before December 12, 2026 this host kept one shared Jeremy store per friend, so one
    # account's words could reach another account's replies. That old shared store stays on disk, unread.
    async with writing_partner_engine(app, DATA_DIR, host="pubpartner_only", scoped_memory=True) as engine:
        governance = engine.governance
        pub_manager = engine.pub_manager
        alex_bridge = engine.alex_bridge
        alex_core = AlexCore(user_id="default", data_dir=DATA_DIR / "alex")
        alex_routes.set_alex_instance(alex_core)
        alex_routes.set_alex_provider(alex_bridge.alex_for)
        spine = engine.spine
        spine_holder["spine"] = spine
        app.state.memory_runtime = engine.memory["runtime"]
        app.state.memory_status = engine.memory["status"]
        # Reuse PubCast's chat Hub in a minimal local host; no cameras or stage.
        chat_hub = Hub(DATA_DIR)
        app.state.hub = chat_hub
        if engine.byok is not None:
            app.state.byok_manager = engine.byok

        # Register the object-bound routers once. This happens before lifespan
        # yields, so the control plane is live before the first request is served.
        if not getattr(app.state, "control_plane_routes_registered", False):
            app.include_router(create_writers_room_router(DATA_DIR))
            app.include_router(create_manuscript_intelligence_router(DATA_DIR))
            app.include_router(create_chat_router(chat_hub, current_identity))
            install_chat_websocket(app, chat_hub, current_identity)
            # The Chat Archive (/2i/chat/archive) reads these, as in main.py.
            app.include_router(create_conversation_router(DATA_DIR, lambda: chat_hub, lambda: spine_holder.get("spine")))
            app.include_router(alex_routes.router)
            app.include_router(create_pub_manager_authority_router(pub_manager, alex_bridge))
            app.include_router(create_pub_manager_control_router(pub_manager, alex_bridge))
            app.include_router(
                create_governance_router(
                    governance,
                    hub=None,
                    authority_bridge=alex_bridge,
                    authority_store=pub_manager,
                )
            )
            app.state.control_plane_routes_registered = True

        app.state.alex_core = alex_core
        app.state.alex_bridge = alex_bridge
        app.state.pub_manager_authority = pub_manager
        app.state.governance = governance
        app.state.pubpartner_spine = spine
        app.state.pubpartner_vessel = engine.vessel
        app.state.cricket_keeper = engine.cricket
        logger.info(
            "PubPartner runtime ready: Alex + Jeremy + Pub Manager + Governance active; "
            "optional PubCast studio systems were not started"
        )
        yield


app = FastAPI(
    title="PubPartner",
    version="0.1.0-prebeta.9-character-audit",
    lifespan=lifespan,
)

_allowed = os.environ.get("PUBCAST_ALLOWED_ORIGINS", "http://127.0.0.1:8000")
origins = [item.strip() for item in _allowed.split(",") if item.strip() and item.strip() != "*"]
if not origins:
    origins = ["http://127.0.0.1:8000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Client-Id"],
)

# Every answer from PubPartner on its own carries this header, so the launchers that look for a running PubCast
# (modules/pubcast_presence.py, used by run_pubpartner.py and 2i/open_2i.py) never take it for PubCast.
HOST_HEADER = "X-PubPartner-Host"
HOST_NAME = "pubpartner-standalone"


@app.middleware("http")
async def mark_pubpartner_host(request, call_next):
    response = await call_next(request)
    response.headers[HOST_HEADER] = HOST_NAME
    return response


# Stateless/global routers can be mounted immediately. Object-bound control
# routers are mounted in lifespan after their stores and bridges exist.
app.include_router(auth_routes.router)
app.include_router(pubpartner_routes.router)
# The standalone app uses the same existing cartridge studio as PubCast.
# Without this mount, the shipped New Cartridge UI fails with 404.
app.include_router(create_pubpartner_cartridge_router(DATA_DIR))
# Existing cartridge editor asks the same avatar import library as PubCast.
app.include_router(create_avatar_import_router(DATA_DIR))
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
if (TWOI_DIR / "2i-assets").is_dir():
    app.mount("/2i-assets", StaticFiles(directory=str(TWOI_DIR / "2i-assets")), name="twoi-assets")
else:
    # Without this guard the whole app fails to import when 2i is not part of the build.
    logger.info("2i is not included in this build; /2i pages are off")


def _twoi_page(name: str) -> FileResponse:
    path = TWOI_DIR / name
    if not path.is_file():
        raise HTTPException(status_code=404, detail="2i is not included in this PubPartner build")
    return FileResponse(path)


@app.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/pubpartner")


@app.get("/pubpartner", include_in_schema=False)
async def pubpartner_page() -> FileResponse:
    return FileResponse(STATIC_DIR / "pubpartner.html")


@app.get("/2i", include_in_schema=False)
@app.get("/writers-room", include_in_schema=False)
@app.get("/2i-v22", include_in_schema=False)
async def portable_writers_room() -> FileResponse:
    """Run the same full 2i editor from the Portable host."""
    return _twoi_page("writers-room-v22.html")


@app.get("/2i/chat", include_in_schema=False)
async def portable_twoi_chat() -> FileResponse:
    """2i Chat mode uses the existing local World Chat Hub.

    Same page as the PubCast host's /2i/chat (main.py), so 2i Chat looks and
    works the same alone and inside PubCast.
    """
    return FileResponse(STATIC_DIR / "twoi_chat.html")


@app.get("/2i/chat/archive", include_in_schema=False)
async def portable_twoi_chat_archive() -> FileResponse:
    # The archive page ships with the 2i program; a build without it answers 404 rather than 500.
    path = STATIC_DIR / "twoi_chat_archive.html"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="the 2i chat archive is not included in this build")
    return FileResponse(path)


@app.get("/api/pubpartner/app-health")
async def app_health() -> dict[str, Any]:
    return {
        "ok": True,
        "runtime": "pubpartner_only",
        "friend_layer": "ready",
        "control_plane": "alex_jeremy_pub_manager_governance",
        "optional_pubcast_studio_started": False,
        "default_friend": "alex",
    }
