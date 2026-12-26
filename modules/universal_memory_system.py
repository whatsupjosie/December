"""
universal_memory_system.py — Shared character memory for PubCast AI
==============================================================================
Rear View Foresight LLC · Feic Mo Chroí™

Provides the per-character memory banks that RoomConductor (Jeremy Cricket)
uses to remember what each character knows, feels, and has experienced.

Interface contract (consumed by room_conductor.py):
    - UniversalMemorySystem._banks       : Dict[str, CharacterMemoryBank]
    - UniversalMemorySystem._profiles    : Dict[str, CharacterProfile]
    - UniversalMemorySystem.get_or_create_bank(char_id) -> CharacterMemoryBank
    - CharacterMemoryBank.add(entry: MemoryEntry)
    - CharacterMemoryBank.search(query: str, limit: int) -> List[MemoryEntry]
    - MemoryEntry.content       : str
    - MemoryEntry.memory_type   : MemoryType
    - MemoryEntry.importance    : float
    - MemoryEntry.tags          : List[str]
    - MemoryEntry.source        : str
    - MemoryType.EPISODIC, .EMOTIONAL, .FACT, .RELATIONSHIP, .PREFERENCE
"""

from __future__ import annotations

import logging
import uuid
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

logger = logging.getLogger("pubcast.universal_memory")


class MemoryPersistenceError(RuntimeError):
    """A requested durable memory could not be committed to its existing store."""


# ────────────────────────────────────────────────────────────────────────────
# MemoryType — superset of values used across room_conductor & jeremy_cricket
# ────────────────────────────────────────────────────────────────────────────

class MemoryType(str, Enum):
    FACT         = "fact"
    EVENT        = "event"
    EPISODIC     = "episodic"
    PREFERENCE   = "preference"
    RELATIONSHIP = "relationship"
    EMOTION      = "emotion"
    EMOTIONAL    = "emotional"
    INSTRUCTION  = "instruction"


# ────────────────────────────────────────────────────────────────────────────
# MemoryEntry — lightweight data object for a single memory
# ────────────────────────────────────────────────────────────────────────────

@dataclass
class MemoryEntry:
    content: str
    memory_type: MemoryType = MemoryType.FACT
    importance: float = 0.5
    tags: List[str] = field(default_factory=list)
    source: str = "system"
    created_at: float = field(default_factory=time.time)
    accessed_at: float = field(default_factory=time.time)
    access_count: int = 0
    event_id: str = ''
    address: str = ''

    def touch(self) -> None:
        """Mark this memory as recently accessed."""
        self.accessed_at = time.time()
        self.access_count += 1


# ────────────────────────────────────────────────────────────────────────────
# CharacterProfile — lightweight compatibility projection for memory-system registration
#
# The full CharacterProfile lives in character_profiles.py; this is a
# compatible subset so room_conductor can reference it without pulling
# the entire character_profiles module.
# ────────────────────────────────────────────────────────────────────────────

@dataclass
class CharacterProfile:
    character_id: str
    display_name: str = ""
    role: str = ""
    voice_notes: str = ""
    system_prompt: str = ""


# ────────────────────────────────────────────────────────────────────────────
# CharacterMemoryBank — per-character memory store
# ────────────────────────────────────────────────────────────────────────────

class CharacterMemoryBank:
    """In-memory bank of MemoryEntry objects for a single character."""

    __slots__ = ("character_id", "_entries", "_max_entries", "_data_dir", "_persist")

    def __init__(
        self,
        character_id: str,
        max_entries: int = 500,
        *,
        data_dir: Optional[Path] = None,
        persist: bool = True,
    ) -> None:
        self.character_id = character_id
        self._entries: List[MemoryEntry] = []
        self._max_entries = max_entries
        self._data_dir = Path(data_dir) if data_dir else None
        self._persist = persist

    # ── write ──────────────────────────────────────────────────────────────

    def add(self, entry: MemoryEntry, *, require_persistence: bool = False) -> None:
        """Store an entry; a required disk commit precedes visibility or eviction.

        Background observations retain their existing best-effort contract. An
        explicit save request must not receive a memory ID for an unsaved entry.
        """
        self._persist_entry(entry, required=require_persistence)
        self._entries.append(entry)
        if len(self._entries) > self._max_entries:
            # Evict lowest importance, oldest first
            self._entries.sort(
                key=lambda e: (e.importance, e.accessed_at), reverse=True
            )
            self._entries = self._entries[: self._max_entries]

    def add_loaded(self, entry: MemoryEntry) -> None:
        """Load a persisted memory without writing it back to SQLite."""
        was_persisting = self._persist
        self._persist = False
        try:
            self.add(entry)
        finally:
            self._persist = was_persisting

    def _persist_entry(self, entry: MemoryEntry, *, required: bool = False) -> None:
        """Write through to the existing SQLite log, or report a required failure."""
        if not self._persist or self._data_dir is None:
            if required:
                raise MemoryPersistenceError(
                    "Memory was not saved: durable storage is not configured."
                )
            return
        try:
            from . import memory_engine

            event = memory_engine.record_event(
                self._data_dir, character_entry=True,
                session_id="persistent",
                project_id="pubcast",
                user_id=self.character_id,
                room_id=f"character_{self.character_id}",
                feature_id=entry.source,
                event_type=entry.memory_type.value,
                summary=entry.content,
                payload={
                    "importance": entry.importance,
                    "tags": entry.tags,
                    "source": entry.source,
                    "created_at": entry.created_at,
                },
            )
            entry.event_id = event["event_id"]
            entry.address = event["payload"]["bank_address"]
        except Exception as exc:
            # A failed write must never borrow a previous occurrence's grant.
            entry.address = uuid.uuid4().hex[:16]
            logger.exception("Could not persist memory for %s", self.character_id)
            if required:
                raise MemoryPersistenceError(
                    "Memory was not saved: storage is unavailable. Keep the original text and retry when storage is restored."
                ) from exc

    # ── read ───────────────────────────────────────────────────────────────

    def search(self, query: str, limit: int = 5) -> List[MemoryEntry]:
        """Return the most relevant memories matching *query*.

        Relevance scoring:
          - keyword overlap between query tokens and entry content/tags
          - importance weight
          - recency boost
        """
        if not query or not self._entries:
            return []

        tokens = query.lower().split()
        now = time.time()
        scored: List[tuple] = []

        for entry in self._entries:
            text = (entry.content + " " + " ".join(entry.tags)).lower()
            overlap = sum(1 for t in tokens if t in text)
            if overlap == 0:
                continue

            age_days = max(0.001, (now - entry.accessed_at) / 86400)
            recency = max(0.05, 1.0 - (age_days / 90) ** 0.5)
            score = overlap * entry.importance * recency
            scored.append((score, entry))

        scored.sort(key=lambda pair: pair[0], reverse=True)

        results = []
        for _score, entry in scored[:limit]:
            entry.touch()
            results.append(entry)
        return results

    def recent(self, limit: int = 10) -> List[MemoryEntry]:
        """Return the *limit* most recently created entries."""
        by_time = sorted(self._entries, key=lambda e: e.created_at, reverse=True)
        return by_time[:limit]

    def all(self) -> List[MemoryEntry]:
        """Return all stored entries (read-only snapshot)."""
        return list(self._entries)

    def __len__(self) -> int:
        return len(self._entries)


# ────────────────────────────────────────────────────────────────────────────
# UniversalMemorySystem — container that manages all character banks
# ────────────────────────────────────────────────────────────────────────────

class UniversalMemorySystem:
    """Registry of per-character memory banks.

    Public attributes consumed by room_conductor:
        _banks    : Dict[str, CharacterMemoryBank]
        _profiles : Dict[str, CharacterProfile]
    """

    def __init__(
        self,
        max_entries_per_bank: int = 500,
        *,
        data_dir: Optional[Path] = None,
    ) -> None:
        self._banks: Dict[str, CharacterMemoryBank] = {}
        self._profiles: Dict[str, CharacterProfile] = {}
        self._max_entries = max_entries_per_bank
        self._data_dir = Path(data_dir) if data_dir else None
        logger.info("UniversalMemorySystem initialised")

    # ── registration ───────────────────────────────────────────────────────

    def register(
        self,
        character_id: str,
        profile: Optional[CharacterProfile] = None,
    ) -> CharacterMemoryBank:
        """Register a character and return its bank (creates if needed)."""
        if character_id not in self._banks:
            self._banks[character_id] = CharacterMemoryBank(
                character_id,
                self._max_entries,
                data_dir=self._data_dir,
            )
            logger.info("Registered memory bank for %s", character_id)
        if profile is not None:
            self._profiles[character_id] = profile
        return self._banks[character_id]

    def get_or_create_bank(self, character_id: str) -> CharacterMemoryBank:
        """Return existing bank or create a new one."""
        if character_id not in self._banks:
            return self.register(character_id)
        return self._banks[character_id]

    # ── queries ────────────────────────────────────────────────────────────

    def get_bank(self, character_id: str) -> Optional[CharacterMemoryBank]:
        """Return bank if it exists, else None."""
        return self._banks.get(character_id)

    def get_profile(self, character_id: str) -> Optional[CharacterProfile]:
        return self._profiles.get(character_id)

    def character_ids(self) -> List[str]:
        return list(self._banks.keys())

    # -- API adapters -----------------------------------------------------

    def store(
        self,
        character_id: str,
        content: str,
        memory_type: str = "fact",
        importance: float = 0.5,
        *,
        require_persistence: bool = False,
    ) -> str:
        """Return an entry ID; explicit API saves require a durable commit."""
        mem_type = MemoryType(memory_type) if memory_type in MemoryType._value2member_map_ else MemoryType.FACT
        entry = MemoryEntry(
            content=content,
            memory_type=mem_type,
            importance=max(0.0, min(1.0, float(importance))),
            source="api",
        )
        self.get_or_create_bank(character_id).add(entry, require_persistence=require_persistence)
        from .memory_access import memory_id
        return entry.address or memory_id(entry.content)

    def get_recent(self, character_id: str, limit: int = 20) -> List[Dict[str, Any]]:
        """Return recent memories for a character as serializable dictionaries.

        Reading never creates a bank: the room conductor treats every bank as a
        character, so a read for an unknown id returns nothing and leaves no trace.
        """
        bank = self._banks.get(character_id)
        return [self._entry_to_dict(entry) for entry in bank.recent(limit)] if bank is not None else []

    def find(self, character_id: str, wanted_id: str) -> Optional[Dict[str, Any]]:
        """One memory by its own id (see modules/memory_access.memory_id), or None. Never creates a bank."""
        bank = self._banks.get(character_id)
        if bank is None:
            return None
        from .memory_access import memory_id
        wanted = str(wanted_id)
        found = next((e for e in bank.all() if (e.address or memory_id(e.content)) == wanted), None)
        return None if found is None else self._entry_to_dict(found)

    def search(self, character_id: str, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        """Search a character bank and return serializable dictionaries (never creates a bank)."""
        bank = self._banks.get(character_id)
        return [self._entry_to_dict(entry) for entry in bank.search(query, limit)] if bank is not None else []

    def load_from_db(self, data_dir: Optional[Path] = None, *, limit: int = 500) -> int:
        """Reload every character's saved memories from the shared SQLite memory log."""
        db_dir = Path(data_dir) if data_dir else self._data_dir
        if db_dir is None:
            return 0

        loaded = 0
        try:
            from . import memory_engine
        except Exception:
            logger.exception("Could not import memory_engine for memory reload")
            return 0

        # Every character whose bank saved memories comes back, not only the banks that
        # already exist (before 2026-12-12 only the five built-in characters did). Only a
        # character's own bank rows load: other events filed under the same id, and any id
        # holding a person's personal-AI memories, stay out, because the room conductor
        # treats every bank as a character.
        character_ids = set(self._banks.keys())
        try:
            character_ids.update(memory_engine.character_memory_ids(db_dir))
        except Exception:
            logger.exception("Could not list characters with saved memories")
        if not character_ids:
            character_ids.update(("pete", "repeat", "sir_purfluous", "jeremy", "default"))

        for character_id in sorted(character_ids):
            try:
                rows = memory_engine.recent_character_memories(
                    db_dir, character_id=character_id, limit=min(limit, self._max_entries), working_set=True)
            except Exception:
                logger.exception("Could not load persisted memories for %s", character_id)
                continue

            bank = self.get_or_create_bank(character_id)
            from .memory_access import memory_id
            existing = {entry.event_id for entry in bank.all()}
            for row in sorted(rows, key=lambda item: item["ts"]):
                content = str(row.get("summary") or "")
                if not content.strip() or row["event_id"] in existing:
                    continue
                payload = row.get("payload") or {}
                # A record can only name its own event or its own original text.
                address = payload.get("bank_address")
                if address not in (row["event_id"], memory_id(content)):
                    address = row["event_id"] if row["occurrences"] > 1 else ""
                raw_type = str(row.get("event_type") or "fact")
                mem_type = MemoryType(raw_type) if raw_type in MemoryType._value2member_map_ else MemoryType.FACT
                entry = MemoryEntry(
                    content=content,
                    event_id=row["event_id"],
                    address=address,
                    memory_type=mem_type,
                    importance=float(payload.get("importance", 0.5)),
                    tags=list(payload.get("tags") or []),
                    source=str(payload.get("source") or row.get("feature_id") or "memory_engine"),
                    created_at=float(payload.get("created_at") or row.get("ts") or time.time()),
                )
                bank.add_loaded(entry)
                existing.add(entry.event_id)
                loaded += 1

        logger.info("Loaded %d persisted character memories", loaded)
        return loaded

    @staticmethod
    def _entry_to_dict(entry: MemoryEntry) -> Dict[str, Any]:
        from .memory_access import memory_id
        return {
            "memory_id": entry.address or memory_id(entry.content),       # a memory's own id, for asking to see that one memory
            "content": entry.content,
            "memory_type": entry.memory_type.value,
            "importance": entry.importance,
            "tags": entry.tags,
            "source": entry.source,
            "created_at": entry.created_at,
        }

    # ── bulk ops ───────────────────────────────────────────────────────────

    def snapshot(self) -> Dict[str, Any]:
        """Diagnostic snapshot for the doctor/status endpoint."""
        return {
            "characters": len(self._banks),
            "banks": {
                cid: {
                    "entries": len(bank),
                    "profile_registered": cid in self._profiles,
                }
                for cid, bank in self._banks.items()
            },
        }

    def clear(self, character_id: Optional[str] = None) -> None:
        """Clear memories. If character_id given, only that bank; else all."""
        if character_id:
            if character_id in self._banks:
                self._banks[character_id] = CharacterMemoryBank(
                    character_id,
                    self._max_entries,
                    data_dir=self._data_dir,
                )
                logger.info("Cleared memory bank for %s", character_id)
        else:
            for cid in list(self._banks):
                self._banks[cid] = CharacterMemoryBank(cid, self._max_entries, data_dir=self._data_dir)
            logger.info("Cleared all memory banks")
