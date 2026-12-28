"""PubPartner core spine for friend-preserving LLM sessions.

This module is deliberately small and dependency-light. It does not call an LLM.
It prepares the packet that should be sent to the chosen engine and preserves the
user's original text before any compacting, summarizing, translating, or voice
normalization happens.

Core laws implemented here:
- The raw LLM is an engine, not the friend.
- The user message is immutable source material, not prompt clay.
- Compact packets may reference exact text, but may not replace it.
- Alex supplies care/tone state; Jeremy supplies continuity/memory routing.
"""
from __future__ import annotations

import hashlib
import asyncio
from . import horizon_handover
import logging
import json
import os
import re
import time
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence

try:  # optional; code still works without Jeremy being present
    from .jeremy_cricket import CricketKeeper, MemoryType as JeremyMemoryType
except Exception:  # pragma: no cover - guarded import for partial builds
    CricketKeeper = Any  # type: ignore
    JeremyMemoryType = None  # type: ignore

try:  # optional; code still works without Alex/Jeremy bridge being present
    from .alex_jeremy_bridge import AlexJeremyBridge
except Exception:  # pragma: no cover
    AlexJeremyBridge = Any  # type: ignore

try:  # optional for partial and legacy builds
    from .pubpartner_vessel import PubPartnerVesselRuntime
except Exception:  # pragma: no cover
    PubPartnerVesselRuntime = Any  # type: ignore


from .turn_serialization import serialized_turn
from .pubpartner_provider import PubPartnerProviderDispatcher
from .pubpartner_voice import AlexPersonalizationEngine
from .pubpartner_rephrase import AlexRephrasingEngine, local_model_generator
from .pubpartner_profiles import PubPartnerProfileStore
from .pubpartner_guidance import PubPartnerGuidanceStore, resolve_for_turn, response_choice
from .pubpartner_blackbox_light import PubPartnerBlackboxLight
from .pubpartner_tokens import PubPartnerTokenCounter
from .pubpartner_durable import (append_row, chain_rows, last_chain_hash, tail_lines, torn_warning,
                                 write_bytes_durable, write_text_durable)
from .pubpartner_names import id_stem, migrate_legacy_names
from .pubpartner_receipts import PubPartnerReceiptStore
from .pubpartner_identity_checkpoint import checkpoint as identity_checkpoint
from .pubpartner_relationship import RelationshipEngine
from .pubpartner_knowledge import PubPartnerKnowledgeBroker
from .pubpartner_work_notes import WorkNotesStore
from .pubpartner_cartridge_context import CartridgeContextBridge
from .pubpartner_stones import FusionItem, StoneLibrary, explain as explain_stone, fuse as fuse_memories, sync_from_vault
from .companion_advisory import CompanionAdvisor
from .contextual_meaning import ContextualMeaningResolver, ref_only as meaning_ref_only
# The EQ observation layer belongs to Alex's EQ work (the alex branch), not to PubPartner.
# PubPartner must also run as a program on its own, so the layer is optional here: when its
# package is not installed on this host, PubPartner runs without it and says so in
# ``eq_observation_status``. A fault inside an installed package is never hidden.
try:
    from .eq_observation import ObservationLayer
except ModuleNotFoundError as _eq_import_error:
    if _eq_import_error.name != f"{__package__}.eq_observation":
        raise
    ObservationLayer = None  # type: ignore[assignment,misc]

FCP_VERSION = "FCP1"
DEFAULT_LANGUAGE = "en-US"
MAX_COMPACT_MESSAGE_CHARS = 900
MAX_MEMORY_SUMMARY_CHARS = 220
MAX_MEMORY_WHY_CHARS = 260
MAX_RULES = 24
MAX_FULL_PROMPT_TEXT_CHARS = 2400

_EXACT_TEXT_KINDS = {
    "lyrics",
    "poem",
    "poetry",
    "legal",
    "quote",
    "transcript",
    "source_code",
    "code",
    "command",
    "prompt",
    "contract",
    "evidence",
}

_PROVIDER_FIXES: Dict[str, List[str]] = {
    "openai": ["trim_boilerplate", "anti_syc", "no_fake_memory"],
    "gpt": ["trim_boilerplate", "anti_syc", "no_fake_memory"],
    "claude": ["trim_overexplaining", "limit_headers", "keep_voice"],
    "anthropic": ["trim_overexplaining", "limit_headers", "keep_voice"],
    "gemini": ["trim_formality", "reduce_safety_prelude", "anti_syc"],
    "google": ["trim_formality", "reduce_safety_prelude", "anti_syc"],
    "grok": ["trim_edgelord", "keep_kindness", "anti_syc"],
    "local": ["simple_syntax", "no_nested_lists", "no_dense_codes"],
    "offline": ["simple_syntax", "short_answer", "no_fake_capabilities"],
    "opencode_zen": ["reference_only", "verify_facts", "no_personal_memory"],
}


def _now() -> float:
    return time.time()


def _safe_slug(value: str, fallback: str = "anon") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(value or fallback)).strip("._-")
    return (cleaned or fallback)[:120]


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _record_save_error(errors: List[Dict[str, str]], stage: str, exc: BaseException) -> None:
    """Note a failed save without losing the reply that was already paid for.

    The reply, the exact source (VerbatimVault) and the Jeremy event are stored
    before and apart from these writes. A failure in one of the later writes is
    logged with its traceback and returned in ``save_errors`` so it is never silent.
    """
    logging.getLogger(__name__).exception("PubPartner could not save %s; the reply is still returned", stage)
    errors.append({"stage": stage, "error": f"{type(exc).__name__}: {exc}"[:300]})


def _clip(text: str, limit: int) -> str:
    text = str(text or "")
    if len(text) <= limit:
        return text
    return text[: max(0, limit - 1)] + "…"


PRIVATE_ROOMS = frozenset({"pubpartner", "phone", "private", "dressing_room"})


def _turn_audience(task: Optional[Dict[str, Any]], room_id: str) -> str:
    requested = str(
        (task or {}).get("audience") or (task or {}).get("visibility") or ""
    ).casefold()
    # A client cannot turn a shared physical room into a private channel just
    # by setting task.audience="private". That would expose personal memories.
    if room_id not in PRIVATE_ROOMS:
        return requested if requested in {"shared", "public"} else "shared"
    if requested in {"shared", "public"}:
        return requested
    return "private"


def _string_list(values: Any, *, limit: int = MAX_RULES) -> List[str]:
    if values is None:
        return []
    if isinstance(values, str):
        raw = [v.strip() for v in re.split(r"[,;\n]+", values) if v.strip()]
    elif isinstance(values, Iterable):
        raw = [str(v).strip() for v in values if str(v).strip()]
    else:
        raw = [str(values).strip()]
    seen: set[str] = set()
    out: List[str] = []
    for item in raw:
        key = item.lower()
        if key not in seen:
            out.append(item[:80])
            seen.add(key)
        if len(out) >= limit:
            break
    return out


def _detect_exact_kind(text: str, declared: str = "") -> str:
    declared = (declared or "").lower().strip()
    if declared in _EXACT_TEXT_KINDS:
        return declared
    lower = text.lower()
    if "```" in text:
        return "code"
    if any(word in lower for word in ("lyrics", "chorus", "verse", "bridge:")):
        return "lyrics"
    if any(word in lower for word in ("here is the exact", "quote this", "verbatim", "do not alter")):
        return "quote"
    if re.search(r"(^|\n)\s*(def |class |function |import |from |const |let |var |python |bash |npm |git )", text):
        return "code"
    # Newline-heavy short lines are often poems/lyrics; preserve cautiously.
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    if len(lines) >= 3 and sum(1 for ln in lines if len(ln) <= 64) >= max(3, int(len(lines) * 0.7)):
        return "poetry"
    return declared or "message"


@dataclass
class SourceRecord:
    """Immutable source message stored before any transformation."""

    source_id: str
    user_id: str
    session_id: str
    text: str
    kind: str
    language: str
    sha256: str
    byte_len: int
    char_len: int
    created_at: float
    parent_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    raw_sha256: str = ""
    encoding: str = "utf-8"
    newline_count: int = 0
    endswith_newline: bool = False
    audit_hash: str = ""
    prev_audit_hash: str = ""
    sealed: bool = True

    def ref(self) -> Dict[str, Any]:
        return {
            "id": self.source_id,
            "kind": self.kind,
            "sha256": self.sha256,
            "raw_sha256": self.raw_sha256 or self.sha256,
            "chars": self.char_len,
            "bytes": self.byte_len,
            "encoding": self.encoding,
            "newline_count": self.newline_count,
            "endswith_newline": self.endswith_newline,
        }

    def integrity(self) -> Dict[str, Any]:
        return {
            "sha256": self.sha256,
            "raw_sha256": self.raw_sha256 or self.sha256,
            "audit_hash": self.audit_hash,
            "prev_audit_hash": self.prev_audit_hash,
            "sealed": self.sealed,
            "encoding": self.encoding,
        }


class VerbatimVault:
    """Lossless source buffer for exact user text.

    The vault stores the user's original UTF-8 bytes before any transformation.
    Metadata is JSON for easy inspection, the exact text is also sealed in a
    sidecar `.utf8` file, and every write appends a tiny hash-chained audit row.
    This is not a full security vault, but it is no longer just a casual note file.
    """

    def __init__(self, data_dir: Path):
        self.root = Path(data_dir) / "pubpartner" / "verbatim"
        self.root.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def folder_name(user_id: str, session_id: str) -> Path:
        """``<user>/<session>`` under the vault, without creating it. Collision-proof (pubpartner_names.id_stem)."""
        return Path(id_stem(user_id)) / id_stem(session_id)

    def _session_dir(self, user_id: str, session_id: str) -> Path:
        # Collision-proof folder names (pubpartner_names.id_stem): two people can never share a folder.
        path = self.root / self.folder_name(user_id, session_id)
        path.mkdir(parents=True, exist_ok=True)
        return path

    def _record_path(self, user_id: str, session_id: str, source_id: str) -> Path:
        return self._session_dir(user_id, session_id) / f"{_safe_slug(source_id)}.json"

    def _raw_path(self, user_id: str, session_id: str, source_id: str) -> Path:
        return self._session_dir(user_id, session_id) / f"{_safe_slug(source_id)}.utf8"

    def _audit_path(self, user_id: str, session_id: str) -> Path:
        return self._session_dir(user_id, session_id) / "audit_hash_chain.jsonl"

    def _last_audit_hash(self, user_id: str, session_id: str) -> str:
        # A row torn by a crash is passed over, so the next row links to the last one written whole. (Before
        # 2026-11-30 a torn row put "UNREADABLE_AUDIT" into the next row and broke the chain for good.)
        return last_chain_hash(self._audit_path(user_id, session_id), "audit_hash")

    @staticmethod
    def _audit_hash(payload: Dict[str, Any]) -> str:
        core = dict(payload)
        core.pop("audit_hash", None)
        return _sha256_text(json.dumps(core, ensure_ascii=False, sort_keys=True, separators=(",", ":")))

    def _prepare_audit(self, rec: SourceRecord, event: str = "store") -> Dict[str, Any]:
        prev = self._last_audit_hash(rec.user_id, rec.session_id)
        payload = {
            "event": event,
            "source_id": rec.source_id,
            "sha256": rec.sha256,
            "raw_sha256": rec.raw_sha256 or rec.sha256,
            "prev_audit_hash": prev,
            "ts": rec.created_at,
        }
        payload["audit_hash"] = self._audit_hash(payload)
        return payload

    def _write_audit(self, rec: SourceRecord, audit_payload: Dict[str, Any]) -> SourceRecord:
        rec.prev_audit_hash = str(audit_payload.get("prev_audit_hash") or "GENESIS")
        rec.audit_hash = str(audit_payload.get("audit_hash") or "")
        audit = self._audit_path(rec.user_id, rec.session_id)
        append_row(audit, json.dumps(audit_payload, ensure_ascii=False, separators=(",", ":")) + "\n")
        return rec

    def _append_audit(self, rec: SourceRecord, event: str = "store") -> SourceRecord:
        # Backward-compatible helper for older call sites. New store path uses
        # prepare -> write metadata/raw -> append, so audit never claims a failed write.
        return self._write_audit(rec, self._prepare_audit(rec, event))

    def store(
        self,
        *,
        user_id: str,
        session_id: str,
        text: str,
        kind: str = "message",
        language: str = DEFAULT_LANGUAGE,
        parent_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> SourceRecord:
        if not isinstance(text, str):
            text = str(text)
        raw = text.encode("utf-8")
        digest = hashlib.sha256(raw).hexdigest()
        source_id = f"src_{int(_now() * 1000)}_{digest[:12]}_{uuid.uuid4().hex[:8]}"
        detected_kind = _detect_exact_kind(text, kind)
        meta = dict(metadata or {})
        meta.update({
            "declared_kind": kind or "message",
            "detected_kind": detected_kind,
            "lossless_capture": True,
            "transform_status": "original_preserved_before_any_transform",
        })
        rec = SourceRecord(
            source_id=source_id,
            user_id=user_id or "anon",
            session_id=session_id or "default",
            text=text,
            kind=detected_kind,
            language=language or DEFAULT_LANGUAGE,
            sha256=digest,
            raw_sha256=digest,
            byte_len=len(raw),
            char_len=len(text),
            newline_count=text.count("\n"),
            endswith_newline=text.endswith("\n"),
            created_at=_now(),
            parent_id=parent_id,
            metadata=meta,
            sealed=True,
        )
        audit_payload = self._prepare_audit(rec, "store")
        rec.prev_audit_hash = str(audit_payload["prev_audit_hash"])
        rec.audit_hash = str(audit_payload["audit_hash"])
        payload = asdict(rec)
        path = self._record_path(rec.user_id, rec.session_id, source_id)
        raw_path = self._raw_path(rec.user_id, rec.session_id, source_id)
        if path.exists() or raw_path.exists():
            raise FileExistsError(f"source id collision or attempted overwrite: {source_id}")
        tmp_raw = raw_path.with_suffix(".utf8.tmp")
        tmp_json = path.with_suffix(".json.tmp")
        try:
            write_bytes_durable(tmp_raw, raw)
            write_text_durable(tmp_json, json.dumps(payload, ensure_ascii=False, indent=2))
            tmp_raw.replace(raw_path)
            tmp_json.replace(path)
            self._write_audit(rec, audit_payload)
        except Exception:
            for tmp_path in (tmp_raw, tmp_json):
                try:
                    if tmp_path.exists():
                        tmp_path.unlink()
                except Exception:
                    pass
            raise
        return rec

    def load(self, *, user_id: str, session_id: str, source_id: str) -> SourceRecord:
        user_id, session_id = user_id or "anon", session_id or "default"
        path = self._record_path(user_id, session_id, source_id)
        if not path.exists():
            raise FileNotFoundError(source_id)
        rec = self.load_file(path)
        if rec.user_id != user_id or rec.session_id != session_id:
            # Folder names no longer collide, so this means a record was copied into the wrong folder by hand.
            raise ValueError(f"verbatim source belongs to another user or session: {source_id}")
        return rec

    def load_file(self, path: Path) -> SourceRecord:
        """Load and check one saved message from its record file, wherever its folder is.

        Checks the text against its hash and against the raw-byte file beside it. Callers that walk the vault's
        folders (stones, the memory map) use this, because a folder name is a name, not the ids themselves.
        """
        path = Path(path)
        payload = json.loads(path.read_text(encoding="utf-8"))
        rec = SourceRecord(**payload)
        source_id = rec.source_id
        raw = rec.text.encode("utf-8")
        if _sha256_text(rec.text) != rec.sha256:
            raise ValueError(f"verbatim source JSON text hash mismatch: {source_id}")
        raw_path = path.with_suffix(".utf8")
        if rec.sealed and not raw_path.exists():
            raise ValueError(f"verbatim source raw-byte sidecar missing for sealed source: {source_id}")
        if raw_path.exists():
            sealed = raw_path.read_bytes()
            if hashlib.sha256(sealed).hexdigest() != (rec.raw_sha256 or rec.sha256):
                raise ValueError(f"verbatim source raw-byte hash mismatch: {source_id}")
            if sealed != raw:
                raise ValueError(f"verbatim source JSON/raw sidecar mismatch: {source_id}")
        return rec

    def list_session(self, *, user_id: str, session_id: str, limit: int = 50) -> List[Dict[str, Any]]:
        folder = self._session_dir(user_id or "anon", session_id or "default")
        rows: List[Dict[str, Any]] = []
        for path in sorted(folder.glob("src_*.json"), reverse=True):
            try:
                payload = json.loads(path.read_text(encoding="utf-8"))
                payload.pop("text", None)
                rows.append(payload)
            except Exception:
                continue
            if len(rows) >= limit:
                break
        return rows

    def verify_session_audit(self, *, user_id: str, session_id: str) -> Dict[str, Any]:
        audit = self._audit_path(user_id or "anon", session_id or "default")
        if not audit.exists():
            return {"ok": True, "entries": 0, "last_hash": "GENESIS", "warning": "no audit rows"}
        prev = "GENESIS"
        entries = 0
        source_ids: List[str] = []
        torn: List[int] = []
        # An unreadable row is a write cut short by a crash; it is skipped only when the rows around it still link
        # (Josie's decision 2026-11-30, item B). Any readable row that does not link or hash still fails.
        for lineno, payload in chain_rows(audit):
            if payload is None:
                torn.append(lineno)
                continue
            expected = self._audit_hash(payload)
            if payload.get("audit_hash") != expected:
                return {"ok": False, "line": lineno, "error": "audit hash mismatch"}
            if payload.get("prev_audit_hash") != prev:
                return {"ok": False, "line": lineno, "error": "audit chain break", "expected_prev": prev}
            src_id = str(payload.get("source_id") or "")
            try:
                rec = self.load(user_id=user_id, session_id=session_id, source_id=src_id)
            except Exception as exc:
                return {"ok": False, "line": lineno, "source_id": src_id, "error": f"source verification failed: {exc}"}
            if rec.audit_hash and rec.audit_hash != payload.get("audit_hash"):
                return {"ok": False, "line": lineno, "source_id": src_id, "error": "record audit hash mismatch"}
            prev = str(payload["audit_hash"])
            entries += 1
            source_ids.append(src_id)
        result: Dict[str, Any] = {"ok": True, "entries": entries, "last_hash": prev, "source_ids": source_ids}
        if torn:
            result["torn_rows"] = torn
            result["warning"] = torn_warning(torn)
        return result


@dataclass
class FriendProfile:
    friend_id: str = "friend"
    display_name: str = "Friend"
    role: List[str] = field(default_factory=lambda: ["ai_friend", "collaborator"])
    tone: List[str] = field(default_factory=lambda: ["warm", "direct", "practical"])
    cadence: List[str] = field(default_factory=lambda: ["plain", "low_fluff"])
    avoid: List[str] = field(default_factory=lambda: ["generic_assistant", "fake_memory"])
    boundaries: List[str] = field(default_factory=lambda: ["no_fake_done", "ask_when_needed"])
    principles: List[str] = field(default_factory=list)
    self_concept: str = ""
    mode_policy: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_payload(cls, payload: Optional[Dict[str, Any]]) -> "FriendProfile":
        payload = dict(payload or {})
        return cls(
            friend_id=_safe_slug(payload.get("friend_id") or payload.get("id") or "friend", "friend"),
            display_name=str(payload.get("display_name") or payload.get("name") or payload.get("friend_id") or "Friend")[:80],
            role=_string_list(payload.get("role") or ["ai_friend", "collaborator"]),
            tone=_string_list(payload.get("tone") or ["warm", "direct", "practical"]),
            cadence=_string_list(payload.get("cadence") or payload.get("cad") or ["plain", "low_fluff"]),
            avoid=_string_list(payload.get("avoid") or ["generic_assistant", "fake_memory"]),
            boundaries=_string_list(payload.get("boundaries") or payload.get("bound") or ["no_fake_done", "ask_when_needed"]),
            principles=_string_list(payload.get("principles") or payload.get("law") or [], limit=16),
            self_concept=_clip(payload.get("self_concept") or payload.get("identity") or "", 480),
            mode_policy=dict(payload.get("mode_policy") or payload.get("modes") or {}),
        )

    def compact(self) -> Dict[str, Any]:
        return {
            "id": self.friend_id,
            "name": self.display_name,
            "role": self.role,
            "tone": self.tone,
            "cad": self.cadence,
            "avoid": self.avoid,
            "bound": self.boundaries,
            "law": self.principles,
            "identity": self.self_concept,
            "modes": self.mode_policy,
        }


@dataclass
class UserPrimer:
    user_id: str = "anon"
    rules: List[str] = field(default_factory=lambda: ["direct", "warm", "no_fluff"])
    workflow: List[str] = field(default_factory=lambda: ["preserve_exact_text", "show_done_not_vibes"])
    accessibility: List[str] = field(default_factory=list)
    language: str = DEFAULT_LANGUAGE

    @classmethod
    def from_payload(cls, user_id: str, payload: Optional[Dict[str, Any]]) -> "UserPrimer":
        payload = dict(payload or {})
        return cls(
            user_id=user_id or str(payload.get("user_id") or "anon"),
            rules=_string_list(payload.get("rules") or payload.get("roe") or ["direct", "warm", "no_fluff"]),
            workflow=_string_list(payload.get("workflow") or ["preserve_exact_text", "show_done_not_vibes"]),
            accessibility=_string_list(payload.get("accessibility") or payload.get("acc") or []),
            language=str(payload.get("language") or payload.get("lang") or DEFAULT_LANGUAGE)[:32],
        )

    def compact(self) -> Dict[str, Any]:
        return {"id": self.user_id, "roe": self.rules, "wf": self.workflow, "acc": self.accessibility}


@dataclass
class ProviderProfile:
    provider: str = "generic"
    model: str = "unknown"
    fixes: List[str] = field(default_factory=lambda: ["trim_boilerplate", "anti_syc", "no_fake_memory"])

    @classmethod
    def from_payload(cls, payload: Optional[Dict[str, Any]]) -> "ProviderProfile":
        payload = dict(payload or {})
        provider = str(payload.get("provider") or payload.get("name") or payload.get("p") or "generic").lower()[:60]
        model = str(payload.get("model") or "unknown")[:120]
        default = _PROVIDER_FIXES.get(provider, ["trim_boilerplate", "anti_syc", "no_fake_memory"])
        return cls(provider=provider, model=model, fixes=_string_list(payload.get("fixes") or payload.get("fix") or default, limit=16))

    def compact(self) -> Dict[str, Any]:
        return {"p": self.provider, "model": self.model, "fix": self.fixes}


@dataclass
class MemoryRef:
    id: str
    kind: str
    text: str
    importance: int = 5
    source: str = "memory"
    # Why this memory came back, in plain words. Emitted only when present, so packets that carry no
    # explanation (everything before stepping stones) are byte-for-byte what they were.
    why: str = ""
    indirect: bool = False

    def compact(self) -> Dict[str, Any]:
        packed = {
            "id": self.id,
            "k": self.kind,
            "imp": self.importance,
            "src": self.source,
            "txt": _clip(self.text, MAX_MEMORY_SUMMARY_CHARS),
        }
        if self.why:
            packed["why"] = _clip(self.why, MAX_MEMORY_WHY_CHARS)
        return packed


@dataclass
class FCP1Packet:
    language: str
    user: UserPrimer
    friend: FriendProfile
    provider: ProviderProfile
    task: Dict[str, Any]
    project: Dict[str, Any]
    safety: List[str]
    output: Dict[str, Any]
    source: SourceRecord
    memories: List[MemoryRef] = field(default_factory=list)
    alex_packet: Optional[Dict[str, Any]] = None
    jeremy_whisper: str = ""
    guidance: List[Dict[str, Any]] = field(default_factory=list)
    vessel_context: Dict[str, Any] = field(default_factory=dict)
    conversation: List[Dict[str, str]] = field(default_factory=list)
    work_notes: Dict[str, Any] = field(default_factory=dict)
    cartridge: Dict[str, Any] = field(default_factory=dict)
    created_at: float = field(default_factory=_now)

    def canonical(self, *, include_source_text: bool = False) -> Dict[str, Any]:
        exact_required = self.source.kind in _EXACT_TEXT_KINDS or self.source.kind != "message"
        msg_block: Dict[str, Any] = {
            "ref": self.source.ref(),
            "lossless": True,
            "verbatim_required": exact_required,
            "text_status": "included" if include_source_text else "omitted_ref_only",
        }
        if include_source_text:
            msg_block["text"] = self.source.text
        else:
            msg_block["preview"] = _clip(self.source.text.replace("\n", "\\n").strip(), 180)
            msg_block["note"] = "Original text is sealed in VerbatimVault; restore by msg.ref.id and verify sha256 before quoting."
        source_policy = {
            "immutable": True,
            "quote_policy": "quote_only_after_restoring_msg_ref",
            "derived_ok": True,
            "derived_must_not_replace_original": True,
            "integrity": self.source.integrity(),
        }
        packet = {
            "v": FCP_VERSION,
            "lang": self.language,
            "u": self.user.compact(),
            "f": self.friend.compact(),
            "m": [m.compact() for m in self.memories],
            "proj": self.project,
            "task": self.task,
            "safe": self.safety,
            "out": self.output,
            "norm": self.provider.compact(),
            "alex": self._compact_alex(),
            "jeremy": self._compact_jeremy(),
            "guide": self.guidance,
            "vessel": self.vessel_context,
            "history": self.conversation,
            "msg": msg_block,
            "source_policy": source_policy,
            "ts": self.created_at,
        }
        # Present only when the user has saved project notes, so packets for
        # users without notes are byte-for-byte what they were before.
        if self.work_notes:
            packet["notes"] = self.work_notes
        # Present only when the friend is an authored cartridge, for the same reason.
        if self.cartridge:
            packet["cartridge"] = self.cartridge
        return packet

    def as_compact_text(self, *, include_source_text: bool = True) -> str:
        data = self.canonical(include_source_text=include_source_text)
        source = data["msg"]
        def j(value: Any) -> str:
            return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
        lines = ["@FCP1"]
        lines.append(f"lang={data['lang']}")
        lines.append(f"u={j(data['u'])}")
        lines.append(f"f={j(data['f'])}")
        if data.get("cartridge"):
            lines.append(f"cartridge={j(data['cartridge'])}")
        if data["m"]:
            lines.append(f"m={j(data['m'])}")
        lines.append(f"proj={j(data['proj'])}")
        lines.append(f"task={j(data['task'])}")
        lines.append(f"safe={j(data['safe'])}")
        lines.append(f"out={j(data['out'])}")
        lines.append(f"norm={j(data['norm'])}")
        if data.get("alex"):
            lines.append(f"alex={j(data['alex'])}")
        if data.get("jeremy"):
            lines.append(f"jeremy={j(data['jeremy'])}")
        if data.get("guide"):
            lines.append(f"guide={j(data['guide'])}")
        if data.get("vessel"):
            lines.append(f"vessel={j(data['vessel'])}")
        if data.get("history"):
            lines.append(f"history={j(data['history'])}")
        if data.get("notes"):
            lines.append(f"notes={j(data['notes'])}")
        lines.append(f"msg_ref={j(source['ref'])};lossless=true;kind={self.source.kind}")
        lines.append(f"source_policy={j(data['source_policy'])}")
        if include_source_text and "text" in source:
            lines.append("msg<<FCP1_VERBATIM")
            lines.append(source["text"])
            lines.append("FCP1_VERBATIM")
        elif "text_b64" in source:
            lines.append(f"msg_b64={source['text_b64']}")
        return "\n".join(lines)

    def as_json(self, *, include_source_text: bool = True) -> str:
        return json.dumps(self.canonical(include_source_text=include_source_text), ensure_ascii=False, separators=(",", ":"))

    def _compact_alex(self) -> Dict[str, Any]:
        if not self.alex_packet:
            return {}
        keys = [
            "alex_state", "user_battery", "tone_guidance", "pace_guidance",
            "intervention_style", "care_priority", "fragility_level", "do_not_touch",
            "response_guidelines", "anchor_message", "analysis_source",
            "private_memory_context_withheld", "emotional_coordination",
            "system_alex_guidance", "care_routine", "alex_signals_suppressed", "peq_reading",
        ]
        return {k: self.alex_packet.get(k) for k in keys if k in self.alex_packet}

    def _compact_jeremy(self) -> Dict[str, Any]:
        if not self.jeremy_whisper:
            return {}
        return {"whisper": _clip(self.jeremy_whisper, 260)}


class PubPartnerSpine:
    """Builds friend-preserving context packets and wires Alex/Jeremy state."""

    def __init__(
        self,
        data_dir: Path,
        *,
        alex_bridge: Optional[AlexJeremyBridge] = None,
        cricket_keeper: Optional[CricketKeeper] = None,
        vessel_runtime: Optional[PubPartnerVesselRuntime] = None,
        scoped_memory: bool = False,
        companion_advisory_enabled: bool = True,
        docking_node: Any = None,
        eq_observation_enabled: bool = True,
        stones_enabled: bool = True,
    ) -> None:
        self.data_dir = Path(data_dir)
        # Move any memory file still under an old, collision-prone name to its new name before anything reads or
        # writes (pubpartner_names). Only files whose contents prove whose they are are moved; nothing is deleted.
        self.name_migration = migrate_legacy_names(self.data_dir)
        self.vault = VerbatimVault(self.data_dir)
        self.alex_bridge = alex_bridge
        self.cricket_keeper = cricket_keeper
        self.vessel_runtime = vessel_runtime
        if hasattr(alex_bridge, "withdrawn_sources") and hasattr(getattr(vessel_runtime, "memory", None), "withdrawn_sources"):
            alex_bridge.withdrawn_sources = vessel_runtime.memory.withdrawn_sources
        self.scoped_memory = scoped_memory
        self.companion_advisory_enabled = companion_advisory_enabled
        if docking_node is not None and docking_node.identity.role != "resident":
            raise ValueError("PubCast Base requires a resident docking node")
        self.docking_node = docking_node
        self.session_dir = self.data_dir / "pubpartner" / "sessions"
        self.session_dir.mkdir(parents=True, exist_ok=True)
        self.provider_dispatcher = PubPartnerProviderDispatcher()
        # The user's AI choice and switching after a usage limit (modules/ai_choice.py). The host
        # turns it on; left as None, every turn dispatches exactly as before.
        self.ai_choice = None
        self.blackbox_witness = None
        self.voice_restorer = AlexPersonalizationEngine()
        # Puts an outside AI's reply into Alex's own voice with the local model (pubpartner_rephrase.py).
        self.voice_rewriter = AlexRephrasingEngine(local_model_generator())
        self.profiles = PubPartnerProfileStore(self.data_dir)
        self.guidance_store = PubPartnerGuidanceStore(self.data_dir)
        self.token_counter = PubPartnerTokenCounter()
        self.receipts = PubPartnerReceiptStore(self.data_dir)
        self.blackbox_light = PubPartnerBlackboxLight(self.data_dir)
        self.relationship = RelationshipEngine(self.data_dir)
        self.knowledge = PubPartnerKnowledgeBroker()
        self.meaning_resolver = ContextualMeaningResolver()
        # User-owned project notes: shared by every friend and model the user
        # talks to, never stored inside a character cartridge or vessel.
        self.work_notes = WorkNotesStore(self.data_dir)
        # Authored cartridge characters: identity, voice and appearance read fresh each turn.
        self.cartridges = CartridgeContextBridge(self.data_dir)
        # Stepping stones: sentence-sized memories recalled by overlap (modules/pubpartner_stones.py). Derived from
        # the verbatim vault and rebuildable from it; private-audience messages only. Off switch: stones_enabled=False.
        # PUBPARTNER_STONES=off (or 0, false, no) turns them off for the whole app without editing code.
        self.stones_enabled = bool(stones_enabled) and os.environ.get("PUBPARTNER_STONES", "").strip().lower() not in {"0", "off", "false", "no"}
        self.stones = StoneLibrary(self.data_dir)
        # Shared EQ observation layer, SHADOW mode: observes and records numbers per person,
        # never changes a reply. See modules/eq_observation/layer.py.
        if ObservationLayer is None:
            self.eq_observation = None
            self.eq_observation_status = "not_installed"
        elif eq_observation_enabled:
            self.eq_observation = ObservationLayer(self.data_dir)
            self.eq_observation_status = "shadow"
        else:
            self.eq_observation = None
            self.eq_observation_status = "switched_off"

    def _default_vessel_friend(self) -> Dict[str, Any]:
        """Combine the single authored Alex voice with her persistent vessel.

        User edits to the canonical friend profile survive sessions; the vessel
        contributes identity state. Explicit per-turn friend profiles still win.
        """
        vessel_friend = self.vessel_runtime.friend_profile()
        if vessel_friend.get("friend_id") != "alex":
            return vessel_friend
        authored = self.profiles.load_profile("friend", "alex", fallback_id="alex")
        merged = {**authored, **vessel_friend}
        for key in ("role", "tone", "cadence", "avoid", "boundaries", "principles"):
            merged[key] = list(dict.fromkeys(
                [*authored.get(key, []), *vessel_friend.get(key, [])]
            ))
        merged["mode_policy"] = {
            **authored.get("mode_policy", {}), **vessel_friend.get("mode_policy", {})
        }
        return merged

    # ═══ DECISION POINT: DECISION-2026-12-01-NOV22-MEMORY ═════════════════════
    # Search for that ID to find every place this choice touches.
    # Full record: handoffs/decisions/DECISION_2026-12-01_VDI_CHAT_AND_NOV22_MEMORY.md
    #
    # Her words (2026-12-01): "Just make sure within the program to make special
    # note of this particular moment and this decision, so we can explore other
    # avenues if there are other problems, because it'll come back to this choice."
    #
    # Choice: this method is the ONE path for a cartridge's memories. The
    # separate "PubPartner Nov 22 commits" memory path (PARTS item 23: Beyond-
    # October 6cba39b and 7fd1fea, rebuilt on pre-dec as 04c8774) was NOT
    # installed. It stays archived in Parts-Live-Archive under
    # pubpartner/from-parts-assembly/patches/pubpartner-nov22-onto-eq/.
    #
    # Why: the parts list records both Nov 22 commits as already inside
    # December's `pubpartner` branch (da0f2a9), which main-assembly used as its
    # base (be3f305). A second path would be a second place able to hand a
    # cartridge's memories to the wrong person, and the memory work since
    # (data-folder lock, torn-row repair, per-user folders, stepping stones)
    # sits on this path. NOT verified line by line: the two Nov 22 commits are
    # not in this clone.
    #
    # If cartridge memories go missing, show up in two places, or reach anyone
    # but the creator: start here, then read the record for the other option
    # (install the Nov 22 path beside or instead of this one) and its cost.
    # This block is comments only. It changes no behavior.
    # ══════════════════════════════════════════════════════════════════════════
    def _owned_cartridge_memories(
        self, *, user_id: str, friend_id: str, message: str,
        limit: int, private: bool,
    ) -> tuple[List[MemoryRef], Dict[str, Any]]:
        """Reuse an existing cartridge's ranked memories, never a second store.

        The published cartridge studio records a creator ID. Do not surface its
        personal memories to other users or shared PubCast rooms. The profile
        is a discovery pointer, not authorization.
        """
        if not private or limit < 1:
            return [], {"status": "skipped", "reason": "not_private_or_no_memory_budget"}
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{1,47}", friend_id):
            return [], {"status": "skipped", "reason": "not_a_cartridge_id"}
        saved = self.profiles.load_profile("friend", friend_id, fallback_id="friend")
        cartridge_metadata = saved.get("cartridge") if isinstance(saved, dict) else None
        if not isinstance(cartridge_metadata, dict) or saved.get("id") != friend_id:
            return [], {"status": "skipped", "reason": "not_a_cartridge"}
        if str(cartridge_metadata.get("created_by") or "") != str(user_id):
            return [], {"status": "skipped", "reason": "different_owner"}
        folder = self.data_dir / "pubpartner" / "cartridges" / friend_id
        if folder.is_symlink() or not (folder / "character.yaml").is_file():
            return [], {"status": "skipped", "reason": "cartridge_unavailable"}
        try:
            import yaml
            from pubpartner.cartridge import load_cartridge

            # The friend profile can be edited independently of the cartridge.
            # Confirm the creator recorded at creation before opening memory.
            appearance_path = folder / "appearance.yaml"
            if appearance_path.is_symlink() or not appearance_path.is_file():
                return [], {"status": "skipped", "reason": "owner_unverified"}
            appearance = yaml.safe_load(appearance_path.read_text(encoding="utf-8"))
            if not user_id or not isinstance(appearance, dict) or appearance.get("created_by") != user_id:
                return [], {"status": "skipped", "reason": "owner_unverified"}
            with load_cartridge(folder) as loaded:
                scored = loaded.memory.query(message, top_k=limit)
            rows = [
                MemoryRef(
                    id=f"cartridge:{friend_id}:{item.memory.id}",
                    kind=item.memory.memory_type,
                    text=item.memory.text,
                    importance=max(1, min(10, round(item.memory.importance * 10))),
                    source="cartridge_memory",
                )
                for item in scored
            ]
            return rows, {"status": "ok", "count": len(rows)}
        except Exception as exc:
            # Missing/corrupted cartridge memory never destroys an otherwise
            # valid conversation. Report failure rather than fabricate recall.
            return [], {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[:200]}

    def set_byok_manager(self, manager: Any) -> None:
        """Attach the encrypted BYOK store after the main app boots it.

        PubPartner is initialized before the legacy BYOK subsystem in the boot
        order, so this explicit late-binding seam keeps startup dependency-safe.
        """
        self.knowledge.set_byok_manager(manager)
        self.provider_dispatcher.set_byok_manager(manager)

    def _session_path(self, user_id: str, session_id: str) -> Path:
        """``sessions/<user>/<session>.json``. One folder per user, names that never collide (pubpartner_names)."""
        return self.session_dir / id_stem(user_id or "anon") / f"{id_stem(session_id or 'default', 'default')}.json"

    def _turns_path(self, user_id: str, session_id: str) -> Path:
        """``sessions/<user>/<session>_turns.jsonl``, beside the session's state file."""
        return self.session_dir / id_stem(user_id or "anon") / f"{id_stem(session_id or 'default', 'default')}_turns.jsonl"

    def _read_session_state(self, user_id: str, session_id: str) -> Dict[str, Any]:
        """Load saved PubPartner session defaults, if present.

        This is intentionally forgiving: a missing or unreadable session file must
        not block a turn. The turn can still run with explicit/default settings.
        """
        path = self._session_path(user_id or "anon", session_id or "default")
        if not path.exists():
            return {}
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(payload, dict):
                return {}
            if payload.get("user_id") != user_id or payload.get("session_id") != session_id:
                return {}
            # Legacy whispers contain an inseparable mixture of room and diary terms.
            packet = payload.get("alex_bridge")
            if not isinstance(packet, dict) or packet.get("thread_policy") != "coordination_only":
                if isinstance(packet, dict):
                    packet["active_threads"] = []
                payload["jeremy_whisper"] = ""
            return payload
        except Exception:
            return {}

    def _turn_whisper(self, packet, user_id, session_id):
        if not packet or packet.get("analysis_error"):
            return ""
        render = getattr(self.alex_bridge, "whisper_for_packet", None)
        if callable(render):
            return render(packet)
        return self.alex_bridge.jeremy_whisper(user_id=user_id, session_id=session_id)

    async def create_session(
        self,
        *,
        user_id: str,
        session_id: Optional[str] = None,
        project_id: str = "default",
        room_id: str = "pubpartner",
        friend: Optional[Dict[str, Any]] = None,
        user_primer: Optional[Dict[str, Any]] = None,
        provider: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        user_id = user_id or "anon"
        session_id = session_id or f"pp_{int(_now() * 1000)}_{uuid.uuid4().hex[:6]}"
        if friend is None and self.vessel_runtime is not None:
            friend = self._default_vessel_friend()
            self.vessel_runtime.ensure_relationship(user_id=user_id)
        friend = self.profiles.resolve_friend(friend)
        if self.vessel_runtime is not None and str(friend.get("friend_id") or friend.get("id")) == "alex" and not (friend.get("self_concept") or friend.get("identity")):
            friend = {**friend, "self_concept": self.vessel_runtime.friend_profile().get("self_concept", "")}
        user_primer = self.profiles.resolve_user(user_id, user_primer)
        provider = self.profiles.resolve_provider(provider)
        profile = FriendProfile.from_payload(friend)
        primer = UserPrimer.from_payload(user_id, user_primer)
        provider_profile = ProviderProfile.from_payload(provider)
        alex_packet = None
        whisper = ""
        if self.alex_bridge is not None:
            alex_packet = self.alex_bridge.build_entry_packet(
                user_id=user_id,
                session_id=session_id,
                project_id=project_id,
                room_id=room_id,
                display_name=profile.display_name,
                metadata={"presence_mode": "pubpartner", "availability": "friend_layer"},
            )
            whisper = self._turn_whisper(alex_packet, user_id, session_id)
        state = {
            "session_id": session_id,
            "user_id": user_id,
            "project_id": project_id,
            "room_id": room_id,
            "friend": profile.compact(),
            "user": primer.compact(),
            "provider": provider_profile.compact(),
            # Keep non-secret connection details for resumed sessions. The FCP1
            # packet deliberately contains only the normalized provider name and
            # model, so it cannot reconstruct a local host or BYOK reference.
            "provider_runtime": {
                key: value for key, value in
                (provider.items() if isinstance(provider, dict) else [])
                if key in {"provider", "name", "model", "host", "base_url",
                           "credential_model_id", "require_api_key", "max_tokens"}
                and isinstance(value, (str, int, float, bool))
            },
            "alex_bridge": alex_packet,
            "jeremy_whisper": whisper,
            "created_at": _now(),
        }
        self._write_session_state(user_id, session_id, state)
        await self._jeremy_remember(
            self.memory_scope(user_id, profile.friend_id, project_id, room_id),
            f"PubPartner session {session_id} opened for user {user_id} project {project_id} room {room_id}.",
            memory_type="event",
            importance=4,
            tags=["pubpartner", "session", user_id, project_id],
            source="system",
        )
        return state

    async def build_turn_packet(
        self,
        *,
        user_id: str,
        session_id: str,
        message: str,
        project_id: str = "default",
        room_id: str = "pubpartner",
        friend: Optional[Dict[str, Any]] = None,
        user_primer: Optional[Dict[str, Any]] = None,
        provider: Optional[Dict[str, Any]] = None,
        task: Optional[Dict[str, Any]] = None,
        output: Optional[Dict[str, Any]] = None,
        safety: Optional[Sequence[str]] = None,
        content_kind: str = "message",
        language: str = DEFAULT_LANGUAGE,
        history: Optional[Sequence[Dict[str, Any]]] = None,
        max_memories: int = 6,
        prompt_mode: str = "auto",
        log_turn: bool = True,
        _companion_advisor: Optional[CompanionAdvisor] = None,
        behaviour: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        user_id = user_id or "anon"
        session_id = session_id or "default"
        session_state = self._read_session_state(user_id, session_id)
        if session_state:
            if project_id == "default":
                project_id = str(session_state.get("project_id") or project_id)
            if room_id == "pubpartner":
                room_id = str(session_state.get("room_id") or room_id)
            friend = friend if friend is not None else session_state.get("friend")
            user_primer = user_primer if user_primer is not None else session_state.get("user")
            provider = provider if provider is not None else session_state.get("provider")
        if friend is None and self.vessel_runtime is not None:
            friend = self._default_vessel_friend()
        friend = self.profiles.resolve_friend(friend)
        # An authored cartridge character: its YAML is the authority for who it is and how it
        # talks, read fresh so edits reach the next turn. Its memories are not read here;
        # _owned_cartridge_memories gives those to the creator only, further down.
        cartridge_context: Dict[str, Any] = {}
        cartridge_status: Dict[str, Any] = {"status": "not_cartridge", "in_context": False}
        try:
            found = self.cartridges.resolve(str(friend.get("friend_id") or friend.get("id") or ""))
            if found is not None:
                friend = self.cartridges.enrich_friend(friend, found)
                cartridge_context = found
                cartridge_status = {"status": "ok", "in_context": True, "id": found["id"]}
        except Exception as exc:
            # Keep the turn and its verbatim record, but say the character did not load
            # rather than talk as if it had.
            cartridge_status = {"status": "error", "in_context": False,
                                "error": f"{type(exc).__name__}: {exc}"[:240]}
            logging.getLogger(__name__).error("PubPartner cartridge context failed: %s", cartridge_status["error"])
        if self.vessel_runtime is not None and str(friend.get("friend_id") or friend.get("id")) == "alex" and not (friend.get("self_concept") or friend.get("identity")):
            friend = {**friend, "self_concept": self.vessel_runtime.friend_profile().get("self_concept", "")}
        user_primer = self.profiles.resolve_user(user_id, user_primer)
        provider = self.profiles.resolve_provider(provider)
        profile = FriendProfile.from_payload(friend)
        primer = UserPrimer.from_payload(user_id, user_primer)
        provider_profile = ProviderProfile.from_payload(provider)
        turn_audience = _turn_audience(task, room_id)
        # Scope is derived by the host. Old diary entries without provenance stay
        # readable by their owner but cannot be assigned to a friend by guessing.
        scope = self.memory_scope(user_id, profile.friend_id, project_id, room_id)
        if turn_audience != "private" and room_id in PRIVATE_ROOMS:
            scope = "aud_" + _sha256_text(json.dumps([scope, turn_audience]))[:48]
        diary_scope = _sha256_text(json.dumps(
            [user_id, profile.friend_id, project_id, room_id, turn_audience], ensure_ascii=False))
        if history is None and turn_audience == "private":
            history = self._saved_private_history(
                user_id=user_id, session_id=session_id, friend_id=profile.friend_id,
                project_id=project_id, room_id=room_id,
            )
        source = self.vault.store(
            user_id=user_id,
            session_id=session_id,
            text=message,
            kind=content_kind,
            language=language or primer.language,
            metadata={"project_id": project_id, "room_id": room_id, "friend_id": profile.friend_id,
                      "audience": turn_audience},
        )
        companion = None
        if self.companion_advisory_enabled:
            advisor = _companion_advisor if _companion_advisor is not None else CompanionAdvisor()
            companion = advisor.prepare(message, user_id=user_id, session_id=session_id,
                friend_id=profile.friend_id, project_id=project_id, room_id=room_id,
                audience=turn_audience, history=history or (), content_kind=source.kind)
        withdrawn = set()
        if hasattr(getattr(self.vessel_runtime, "memory", None), "withdrawn_sources"):
            withdrawn = self.vessel_runtime.memory.withdrawn_sources(user_id)
            if withdrawn and hasattr(self.alex_bridge, "withdraw_turns"):
                self.alex_bridge.withdraw_turns(user_id, withdrawn)
        vessel_context: Dict[str, Any] = {}
        vessel_event_id = ""
        if self.vessel_runtime is not None:
            vessel_friend_id = str(
                self.vessel_runtime.friend_profile().get("friend_id") or ""
            )
            if profile.friend_id == vessel_friend_id:
                budget_profile = "generous"
                compiled = self.vessel_runtime.compile_turn(
                    user_id=user_id,
                    message=message,
                    session_id=session_id,
                    room_id=room_id,
                    project_id=project_id,
                    budget_profile=budget_profile,
                    audience=turn_audience,
                )
                vessel_context = compiled.to_dict()
                # Conversation capture belongs to VerbatimVault. Admission to
                # durable vessel memory happens only after explicit lessons are
                # detected below; an ordinary turn is not automatically a memory.

        # Jeremy receives a memory pointer, not a lossy rewrite of the user text.
        jeremy_problems: List[str] = []
        await self._jeremy_remember(
            scope,
            f"Exact user turn preserved as {source.source_id} sha256={source.sha256} kind={source.kind}: {_clip(message, 500)}",
            memory_type="event" if source.kind == "message" else "instruction",
            importance=7 if source.kind in _EXACT_TEXT_KINDS else 5,
            tags=["pubpartner", "verbatim", source.kind, user_id, project_id],
            source="conversation",
            problems=jeremy_problems,
        )

        memories = await self._jeremy_memories(
            scope,
            message, history or [], max_memories=max_memories, problems=jeremy_problems,
            exclude_source_ids=(source.source_id, *withdrawn),
        )
        memories, stones_status = self._stone_turn(
            user_id=user_id, friend_id=profile.friend_id, source=source, message=message,
            project_id=project_id, room_id=room_id, audience=turn_audience, history=history or [],
            max_memories=max_memories, jeremy_refs=memories, withdrawn=withdrawn,
        )
        alex_packet = None
        whisper = ""
        if self.alex_bridge is not None:
            try:
                alex_packet = await self.alex_bridge.process_user_turn(
                    user_id=user_id,
                    session_id=session_id,
                    text=message,
                    project_id=project_id,
                    room_id=room_id,
                    metadata={"source_id": source.source_id, "content_kind": source.kind,
                              "recall_scope": diary_scope},
                )
            except Exception as exc:
                # Preserve the turn without borrowing a prior room's response policy
                # or copying exception text (which can contain private input).
                alex_packet = {"analysis_source": "analysis_unavailable",
                               "analysis_error": type(exc).__name__}
            whisper = self._turn_whisper(alex_packet, user_id, session_id)

            # Alex's own remembered content reaches the model only on the user's private
            # audience (same rule as guidance below), selected by relevance to this message.
            if turn_audience == "private" and max_memories > 0 and hasattr(self.alex_bridge, "recalled_for_speaker"):
                try:
                    have = {m.text for m in memories}
                    for row in self.alex_bridge.recalled_for_speaker(
                            user_id=user_id, query=message, limit=min(3, max_memories), recall_scope=diary_scope):
                        if row["text"] in have:
                            continue
                        have.add(row["text"])
                        memories.append(MemoryRef(
                            id=f"alex:{row['id']}", kind=row["kind"], text=row["text"],
                            importance=6, source="alex_memory"))
                except Exception:
                    pass  # recall is an enrichment; it must never break the turn

        # PEQ's reading of this very line reaches Alex as quiet context (owner, 2026-12-02: "that's how
        # Alex was supposed to work the entire friggin' time"). Private turns only, like the EQ shadow
        # below; never in care mode, where the line Alex sees is masked. modules/peq_live_reading.py.
        if (turn_audience == "private" and len(message) <= 4000
                and (alex_packet or {}).get("alex_signals_suppressed") != "care_mode_masked_input"):
            try:
                from .peq_live_reading import read_line as _peq_read_line
                peq_reading = _peq_read_line(data_dir=self.data_dir, subject_id=user_id, text=message,
                                             history=history or [])
                if peq_reading:
                    alex_packet = {**(alex_packet or {}), "peq_reading": peq_reading}
            except Exception:
                logging.getLogger(__name__).exception("PEQ live reading failed; Alex answers without it")


        # User-owned guidance is private relationship material. Reuse the same
        # audience boundary already applied to Vessel and Relationship Engine:
        # shared studio rooms must not receive someone's private preferences.
        guidance = (
            self.guidance_store.compact(
                user_id=user_id,
                friend_id=profile.friend_id,
                project_id=project_id or "default",
                task=task or {},
                limit=8,
            ) if turn_audience == "private" else []
        )
        relationship_guidance = (
            self.relationship.compact(
                user_id=user_id,
                friend_id=profile.friend_id,
                project_id=project_id or "*",
                session_id=session_id or "*",
                query=message,
                limit=8,
            )
            if turn_audience == "private"
            else []
        )
        if relationship_guidance and hasattr(getattr(self.vessel_runtime, "memory", None), "inactive_lessons"):
            inactive = self.vessel_runtime.memory.inactive_lessons(user_id)
            relationship_guidance = [g for g in relationship_guidance if g.get("id") not in inactive]
        # Relationship lessons are user-owned guidance derived from explicit
        # encounters. Keep their provenance visible in FCP1 rather than silently
        # blending them into generic profile text.
        guidance = resolve_for_turn(relationship_guidance, guidance, message=message)[:16]
        if companion:
            guidance = [*guidance, *companion["guidance"][:6]]
        docked_recall = handover = None
        node = self.docking_node
        if node is not None and node.owner_id == user_id and turn_audience == "private":
            handover = await asyncio.to_thread(horizon_handover.automatic, self, node, user_id)
            try:
                docked_recall = self.docking_node.recall(owner_id=user_id,
                    friend_id=profile.friend_id, query=message)
            except Exception as exc:
                docked_recall = {"items": [], "complete": False, "error": type(exc).__name__}
            memories.extend(MemoryRef(id="dock:" + row["id"], kind=row["kind"],
                text=row["text"], importance=5, source="horizon_base_dock")
                for row in docked_recall["items"])
        consultation = None
        if (turn_audience == "private" and profile.friend_id == "alex"
                and alex_packet and not any(alex_packet.get(k) for k in (
                    "analysis_error", "shared_persistence_withheld", "alex_signals_suppressed"))
                and (task or {}).get("mode") != "provider_diagnostic"):
            from .partner_delegation import consult, requested_topic
            topic = requested_topic(message, source.kind)
            if topic:
                consultation = await asyncio.to_thread(consult, self.data_dir, topic)
                # Owner-authored rules stay in the local result, outside the provider prompt.
                guidance.append({"source": "jeremy_protocol", "text":
                    "PubPartner displays the resident rule check separately. Do not guess policy or claim an action."})
        work_notes_block: Dict[str, Any] = {}
        work_notes_status: Dict[str, Any] = {"status": "not_private", "in_context": 0}
        if turn_audience == "private":
            try:
                saved_notes = self.work_notes.context_for_model(
                    user_id=user_id, project_id=project_id or "default")
                work_notes_status = {"status": "ok", "in_context": len(saved_notes["notes"]),
                                     "saved_total": saved_notes["saved_total"],
                                     "not_shown": saved_notes["not_shown"]}
                if saved_notes["notes"]:
                    work_notes_block = {
                        "rule": ("Project notes the user saved. Quote them exactly. 'decided' is settled, "
                                 "'open' is unresolved, 'from: assistant' was said by a model, not the user. "
                                 "not_shown counts saved notes left out for length; never assume they say nothing."),
                        "project": project_id or "default",
                        "items": saved_notes["notes"],
                        "saved_total": saved_notes["saved_total"],
                        "not_shown": saved_notes["not_shown"],
                    }
            except Exception as exc:
                # Notes enrich a turn; a damaged notes file must never block one.
                work_notes_status = {"status": "unavailable", "in_context": 0,
                                     "error": f"{type(exc).__name__}: {exc}"[:240]}
        # Existing portable cartridges already have ranked SQLite memory. Reuse
        # it in hosted PubPartner for the cartridge's owner only; profile data
        # alone otherwise loses all portable memory at the hosted boundary.
        cartridge_memories, cartridge_recall = self._owned_cartridge_memories(
            user_id=user_id, friend_id=profile.friend_id, message=message,
            limit=min(3, max(0, max_memories)), private=turn_audience == "private",
        )
        if cartridge_memories:
            memories = [*cartridge_memories, *memories][:max_memories]
        # Only consider evidence still present after all private selection and budgets.
        if turn_audience == "private":
            choice = response_choice(guidance, memories, alex_packet)
            if choice:
                guidance.append(choice)
        prompt_policy = self.prompt_policy(source, prompt_mode=prompt_mode)
        personal_notes = []
        if source.kind == "message" and prompt_policy["include_source_text"]:
            from .twoi_wordnet import conversation_reference
            import asyncio as _lookup_tasks
            reference = await _lookup_tasks.to_thread(conversation_reference, message)
            if reference:
                guidance.append({"source": "twoi_wordnet", "kind": "reference", "text": reference})
            if turn_audience == "private":
                personal_notes = self.guidance_store.meanings(
                    user_id, profile.friend_id, project_id or "default", message)
                guidance.extend(personal_notes)
        # Reuse the authorized snapshot. Only pointers go to the shadow reader
        # and its log. A saved possibility cannot outrank the literal reading.
        meaning_block = self._resolve_meaning(
            message=message, source=source, history=history, task=task,
            relationship_guidance=relationship_guidance, personal_notes=personal_notes)
        packet = FCP1Packet(
            language=language or primer.language,
            user=primer,
            friend=profile,
            provider=provider_profile,
            task=self._task_block(task, source),
            project={"id": project_id or "default", "room": room_id or "pubpartner"},
            safety=list(safety or self._default_safety(source)),
            output=dict(output or {"fmt": "plain", "len": "useful", "lang": language or primer.language}),
            source=source,
            memories=memories,
            alex_packet=alex_packet,
            jeremy_whisper=whisper,
            guidance=guidance,
            vessel_context=vessel_context,
            conversation=[{"role": row["role"], "content": row["content"]} for row in (history or [])],
            work_notes=work_notes_block,
            cartridge=cartridge_context,
        )
        llm_prompt_text = packet.as_compact_text(include_source_text=prompt_policy["include_source_text"])
        llm_prompt_json = packet.as_json(include_source_text=prompt_policy["include_source_text"])
        turn_id = f"turn_{int(_now() * 1000)}_{uuid.uuid4().hex[:8]}"
        eq_observation: Optional[Dict[str, Any]] = None
        # Private turns only: a person writes differently on a shared stage, and their
        # personal baseline must describe how they write to their partner.
        if self.eq_observation is not None and source.kind == "message" and turn_audience == "private":
            try:
                reading = self.eq_observation.observe_turn(
                    user_id=user_id, session_id=session_id, turn_id=turn_id,
                    source_id=source.source_id, text=message, behaviour=behaviour)
                eq_observation = self.eq_observation.shadow_view(reading)
            except Exception as exc:
                # Observation enriches a turn; it must never block one.
                eq_observation = {"status": "unavailable", "influence": "none",
                                  "error": f"{type(exc).__name__}: {exc}"[:240]}
        result = {
            "ok": True,
            "turn_id": turn_id,
            "source": source.ref(),
            "verbatim_restores": True,
            "fcp1": packet.canonical(include_source_text=True),
            "fcp1_text": packet.as_compact_text(include_source_text=True),
            "fcp1_json": packet.as_json(include_source_text=True),
            "llm_prompt_text": llm_prompt_text,
            "llm_prompt_json": llm_prompt_json,
            "prompt_policy": prompt_policy,
            "token_estimate": self.token_counter.estimate(llm_prompt_text, provider=provider_profile.provider, model=provider_profile.model),
            "full_packet_token_estimate": self.token_counter.estimate(packet.as_compact_text(include_source_text=True), provider=provider_profile.provider, model=provider_profile.model),
            "token_comparison": self.token_counter.compare(llm_prompt_text, packet.as_compact_text(include_source_text=True), provider=provider_profile.provider, model=provider_profile.model),
            "guidance_count": len(guidance),
            "alex_bridge": alex_packet,
            "jeremy_whisper": whisper,
            "memory_count": len(memories),
            "cartridge_recall": cartridge_recall,
            "cartridge_context": cartridge_status,
            "vessel_context_hash": vessel_context.get("context_hash"),
            "vessel_claim_count": len(vessel_context.get("claims") or []),
            "vessel_event_count": len(vessel_context.get("events") or []),
            "vessel_recorded_event_id": vessel_event_id,
            "work_notes_context": work_notes_status,
            "jeremy_status": {"configured": self.cricket_keeper is not None, "problems": list(jeremy_problems)},
            "stones_status": stones_status,
            "meaning_state": meaning_block,
        }
        if consultation:
            result["protocol_consultation"] = consultation
        if eq_observation is not None:
            result["eq_observation"] = eq_observation
        if log_turn:
            if companion is not None:
                result["companion_advisory"] = companion
            self._append_turn(user_id, session_id, result)
        elif companion is not None:
            result["companion_advisory"] = companion
        if handover is not None:
            result["horizon_handover"] = {"before": handover}
        if docked_recall is not None:
            result["docking_recall"] = {"complete": docked_recall["complete"], "count": len(docked_recall["items"]),
                                         **({"error": docked_recall["error"]} if "error" in docked_recall else {})}
        return result

    @serialized_turn
    async def run_turn(
        self,
        *,
        user_id: str,
        session_id: str,
        message: str,
        project_id: str = "default",
        room_id: str = "pubpartner",
        friend: Optional[Dict[str, Any]] = None,
        user_primer: Optional[Dict[str, Any]] = None,
        provider: Optional[Dict[str, Any]] = None,
        task: Optional[Dict[str, Any]] = None,
        output: Optional[Dict[str, Any]] = None,
        safety: Optional[Sequence[str]] = None,
        content_kind: str = "message",
        language: str = DEFAULT_LANGUAGE,
        history: Optional[Sequence[Dict[str, Any]]] = None,
        max_memories: int = 6,
        prompt_mode: str = "auto",
        allow_fallback: bool = True,
        knowledge: Optional[Dict[str, Any]] = None,
        behaviour: Optional[Dict[str, Any]] = None,
        pin_provider: bool = False,
    ) -> Dict[str, Any]:
        """Build an FCP1 turn, dispatch it to a provider, then restore friend voice.

        This is the first real PubPartner live-loop vertebra. It still defaults
        to deterministic/local providers unless a caller supplies a live provider
        configuration. Missing live services are reported honestly and can fall
        back to the offline provider without pretending the requested provider ran.
        """
        companion_advisor = CompanionAdvisor() if self.companion_advisory_enabled else None
        turn = await self.build_turn_packet(
            user_id=user_id,
            session_id=session_id,
            message=message,
            project_id=project_id,
            room_id=room_id,
            friend=friend,
            user_primer=user_primer,
            provider=provider,
            task=task,
            output=output,
            safety=safety,
            content_kind=content_kind,
            language=language,
            history=history,
            max_memories=max_memories,
            prompt_mode=prompt_mode,
            log_turn=False,
            _companion_advisor=companion_advisor,
            behaviour=behaviour,
        )
        knowledge_task = dict(task or {})
        knowledge_task.setdefault("content_kind", content_kind)
        knowledge_result = await self.knowledge.query(
            user_id=user_id or "anon",
            message=message,
            config=knowledge,
            task=knowledge_task,
        )
        turn = self.knowledge.inject_reference(turn, knowledge_result)
        if self.blackbox_witness is not None:
            turn['blackbox_started'] = bool(self.blackbox_witness.record_event(
                'partner.turn_started', source='pubpartner', actor=user_id,
                data={'turn_id':turn.get('turn_id'), 'session_id':session_id,
                      'room_id':room_id, 'message':message,
                      'coordination':{'sender':'jeremy',
                          'recipient':(turn.get('fcp1') or {}).get('f', {}).get('id'),
                          'text':turn.get('jeremy_whisper', '')}}))
        # A resumed session must use its saved non-secret provider connection,
        # not silently fall back to localhost/default just because this turn
        # omitted the provider object. Explicit per-turn configuration wins.
        dispatch_config = provider
        if dispatch_config is None:
            saved = self._read_session_state(user_id or "anon", session_id or "default")
            dispatch_config = saved.get("provider_runtime") or saved.get("provider")
        if isinstance(dispatch_config, str):
            dispatch_config = self.profiles.resolve_provider(dispatch_config)
        if not isinstance(dispatch_config, dict):
            dispatch_config = {}
        failure_stage = 'identity_checkpoint'
        try:
            # Receipt chain is durable per user/session and survives host restarts.
            # Counting completed live dispatches, not packet-preview requests, keeps
            # response 1, 4, 7... stable even when preview endpoints are called.
            receipt_state = self.receipts.verify(user_id=user_id or "anon", session_id=session_id or "default")
            if not receipt_state.get("ok"):
                raise ValueError("Cannot establish identity checkpoint sequence: receipt chain invalid")
            response_number = int(receipt_state["entries"]) + 1
            turn["identity_checkpoint"] = await identity_checkpoint(turn, response_number)
            failure_stage = 'provider_dispatch'
            provider_switch: Optional[Dict[str, Any]] = None
            # A provider diagnostic tests exactly the AI asked for, so it never switches.
            if self.ai_choice is not None and not pin_provider and (task or {}).get("mode") != "provider_diagnostic":
                provider_result, provider_switch = await self.ai_choice.dispatch(
                    user_id or "anon", turn, dispatch_config, self.provider_dispatcher)
            else:
                provider_result = await self.provider_dispatcher.dispatch(turn, dispatch_config)
            provider_fallback: Optional[Dict[str, Any]] = None
            if allow_fallback and not provider_result.ok and provider_result.provider not in {"offline", "mock"}:
                provider_fallback = provider_result.as_dict()
                fallback_config = dict(dispatch_config)
                fallback_config["provider"] = "offline"
                provider_result = await self.provider_dispatcher.dispatch(turn, fallback_config)
                provider_result.warnings.append("fell back to offline provider after requested provider was unavailable")
        except (asyncio.CancelledError, Exception) as exc:
            if self.blackbox_witness is not None:
                try:
                    self.blackbox_witness.record_event('partner.turn_failed', source='pubpartner', actor=user_id,
                        data={'turn_id':turn.get('turn_id'), 'session_id':session_id, 'room_id':room_id,
                              'state':'interrupted' if isinstance(exc, asyncio.CancelledError) else 'failed',
                              'stage':failure_stage, 'error_type':type(exc).__name__})
                except Exception:
                    logging.getLogger(__name__).exception('Unable to witness failed PubPartner dispatch')
            raise

        source_policy = ((turn.get("fcp1") or {}).get("source_policy") or {})
        friend_block = ((turn.get("fcp1") or {}).get("f") or {})
        provider_block = ((turn.get("fcp1") or {}).get("norm") or {})
        voice_args: Dict[str, Any] = dict(
            friend=friend_block,
            provider=provider_block,
            source_policy=source_policy,
            provider_result=provider_result.as_dict(),
            current_message=message,
            alex_packet=turn.get("alex_bridge") or {},
            guidance=((turn.get("fcp1") or {}).get("guide") or []),
        )
        if self._wants_alex_rewrite(friend_block, provider_result):
            voice = await self.voice_rewriter.arestore(
                provider_result.raw_response,
                voice_prompt=self._alex_voice_prompt(turn),
                user_name=str(((turn.get("fcp1") or {}).get("u") or {}).get("name") or ""),
                **{**voice_args, "source_policy": self._rewrite_policy(source_policy, provider_result.raw_response)})
        else:
            voice = self.voice_restorer.restore(provider_result.raw_response, **voice_args)
        live_result = dict(turn)
        receipt = self._live_receipt(
            turn,
            provider_result.as_dict(),
            voice.as_dict(),
            provider_fallback,
            knowledge_result.as_dict(),
        )
        if companion_advisor is not None:
            review = companion_advisor.review(message, voice.friend_response, content_kind=str((turn.get("source") or {}).get("kind") or content_kind))
            receipt["companion_review"] = review
            live_result["companion_review"] = review
        if self.eq_observation is not None and turn.get("eq_observation") and isinstance(voice.friend_response, str):
            # Perception reader, SHADOW: how the reply is likely to come across, recorded for scoring.
            try:
                live_result["eq_perception"] = self.eq_observation.perceive_reply(
                    user_id=user_id or "anon", turn_id=str(turn.get("turn_id") or ""),
                    reply=voice.friend_response, user_message=message)
            except Exception as exc:
                live_result["eq_perception"] = {"status": "unavailable", "influence": "none",
                                                "error": f"{type(exc).__name__}: {exc}"[:240]}
        receipt["identity_checkpoint"] = turn["identity_checkpoint"]
        # From here the provider reply exists and has been paid for. A failed write below
        # is reported in save_errors; it must never throw the reply away.
        save_errors: List[Dict[str, str]] = []
        for problem in (turn.get("jeremy_status") or {}).get("problems") or []:
            save_errors.append({"stage": "jeremy", "error": str(problem)[:300]})
        try:
            receipt_chain_row = self.receipts.append(user_id=user_id or "anon", session_id=session_id or "default", receipt=receipt)
            receipt_chain = {"ok": True, "receipt_chain_hash": receipt_chain_row.get("receipt_chain_hash"), "prev_receipt_hash": receipt_chain_row.get("prev_receipt_hash")}
        except Exception as exc:
            _record_save_error(save_errors, "receipt", exc)
            receipt_chain = {"ok": False, "error": f"{type(exc).__name__}: {exc}"[:300]}
        live_result.update({
            "live_loop": True,
            "provider_result": provider_result.as_dict(),
            "provider_fallback": provider_fallback,
            # Set when the chosen AI hit a limit (or had no key, no internet, no answer) and another
            # AI answered, or none could. Its message is written for the person to read.
            "provider_switch": provider_switch,
            "knowledge_result": knowledge_result.as_dict(),
            "raw_response": provider_result.raw_response,
            "friend_response": voice.friend_response,
            "voice_restoration": voice.as_dict(),
            "receipt": receipt,
            "receipt_chain": receipt_chain,
            "provenance": {
                "source_ref": turn["source"],
                "memory_count": turn.get("memory_count", 0),
                "vessel_context_hash": turn.get("vessel_context_hash"),
                "vessel_claim_count": turn.get("vessel_claim_count", 0),
                "vessel_event_count": turn.get("vessel_event_count", 0),
                "provider": provider_result.provider,
                "model": provider_result.model,
                "fallback_used": provider_fallback is not None,
                "knowledge_provider": knowledge_result.provider if knowledge_result.requested else None,
                "knowledge_mode": knowledge_result.mode,
                "knowledge_used": knowledge_result.used_in_prompt,
                "knowledge_privacy_scope": knowledge_result.privacy_scope,
                "prompt_policy": turn.get("prompt_policy"),
                "verbatim_restores": turn.get("verbatim_restores") is True,
            },
        })
        friend_id = str(friend_block.get("id") or friend_block.get("friend_id") or "friend")
        try:
            encounter = self.relationship.record_encounter(
                user_id=user_id or "anon",
                friend_id=friend_id,
                session_id=session_id or "default",
                project_id=project_id or "default",
                source_id=str((turn.get("source") or {}).get("id") or ""),
                source_sha256=str((turn.get("source") or {}).get("sha256") or ""),
                user_excerpt=message,
                raw_response=provider_result.raw_response,
                friend_response=voice.friend_response,
                provider=provider_result.provider,
                model=provider_result.model,
                receipt_id=str(receipt.get("receipt_id") or ""),
                guidance_count=int(turn.get("guidance_count") or 0),
                relationship_lesson_ids=[
                    str(row.get("id"))
                    for row in ((turn.get("fcp1") or {}).get("guide") or [])
                    if isinstance(row, dict) and row.get("source") == "relationship" and row.get("id")
                ],
                metadata={
                    "fallback_used": provider_fallback is not None,
                    "content_kind": content_kind,
                    "knowledge_provider": knowledge_result.provider if knowledge_result.requested else None,
                    "knowledge_mode": knowledge_result.mode,
                    "knowledge_used": knowledge_result.used_in_prompt,
                },
            )
        except Exception as exc:
            _record_save_error(save_errors, "relationship_encounter", exc)
            encounter = {}
        lesson_extraction_errors: List[Dict[str, str]] = []
        try:
            learned = self.relationship.extract_explicit_lessons(
                user_id=user_id or "anon",
                friend_id=friend_id,
                text=message,
                encounter_id=str(encounter.get("encounter_id") or ""),
                project_id=project_id or "*",
                session_id=session_id or "*",
            ) if str((turn.get("source") or {}).get("kind") or content_kind) == "message" else []
        except Exception as exc:
            # Admission is downstream of generation; retain the reply and the
            # archived source when learning fails, and report the failure.
            learned = []
            lesson_extraction_errors.append({"error": f"{type(exc).__name__}: {exc}"[:300]})
        vessel_learning: List[Dict[str, Any]] = []
        vessel_learning_errors: List[Dict[str, str]] = []
        if (
            self.vessel_runtime is not None
            and learned
            and friend_id == str(self.vessel_runtime.friend_profile().get("friend_id") or "")
        ):
            audience = ((turn.get("fcp1") or {}).get("vessel") or {}).get("audience", "private")
            try:
                event = self.vessel_runtime.record_user_turn(
                    user_id=user_id or "anon", message=message,
                    source_ref=str((turn.get("source") or {}).get("id") or ""),
                    source_hash=str((turn.get("source") or {}).get("sha256") or ""),
                    session_id=session_id or "default", room_id=room_id,
                    literalness="literal",
                    visibility="private_relationship" if audience == "private" else "room_scoped",
                )
                turn["vessel_recorded_event_id"] = event["event_id"]
                live_result["vessel_recorded_event_id"] = event["event_id"]
            except Exception as exc:
                vessel_learning_errors.append({"lesson_id": "", "error": f"{type(exc).__name__}: {exc}"[:300]})
            for lesson in learned if turn.get("vessel_recorded_event_id") else []:
                try:
                    vessel_learning.append(
                        self.vessel_runtime.ingest_explicit_lesson(
                            user_id=user_id or "anon",
                            event_id=str(turn["vessel_recorded_event_id"]),
                            lesson=lesson,
                        )
                    )
                except Exception as exc:
                    vessel_learning_errors.append(
                        {
                            "lesson_id": str(lesson.get("lesson_id") or ""),
                            "error": f"{type(exc).__name__}: {exc}"[:300],
                        }
                    )
        live_result["relationship"] = {
            "encounter_id": encounter.get("encounter_id"),
            "encounter_hash": encounter.get("encounter_hash"),
            "applied_lessons": [
                row for row in ((turn.get("fcp1") or {}).get("guide") or [])
                if isinstance(row, dict) and row.get("source") == "relationship"
            ],
            "learned_lessons": learned,
            "lesson_extraction_errors": lesson_extraction_errors,
            "learning_mode": "explicit_user_signals_only",
            "vessel_claims": vessel_learning,
            "vessel_sync_errors": vessel_learning_errors,
        }
        effective_project = (turn.get("fcp1") or {}).get("proj") or {}
        effective_room = str(effective_project.get("room") or room_id)
        if (self.docking_node is not None and self.docking_node.owner_id == user_id
                and _turn_audience(task, effective_room) == "private" and provider_result.ok):
            try:
                node = self.docking_node
                experience_id = node.record_experience(
                    user_text=message, reply_text=voice.friend_response,
                    session_id=session_id, friend_id=friend_id,
                    source_ref=str((turn.get("source") or {}).get("id") or ""),
                    review=live_result.get("companion_review"))
                live_result["docking_capture"] = {"status": "recorded", "id": experience_id}
                after = await asyncio.to_thread(horizon_handover.automatic, self, node, user_id)
                if after is not None:
                    live_result.setdefault("horizon_handover", {})["after"] = after
            except Exception as exc:
                live_result["docking_capture"] = {"status": "failed", "error": type(exc).__name__}
        # Reuse ConversationArchive as the searchable exact-dialogue projection.
        # Original user text still belongs to VerbatimVault; shared rooms stay out.
        archive_result: Dict[str, Any] = {"status": "skipped", "reason": "not_successful_private_turn"}
        if provider_result.ok and _turn_audience(task, effective_room) == "private":
            try:
                archive_result = self.blackbox_light.capture_exchange(
                    user_id=user_id or "anon", friend_id=friend_id,
                    session_id=session_id or "default",
                    source_id=str((turn.get("source") or {}).get("id") or ""),
                    user_text=message, friend_response=voice.friend_response,
                    provider=provider_result.provider, model=provider_result.model,
                    receipt_id=str(receipt.get("receipt_id") or ""),
                )
            except Exception as exc:
                archive_result = {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[:240]}
        live_result["blackbox_light"] = archive_result
        if _turn_audience(task, effective_room) == "private" and not pin_provider and (task or {}).get("mode") != "provider_diagnostic":
            delegate = getattr(self.alex_bridge, "delegate_system_review", None)
            if delegate:
                phases = live_result.get("horizon_handover") or {}
                reviews = await delegate(
                    turn_id=turn["turn_id"],
                    analysis_failed=bool((turn.get("alex_bridge") or {}).get("analysis_error")),
                    capture_failed=(live_result.get("docking_capture") or {}).get("status") == "failed",
                    handover_status=(phases.get("after") or phases.get("before") or {}).get("status"))
                if reviews:
                    live_result["system_delegations"] = reviews
        # Same list object: a failure of the turn-log write below shows up in the returned result too.
        live_result["save_errors"] = save_errors
        try:
            self._append_turn(user_id or "anon", session_id or "default", live_result)
        except Exception as exc:
            _record_save_error(save_errors, "turn_log", exc)
        live_result["work_notes"] = self._record_work_notes(
            user_id=user_id or "anon", session_id=session_id or "default",
            # The packet's project is authoritative: a saved session may have
            # supplied it when the caller left project_id at its default.
            project_id=str(((turn.get("fcp1") or {}).get("proj") or {}).get("id") or project_id or "default"),
            turn=turn, message=message,
            reply=voice.friend_response, provider_result=provider_result,
            content_kind=content_kind,
        )
        if self.blackbox_witness is not None:
            live_result['blackbox_committed'] = bool(self.blackbox_witness.record_event(
                'partner.private_turn', source='pubpartner', actor=user_id,
                data={'session_id': session_id, 'room_id': room_id,
                      'turn_id':turn.get('turn_id'),
                      'message': message, 'reply': live_result.get('friend_response', ''),
                      'receipt_id': receipt.get('receipt_id'), 'provider_ok': provider_result.ok,
                      'provider_error':provider_result.error,
                      'friend_id':friend_id}))
        return live_result

    def _record_work_notes(
        self,
        *,
        user_id: str,
        session_id: str,
        project_id: str,
        turn: Dict[str, Any],
        message: str,
        reply: str,
        provider_result: Any,
        content_kind: str,
    ) -> Dict[str, Any]:
        """Add draft project notes found in this exchange to the session autosave.

        Runs after the turn is already saved, so every draft can point back to
        a turn that exists. Pasted code, lyrics, and other exact-text kinds are
        not mined for notes. Replies are mined only when a real model answered.
        """
        source = turn.get("source") or {}
        source_kind = str(source.get("kind") or content_kind or "message")
        real_reply = bool(
            provider_result.ok
            and provider_result.provider not in {"mock", "echo", "offline"}
            and isinstance(reply, str) and reply.strip()
        )
        try:
            return self.work_notes.record_turn(
                user_id=user_id,
                project_id=project_id,
                session_id=session_id,
                turn_id=str(turn.get("turn_id") or ""),
                user_text=message,
                source_id=str(source.get("id") or ""),
                source_sha256=str(source.get("sha256") or ""),
                reply_text=reply if real_reply else "",
                detect_user=source_kind == "message",
                detect_reply=real_reply,
            )
        except Exception as exc:
            # The exchange is already saved; a notes failure is reported, not raised.
            logging.getLogger(__name__).exception("PubPartner work notes could not be recorded")
            return {"ok": False, "added": [], "error": f"{type(exc).__name__}: {exc}"[:300]}

    def work_note_source(self, *, user_id: str, note_id: str) -> Dict[str, Any]:
        """Restore the exact chat text a detected note was quoted from and check it."""
        note = self.work_notes.note(user_id=user_id, note_id=note_id)
        if note["origin"] == "user_entry":
            return {"ok": True, "note": note, "source": None,
                    "verified": None, "detail": "written directly by the user; no chat source"}
        start, end = note["span_start"], note["span_end"]
        if note["origin"] == "user_message":
            record = self.vault.load(user_id=user_id, session_id=note["session_id"], source_id=note["source_id"])
            full_text = record.text
            matches_source = record.sha256 == note["source_sha256"]
            source = {"kind": "user_message", "source_id": record.source_id, "sha256": record.sha256}
        else:
            turns = self.list_turns(user_id=user_id, session_id=note["session_id"], limit=500)["turns"]
            row = next((t for t in turns if isinstance(t, dict) and t.get("turn_id") == note["turn_id"]), None)
            if row is None:
                return {"ok": False, "note": note, "source": None, "verified": False,
                        "detail": "the turn this note came from is not in the last 500 turns of its session"}
            full_text = str(row.get("friend_response") or "")
            matches_source = _sha256_text(full_text) == note["source_sha256"]
            source = {"kind": "assistant_reply", "turn_id": note["turn_id"], "sha256": _sha256_text(full_text)}
        excerpt = full_text[start:end]
        verified = bool(matches_source and excerpt == note["text"])
        return {"ok": True, "note": note, "source": source, "excerpt": excerpt,
                "context": full_text, "verified": verified,
                "detail": "exact match" if verified else "the note no longer matches its source"}

    def _wants_alex_rewrite(self, friend: Dict[str, Any], result: Any) -> bool:
        """Only when an outside AI answered for Alex and the launcher's local model is there to rewrite it.
        A reply the local model wrote itself is already in her voice. PUBCAST_ALEX_REWRITE=0 turns it off."""
        if os.getenv("PUBCAST_ALEX_REWRITE", "1").strip() == "0":
            return False
        names = {str(friend.get(key) or "").strip().casefold() for key in ("id", "friend_id", "name")}
        if "alex" not in names or not result.ok or result.provider in {"offline", "mock", "echo", "ollama"}:
            return False
        if (result.usage or {}).get("credential_source") == "launcher_ephemeral":
            return False
        try:
            from .local_model_config import configured_url
            return bool(configured_url())
        except ValueError:
            return False

    @staticmethod
    def _rewrite_policy(policy: Dict[str, Any], reply: str) -> Dict[str, Any]:
        """Every turn marks the user's own message immutable. That protects their words, not the AI's reply,
        so it holds a reply back from the rewrite only when the reply quotes something."""
        if any(mark in (reply or "") for mark in ('"', "\u201c", "\u201d")):
            return policy
        return {key: value for key, value in policy.items() if key != "immutable"}

    @staticmethod
    def _alex_voice_prompt(turn: Dict[str, Any]) -> str:
        """Who Alex is, for the rewrite: her own identity and cartridge, never the user's memories."""
        packet = turn.get("fcp1") or {}
        friend = packet.get("f") or {}
        authored = {key: friend[key] for key in ("name", "identity", "role", "tone", "cad", "avoid", "bound", "law")
                    if friend.get(key)}
        if packet.get("cartridge"):
            authored["character"] = packet["cartridge"]
        return "You are speaking as this friend.\n" + json.dumps(authored, ensure_ascii=False, default=str)

    def _live_receipt(
        self,
        turn: Dict[str, Any],
        provider_result: Dict[str, Any],
        voice_result: Dict[str, Any],
        provider_fallback: Optional[Dict[str, Any]],
        knowledge_result: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        raw = str(provider_result.get("raw_response") or "")
        friend_response = str(voice_result.get("friend_response") or "")
        prompt = str(turn.get("llm_prompt_text") or "")
        return {
            "event": "pubpartner.turn.live",
            "receipt_id": f"rcpt_{int(_now() * 1000)}_{uuid.uuid4().hex[:8]}",
            "turn_id": turn.get("turn_id"),
            "ts": _now(),
            "source_id": (turn.get("source") or {}).get("id"),
            "source_sha256": (turn.get("source") or {}).get("sha256"),
            "prompt_sha256": _sha256_text(prompt),
            "raw_response_sha256": _sha256_text(raw),
            "friend_response_sha256": _sha256_text(friend_response),
            "personalization": {
                "applied": bool(voice_result.get("personalization_applied", True)),
                "change_level": voice_result.get("change_level", "unknown"),
                "reason": voice_result.get("reason", ""),
                "rules_used": list(voice_result.get("rules_used") or []),
                "protected_text_preserved": bool(voice_result.get("protected_text_preserved", True)),
                "warnings": list(voice_result.get("warnings") or []),
            },
            "alex_analysis": {
                "source": ((turn.get("alex_bridge") or {}).get("analysis_source")),
                "state": ((turn.get("alex_bridge") or {}).get("alex_state")),
                "processing_time_ms": ((turn.get("alex_bridge") or {}).get("processing_time_ms")),
                "private_memory_context_withheld": bool((turn.get("alex_bridge") or {}).get("private_memory_context_withheld")),
            },
            "provider": provider_result.get("provider"),
            "model": provider_result.get("model"),
            "provider_ok": provider_result.get("ok"),
            "fallback_used": provider_fallback is not None,
            "knowledge": {
                "requested": bool((knowledge_result or {}).get("requested")),
                "provider": (knowledge_result or {}).get("provider"),
                "model": (knowledge_result or {}).get("model"),
                "mode": (knowledge_result or {}).get("mode"),
                "used_in_prompt": bool((knowledge_result or {}).get("used_in_prompt")),
                "ok": bool((knowledge_result or {}).get("ok")),
                "text_sha256": (knowledge_result or {}).get("text_sha256"),
                "privacy_scope": (knowledge_result or {}).get("privacy_scope"),
            },
            "token_estimate": turn.get("token_estimate"),
            "prompt_policy": turn.get("prompt_policy"),
            "verbatim_restores": turn.get("verbatim_restores") is True,
            "vessel_context_hash": turn.get("vessel_context_hash"),
            "vessel_claim_count": turn.get("vessel_claim_count", 0),
            "vessel_event_count": turn.get("vessel_event_count", 0),
        }

    def restore_source(self, *, user_id: str, session_id: str, source_id: str) -> Dict[str, Any]:
        rec = self.vault.load(user_id=user_id, session_id=session_id, source_id=source_id)
        return {
            "ok": True,
            "source": rec.ref(),
            "text": rec.text,
            "language": rec.language,
            "metadata": rec.metadata,
            "integrity": rec.integrity(),
        }

    def restore_source_span(
        self,
        *,
        user_id: str,
        session_id: str,
        source_id: str,
        start: int = 0,
        end: Optional[int] = None,
    ) -> Dict[str, Any]:
        rec = self.vault.load(user_id=user_id, session_id=session_id, source_id=source_id)
        text_len = len(rec.text)
        start = max(0, min(int(start), text_len))
        end = text_len if end is None else max(start, min(int(end), text_len))
        span = rec.text[start:end]
        return {
            "ok": True,
            "source": rec.ref(),
            "span": {
                "start": start,
                "end": end,
                "chars": len(span),
                "sha256": _sha256_text(span),
                "text": span,
                "restore_policy": "verbatim_slice_from_immutable_source",
            },
        }

    def verify_quote(
        self,
        *,
        user_id: str,
        session_id: str,
        source_id: str,
        quote: str,
        normalize_newlines: bool = False,
    ) -> Dict[str, Any]:
        if not isinstance(quote, str):
            raise TypeError("quote must be a string")
        rec = self.vault.load(user_id=user_id, session_id=session_id, source_id=source_id)
        haystack = rec.text
        needle = quote
        if normalize_newlines:
            haystack = haystack.replace("\r\n", "\n").replace("\r", "\n")
            needle = needle.replace("\r\n", "\n").replace("\r", "\n")
        spans: List[Dict[str, Any]] = []
        if needle:
            start = 0
            while True:
                idx = haystack.find(needle, start)
                if idx < 0:
                    break
                end = idx + len(needle)
                spans.append({
                    "start": idx,
                    "end": end,
                    "chars": len(needle),
                    "sha256": _sha256_text(needle),
                })
                start = idx + 1
        return {
            "ok": bool(spans),
            "source": rec.ref(),
            "quote_sha256": _sha256_text(quote),
            "exact_match": bool(spans) and not normalize_newlines,
            "normalized_newlines": bool(normalize_newlines),
            "matches": spans,
            "match_count": len(spans),
            "policy": "quote is display-safe only if ok=true and exact_match=true, otherwise restore source span or ask user",
        }

    def session_sources(self, *, user_id: str, session_id: str, limit: int = 50) -> Dict[str, Any]:
        return {
            "ok": True,
            "sources": self.vault.list_session(user_id=user_id, session_id=session_id, limit=limit),
            "audit": self.vault.verify_session_audit(user_id=user_id, session_id=session_id),
        }

    def verify_session(self, *, user_id: str, session_id: str) -> Dict[str, Any]:
        return self.vault.verify_session_audit(user_id=user_id, session_id=session_id)


    async def launch_check(self) -> Dict[str, Any]:
        """Pre-flight report for turning PubPartner on locally.

        This does not claim live cloud providers work. It proves the local friend
        loop has the required pieces and reports unavailable providers honestly.
        """
        providers = await self.provider_dispatcher.status("all")
        friend_profiles = self.profiles.list_profiles("friend").get("profiles", [])
        user_profiles = self.profiles.list_profiles("user").get("profiles", [])
        ui_path = Path("static") / "pubpartner.html"
        checks = {
            "verbatim_vault": self.vault.root.exists(),
            "session_store": self.session_dir.exists(),
            "guidance_store": self.guidance_store.root.exists(),
            "receipt_store": self.receipts.root.exists(),
            "relationship_store": self.relationship.root.exists(),
            "backup_module": (Path(__file__).with_name("pubpartner_backup.py")).exists(),
            "friend_profiles_seeded": bool(friend_profiles),
            "user_profiles_seeded": bool(user_profiles),
            "mock_provider_available": providers.get("providers", {}).get("mock", {}).get("available") is True,
            "offline_provider_available": providers.get("providers", {}).get("offline", {}).get("available") is True,
            "ui_file_present": ui_path.exists(),
            "alex_bridge_hook": self.alex_bridge is not None,
            "jeremy_cricket_hook": self.cricket_keeper is not None,
        }
        required = [
            "verbatim_vault", "session_store", "guidance_store", "receipt_store",
            "relationship_store", "backup_module",
            "friend_profiles_seeded", "user_profiles_seeded",
            "mock_provider_available", "offline_provider_available", "ui_file_present",
        ]
        return {
            "ok": all(checks.get(k) for k in required),
            "mode": "local_activation_preflight",
            "checks": checks,
            "providers": providers,
            "friend_profiles": [p.get("id") for p in friend_profiles],
            "user_profiles": [p.get("id") for p in user_profiles],
            "ui": "/pubpartner",
            "notes": [
                "mock/offline providers are enough to turn on the local friend loop",
                "openai/ollama are optional until configured and tested",
                "exact source text remains in VerbatimVault and is restored by source id",
                "explicit relationship lessons are reviewable, portable, and provider-independent",
                "friend backups exclude provider keys and runtime secrets",
            ],
        }

    def _saved_private_history(self, *, user_id: str, session_id: str,
                               friend_id: str, project_id: str, room_id: str, exchanges: int = 4) -> List[Dict[str, str]]:
        """Resume an authenticated friend's completed private dialogue from disk.

        Only completed real-provider replies are conversation history. Exact user
        turns come back from the existing VerbatimVault, not stripped JSON logs.
        We intentionally do not import private chat into shared/public rooms.
        """
        try:
            turns = self.list_turns(user_id=user_id, session_id=session_id, limit=40)["turns"]
        except (OSError, ValueError, KeyError):
            return []
        pairs: List[List[Dict[str, str]]] = []
        for row in reversed(turns):
            if not isinstance(row, dict):
                continue
            fcp1 = row.get("fcp1") or {}
            if not isinstance(fcp1, dict):
                continue
            saved_friend = (fcp1.get("f") or {}).get("id")
            saved_project = fcp1.get("proj") or {}
            if saved_project.get("id") != project_id or saved_project.get("room") != room_id:
                continue
            if saved_friend != friend_id or _turn_audience(fcp1.get("task"), str(saved_project.get("room") or "")) != "private":
                continue
            provider = row.get("provider_result") or {}
            if provider.get("ok") is not True or provider.get("provider") in {"mock", "echo", "offline"}:
                continue
            reply = row.get("friend_response")
            source_id = (row.get("source") or {}).get("id")
            if not isinstance(reply, str) or not reply.strip() or not isinstance(source_id, str):
                continue
            try:
                original = self.vault.load(user_id=user_id, session_id=session_id, source_id=source_id)
                user_text = original.text
            except (OSError, ValueError, KeyError, FileNotFoundError):
                continue
            pairs.append([
                {"role": "user", "content": _clip(user_text, 700)},
                {"role": "assistant", "content": _clip(reply, 900)},
            ])
            if len(pairs) >= exchanges:
                break
        return [entry for pair in reversed(pairs) for entry in pair]

    def export_chats(self, *, user_id: str) -> list[dict]:
        """Resolve transcript text from the owner's sealed sources and matched live replies."""
        owner_root = self.vault.root / id_stem(user_id)
        sessions = {}
        for candidate in sorted(owner_root.glob("*/*.json")):
            metadata = json.loads(candidate.read_text(encoding="utf-8"))
            if metadata.get("user_id") == user_id and "source_id" in metadata:
                sessions.setdefault(metadata["session_id"], set()).add(metadata["source_id"])
        result = []
        for session_id, source_ids in sorted(sessions.items()):
            path = self._turns_path(user_id, session_id)
            if not path.is_file():
                continue
            turns = []
            with path.open(encoding="utf-8") as log:
                for line in log:
                    if not line.strip():
                        continue
                    row = json.loads(line)
                    reference = row.get("source") or {}
                    source_id = reference.get("id")
                    if row.get("live_loop") is not True or source_id not in source_ids:
                        continue
                    original = self.vault.load(user_id=user_id, session_id=session_id, source_id=source_id)
                    if original.user_id != user_id or original.session_id != session_id or reference.get("sha256") != original.sha256:
                        continue
                    packet = row.get("fcp1") or {}
                    if (packet.get("proj") or {}).get("room") == "writers-room" and session_id.startswith("narrative_"):
                        continue
                    provider = row.get("provider_result") or {}
                    reply = row.get("friend_response")
                    turns.append({"turn_id": row.get("turn_id"), "sent_at": original.created_at,
                                  "partner": (packet.get("f") or {}).get("id"), "user_text": original.text,
                                  "reply": reply if provider.get("ok") is True and isinstance(reply, str) else None})
            if turns:
                result.append({"session_id": session_id, "turns": turns})
        return result

    def list_turns(self, *, user_id: str, session_id: str, limit: int = 50) -> Dict[str, Any]:
        path = self._turns_path(user_id, session_id)
        rows: List[Dict[str, Any]] = []
        wanted = max(1, min(500, int(limit)))
        if path.exists():
            # Only the last rows are wanted, and each row is large (about 35 KB), so read from the end of the
            # file. Parsing the whole log on every turn made each turn slower than the one before it.
            for line in tail_lines(path, wanted):
                try:
                    rows.append(json.loads(line))
                except Exception:
                    rows.append({"error": "invalid turn log row"})
        return {"ok": True, "turns": rows[-wanted:]}

    def find_archived_turns(self, *, user_id: str, session_id: str,
                            refs: set[tuple[str, str]]) -> list[dict[str, Any]]:
        """Restore exact (turn id, source id) pairs beyond the recent-turn window."""
        remaining = set(refs)
        matches = []
        if not remaining:
            return matches
        try:
            with self._turns_path(user_id, session_id).open(encoding="utf-8") as log:
                for line in log:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if not isinstance(row, dict) or not (row.get("provider_result") or {}).get("ok"):
                        continue
                    turn_id = row.get("turn_id") or (row.get("receipt") or {}).get("receipt_id")
                    source_id = (row.get("source") or {}).get("id")
                    if not isinstance(turn_id, str) or not isinstance(source_id, str):
                        continue
                    ref = (turn_id, source_id)
                    if ref in remaining:
                        matches.append(row)
                        remaining.remove(ref)
                        if not remaining:
                            break
        except FileNotFoundError:
            return []
        return matches

    def list_profiles(self, kind: str) -> Dict[str, Any]:
        return self.profiles.list_profiles(kind)

    def load_profile(self, kind: str, profile_id: str) -> Dict[str, Any]:
        return {"ok": True, "kind": kind, "profile": self.profiles.load_profile(kind, profile_id, fallback_id="friend" if kind == "friend" else ("anon" if kind == "user" else "mock"))}

    def save_profile(self, kind: str, profile_id: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return self.profiles.save_profile(kind, profile_id, payload)

    def add_guidance(self, **kwargs: Any) -> Dict[str, Any]:
        return self.guidance_store.add(**kwargs)

    def list_guidance(self, *, user_id: str, friend_id: str = "*", project_id: str = "*", limit: int = 100) -> Dict[str, Any]:
        return self.guidance_store.list(user_id=user_id, friend_id=friend_id, project_id=project_id, limit=limit)

    def list_receipts(self, *, user_id: str, session_id: str, limit: int = 50) -> Dict[str, Any]:
        return self.receipts.list(user_id=user_id, session_id=session_id, limit=limit)

    def verify_receipts(self, *, user_id: str, session_id: str) -> Dict[str, Any]:
        return self.receipts.verify(user_id=user_id, session_id=session_id)

    def relationship_summary(self, *, user_id: str, friend_id: str, project_id: str = "*", session_id: str = "*") -> Dict[str, Any]:
        return self.relationship.summary(user_id=user_id, friend_id=friend_id, project_id=project_id, session_id=session_id)

    def list_relationship_lessons(self, *, user_id: str, friend_id: str, status: str = "all", project_id: str = "*", session_id: str = "*", limit: int = 200) -> Dict[str, Any]:
        return self.relationship.list_lessons(user_id=user_id, friend_id=friend_id, status=status, project_id=project_id, session_id=session_id, limit=limit)

    def update_relationship_lesson(self, *, user_id: str, friend_id: str, lesson_id: str, patch: Dict[str, Any]) -> Dict[str, Any]:
        return self.relationship.update_lesson(user_id=user_id, friend_id=friend_id, lesson_id=lesson_id, patch=patch)

    def add_relationship_lesson(self, **kwargs: Any) -> Dict[str, Any]:
        return self.relationship.add_lesson(**kwargs)

    def list_relationship_encounters(self, *, user_id: str, friend_id: str, limit: int = 100) -> Dict[str, Any]:
        return self.relationship.list_encounters(user_id=user_id, friend_id=friend_id, limit=limit)

    def estimate_prompt_tokens(self, *, text: str, provider: str = "generic", model: str = "unknown") -> Dict[str, Any]:
        return {"ok": True, "token_estimate": self.token_counter.estimate(text, provider=provider, model=model)}

    @staticmethod
    def prompt_policy(source: SourceRecord, *, prompt_mode: str = "auto") -> Dict[str, Any]:
        """Choose whether the outgoing LLM prompt should carry full source text.

        `fcp1_text` always remains available as a full debug/proof packet. This
        policy only controls the token-conscious prompt intended for the engine.
        Exact artifacts are included when small enough; long artifacts travel by
        reference unless a caller explicitly requests `full`.
        """
        mode = (prompt_mode or "auto").lower().strip()
        if mode in {"full", "include", "include_source_text"}:
            return {"mode": "full", "include_source_text": True, "reason": "caller_requested_full_source_text"}
        if mode in {"ref", "ref_only", "omit"}:
            return {"mode": "ref_only", "include_source_text": False, "reason": "caller_requested_ref_only", "requires_restore_before_quote": True}
        exact = source.kind in _EXACT_TEXT_KINDS or source.kind != "message"
        if source.char_len <= MAX_COMPACT_MESSAGE_CHARS:
            return {"mode": "auto_small", "include_source_text": True, "reason": "small_source_needed_for_turn"}
        if exact and source.char_len <= MAX_FULL_PROMPT_TEXT_CHARS:
            return {"mode": "auto_exact_full", "include_source_text": True, "reason": "exact_artifact_small_enough_for_direct_work"}
        return {
            "mode": "auto_ref_only",
            "include_source_text": False,
            "reason": "source_too_large_for_token_light_prompt",
            "requires_restore_before_quote": True,
            "recommendation": "retrieve targeted spans from VerbatimVault before asking model to edit or quote",
        }

    @staticmethod
    def estimate_tokens(text: str) -> Dict[str, Any]:
        # Conservative no-dependency estimator; provider token APIs should replace
        # this during dispatch. Kept here so tests and offline mode have a budget.
        utf8 = text.encode("utf-8")
        rough = max(1, int(len(text) / 4))
        return {"provider": "rough_local", "estimated_tokens": rough, "chars": len(text), "bytes": len(utf8)}

    def _stone_turn(
        self,
        *,
        user_id: str,
        friend_id: str,
        source: SourceRecord,
        message: str,
        project_id: str,
        room_id: str,
        audience: str,
        history: Sequence[Dict[str, Any]],
        max_memories: int,
        jeremy_refs: List[MemoryRef], withdrawn=(),
    ) -> Any:
        """Recall stones for this message, merge them with Jeremy's list, then read this message into stones.

        Returns ``(memories, status)``. Stones are private: they are recalled and written only for a private
        audience and only for ordinary messages (not code, lyrics or pasted documents). Hosts that isolate
        memory by project and room (``scoped_memory``) get the same isolation here. A failure never blocks the
        turn; it is named in ``status["problems"]``.
        """
        status: Dict[str, Any] = {"status": "disabled", "recalled": 0, "ring2": 0, "ingested": 0, "problems": []}
        if not self.stones_enabled:
            return jeremy_refs, status
        if audience != "private" or source.kind != "message":
            status["status"] = "not_private" if audience != "private" else "not_message"
            return jeremy_refs, status
        status["status"] = "ok"
        try:
            store = self.stones.store(user_id, friend_id)
        except Exception as exc:
            logging.getLogger(__name__).exception("PubPartner stones could not open (%s)", friend_id)
            status["status"] = "unavailable"
            status["problems"].append(f"open: {type(exc).__name__}: {exc}"[:300])
            return jeremy_refs, status
        memories = jeremy_refs
        try:
            scope = {"project_id": project_id, "room_id": room_id} if self.scoped_memory else {}
            history_text = [str(row.get("content") or "") for row in history if isinstance(row, dict)]
            recalled = store.recall(message, limit=max(0, max_memories), skip_if_in=history_text, **scope)
            recalled = [item for item in recalled if item.source_id not in withdrawn]
            if recalled:
                stone_items = [
                    FusionItem(key=item.excerpt, source_id=item.source_id, payload=MemoryRef(
                        id=f"stone:{item.stone_id}", kind="said", text=item.excerpt, importance=item.importance,
                        source="pubpartner_stones", why=explain_stone(item), indirect=item.ring == 2))
                    for item in recalled
                ]
                jeremy_items = [FusionItem(key=ref.text, source_id="", payload=ref) for ref in jeremy_refs]
                memories = fuse_memories(stone_items, jeremy_items, limit=max_memories,
                                         exclude_source_ids=(source.source_id,))
                used = {int(ref.id.split(":", 1)[1]) for ref in memories if ref.id.startswith("stone:")}
                status["recalled"] = len(used)
                status["ring2"] = sum(1 for item in recalled if item.ring == 2 and item.stone_id in used)
                if used:
                    store.mark_surfaced(used)
        except Exception as exc:
            logging.getLogger(__name__).exception("PubPartner stones could not recall (%s)", friend_id)
            status["problems"].append(f"recall: {type(exc).__name__}: {exc}"[:300])
            memories = jeremy_refs
        try:
            result = store.ingest(
                source_id=source.source_id, session_id=source.session_id, text=source.text,
                created_at=source.created_at, language=source.language, project_id=project_id, room_id=room_id,
                sha256=source.sha256, kind=source.kind,
            )
            status["ingested"] = int(result.get("stones") or 0)
            if result.get("dropped_ungrounded"):
                status["problems"].append("ungrounded answers dropped: " + "; ".join(result["dropped_ungrounded"][:3]))
        except Exception as exc:
            logging.getLogger(__name__).exception("PubPartner stones could not save (%s)", friend_id)
            status["problems"].append(f"ingest: {type(exc).__name__}: {exc}"[:300])
        return memories, status

    def _turn_log_audiences(self, user_id: str, session_id: str) -> Dict[str, str]:
        """What audience each logged turn of one session had, by source id. Unreadable lines are skipped."""
        path = self._turns_path(user_id, session_id)
        found: Dict[str, str] = {}
        if not path.exists():
            return found
        try:
            with path.open("r", encoding="utf-8") as handle:
                for line in handle:
                    try:
                        row = json.loads(line)
                        fcp1 = row.get("fcp1") or {}
                        source_id = str((row.get("source") or {}).get("id") or "")
                        if source_id and isinstance(fcp1, dict):
                            room = str((fcp1.get("proj") or {}).get("room") or "")
                            found[source_id] = _turn_audience(fcp1.get("task"), room)
                    except (ValueError, AttributeError):
                        continue
        except OSError:
            return found
        return found

    def sync_stones(self, *, time_budget_s: float = 5.0, retry_unverified: bool = False) -> Dict[str, Any]:
        """Read past vault messages into stones (first run, or after stones were turned on late).

        A message is admitted only when its audience can be shown to be private: the vault record says so, or
        the session's turn log does. Anything else is counted as ``unverified`` and left out. Safe to call
        often; each call stops at the time budget and the next one carries on.
        """
        if not self.stones_enabled:
            return {"status": "disabled"}
        cache: Dict[Any, Dict[str, str]] = {}

        def audience_of(record: Any) -> Optional[str]:
            stated = (record.metadata or {}).get("audience")
            if isinstance(stated, str) and stated:
                return stated
            key = (record.user_id, record.session_id)
            if key not in cache:
                cache[key] = self._turn_log_audiences(*key)
            return cache[key].get(record.source_id)

        try:
            return {"status": "ok", **sync_from_vault(
                self.stones, self.vault, audience_of=audience_of, time_budget_s=time_budget_s,
                retry_unverified=retry_unverified)}
        except Exception as exc:
            logging.getLogger(__name__).exception("PubPartner stones could not sync from the vault")
            return {"status": "failed", "error": f"{type(exc).__name__}: {exc}"[:300]}

    def memory_scope(self, user_id: str, friend_id: str, project_id: str, room_id: str) -> str:
        if not self.scoped_memory:
            return friend_id
        # Integrated hosts isolate relationship/project memories. Historical
        # character-wide stores are preserved; attribution is needed to import.
        key = json.dumps([user_id, friend_id, project_id, room_id], ensure_ascii=False)
        return "pp_" + _sha256_text(key)[:48]

    async def _jeremy_remember(
        self,
        friend_id: str,
        content: str,
        *,
        memory_type: str = "event",
        importance: int = 5,
        tags: Optional[List[str]] = None,
        source: str = "system",
        problems: Optional[List[str]] = None,
    ) -> int:
        if self.cricket_keeper is None:
            return -1
        try:
            cricket = await self.cricket_keeper.get(friend_id or "friend")
            mtype = JeremyMemoryType(memory_type) if JeremyMemoryType is not None else memory_type
            return await cricket.remember(content, memory_type=mtype, importance=importance, tags=tags or [], source=source)
        except Exception as exc:
            # A memory that cannot be written is the failure the owner most needs to hear about; it was silent before.
            logging.getLogger(__name__).exception("Jeremy could not save a memory (%s)", friend_id)
            if problems is not None:
                problems.append(f"remember: {type(exc).__name__}: {exc}"[:300])
            return -1

    async def _jeremy_memories(
        self,
        friend_id: str,
        prompt: str,
        history: Sequence[Dict[str, Any]],
        *,
        max_memories: int,
        problems: Optional[List[str]] = None,
        exclude_source_ids: Sequence[str] = (),
    ) -> List[MemoryRef]:
        if self.cricket_keeper is None:
            return []
        try:
            cricket = await self.cricket_keeper.get(friend_id or "friend")
            # The message being answered was stored as a pointer a moment ago (so its exact text is safe before
            # anything else runs), which makes it the best match for itself. Ask for one extra and leave it out,
            # so a slot is not spent echoing the message back at the model.
            spare = 1 if exclude_source_ids else 0
            recalled = await cricket.recall(prompt, max_results=max_memories + spare, min_importance=3)
            refs: List[MemoryRef] = []
            for mem in recalled:
                if len(refs) >= max_memories:
                    break
                if any(sid and sid in str(mem.content) for sid in exclude_source_ids):
                    continue
                refs.append(MemoryRef(
                    id=f"jeremy:{mem.id}",
                    kind=getattr(mem.memory_type, "value", str(mem.memory_type)),
                    text=mem.content,
                    importance=int(mem.importance),
                    source=mem.source,
                ))
            return refs
        except Exception as exc:
            logging.getLogger(__name__).exception("Jeremy could not recall memories (%s)", friend_id)
            if problems is not None:
                problems.append(f"recall: {type(exc).__name__}: {exc}"[:300])
            return []

    def _task_block(self, task: Optional[Dict[str, Any]], source: SourceRecord) -> Dict[str, Any]:
        base = dict(task or {})
        base.setdefault("mode", "friend_chat")
        base.setdefault("goal", "answer_as_recognizable_friend")
        guards = _string_list(base.get("guard") or [])
        guards.extend(["preserve_user_intent", "no_fake_memory"])
        if source.kind in _EXACT_TEXT_KINDS or source.kind != "message":
            guards.append("do_not_alter_exact_text")
            guards.append("quote_only_from_msg_ref")
        base["guard"] = _string_list(guards, limit=20)
        return base

    def _default_safety(self, source: SourceRecord) -> List[str]:
        rules = [
            "privacy_first",
            "no_fake_memories",
            "distinguish_source_text_from_summary",
            "do_not_claim_llm_work_is_done_without_proof",
        ]
        if source.kind in _EXACT_TEXT_KINDS or source.kind != "message":
            rules.extend([
                "immutable_source_text: never paraphrase when quoting",
                "derived summaries must cite msg_ref and cannot replace original",
            ])
        return rules

    def _message_looks_stressed(self, text: str) -> bool:
        lower = text.lower()
        return any(token in lower for token in ("fuck", "pissed", "tired", "angry", "panic", "overwhelmed", "can't", "cant"))

    def _write_session_state(self, user_id: str, session_id: str, state: Dict[str, Any]) -> None:
        path = self._session_path(user_id, session_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    def meaning_drafts(self, user_id: str, friend_id: str):
        """Private phone review across sessions. Recompute from live originals on each opening."""
        from .wired.meaning_maker import MeaningExtractor
        if not self.stones_enabled or self.vessel_runtime is None:
            return {"available": False, "drafts": []}
        if not self.stones.path_for(user_id, friend_id).is_file():
            return {"available": True, "drafts": [], "skipped": 0}
        reader = MeaningExtractor()
        store = self.stones.store(user_id, friend_id)
        withdrawn = self.vessel_runtime.memory.withdrawn_sources(user_id)
        drafts = {}
        skipped = 0
        for ref, session, digest in store.recent_source_refs("pubpartner", "phone"):
            if ref in withdrawn:
                continue
            try:
                source = self.vault.load(user_id=user_id, session_id=session, source_id=ref)
            except (OSError, ValueError, TypeError, KeyError):
                skipped += 1
                continue
            if source.source_id != ref or source.sha256 != digest:
                skipped += 1
                continue
            meta = source.metadata or {}
            if source.kind != "message" or any(meta.get(k) != v for k, v in (
                ("friend_id", friend_id), ("project_id", "pubpartner"),
                ("room_id", "phone"), ("audience", "private"),
            )):
                continue
            item = reader.draft_from_turn(source.text, ref)
            if item:
                key = item["excerpt"]
                if key in drafts:
                    drafts[key]["source_turn_ids"].append(ref)
                else:
                    drafts[key] = item
        return {"available": True, "drafts": list(drafts.values()), "skipped": skipped}

    def _resolve_meaning(self, *, message: str, source: SourceRecord,
                         personal_notes: Sequence[Dict[str, Any]],
                         history: Optional[Sequence[Dict[str, Any]]],
                         relationship_guidance: Sequence[Dict[str, Any]],
                         task: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        """The resolver's reading of this turn, in shadow. Never blocks a turn.

        A host that knows what the person is looking at sends it as
        task.attention ({"current_focus": ..., "confidence": 0..1}); task.active_frame
        names the current activity. Relationship guidance is empty on shared turns,
        so a room never sees which private lessons exist.
        """
        task = task if isinstance(task, dict) else {}
        attention = task.get("attention")
        try:
            refs = [f"personal_meaning:{note['id']}:{note['entry']}" for note in personal_notes]
            state = self.meaning_resolver.resolve(
                witnesses=[{"ref": ref, "meaning": ref} for ref in refs],
                utterance=message, source_ref=source.source_id, history=list(history or []),
                relationship_guidance=relationship_guidance,
                active_frame=str(task.get("active_frame") or ""),
                attention=attention if isinstance(attention, dict) else None,
            )
            block = state.to_dict()
            request = self.meaning_resolver.information_request(state)
            if request:
                block["information_request"] = request
            block["influence"] = "none"
            return block
        except Exception as exc:
            logging.getLogger(__name__).exception("Meaning resolver failed; the turn goes on without it")
            return {"status": "unavailable", "influence": "none",
                    "error": f"{type(exc).__name__}: {exc}"[:240]}

    def _append_turn(self, user_id: str, session_id: str, turn: Dict[str, Any]) -> None:
        path = self._turns_path(user_id, session_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        light = dict(turn)
        # Turn logs are pointers/provenance, not another verbatim text store.
        # The exact source lives in VerbatimVault. This prevents long lyrics/code/legal
        # artifacts from being silently duplicated in session JSONL.
        if isinstance(light.get("fcp1"), dict):
            light["fcp1"] = json.loads(json.dumps(light["fcp1"], ensure_ascii=False))
            msg = light["fcp1"].get("msg") if isinstance(light["fcp1"], dict) else None
            if isinstance(msg, dict) and "text" in msg:
                msg.pop("text", None)
                msg["text_status"] = "omitted_turn_log_ref_only"
                msg["note"] = "Exact source text lives only in VerbatimVault; restore by msg.ref.id."
            notes = light["fcp1"].get("notes") if isinstance(light["fcp1"], dict) else None
            if isinstance(notes, dict) and isinstance(notes.get("items"), list):
                # Saved project notes live in the work-notes store; log which
                # ones were used, not another copy of their words per turn.
                notes["items"] = [{"id": item.get("id"), "kind": item.get("kind")}
                                  for item in notes["items"] if isinstance(item, dict)]
                notes["text_status"] = "omitted_turn_log_ref_only"
        # The meaning reading quotes the message; the log keeps refs, not words.
        if isinstance(light.get("meaning_state"), dict) and "literal_reading" in light["meaning_state"]:
            light["meaning_state"] = meaning_ref_only(light["meaning_state"])
        # These live/debug renderings can contain the exact source and attached
        # private context even after the structured packet has been trimmed.
        for field in ("fcp1_text", "fcp1_json", "llm_prompt_text", "llm_prompt_json"):
            light.pop(field, None)
        # default=str: one value that JSON cannot encode (a Path, a dataclass) must not cost the whole turn row.
        row = json.dumps(light, ensure_ascii=False, default=str) + "\n"
        append_row(path, row)
