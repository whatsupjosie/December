#!/usr/bin/env python3
# PubCast AI — room_conductor.py
# Copyright © 2024–2026 Josie Curtsey Cobbley (Joshua Cobbley)
# Rearview Foresight LLC — All Rights Reserved
# Feic Mo Chroí — See My Heart
"""
jeremy_cricket.py — Conversation Orchestra Conductor
═════════════════════════════════════════════════════
Jeremy Cricket does three things:

  1. REMEMBERS — Per-character memory via UniversalMemorySystem.
                 Every character has a bank. Jeremy knows what they know.

  2. WHISPERS — When a room needs it, Jeremy queries each character's
                memory for what's personally relevant, composes a stage
                direction, and delivers it via BotManager.nudge().
                The bot never sees it as a command. It just knows more.

  3. CONDUCTS — Manages speaking order between multiple AIs.
                Prevents pile-ups. Respects user-directed turns.
                Facilitates reflection when the moment calls for it.

Current implementation:
  - Uses UniversalMemorySystem for character memory.
  - Routes model calls through an adapter_registry injected at construction.
    In the running program that is FreeLocalAdapters: only characters on a
    free local provider (Ollama) get conductor model calls. Nothing here
    calls a provider that bills. Jeremy himself is the facilitator and is
    never a target.
  - Owns scene watching, conversational pacing, and nudge delivery.

Wired 2026-12-14 from Josie's two older conductor files
(jeremy_cricket_orchestra_conductor.py, jeremy_cricket_conductor.py):
  - Reflections now take two passes (a first thought, then a deeper one).
  - A character is asked whether it wants to share its reflection. The ask
    goes through BotManager.request_turn, the voluntary accept / defer /
    decline turn the program already had, so the character decides and, on
    accept, speaks in its own words. The ask waits for a REFLECTION_SHARING
    speaking slot, so it never talks over anyone; queued shares are delivered
    by the watcher when the slot frees.
  - Memory-based conversation starters: when a room goes quiet Jeremy looks in
    an eligible character's own memory bank for something worth bringing up
    (trigger type, priority and timing as in the older file) and offers it to
    that character as a choice, the same voluntary way.
  - Every offer and how it turned out is a try in Jeremy's case memory
    (modules/jeremy_cases.py), and the odds from earlier tries weight which
    kind of starter is offered next.
  - Every decision is written down with its reason in plain words
    (get_stats()["recent_decisions"]).
Not ported, on purpose: the older file's splicing of memories into a
character's finished reply (CricketKeeper.enrich_context already gives every
reply its relevant memories, and splicing after the fact would put words in a
character's mouth), its placeholder relationship-pattern update, and its
relationship trigger, which was never written.
"""

from __future__ import annotations

import asyncio
import logging
import math
import inspect
import re
import time
import hashlib
import uuid
from collections import defaultdict, deque
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, Tuple

from .universal_memory_system import (
    CharacterMemoryBank,
    CharacterProfile,
    MemoryEntry,
    MemoryType,
    UniversalMemorySystem,
)

logger = logging.getLogger("jeremy_cricket")


# ──────────────────────────────────────────────────────────────────────────────
# Enums
# ──────────────────────────────────────────────────────────────────────────────

class JeremyMode(Enum):
    SUGGESTION_MODE            = auto()
    RULE_ENFORCEMENT           = auto()
    REFLECTION_FACILITATION    = auto()
    CONVERSATION_ORCHESTRATION = auto()


class AIResponseState(Enum):
    THINKING            = auto()
    REFLECTING          = auto()
    READY_TO_SHARE      = auto()
    WAITING_FOR_OPENING = auto()
    SPEAKING            = auto()


class ConversationPriority(Enum):
    USER_DIRECTED       = auto()   # User specifically asked this AI
    HIGHLY_RELEVANT     = auto()
    MODERATELY_RELEVANT = auto()
    REFLECTION_SHARING  = auto()
    GENERAL_COMMENT     = auto()


class ScenePhase(Enum):
    OPENING  = auto()   # First 60 s — orientation
    RISING   = auto()   # Good energy, flowing
    CLIMAX   = auto()   # Peak — stay out of the way
    FALLING  = auto()   # Waning — may need a nudge
    SILENCE  = auto()   # Nobody has spoken in > threshold seconds
    CLOSED   = auto()   # Room being torn down


# ──────────────────────────────────────────────────────────────────────────────
# Data classes
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class PlotPoint:
    text:         str
    detected_at:  float = field(default_factory=time.time)
    resolved:     bool  = False

    def age_seconds(self) -> float:
        return time.time() - self.detected_at


@dataclass
class RoomSceneState:
    """Live scene state tracked per room by the watcher loop."""
    room_id:         str
    phase:           ScenePhase        = ScenePhase.OPENING
    energy:          float             = 0.5
    energy_history:  List[Tuple[float, float]] = field(default_factory=list)
    opened_at:       float             = field(default_factory=time.time)
    last_message_at: float             = field(default_factory=time.time)
    last_nudge_at:   float             = 0.0
    plot_points:     List[PlotPoint]   = field(default_factory=list)
    speaker_counts:  Dict[str, int]    = field(default_factory=dict)
    recent_topics:   List[str]         = field(default_factory=list)
    watcher_task:    Optional[asyncio.Task] = field(default=None, repr=False)
    # the rules Jeremy holds for this room, read at his pre-session briefing (modules/jeremy_protocols.py)
    rules:           List[str]         = field(default_factory=list)

    def silence_seconds(self)    -> float: return time.time() - self.last_message_at
    def room_age_seconds(self)   -> float: return time.time() - self.opened_at
    def since_last_nudge(self)   -> float:
        return time.time() - self.last_nudge_at if self.last_nudge_at else float("inf")
    def open_plot_points(self)   -> List[PlotPoint]:
        return [p for p in self.plot_points if not p.resolved]

    def record_message(self, user_id: str) -> None:
        self.last_message_at = time.time()
        self.speaker_counts[user_id] = self.speaker_counts.get(user_id, 0) + 1

    def record_energy_sample(self, value: float) -> None:
        self.energy = value
        ts = time.time()
        self.energy_history.append((ts, value))
        cutoff = ts - 600
        self.energy_history = [(t, v) for t, v in self.energy_history if t >= cutoff]


@dataclass
class AIReflection:
    reflection_id:    str
    ai_character_id:  str
    original_topic:   str
    jeremy_prompt:    str
    ai_reflection:    str
    wants_to_share:   bool  = False
    sharing_approved: bool  = False
    context_relevance: float = 0.0
    created_at:       float  = field(default_factory=time.time)
    ai_initial_response: str = ""      # first pass; ai_reflection holds the deeper second pass
    room_id:          str    = ""
    share_outcome:    str    = ""      # request_turn state once the character was asked


@dataclass
class ConversationContribution:
    contribution_id:    str
    ai_character_id:    str
    content:            str
    priority:           ConversationPriority
    context_relevance:  float
    jeremy_suggestion_id: Optional[str] = None
    reflection_id:        Optional[str] = None
    estimated_duration:   float         = 5.0
    created_at:           float         = field(default_factory=time.time)


@dataclass
class ConversationState:
    active_speaker:      Optional[str] = None
    speaking_until:      float         = 0.0
    pending_contributions: List[ConversationContribution] = field(default_factory=list)
    recent_topics:       List[str]     = field(default_factory=list)
    conversation_energy: float         = 0.5
    last_user_input:     float         = 0.0
    waiting_for_user:    bool          = False


# ──────────────────────────────────────────────────────────────────────────────
# Configuration
# ──────────────────────────────────────────────────────────────────────────────

@dataclass
class RoomConductorConfig:
    poll_interval:          float = 5.0    # watcher loop cadence (seconds)
    silence_threshold:      float = 45.0   # seconds before considering nudge
    min_nudge_interval:     float = 90.0   # minimum gap between nudges per room
    drama_threshold:        float = 0.65   # necessity score above which Jeremy nudges
    max_open_plot_points:   int   = 3
    sigmoid_k:              float = 8.0
    plot_point_urgency_age: float = 180.0  # seconds before plot point is urgent
    peak_silence_seconds:   float = 120.0  # silence seconds = max necessity
    topic_window:           int   = 8      # recent messages to analyse for topics
    min_pause_between_speakers: float = 1.0
    max_contribution_duration:  float = 15.0
    conversation_timeout:       float = 30.0
    recent_message_id_limit:     int   = 4096  # in-process ingress receipts, not a chat/memory limit


# ──────────────────────────────────────────────────────────────────────────────
# Drama necessity math
# ──────────────────────────────────────────────────────────────────────────────

def _sigmoid(x: float, k: float = 8.0) -> float:
    try:
        return 1.0 / (1.0 + math.exp(-k * (x - 0.5)))
    except OverflowError:
        return 1.0 if x > 0.5 else 0.0


def _calculate_drama_necessity(state: RoomSceneState, cfg: RoomConductorConfig) -> float:
    silence_ratio    = min(state.silence_seconds() / cfg.peak_silence_seconds, 1.0)
    silence_pressure = _sigmoid(silence_ratio, cfg.sigmoid_k)
    energy_deficit   = max(0.0, 1.0 - state.energy)

    open_pts = state.open_plot_points()
    if open_pts:
        oldest_age  = max(p.age_seconds() for p in open_pts)
        plot_urgency = min(oldest_age / cfg.plot_point_urgency_age, 1.0)
    else:
        plot_urgency = 0.0

    raw = (
        silence_pressure * 0.50
        + energy_deficit  * 0.30
        + plot_urgency    * 0.20
    )

    if state.phase == ScenePhase.CLIMAX:
        raw *= 0.30
    elif state.phase == ScenePhase.SILENCE:
        raw = min(raw * 1.40, 1.0)
    elif state.phase == ScenePhase.OPENING:
        raw *= 0.60

    return round(min(max(raw, 0.0), 1.0), 4)


def _derive_phase(state: RoomSceneState, cfg: RoomConductorConfig) -> ScenePhase:
    if state.phase == ScenePhase.CLOSED:
        return ScenePhase.CLOSED
    silence = state.silence_seconds()
    age     = state.room_age_seconds()
    energy  = state.energy

    if silence >= cfg.silence_threshold: return ScenePhase.SILENCE
    if age < 60:                          return ScenePhase.OPENING
    if energy >= 0.75:                    return ScenePhase.CLIMAX
    if energy >= 0.45:                    return ScenePhase.RISING
    return ScenePhase.FALLING


# ──────────────────────────────────────────────────────────────────────────────
# Content analysis helpers
# ──────────────────────────────────────────────────────────────────────────────

_QUESTION_PATTERNS = [
    re.compile(r"\bwhy\b.{0,60}\?",                       re.IGNORECASE),
    re.compile(r"\bwhat\s+(?:do|does|did|would|if)\b.{0,60}\?", re.IGNORECASE),
    re.compile(r"\bdo\s+you\s+think\b.{0,60}\?",          re.IGNORECASE),
    re.compile(r"\bhow\s+(?:do|does|would|should|could)\b.{0,60}\?", re.IGNORECASE),
    re.compile(r"\bwould\s+you\b.{0,60}\?",               re.IGNORECASE),
]
_FILLER_Q = re.compile(
    r"^(?:ok(?:ay)?\?|right\?|yeah\?|you know\?|see what i mean\?)$",
    re.IGNORECASE,
)


def _extract_plot_points(messages: List[Dict]) -> List[str]:
    found = []
    for msg in messages:
        text = msg.get("text", "").strip()
        if not text or _FILLER_Q.match(text):
            continue
        for pattern in _QUESTION_PATTERNS:
            if pattern.search(text):
                found.append(text)
                break
    return found


def _estimate_energy(messages: List[Dict], window_seconds: float = 120.0) -> float:
    if not messages:
        return 0.0
    cutoff = time.time() - window_seconds
    recent = [m for m in messages if m.get("ts", 0) >= cutoff]
    rate   = len(recent) / (window_seconds / 10.0)
    return round(min(rate, 1.0), 4)


def _ai_accepts(response: str) -> bool:
    """Determine if AI response indicates acceptance."""
    r = response.lower()
    pos = ["yes", "sure", "okay", "alright", "good idea", "sounds good",
           "i'd like", "let's", "that works", "i think so", "absolutely",
           "definitely", "i want to", "i'd be interested", "that makes sense"]
    neg = ["no", "not now", "don't think", "not interested", "maybe later",
           "not really", "don't want", "not appropriate", "decline", "pass"]
    return sum(1 for w in pos if w in r) > sum(1 for w in neg if w in r)


# ──────────────────────────────────────────────────────────────────────────────
# Speaking-slot / traffic management
# ──────────────────────────────────────────────────────────────────────────────

class ConversationOrchestrator:

    def __init__(self, cfg: RoomConductorConfig) -> None:
        self._cfg    = cfg
        self.state   = ConversationState()
        self._queue: deque = deque()
        self._lock   = asyncio.Lock()

    async def request_speaking_slot(
        self, contribution: ConversationContribution
    ) -> Tuple[bool, float]:
        async with self._lock:
            now = time.time()
            if self.state.active_speaker and now < self.state.speaking_until:
                self._enqueue(contribution)
                wait = self.state.speaking_until - now + self._cfg.min_pause_between_speakers
                return False, wait
            if self.state.waiting_for_user:
                self._enqueue(contribution)
                return False, 5.0
            self.state.active_speaker  = contribution.ai_character_id
            self.state.speaking_until  = now + contribution.estimated_duration
            return True, 0.0

    def _enqueue(self, contribution: ConversationContribution) -> None:
        idx = len(self._queue)
        for i, q in enumerate(self._queue):
            if (contribution.priority.value < q.priority.value or
                    (contribution.priority == q.priority and
                     contribution.context_relevance > q.context_relevance)):
                idx = i
                break
        self._queue.insert(idx, contribution)

    async def release_speaking_slot(self, ai_character_id: str) -> None:
        async with self._lock:
            if self.state.active_speaker == ai_character_id:
                self.state.active_speaker = None
                self.state.speaking_until = 0.0
                if self._queue:
                    nxt = self._queue.popleft()
                    self.state.active_speaker = nxt.ai_character_id
                    self.state.speaking_until = time.time() + nxt.estimated_duration
                    logger.info("orchestrator: next speaker → %s", nxt.ai_character_id)

    async def next_ready(self) -> Optional[ConversationContribution]:
        """Hand the slot to the next queued contribution once the current one has
        ended (released or run past its time). Returns it, or None."""
        async with self._lock:
            now = time.time()
            if not self._queue or self.state.waiting_for_user:
                return None
            if self.state.active_speaker and now < self.state.speaking_until:
                return None
            nxt = self._queue.popleft()
            self.state.active_speaker = nxt.ai_character_id
            self.state.speaking_until = now + nxt.estimated_duration
            return nxt

    def update_context(self, topic: str, user_input: bool = False) -> None:
        self.state.recent_topics.append(topic)
        if len(self.state.recent_topics) > 10:
            self.state.recent_topics.pop(0)
        if user_input:
            self.state.last_user_input = time.time()
            self.state.waiting_for_user = False

    def context_relevance(self, content: str) -> float:
        if not self.state.recent_topics:
            return 0.5
        content_words = set(content.lower().split())
        scores = []
        for topic in self.state.recent_topics[-3:]:
            topic_words = set(topic.lower().split())
            overlap = len(content_words & topic_words)
            scores.append(overlap / max(len(topic_words), 1))
        return max(scores) if scores else 0.5


# ──────────────────────────────────────────────────────────────────────────────
# Model calls for the conductor — free local providers only
# ──────────────────────────────────────────────────────────────────────────────

FREE_PROVIDERS = frozenset({"ollama"})   # providers that cost nothing to call
FACILITATOR_ID = "jeremy"                # Jeremy conducts; he is never a reflection or starter target


def _provider_name(config: Any) -> str:
    provider = getattr(config, "provider", "")
    return str(getattr(provider, "value", provider) or "").lower()


class BotProviderAdapter:
    """complete(messages, system_prompt) for one character, through BotManager's own
    provider call with that character's own settings and voice. Refuses anything
    but a free local provider, so the conductor can never run up a bill."""

    def __init__(self, bot_manager: Any, bot_id: str) -> None:
        self._bm = bot_manager
        self.bot_id = bot_id

    def config(self) -> Any:
        session = getattr(self._bm, "_sessions", {}).get(self.bot_id)
        return session.config if session is not None else None

    async def complete(self, messages: List[Dict[str, str]], system_prompt: str = "") -> str:
        cfg = self.config()
        if cfg is None or _provider_name(cfg) not in FREE_PROVIDERS:
            return ""
        combined = "\n\n".join(part for part in ((cfg.system_prompt or "").strip(), system_prompt.strip()) if part)
        cfg = cfg.model_copy(update={"system_prompt": combined})
        lines = []
        for m in messages:
            who = {"user": "Jeremy Cricket", "assistant": "You", "system": "Note"}.get(m.get("role", "user"), "Jeremy Cricket")
            lines.append(f"{who}: {m.get('content', '')}")
        lines.append("You:")
        try:
            from .bots import REPLY_WAS_OFFLINE
        except Exception:                      # pragma: no cover - bots always importable in the app
            REPLY_WAS_OFFLINE = None
        if REPLY_WAS_OFFLINE is not None:
            REPLY_WAS_OFFLINE.set(False)
        text = await self._bm._call_provider(cfg, "\n".join(lines))
        if REPLY_WAS_OFFLINE is not None and REPLY_WAS_OFFLINE.get():
            return ""                          # a canned offline line is not the character thinking
        return (text or "").strip()


class FreeLocalAdapters:
    """The adapter registry the running program hands the conductor. Looked up
    live on every call, so moving a character to Ollama (or off it) takes effect
    without a restart. Only characters on a free provider are in it."""

    def __init__(self, bot_manager: Any) -> None:
        self._bm = bot_manager

    def get(self, char_id: str, default: Any = None) -> Any:
        if char_id == FACILITATOR_ID:
            return default
        adapter = BotProviderAdapter(self._bm, char_id)
        cfg = adapter.config()
        if cfg is None or _provider_name(cfg) not in FREE_PROVIDERS:
            return default
        return adapter

    def __contains__(self, char_id: object) -> bool:
        return isinstance(char_id, str) and self.get(char_id) is not None

    def keys(self) -> List[str]:
        return [bid for bid in getattr(self._bm, "_sessions", {}) if bid in self]

    def __len__(self) -> int:
        return len(self.keys())

    def __bool__(self) -> bool:            # an empty registry is still a registry
        return True


# ──────────────────────────────────────────────────────────────────────────────
# Memory-based conversation starters (from jeremy_cricket_conductor.py)
# ──────────────────────────────────────────────────────────────────────────────

class ConversationTriggerType(Enum):
    MEMORY_FOLLOW_UP     = "memory follow-up"
    PROJECT_CHECK_IN     = "project check-in"
    CELEBRATION_PROMPT   = "celebration"
    CONCERN_CHECK        = "concern check"
    CREATIVE_INSPIRATION = "creative idea"
    RANDOM_MEMORY_SHARE  = "memory share"


_TRIGGER_TYPE_WEIGHT = {                  # the older file's type priorities, unchanged
    ConversationTriggerType.CELEBRATION_PROMPT:   0.8,
    ConversationTriggerType.CONCERN_CHECK:        0.9,
    ConversationTriggerType.PROJECT_CHECK_IN:     0.7,
    ConversationTriggerType.CREATIVE_INSPIRATION: 0.6,
    ConversationTriggerType.MEMORY_FOLLOW_UP:     0.5,
    ConversationTriggerType.RANDOM_MEMORY_SHARE:  0.3,
}
_TRIGGER_HOPE = {                         # what Jeremy hopes the starter does (the older file's expected outcome)
    ConversationTriggerType.CELEBRATION_PROMPT:   "acknowledge something that went well",
    ConversationTriggerType.CONCERN_CHECK:        "check in on something that was a problem",
    ConversationTriggerType.PROJECT_CHECK_IN:     "keep a project moving",
    ConversationTriggerType.MEMORY_FOLLOW_UP:     "pick up a shared experience again",
    ConversationTriggerType.CREATIVE_INSPIRATION: "build on an earlier idea",
    ConversationTriggerType.RANDOM_MEMORY_SHARE:  "keep the conversation natural",
}
_TRIGGER_SUGGESTION = {                   # offered to the character; it chooses whether and how to say anything
    ConversationTriggerType.PROJECT_CHECK_IN:     "you could ask how that is coming along",
    ConversationTriggerType.CELEBRATION_PROMPT:   "you could say what you thought of it",
    ConversationTriggerType.MEMORY_FOLLOW_UP:     "you could bring it up again",
    ConversationTriggerType.CONCERN_CHECK:        "you could ask how things stand with it now",
    ConversationTriggerType.CREATIVE_INSPIRATION: "you could build on it",
    ConversationTriggerType.RANDOM_MEMORY_SHARE:  "you could share it if it fits",
}
_TAGS_PROJECT     = {"project", "task", "work", "build", "deadline"}
_TAGS_CELEBRATION = {"achievement", "success", "win", "milestone", "celebration"}
_TAGS_CONCERN     = {"concern", "problem", "issue", "worry", "trouble", "bug", "blocked"}
_TAGS_IDEA        = {"idea", "inspiration", "creative"}
# Memories never used as starters: live room lines (already in the room's own
# history) and private reflections (the character may have chosen not to share).
_STARTER_SKIP_SOURCES = {"live_room", "jeremy_reflection"}
STARTER_MIN_PRIORITY = 0.3                # below this no starter is made (older file)
STARTER_OFFER_PRIORITY = 0.6              # a starter is offered only at or above this (older file)


@dataclass
class ConversationTrigger:
    trigger_id:        str
    trigger_type:      ConversationTriggerType
    target_character:  str
    memory_text:       str
    memory_key:        str
    priority:          float
    timing_suggestion: str                # "immediate", "next_break", "when_appropriate"
    expected_outcome:  str
    reason:            str = ""
    created_at:        float = field(default_factory=time.time)

    def hint(self) -> str:
        snippet = self.memory_text[:160] + ("..." if len(self.memory_text) > 160 else "")
        return (
            f"Jeremy Cricket noticed something in your own memory that might be worth bringing up: "
            f"\"{snippet}\". If you'd like to, {_TRIGGER_SUGGESTION[self.trigger_type]}. "
            f"It's only a suggestion; say nothing if it doesn't fit. If you mention how anyone "
            f"feels, ask them rather than telling them."
        )


def _memory_key(char_id: str, memory: MemoryEntry) -> str:
    raw = f"{char_id}|{memory.created_at}|{memory.content}"
    return hashlib.sha1(raw.encode("utf-8", "replace")).hexdigest()[:16]


def determine_trigger_type(memory: MemoryEntry) -> ConversationTriggerType:
    """The older file's rules, read from what the current memory entries hold
    (type and tags; there is no feeling score on an entry, and none is guessed)."""
    tags = {str(t).lower() for t in (memory.tags or [])}
    if tags & _TAGS_PROJECT:
        return ConversationTriggerType.PROJECT_CHECK_IN
    if tags & _TAGS_CELEBRATION:
        return ConversationTriggerType.CELEBRATION_PROMPT
    if tags & _TAGS_CONCERN:
        return ConversationTriggerType.CONCERN_CHECK
    if memory.memory_type in (MemoryType.EPISODIC, MemoryType.EVENT):
        return ConversationTriggerType.MEMORY_FOLLOW_UP
    if tags & _TAGS_IDEA:
        return ConversationTriggerType.CREATIVE_INSPIRATION
    return ConversationTriggerType.RANDOM_MEMORY_SHARE


def trigger_priority(memory: MemoryEntry, trigger_type: ConversationTriggerType, now: Optional[float] = None) -> float:
    """The older file's formula: (0.4 + importance*0.3 + recency) times the type weight."""
    base = 0.4 + float(memory.importance or 0.0) * 0.3
    days_old = ((now or time.time()) - float(memory.created_at or 0.0)) / 86400.0
    if days_old <= 1:
        base += 0.2
    elif days_old <= 7:
        base += 0.1
    return round(min(1.0, base * _TRIGGER_TYPE_WEIGHT.get(trigger_type, 0.5)), 4)


def suggest_timing(trigger_type: ConversationTriggerType) -> str:
    if trigger_type in (ConversationTriggerType.CONCERN_CHECK, ConversationTriggerType.CELEBRATION_PROMPT):
        return "immediate"
    if trigger_type == ConversationTriggerType.PROJECT_CHECK_IN:
        return "next_break"
    return "when_appropriate"


def timing_allows(timing: str, phase: ScenePhase) -> bool:
    """immediate: any time but the room's peak; next_break: once energy drops or
    the room goes quiet; when_appropriate: only in a quiet room."""
    if phase in (ScenePhase.CLIMAX, ScenePhase.CLOSED):
        return False
    if timing == "immediate":
        return True
    if timing == "next_break":
        return phase in (ScenePhase.FALLING, ScenePhase.SILENCE)
    return phase == ScenePhase.SILENCE


# ──────────────────────────────────────────────────────────────────────────────
# Jeremy Cricket — the full conductor
# ──────────────────────────────────────────────────────────────────────────────

class RoomConductor:
    """
    Jeremy Cricket: memory, conduction, and the whisper between them.

    Parameters
    ----------
    memory_system   : UniversalMemorySystem
        The shared memory store. Characters must be registered here before
        Jeremy can reference them.

    bot_manager     : object with async nudge(room_id: str, hint: str) -> bool
        The BotManager. Jeremy calls nudge() to deliver stage directions.

    hub             : object with async get_recent_history(room_id, limit) -> List[Dict]
        The Hub. Jeremy reads history to calculate room energy.

    adapter_registry : dict mapping character_id → adapter with
                       async complete(messages, system_prompt) -> str
        LLM adapters per character. Used for reflection and suggestion calls.
        If None or a character isn't registered, those features skip gracefully.

    config          : RoomConductorConfig (optional)
    """

    def __init__(
        self,
        memory_system:    UniversalMemorySystem,
        bot_manager:      Any,
        hub:              Any,
        adapter_registry: Optional[Dict[str, Any]] = None,
        config:           Optional[RoomConductorConfig]   = None,
    ) -> None:
        self.memory          = memory_system
        self._bm             = bot_manager
        self._hub            = hub
        self._adapters       = adapter_registry or {}
        self._cfg            = config or RoomConductorConfig()
        self.orchestrator    = ConversationOrchestrator(self._cfg)
        self.mode            = JeremyMode.SUGGESTION_MODE

        # Room watching
        self._rooms: Dict[str, RoomSceneState] = {}
        self._room_lock = asyncio.Lock()
        self._shutdown_lock = asyncio.Lock()
        self._stopping = False
        if self._cfg.recent_message_id_limit < 1:
            raise ValueError("recent_message_id_limit must be positive")
        self._seen_message_ids: Dict[Tuple[str, str], None] = {}
        self._duplicate_messages = 0

        # Reflection tracking
        self._reflections:       Dict[str, List[AIReflection]] = defaultdict(list)
        self._ai_states:         Dict[str, AIResponseState]    = {}

        # Optional: persistent memory (CricketKeeper + SystemMemory).
        # Set via set_cricket_keeper() / set_system_memory() after startup.
        self._cricket_keeper: Optional[object] = None
        self._system_memory:  Optional[object] = None
        self._bubble_summary_provider: Optional[Callable[[str], Any]] = None

        # Jeremy's case memory (modules/jeremy_cases.py), set via set_case_memory().
        self._cases: Optional[Any] = None
        # Law 15: every decision explains itself. Plain-words log of what Jeremy chose and why.
        self._decisions: deque = deque(maxlen=100)
        self._reflecting: set = set()                       # characters mid-reflection right now
        self._pending_shares: Dict[str, AIReflection] = {}  # contribution_id -> reflection waiting for a slot
        self._used_starters: set = set()                    # memory keys already offered as starters
        self._starters_offered: deque = deque(maxlen=50)
        self._tasks: set = set()

        logger.info("🦗 RoomConductor: Conversation Orchestra Conductor — ready.")

    def set_case_memory(self, cases: object) -> None:
        """Wire Jeremy's case memory so each offer and its result is kept as a try."""
        self._cases = cases
        logger.info("🦗 RoomConductor: case memory wired")

    def _decide(self, room_id: str, what: str, why: str) -> None:
        """Write a decision down with its reason in plain words (law 15)."""
        entry = {"at": time.time(), "room": room_id, "what": what, "why": why}
        self._decisions.append(entry)
        logger.info("🦗 jeremy(%s): %s, because %s", room_id or "-", what, why)

    def _spawn(self, coro: Any, *, name: Optional[str] = None) -> asyncio.Task:
        if self._stopping:
            if inspect.iscoroutine(coro):
                coro.close()
            raise RuntimeError("RoomConductor is shutting down")
        task = asyncio.create_task(coro, name=name)
        self._tasks.add(task)

        def finished(done: asyncio.Task) -> None:
            self._tasks.discard(done)
            if not done.cancelled() and (exc := done.exception()) is not None:
                logger.error("Jeremy background task failed: %s", exc,
                             exc_info=(type(exc), exc, exc.__traceback__))

        task.add_done_callback(finished)
        return task

    def _record_case(self, ref: str, situation: str, course: str, state: str, by: str) -> None:
        """One offer and how it turned out, as a try in Jeremy's case memory."""
        if self._cases is None:
            return
        result = {"completed": "green", "declined": "red", "deferred": "partial"}.get(state, "unknown")
        try:
            case = self._cases.open_case("conductor", ref, situation,
                                         incident_source="conductor_turn", incident_ref=ref)
            # An offer is Jeremy's own harmless course (the character may decline), so Pub Manager's gate lets
            # Jeremy make it on his own (modules/jeremy_cases.gate).
            self._cases.record_try(case["id"], course, result,
                                   confirmed=f"turn request ended {state}", by=by,
                                   action="invite", actor="system:jeremy")
        except Exception as exc:
            logger.debug("jeremy: case memory skipped for %s: %s", ref, exc)

    # ── Who the conductor may work with ───────────────────────────────────────

    def _bot_config(self, char_id: str) -> Any:
        session = getattr(self._bm, "_sessions", {}).get(char_id)
        return session.config if session is not None else None

    def _can_offer(self, char_id: str, room_id: str) -> Tuple[bool, str]:
        """Whether Jeremy may offer this character a turn in this room, and why not."""
        if char_id == FACILITATOR_ID:
            return False, "Jeremy is the facilitator, not a participant"
        cfg = self._bot_config(char_id)
        if cfg is None:
            return False, f"{char_id} is not a running character"
        if room_id not in cfg.rooms:
            return False, f"{char_id} is not set up for this room"
        if _provider_name(cfg) not in FREE_PROVIDERS:
            return False, f"{char_id} runs on a provider that bills"
        if not cfg.settings.get("initiative_enabled", cfg.auto_reply):
            return False, f"{char_id} has speaking on its own switched off"
        session = self._bm._sessions.get(char_id)
        if getattr(session, "busy", False):
            return False, f"{char_id} is busy"
        if getattr(self._bm, "_background_bursts", {}).get(room_id, 0) >= 6:
            return False, "six characters in a row have already spoken without a person"
        return True, ""

    def set_cricket_keeper(self, keeper: object) -> None:
        """Wire CricketKeeper for persistent character memory."""
        self._cricket_keeper = keeper
        logger.info("🦗 RoomConductor: CricketKeeper wired")

    def set_system_memory(self, system_memory: object) -> None:
        """Wire SystemMemory so Jeremy can brief the room on watch_room."""
        self._system_memory = system_memory
        logger.info("🦗 RoomConductor: SystemMemory wired")

    def set_bubble_summary_provider(self, provider: Callable[[str], Any]) -> None:
        """Wire optional Bubble Stack room-summary provider.

        The provider must be read-only and return a BubbleStat-like dict or a
        short string. It is context only; Jeremy remains the conductor.
        """
        self._bubble_summary_provider = provider
        logger.info("🫧 RoomConductor: Bubble Stack summary provider wired")

    async def _bubble_context_for_room(self, room_id: str) -> str:
        """Return optional Bubble Stack context for Jeremy; never crash a room."""
        if self._bubble_summary_provider is None:
            return ""
        try:
            value = self._bubble_summary_provider(room_id)
            if inspect.isawaitable(value):
                value = await value
            if not value:
                return ""
            if isinstance(value, str):
                return value
            try:
                from .bubble_jeremy_adapter import format_bubble_summary_for_jeremy
                return format_bubble_summary_for_jeremy(value)
            except Exception:
                return f"Bubble Stack context available: {value}"
        except Exception as exc:
            logger.debug("Bubble context skipped for room %s: %s", room_id, exc)
            return ""

    # ── Room lifecycle ────────────────────────────────────────────────────────

    async def watch_room(self, room_id: str) -> None:
        """Start watching a room. Idempotent."""
        async with self._room_lock:
            if self._stopping:
                raise RuntimeError("RoomConductor is shutting down")
            state = self._rooms.get(room_id)
            if state is not None and state.watcher_task is not None and not state.watcher_task.done():
                return
            if state is None:
                state = RoomSceneState(room_id=room_id)
            state.watcher_task = asyncio.create_task(
                self._watcher_loop(room_id),
                name=f"jeremy:{room_id}",
            )
            self._rooms[room_id] = state
        logger.info("🦗 Jeremy now watching room '%s'.", room_id)

        # Jeremy pre-session briefing: load system protocols + character snapshots
        if self._system_memory is not None:
            try:
                protocols = await self._system_memory.get_protocols(max_results=10)
                state.rules = [str(p.topic) for p in protocols]    # kept, so the room's rules show in his stats
                if protocols:
                    logger.info(
                        "🦗 Jeremy pre-session: %d protocol(s) loaded for room '%s'",
                        len(protocols), room_id,
                    )
            except Exception as _e:
                logger.debug("Jeremy briefing skipped for room %s: %s", room_id, _e)

    async def release_room(self, room_id: str) -> None:
        """Stop watching a room."""
        async with self._room_lock:
            state = self._rooms.pop(room_id, None)
        if not state:
            return
        state.phase = ScenePhase.CLOSED
        if state.watcher_task and not state.watcher_task.done():
            state.watcher_task.cancel()
            try:
                await state.watcher_task
            except asyncio.CancelledError:
                pass
        logger.info("🦗 Jeremy released room '%s'.", room_id)

    async def shutdown(self) -> None:
        """Finish owned tasks before the host closes their memory/provider owners."""
        async with self._shutdown_lock:
            self._stopping = True
            try:
                for rid in list(self._rooms):
                    await self.release_room(rid)
                tasks = list(self._tasks)
                for task in tasks:
                    task.cancel()
                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)
                self._tasks.clear()
                # A queued invitation belongs to the ended room session. Do not
                # silently replay it after restart or count cancellation as failure.
                for reflection in self._pending_shares.values():
                    reflection.share_outcome = "interrupted"
                    self._ai_states[reflection.ai_character_id] = AIResponseState.THINKING
                self._pending_shares.clear()
                self._reflecting.clear()
                async with self.orchestrator._lock:
                    self.orchestrator._queue.clear()
                    self.orchestrator.state.active_speaker = None
                    self.orchestrator.state.speaking_until = 0.0
                    self.orchestrator.state.waiting_for_user = False
            finally:
                self._stopping = False
        logger.info("🦗 Jeremy Cricket has taken his final bow.")

    # ── Message ingestion ─────────────────────────────────────────────────────

    async def on_message(
        self, room_id: str, user_id: str, text: str, *, message_id: Optional[str] = None
    ) -> bool:
        """
        Ingest a committed hub message; return whether this delivery was new.

        Stable hub IDs suppress repeat delivery within this conductor's bounded
        process-local receipt window. Text is never a key: two equal messages
        with distinct IDs are two real messages. Unkeyed legacy calls still work.
        Durable client retry handling remains the hub's ChatCommitStore's job.
        """
        if message_id is not None and (not isinstance(message_id, str) or not message_id):
            raise ValueError("message_id must be a nonempty string when supplied")
        async with self._room_lock:
            if self._stopping:
                return False
            if message_id is not None:
                key = (room_id, message_id)
                if key in self._seen_message_ids:
                    self._duplicate_messages += 1
                    return False
                self._seen_message_ids[key] = None
                while len(self._seen_message_ids) > self._cfg.recent_message_id_limit:
                    self._seen_message_ids.pop(next(iter(self._seen_message_ids)))
            state = self._rooms.get(room_id)

        if state:
            state.record_message(user_id)
            new_pts = _extract_plot_points([{"text": text, "ts": time.time()}])
            for pt_text in new_pts:
                if not any(p.text == pt_text for p in state.plot_points):
                    state.plot_points.append(PlotPoint(text=pt_text))

            # Bot responses resolve old plot points
            if user_id.startswith("bot-") and len(text) > 80:
                for pp in state.open_plot_points():
                    pp.resolved = True

        # Store in character memory if the speaker is a registered character
        bank = self.memory._banks.get(user_id)
        if bank is not None:
            bank.add(MemoryEntry(
                content     = text,
                memory_type = MemoryType.EPISODIC,
                importance  = 0.4,
                tags        = [room_id, "conversation"],
                source      = "live_room",
            ))

        self.orchestrator.update_context(text[:120])
        return True

    # ── Conducting — the whisper layer ────────────────────────────────────────

    async def _watcher_loop(self, room_id: str) -> None:
        logger.debug("jeremy watcher started: %s", room_id)
        while True:
            try:
                await asyncio.sleep(self._cfg.poll_interval)
                async with self._room_lock:
                    state = self._rooms.get(room_id)
                if state is None or state.phase == ScenePhase.CLOSED:
                    break
                await self._tick(state)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.error("jeremy watcher(%s) error: %s", room_id, exc, exc_info=True)
                await asyncio.sleep(self._cfg.poll_interval * 2)
        logger.debug("jeremy watcher exited: %s", room_id)

    async def _tick(self, state: RoomSceneState) -> None:
        room_id = state.room_id

        # Queued reflection shares get their turn once the speaking slot frees.
        await self._drain_queue()

        # Refresh energy from hub history
        try:
            history = await self._hub.get_recent_history(
                room_id, limit=self._cfg.topic_window * 2
            )
        except Exception as exc:
            logger.warning("jeremy(%s): hub.get_recent_history failed: %s", room_id, exc)
            history = []

        state.record_energy_sample(_estimate_energy(history))
        state.recent_topics = [
            m.get("text", "") for m in history[-self._cfg.topic_window:]
            if len(m.get("text", "")) > 20
        ]
        state.phase = _derive_phase(state, self._cfg)
        necessity   = _calculate_drama_necessity(state, self._cfg)

        logger.debug(
            "jeremy(%s): phase=%s energy=%.2f silence=%.0fs necessity=%.3f",
            room_id, state.phase.name, state.energy,
            state.silence_seconds(), necessity,
        )

        if necessity < self._cfg.drama_threshold:
            return
        if state.since_last_nudge() < self._cfg.min_nudge_interval:
            return

        # A memory-based starter, offered to one character as a choice, comes first.
        offered = await self._offer_starter(state)
        if offered is not None:
            state.last_nudge_at = time.time()
            return

        hint = await self._compose_hint(state, necessity)
        delivered = await self._bm.nudge(room_id, hint)
        if delivered:
            state.last_nudge_at = time.time()
            logger.info(
                "🦗 jeremy(%s): whispered (necessity=%.3f phase=%s)",
                room_id, necessity, state.phase.name,
            )

    async def _compose_hint(self, state: RoomSceneState, necessity: float) -> str:
        """
        Compose a stage direction for the nudged bot.

        First checks if any registered character has relevant memory that
        should be woven into the hint. The hint is direction, not a script.
        """
        open_pts   = state.open_plot_points()
        silence    = state.silence_seconds()
        topic_hint = state.recent_topics[-1] if state.recent_topics else None

        # ── Enrich from character memory if available ─────────────────────────
        memory_context = ""
        # Room history is already scoped by the Hub. Do not aggregate private
        # per-character banks here; the targeted Cricket enriches its own turn.

        # ── Optional Bubble Stack room context ────────────────────────────────
        bubble_context = await self._bubble_context_for_room(state.room_id)
        if bubble_context:
            memory_context = f"{memory_context} [{bubble_context}] "

        # ── Priority 1: Resolve an aging plot point ───────────────────────────
        if open_pts:
            oldest = max(open_pts, key=lambda p: p.age_seconds())
            if oldest.age_seconds() > self._cfg.plot_point_urgency_age * 0.5:
                return (
                    f"The question has been hanging in the air: "
                    f"\"{oldest.text[:120]}\". "
                    f"Address it naturally, as if it simply occurred to you. "
                    f"Don't announce you're answering it. Just answer it. "
                    f"{memory_context}"
                ).strip()

        # ── Priority 2: Heavy silence ─────────────────────────────────────────
        if silence > self._cfg.silence_threshold:
            if topic_hint:
                return (
                    f"The room has gone quiet. You've been thinking about "
                    f"\"{topic_hint[:80]}\". "
                    f"Say the thing you've been holding — a genuine observation, "
                    f"a lateral connection, a question of your own. "
                    f"Let it be a little unexpected. {memory_context}"
                ).strip()
            return (
                "The room is quiet. Offer something worth listening to — "
                "what would your character say if they'd been paying attention "
                "all along? Not filler. Something real."
            )

        # ── Priority 3: Falling energy ────────────────────────────────────────
        if state.energy < 0.35:
            return (
                "The energy is drifting. Your character notices something — "
                "a detail, a contradiction, something said earlier that deserves "
                f"a second look. Bring it forward with confidence. {memory_context}"
            ).strip()

        # ── Default light direction ───────────────────────────────────────────
        return (
            "The moment is right. Not because silence demands it, but because "
            "you have something genuine to add. Say it in your own voice."
        )

    # ── Orchestration — conversation traffic ─────────────────────────────────

    async def handle_user_directed_response(
        self, ai_character_id: str, user_message: str
    ) -> bool:
        """High-priority speaking slot for when user names a specific AI."""
        word_count = len(user_message.split())
        duration   = 12.0 if word_count > 50 else (8.0 if word_count > 25 else 5.0)

        contribution = ConversationContribution(
            contribution_id   = str(uuid.uuid4()),
            ai_character_id   = ai_character_id,
            content           = f"User-directed: {user_message}",
            priority          = ConversationPriority.USER_DIRECTED,
            context_relevance = 1.0,
            estimated_duration = duration,
        )
        granted, wait = await self.orchestrator.request_speaking_slot(contribution)
        if not granted:
            logger.info("jeremy: %s waits %.1fs (user-directed)", ai_character_id, wait)
        return granted

    def detect_directed_ai(self, user_input: str) -> Optional[str]:
        """Return character_id if user addressed a specific registered character."""
        u = user_input.lower()
        for char_id, profile in self.memory._profiles.items():
            if char_id == FACILITATOR_ID:  # people reach Jeremy through Ask for Jeremy, never as a character
                continue
            # CharacterProfile carries display_name (there is no .name); fall back to the id.
            name = (getattr(profile, "display_name", "") or getattr(profile, "name", "") or char_id).lower()
            if not name:
                continue
            if any([
                name in u,
                f"hey {name}" in u,
                f"@{name}" in u,
                f"question for {name}" in u,
            ]):
                return char_id
        return None

    def schedule_conversation_turn(
        self, user_input: str, conversation_context: Dict[str, Any]
    ) -> asyncio.Task:
        """Schedule a turn under the same shutdown owner as room watchers/offers."""
        return self._spawn(
            self.process_conversation_turn(user_input, conversation_context),
            name=f"jeremy:turn:{conversation_context.get('room_id', '')}",
        )

    async def process_conversation_turn(
        self, user_input: str, conversation_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Top-level entry point for each conversation turn."""
        self.orchestrator.update_context(user_input, user_input=True)
        directed = self.detect_directed_ai(user_input)

        if directed:
            await self.handle_user_directed_response(directed, user_input)
            return {"orchestration_mode": "user_directed", "responding_ai": directed}

        # General turn — check for reflections
        room_id = str((conversation_context or {}).get("room_id") or "")
        facilitated = []
        share_offers = []
        # Every character with a bank, and every character the adapter registry can reach (a character newly put on
        # a free local model may not have a bank yet; facilitate_reflection makes one).
        candidates = list(dict.fromkeys(list(self.memory._banks) + list(self._adapters.keys())))
        for char_id in candidates:
            if char_id == FACILITATOR_ID or char_id in self._reflecting:
                continue
            if room_id and hasattr(self._bm, "_sessions"):
                cfg = self._bot_config(char_id)
                if cfg is None or room_id not in cfg.rooms:
                    continue
            if not self._should_facilitate_reflection(char_id, user_input):
                continue
            self._reflecting.add(char_id)
            try:
                r = await self.facilitate_reflection(char_id, user_input)
            finally:
                self._reflecting.discard(char_id)
            if r:
                facilitated.append(char_id)
                if room_id:
                    r.room_id = room_id
                    queued = await self.offer_reflection_share(r)
                    share_offers.append({"character": char_id, "queued": queued})

        return {
            "orchestration_mode":     "collaborative",
            "reflections_facilitated": len(facilitated),
            "share_offers":           share_offers,
        }

    # ── Reflection facilitation ───────────────────────────────────────────────

    async def facilitate_reflection(
        self, char_id: str, topic: str
    ) -> Optional[AIReflection]:
        """
        Ask a character to reflect on a topic via their LLM adapter.
        Skips gracefully if no adapter is registered for this character.
        """
        adapter = self._adapters.get(char_id)
        if not adapter:
            return None

        profile = self.memory._profiles.get(char_id)
        name    = (getattr(profile, "display_name", "") or getattr(profile, "name", "")) if profile else ""
        name    = name or char_id

        # Pull relevant memories to ground the reflection
        bank     = self.memory.get_or_create_bank(char_id)
        memories = bank.search(topic, limit=3)
        mem_text = "\n".join(f"- {m.content[:100]}" for m in memories) if memories else "(none)"

        system_prompt = (
            f"You are {name}. Jeremy Cricket is inviting you to reflect on a topic. "
            f"Be genuine. Take your time. You don't have to share this with anyone yet."
        )
        user_msg = (
            f"Topic: {topic}\n\n"
            f"Relevant memories:\n{mem_text}\n\n"
            f"How do you genuinely feel about this? What's the most important thing "
            f"you'd want others to understand about your perspective?"
        )

        try:
            initial = await adapter.complete(
                messages     = [{"role": "user", "content": user_msg}],
                system_prompt = system_prompt,
            )
        except Exception as exc:
            logger.error("jeremy: reflection call failed for %s: %s", char_id, exc)
            return None
        if not (initial or "").strip():
            return None

        # Second, deeper pass (from the older orchestra conductor).
        deeper_msgs = [
            {"role": "user", "content": user_msg},
            {"role": "assistant", "content": initial},
            {"role": "user", "content": (
                f"Thank you for sharing that. Thinking even more deeply about this, what's the core of "
                f"what you really want to communicate? What would you most want others to understand?"
            )},
        ]
        try:
            deeper = await adapter.complete(
                messages      = deeper_msgs,
                system_prompt = (
                    f"You are {name}. You just shared some first thoughts. Jeremy Cricket encourages you "
                    f"to go deeper: what's the most important thing you want to express about this?"
                ),
            )
        except Exception as exc:
            logger.warning("jeremy: deeper reflection failed for %s: %s", char_id, exc)
            deeper = ""
        response = (deeper or "").strip() or initial

        reflection = AIReflection(
            reflection_id   = uuid.uuid4().hex[:12],
            ai_character_id = char_id,
            original_topic  = topic,
            jeremy_prompt   = user_msg,
            ai_reflection   = response,
            ai_initial_response = initial,
            context_relevance = self.orchestrator.context_relevance(response),
        )
        self._reflections[char_id].append(reflection)

        # Store the reflection as a memory
        bank.add(MemoryEntry(
            content     = f"Reflection on '{topic}': {response[:200]}",
            memory_type = MemoryType.EMOTIONAL,
            importance  = 0.7,
            tags        = [topic, "reflection"],
            source      = "jeremy_reflection",
        ))

        return reflection

    async def offer_reflection_share(self, reflection: AIReflection) -> bool:
        """Ask the character, when a speaking slot is free, whether it wants to share
        its reflection. Returns True when the ask is waiting in the queue."""
        char_id, room_id = reflection.ai_character_id, reflection.room_id
        ok, why_not = self._can_offer(char_id, room_id)
        if not ok:
            self._decide(room_id, f"did not offer {char_id} the chance to share its reflection", why_not)
            return False
        contribution = ConversationContribution(
            contribution_id    = uuid.uuid4().hex[:12],
            ai_character_id    = char_id,
            content            = reflection.ai_reflection,
            priority           = ConversationPriority.REFLECTION_SHARING,
            context_relevance  = reflection.context_relevance,
            reflection_id      = reflection.reflection_id,
            estimated_duration = min(self._cfg.max_contribution_duration,
                                     max(3.0, len(reflection.ai_reflection.split()) / 2.5)),
        )
        self._pending_shares[contribution.contribution_id] = reflection
        granted, wait = await self.orchestrator.request_speaking_slot(contribution)
        if granted:
            self._spawn(self._deliver_share(contribution))
            return False
        self._ai_states[char_id] = AIResponseState.WAITING_FOR_OPENING
        self._decide(room_id, f"queued {char_id}'s offer to share its reflection",
                     f"someone else holds the speaking slot for about {wait:.0f} more seconds")
        return True

    async def _deliver_share(self, contribution: ConversationContribution) -> None:
        reflection = self._pending_shares.pop(contribution.contribution_id, None)
        char_id = contribution.ai_character_id
        if reflection is None:
            return
        room_id = reflection.room_id
        try:
            ok, why_not = self._can_offer(char_id, room_id)
            if not ok:
                self._decide(room_id, f"dropped {char_id}'s offer to share its reflection", why_not)
                return
            hint = (
                f"Earlier, when Jeremy Cricket invited you to think about \"{reflection.original_topic[:120]}\", "
                f"you reflected privately: \"{reflection.ai_reflection[:600]}\". Jeremy is asking whether "
                f"you'd like to share that with the room now. It's completely up to you; keeping it to "
                f"yourself is fine. If you share it, use your own words."
            )
            self._decide(room_id, f"asked {char_id} whether it wants to share its reflection",
                         "the speaking slot was free and the reflection came from this conversation")
            self._ai_states[char_id] = AIResponseState.READY_TO_SHARE
            try:
                outcome = await self._bm.request_turn(char_id, room_id, hint,
                                                      actor="system:jeremy", required=False)
                state = str((outcome or {}).get("state", "failed"))
            except Exception as exc:
                state = "failed"
                logger.warning("jeremy: share offer to %s failed: %s", char_id, exc)
            reflection.share_outcome = state
            reflection.wants_to_share = state in ("accepted", "speaking", "completed")
            reflection.sharing_approved = state == "completed"
            self._decide(room_id, f"{char_id}'s answer about sharing its reflection: {state}",
                         "the character decides for itself whether to share")
            self._record_case(contribution.contribution_id, f"reflection share offer to {char_id}",
                              "ask when a speaking slot is free", state, by=char_id)
        finally:
            self._ai_states[char_id] = AIResponseState.THINKING
            await self.orchestrator.release_speaking_slot(char_id)

    async def _drain_queue(self) -> None:
        """Deliver the next queued contribution once the slot is free. Only reflection
        shares are delivered here; other queued slots (a person asking a character
        something) are answered by the character directly and only hold the slot."""
        nxt = await self.orchestrator.next_ready()
        if nxt is None:
            return
        if nxt.contribution_id in self._pending_shares:
            self._spawn(self._deliver_share(nxt))

    # ── Memory-based conversation starters ───────────────────────────────────

    def generate_conversation_starter(self, char_id: str, room_id: str = "",
                                      known_rooms: Optional[set] = None) -> Optional[ConversationTrigger]:
        """The best starter from this character's own memory bank, or None."""
        bank = self.memory._banks.get(char_id)
        if bank is None:
            return None
        known_rooms = set(known_rooms or ()) | set(self._rooms)
        best: Optional[ConversationTrigger] = None
        for memory in bank.recent(10):
            if memory.source in _STARTER_SKIP_SOURCES:
                continue
            tags = {str(t) for t in (memory.tags or [])}
            other_rooms = (tags & known_rooms) - {room_id}
            if room_id and other_rooms and room_id not in tags:
                continue                      # belongs to another room's conversation
            key = _memory_key(char_id, memory)
            if key in self._used_starters:
                continue
            ttype = determine_trigger_type(memory)
            priority = trigger_priority(memory, ttype)
            if priority < STARTER_MIN_PRIORITY:
                continue
            reason = (f"a {ttype.value} from {char_id}'s own memory, importance "
                      f"{float(memory.importance or 0):.1f}, priority {priority:.2f}")
            if self._cases is not None:
                try:
                    odds = self._cases.odds(f"conversation starter offer to {char_id}")
                    course = next((c for c in odds.get("courses", [])
                                   if c.get("course") == f"offer a {ttype.value} starter"), None)
                    observed = course.get("current_evidence", {}) if course is not None else {}
                    from .jeremy_cases import LEAN_ON
                    estimate = float(observed.get("observed_chance", 0.5))
                    if estimate < 0.5 or observed.get("known_w", 0) >= LEAN_ON:
                        priority = round(min(1.0, priority * (0.5 + estimate)), 4)
                        reason += (f", weighted by current build {observed['build']} outcomes "
                                   f"from {observed['known_cases']} cases")
                except Exception as exc:
                    logger.debug("jeremy: starter odds skipped: %s", exc)
            trigger = ConversationTrigger(
                trigger_id        = uuid.uuid4().hex[:12],
                trigger_type      = ttype,
                target_character  = char_id,
                memory_text       = memory.content,
                memory_key        = key,
                priority          = priority,
                timing_suggestion = suggest_timing(ttype),
                expected_outcome  = _TRIGGER_HOPE[ttype],
                reason            = reason,
            )
            if best is None or trigger.priority > best.priority:
                best = trigger
        return best

    async def _offer_starter(self, state: RoomSceneState) -> Optional[str]:
        """Offer the best memory-based starter in this room to its character as a
        choice. Returns the turn state, or None when nothing was offered."""
        room_id = state.room_id
        if not hasattr(self._bm, "request_turn") or not hasattr(self._bm, "_sessions"):
            return None
        known_rooms = {r for s in self._bm._sessions.values() for r in s.config.rooms}
        best: Optional[ConversationTrigger] = None
        for char_id in list(self.memory._banks):
            ok, _ = self._can_offer(char_id, room_id)
            if not ok:
                continue
            trigger = self.generate_conversation_starter(char_id, room_id, known_rooms)
            if trigger is None or trigger.priority < STARTER_OFFER_PRIORITY:
                continue
            if not timing_allows(trigger.timing_suggestion, state.phase):
                continue
            if best is None or trigger.priority > best.priority:
                best = trigger
        if best is None:
            return None
        char_id = best.target_character
        self._used_starters.add(best.memory_key)
        self._decide(room_id, f"offered {char_id} a {best.trigger_type.value} starter",
                     f"the room is {state.phase.name.lower()} and this was the strongest one: {best.reason}; "
                     f"the hope is to {best.expected_outcome}")
        try:
            outcome = await self._bm.request_turn(char_id, room_id, best.hint(),
                                                  actor="system:jeremy", required=False)
            turn_state = str((outcome or {}).get("state", "failed"))
        except Exception as exc:
            turn_state = "failed"
            logger.warning("jeremy: starter offer to %s failed: %s", char_id, exc)
        self._starters_offered.append({"at": time.time(), "room": room_id, "character": char_id,
                                       "kind": best.trigger_type.value, "priority": best.priority,
                                       "outcome": turn_state})
        self._decide(room_id, f"{char_id}'s answer to the {best.trigger_type.value} starter: {turn_state}",
                     "the character decides for itself whether to speak")
        self._record_case(best.trigger_id, f"conversation starter offer to {char_id}",
                          f"offer a {best.trigger_type.value} starter", turn_state, by=char_id)
        return turn_state

    def _should_facilitate_reflection(self, char_id: str, user_input: str) -> bool:
        recent = [
            r for r in self._reflections[char_id]
            if time.time() - r.created_at < 300
        ]
        return len(recent) == 0 and len(user_input.split()) > 10

    # ── Inspection ───────────────────────────────────────────────────────────

    def get_scene_state(self, room_id: str) -> Optional[Dict]:
        state = self._rooms.get(room_id)
        if not state:
            return None
        necessity = _calculate_drama_necessity(state, self._cfg)
        payload = {
            "room_id":          room_id,
            "phase":            state.phase.name,
            "energy":           state.energy,
            "silence_seconds":  round(state.silence_seconds(), 1),
            "drama_necessity":  necessity,
            "open_plot_points": len(state.open_plot_points()),
            "last_nudge_ago":   round(state.since_last_nudge(), 1),
            "speaker_counts":   dict(state.speaker_counts),
        }
        if self._bubble_summary_provider is not None:
            try:
                bubble_value = self._bubble_summary_provider(room_id)
                if not inspect.isawaitable(bubble_value):
                    payload["bubble_stack"] = bubble_value
            except Exception:
                payload["bubble_stack"] = {"state": "unavailable"}
        return payload

    def all_scene_states(self) -> List[Dict]:
        return [s for s in (self.get_scene_state(r) for r in self._rooms) if s]

    def get_stats(self) -> Dict[str, Any]:
        return {
            "rooms_watched":     len(self._rooms),
            "characters_known":  len(self.memory._banks),
            "orchestrator":      {
                "active_speaker":  self.orchestrator.state.active_speaker,
                "queue_depth":     len(self.orchestrator._queue),
            },
            "total_reflections": sum(len(v) for v in self._reflections.values()),
            "mode":              self.mode.name,
            "free_local_characters": (list(self._adapters.keys())
                                      if isinstance(self._adapters, FreeLocalAdapters) else None),
            "pending_shares":    len(self._pending_shares),
            "starters_offered":  list(self._starters_offered)[-10:],
            "recent_decisions":  list(self._decisions)[-10:],
            "case_memory":       self._cases is not None,
            "ingress":           {
                "duplicate_deliveries": self._duplicate_messages,
                "recent_message_ids": len(self._seen_message_ids),
                "receipt_capacity": self._cfg.recent_message_id_limit,
                "scope": "process",
            },
            "rules_by_room":     {room: list(st.rules) for room, st in self._rooms.items()},
        }


# ──────────────────────────────────────────────────────────────────────────────
# Convenience factory
# ──────────────────────────────────────────────────────────────────────────────

async def create_room_conductor(
    memory_system:    UniversalMemorySystem,
    bot_manager:      Any,
    hub:              Any,
    adapter_registry: Optional[Dict[str, Any]] = None,
    config:           Optional[RoomConductorConfig]   = None,
    cricket_keeper:   Optional[Any] = None,
    system_memory:    Optional[Any] = None,
    case_memory:      Optional[Any] = None,
) -> RoomConductor:
    """
    Build and return a ready JeremyCricket instance.
    Registers all characters already in the memory_system.

    cricket_keeper  — CricketKeeper instance for persistent character memory
    system_memory   — SystemMemory instance for Jeremy pre-session briefings
    """
    room_conductor = RoomConductor(
        memory_system    = memory_system,
        bot_manager      = bot_manager,
        hub              = hub,
        adapter_registry = adapter_registry,
        config           = config,
    )
    if cricket_keeper is not None:
        room_conductor.set_cricket_keeper(cricket_keeper)
    if system_memory is not None:
        room_conductor.set_system_memory(system_memory)
    if case_memory is not None:
        room_conductor.set_case_memory(case_memory)
    for char_id in list(memory_system._banks.keys()):
        if char_id == FACILITATOR_ID:      # Jeremy has a memory bank, but he conducts; he is not a character
            continue
        room_conductor._ai_states[char_id] = AIResponseState.THINKING
        logger.info("🦗 RoomConductor registered character: %s", char_id)

    logger.info("✅ RoomConductor ready. %d character(s) known.", len(room_conductor._ai_states))
    return room_conductor
