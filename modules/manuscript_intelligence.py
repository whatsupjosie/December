"""2i manuscript intelligence: what PubPartner learns from a writer's manuscript.

2i owns the manuscript. The engine in modules/manuscript/ owns what was learned
from it: characters, locations, plot threads and objects with aliases and
provenance, continuity flags, a style profile built from accept/reject/rewrite
signals, and a ledger of what changed. Unchanged chapters are skipped by a hash
gate that matches 2i's djb2, and a commit never fails because indexing failed.

This file is the HTTP layer. It keeps what the earlier 122-line route had:
  - the writer comes from the signed-in identity (modules.route_security),
    never from the request body;
  - project ids, sizes and texts are checked before anything is stored;
  - generation goes through the PubPartner spine with the writer's chosen AI.
Each writer has a separate store file, so one writer's manuscripts, entities
and voice signals never mix with another's.

Wired 2026-12-11 from recovery/2026-10-21/communications/recovery_donors/
pubpartner-manuscript-intelligence.zip (engine) combined with the earlier
modules/manuscript_intelligence.py (auth, limits, spine generation). The
earlier version and the donor zip are kept on the archive branch.
"""
from __future__ import annotations

import hashlib
import logging
import re
import sqlite3
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request

from modules.ai_choice import chosen_or_default
from modules.local_model_config import default_provider  # noqa: F401  (kept for callers that import it here)
from modules.manuscript import ManuscriptPipeline, ManuscriptStore
from modules.manuscript.models import VoiceSignal, VoiceSignalType
from modules.manuscript.voice import build_profile
from modules.route_security import current_identity
from modules.writing_pace import pace_settings, with_pace

logger = logging.getLogger(__name__)

MAX_CHAPTERS = 500
MAX_LINES = 30000
MAX_LINE_CHARS = 10000
MAX_SIGNAL_CHARS = 20000
MAX_CONTEXT_LINES = 50
MAX_INSTRUCTION_CHARS = 2000
MAX_ATTRIBUTES_CHARS = 20000
_IDENT = re.compile(r"[A-Za-z0-9_-]{1,120}")
_LEGACY_DONE = "legacy_intelligence_sqlite3_imported"


def _ident(value: Any, what: str = "project id") -> str:
    if not isinstance(value, str) or not _IDENT.fullmatch(value):
        raise HTTPException(422, f"invalid {what}")
    return value


def _owner(identity: Dict[str, Any]) -> str:
    user = str(identity.get("user_id") or "anon")
    if user == "anon":
        raise HTTPException(401, "A writer identity is required")
    return user


async def _body_json(request: Request) -> Dict[str, Any]:
    try:
        data = await request.json()
    except Exception:
        raise HTTPException(400, "invalid JSON")
    if not isinstance(data, dict):
        raise HTTPException(422, "expected JSON object")
    return data


def _optional_chapter(value: Any) -> Optional[int]:
    """A chapter hint. An unusable one is dropped rather than refused: it only
    narrows which continuity notes go into the prompt, and a bad hint should
    not stop the writer getting a continuation."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0 or value >= MAX_CHAPTERS:
        return None
    return value


def _import_legacy(store: ManuscriptStore, owner: str, legacy: Path) -> None:
    """Carry this writer's voice signals from the earlier single-file store.

    The earlier route kept every writer in data/writers_room/intelligence.sqlite3.
    Its chapters are re-learned on 2i's next commit (2i sends every chapter),
    and its flags table was never written, so only the voice signals need
    carrying. The old file is opened read-only and left as it is.
    """
    if store.get_meta(_LEGACY_DONE) or not legacy.exists():
        return
    try:
        src = sqlite3.connect(f"file:{legacy}?mode=ro", uri=True, timeout=20)
        src.row_factory = sqlite3.Row
        try:
            rows = src.execute(
                "SELECT project, kind, ai_text, human_text, chapter_idx, created "
                "FROM signals WHERE owner=? ORDER BY id",
                (owner,),
            ).fetchall()
        finally:
            src.close()
    except sqlite3.Error as exc:
        logger.warning("manuscript intelligence: earlier store not readable yet: %s", exc)
        return
    projects = set()
    for r in rows:
        try:
            kind = VoiceSignalType(r["kind"])
        except ValueError:
            continue
        if not isinstance(r["project"], str) or not _IDENT.fullmatch(r["project"]):
            continue
        store.add_voice_signal(VoiceSignal(
            project_id=r["project"],
            signal_type=kind,
            ai_text=str(r["ai_text"] or ""),
            human_text=r["human_text"],
            chapter_index=r["chapter_idx"] if isinstance(r["chapter_idx"], int) else None,
            created_at=float(r["created"] or 0.0),
        ))
        projects.add(r["project"])
    for project in projects:
        store.save_style_profile(build_profile(project, store.list_voice_signals(project)))
    store.set_meta(_LEGACY_DONE, str(len(rows)))


def _clean_lines(raw: str) -> List[str]:
    lines = [line.strip() for line in (raw or "").split("\n")]
    return [line for line in lines if line and not line.startswith(("#", "```"))]


def make_router(data_dir: Path) -> APIRouter:
    router = APIRouter(prefix="/api/pubpartner/manuscript", tags=["manuscript-intelligence"])
    root = Path(data_dir) / "writers_room" / "intelligence"
    legacy = Path(data_dir) / "writers_room" / "intelligence.sqlite3"
    pipelines: Dict[str, ManuscriptPipeline] = {}
    pipelines_lock = threading.Lock()

    def pipeline_for(owner: str) -> ManuscriptPipeline:
        with pipelines_lock:
            pipeline = pipelines.get(owner)
            if pipeline is None:
                key = hashlib.sha256(owner.encode("utf-8")).hexdigest()[:32]
                store = ManuscriptStore(root / f"{key}.sqlite3")
                _import_legacy(store, owner, legacy)
                pipeline = ManuscriptPipeline(store)
                pipelines[owner] = pipeline
            return pipeline

    router.pipeline_for = pipeline_for  # type: ignore[attr-defined]  (tests and diagnostics)

    @router.post("/commit")
    async def commit(request: Request, identity=Depends(current_identity)):
        b = await _body_json(request)
        p = _ident(b.get("project_id"))
        raw = b.get("chapters")
        if not isinstance(raw, list) or len(raw) > MAX_CHAPTERS:
            raise HTTPException(422, "invalid chapter list")
        revision = b.get("revision_id")
        if revision is not None:
            revision = _ident(revision, "revision id")
        chapters: List[Dict[str, Any]] = []
        seen = set()
        total = 0
        for i, ch in enumerate(raw):
            if not isinstance(ch, dict) or not isinstance(ch.get("lines"), list):
                raise HTTPException(422, "invalid chapter")
            index = ch.get("index", i)
            if isinstance(index, bool) or not isinstance(index, int) or index < 0 or index >= MAX_CHAPTERS or index in seen:
                raise HTTPException(422, "invalid chapter index")
            seen.add(index)
            lines = ch["lines"]
            total += len(lines)
            if total > MAX_LINES or any(not isinstance(s, str) or len(s) > MAX_LINE_CHARS for s in lines):
                raise HTTPException(413, "manuscript too large")
            title = ch.get("title")
            chapters.append({
                "index": index,
                "title": str(title)[:250] if title is not None else f"Chapter {index + 1}",
                "lines": lines,
            })
        pipeline = pipeline_for(_owner(identity))
        try:
            result = await pipeline.commit(
                p, chapters, revision_id=revision, force_reindex=bool(b.get("force_reindex")),
            )
        except ValueError as exc:
            raise HTTPException(400, str(exc)) from exc
        pipeline.store.forget_chapters_not_in(p, sorted(seen))
        return {"ok": True, **result.to_dict()}

    @router.get("/{project}/health")
    async def health(project: str, request: Request, identity=Depends(current_identity)):
        p = _ident(project)
        store = pipeline_for(_owner(identity)).store
        return {
            "ok": True,
            "project_id": p,
            "model_available": getattr(request.app.state, "pubpartner_spine", None) is not None,
            "stats": store.project_stats(p),
            "recent_events": store.read_ledger(p, limit=20),
        }

    @router.get("/{project}/intelligence")
    async def intelligence(project: str, identity=Depends(current_identity)):
        p = _ident(project)
        return {"ok": True, **pipeline_for(_owner(identity)).intelligence(p)}

    @router.post("/{project}/correct")
    async def correct(project: str, request: Request, identity=Depends(current_identity)):
        p = _ident(project)
        b = await _body_json(request)
        entity_id = _ident(b.get("entity_id"), "entity id")
        name = b.get("name")
        if name is not None and (not isinstance(name, str) or not name.strip() or len(name) > 200):
            raise HTTPException(422, "name must be 1-200 characters")
        attributes = b.get("attributes") or None
        if attributes is not None:
            if not isinstance(attributes, dict) or len(repr(attributes)) > MAX_ATTRIBUTES_CHARS:
                raise HTTPException(422, "invalid attributes")
        entity = pipeline_for(_owner(identity)).store.correct_entity(
            p, entity_id, name=name.strip() if name else None, attributes=attributes,
        )
        if entity is None:
            raise HTTPException(404, "entity not found")
        return {"ok": True, "entity": entity.to_dict()}

    @router.post("/{project}/merge")
    async def merge(project: str, request: Request, identity=Depends(current_identity)):
        p = _ident(project)
        b = await _body_json(request)
        survivor = _ident(b.get("survivor_id"), "entity id")
        absorbed = _ident(b.get("absorbed_id"), "entity id")
        entity = pipeline_for(_owner(identity)).store.merge_entities(p, survivor, absorbed)
        if entity is None:
            raise HTTPException(400, "merge needs two different live entities of the same kind")
        return {"ok": True, "entity": entity.to_dict()}

    @router.post("/{project}/flags/{flag}/resolve")
    async def resolve(project: str, flag: str, identity=Depends(current_identity)):
        p = _ident(project)
        f = _ident(flag, "flag id")
        if not pipeline_for(_owner(identity)).store.resolve_flag(p, f):
            raise HTTPException(404, "flag not found")
        return {"ok": True, "flag_id": f}

    @router.post("/voice-signal")
    async def voice_signal(request: Request, identity=Depends(current_identity)):
        b = await _body_json(request)
        p = _ident(b.get("project_id"))
        kind = b.get("type")
        if kind not in ("accepted", "rejected", "rewritten"):
            raise HTTPException(422, "invalid signal type")
        ai = b.get("ai_text")
        human = b.get("human_text")
        if (not isinstance(ai, str) or not ai.strip() or len(ai) > MAX_SIGNAL_CHARS
                or (human is not None and (not isinstance(human, str) or len(human) > MAX_SIGNAL_CHARS))):
            raise HTTPException(422, "invalid signal text")
        chapter = _optional_chapter(b.get("chapter_index"))
        profile = pipeline_for(_owner(identity)).record_voice_signal(
            p, kind, ai, human_text=human, chapter_index=chapter,
        )
        return {
            "ok": True,
            "sample_count": profile.sample_count,
            "profile_active": profile.is_meaningful(),
            "profile": profile.to_dict(),
        }

    @router.post("/generate")
    async def generate(request: Request, identity=Depends(current_identity)):
        b = await _body_json(request)
        p = _ident(b.get("project_id"))
        context = b.get("context_lines", [])
        if (not isinstance(context, list) or len(context) > MAX_CONTEXT_LINES
                or any(not isinstance(x, str) or len(x) > MAX_LINE_CHARS for x in context)):
            raise HTTPException(422, "invalid context")
        current_chapter = _optional_chapter(b.get("current_chapter"))
        instruction = b.get("instruction")
        if instruction is None:
            instruction = "Continue the manuscript in the established voice."
        if not isinstance(instruction, str) or not instruction.strip() or len(instruction) > MAX_INSTRUCTION_CHARS:
            raise HTTPException(422, "instruction must be 1–2000 characters")
        spine = getattr(request.app.state, "pubpartner_spine", None)
        if spine is None:
            raise HTTPException(503, "PubPartner inference not running")
        # "Generate next" is 2i's prose pace (modules/writing_pace.py) unless the page asks for another.
        pace_name = b.get("pace") if pace_settings(b.get("pace")) is not None else "prose"
        pace = pace_settings(pace_name)
        owner = _owner(identity)
        pipeline = pipeline_for(owner)
        system, user = pipeline.build_generation_prompt(
            p, context, current_chapter=current_chapter, instruction=instruction,
        )
        message = system + "\n\n" + user
        result = await spine.run_turn(
            user_id=owner, session_id="manuscript-" + p, project_id=p, room_id="2i",
            message=message, friend=None, user_primer=None,
            provider=with_pace(chosen_or_default(data_dir, owner), pace_name),
            task={"mode": "manuscript_continuation", "goal": "write_only_requested_new_prose"},
            output={"fmt": "plain", "len": "as_requested"}, safety=None,
            content_kind="manuscript", language="en-US", history=None,
            max_memories=pace["max_memories"], prompt_mode="full", allow_fallback=False,
        )
        provider = result.get("provider_result") or {}
        if not provider.get("ok"):
            raise HTTPException(503, provider.get("error") or "PubPartner model unavailable")
        lines = _clean_lines(str(result.get("friend_response") or ""))
        if not lines:
            raise HTTPException(503, "PubPartner returned empty text")
        stats = pipeline.store.project_stats(p)
        profile = pipeline.store.get_style_profile(p)
        return {
            "ok": True,
            "lines": lines,
            "pace": pace_name,
            "intelligence_used": True,
            "context": {
                "entities_known": stats["entities"],
                "flags_open": stats["flags_open"],
                "style_profile_active": bool(profile and profile.is_meaningful()),
            },
        }

    return router
