"""Which AI answers: the user's choice, the best available one when they press OK, and another
one when the chosen AI hits a usage limit.

Owner's design (2026-12-01), in her words where quoted:
  - "You should be able to choose which AI you want to use."
  - "If no AI is selected, then PubCast or whichever program should let you know that an AI is
    ideal if not required, for certain processes, and if you click OK, it will select the best
    available option, and then tell you what the best available option was."
  - Best available "depends on whether or not there's internet" and whether there is an active
    subscription. For basic chat, "default to probably ChatGPT, or maybe even Gemini".
  - "If the usage limit pops up, then we need to have it automatically switch to another provider."

This module holds that logic once, so PubPartner, 2i and the manuscript tools behave the same.
It stores only provider settings (provider name, model, the opaque id of a saved key, a local
address). Keys and tokens never enter these files; they stay in the encrypted key store or in host
memory, exactly as before.
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from .provider_capabilities import canonical_provider, provider_capability

# ── Failure kinds ─────────────────────────────────────────────────────────────────────────────
# A switch happens for these four. Anything else (a refusal, a malformed reply) is reported as it
# is, because answering it with a different AI would hide a real problem.
SWITCHABLE = ("limit", "no_key", "offline", "unreachable")

_PATTERNS = (
    ("limit", re.compile(r"\b429\b|rate.?limit|too many requests|quota|resource.?exhausted|usage limit"
                         r"|insufficient_quota|\b402\b|credit balance|billing", re.I)),
    ("no_key", re.compile(r"missing env/key|missing_credential|credential_unavailable|requires an api credential"
                          r"|missing a required credential|\b401\b|\b403\b|unauthori[sz]ed|invalid api key"
                          r"|reconnect chatgpt", re.I)),
    ("offline", re.compile(r"connecterror|name or service not known|getaddrinfo|name resolution"
                           r"|network is unreachable|no internet", re.I)),
    ("unreachable", re.compile(r"not reachable|unreachable|connection refused|timeout|timed out|\bhttp 50\d\b"
                               r"|hosted request failed|unavailable|returned no usable text|empty response"
                               r"|returned empty", re.I)),
)

# How long a provider is passed over after each kind of failure. A repeated limit doubles the wait.
COOLDOWN_SECONDS = {"limit": 600, "offline": 120, "unreachable": 120, "no_key": 3600}
MAX_LIMIT_COOLDOWN = 6 * 3600
MAX_SWITCH_ATTEMPTS = 3

REASON_WORDS = {
    "limit": "hit its usage limit",
    "no_key": "needs its key or sign-in fixed",
    "offline": "can't be reached without internet",
    "unreachable": "isn't responding",
}

# Owner's stated order for basic chat: ChatGPT, then Gemini; the other hosted services after.
HOSTED_ORDER = ("chatgpt_plan", "gemini", "openai", "anthropic", "mistral", "groq", "xai", "opencode_zen")
_HOSTED = set(HOSTED_ORDER)

NOTICE = ("No AI is selected. Talking with your partner needs one, and 2i's writing help and manuscript "
          "review work best with one. Press OK and the program will pick the best AI available right now "
          "and tell you which one it picked, or choose one yourself.")

# Only these settings are ever saved or sent back. Secrets are never among them.
_PUBLIC_KEYS = ("provider", "model", "credential_model_id", "base_url", "host", "require_api_key",
                "temperature", "max_tokens", "timeout", "num_ctx")


def classify_failure(error: str) -> str:
    """One of limit, no_key, offline, unreachable, or other."""
    text = str(error or "")
    for kind, pattern in _PATTERNS:
        if pattern.search(text):
            return kind
    return "other"


def public_config(config: Any) -> Optional[Dict[str, Any]]:
    """The provider settings with everything secret removed, or None when there is no provider."""
    if isinstance(config, str):
        config = {"provider": config}
    if not isinstance(config, dict) or not str(config.get("provider") or "").strip():
        return None
    clean = {key: config[key] for key in _PUBLIC_KEYS if key in config and config[key] not in (None, "")}
    clean["provider"] = canonical_provider(str(config["provider"]))
    for key in ("model", "credential_model_id", "base_url", "host"):
        if key in clean:
            clean[key] = str(clean[key])[:300]
    return clean


def candidate_key(config: Dict[str, Any]) -> str:
    """A stable name for one provider setting, used for cooldowns and to avoid retrying the same one."""
    provider = canonical_provider(str(config.get("provider") or ""))
    detail = (config.get("credential_model_id") or config.get("model") or config.get("base_url")
              or config.get("host") or "")
    return f"{provider}:{detail}"


def label(config: Optional[Dict[str, Any]]) -> str:
    """A plain name for the person, such as "ChatGPT account (gpt-5)"."""
    if not config:
        return "no AI"
    provider = canonical_provider(str(config.get("provider") or ""))
    if provider == "openai_compatible" and str(config.get("base_url") or "").startswith(("http://127.0.0.1", "http://localhost")):
        name = "Local AI on this device"
    else:
        capability = provider_capability(provider)
        name = capability.display_name if capability else provider
    model = str(config.get("model") or "").strip()
    return f"{name} ({model})" if model else name


def _kind(provider: str) -> str:
    if provider == "chatgpt_plan":
        return "subscription"
    if provider in _HOSTED:
        return "pay_per_use"
    if provider in {"ollama", "openai_compatible", "runtime_profile"}:
        return "local"
    return "diagnostic"


def _now_iso(clock: Callable[[], float]) -> str:
    return datetime.fromtimestamp(clock(), timezone.utc).isoformat()


class AIChoiceStore:
    """One small settings file per user under data/pubpartner/ai_choice/. No secrets."""

    def __init__(self, data_dir: Path) -> None:
        self.root = Path(data_dir) / "pubpartner" / "ai_choice"
        self._lock = threading.Lock()

    def _path(self, user_id: str) -> Path:
        digest = hashlib.sha256(str(user_id or "anon").encode("utf-8")).hexdigest()[:24]
        return self.root / f"{digest}.json"

    def get(self, user_id: str) -> Dict[str, Any]:
        path = self._path(user_id)
        with self._lock:
            try:
                record = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                record = {}
        if not isinstance(record, dict):
            record = {}
        record.setdefault("version", 1)
        record.setdefault("choice", None)
        record.setdefault("chosen_by", None)
        record.setdefault("auto_switch", True)
        if not isinstance(record.get("cooldowns"), dict):
            record["cooldowns"] = {}
        return record

    def save(self, user_id: str, record: Dict[str, Any]) -> None:
        path = self._path(user_id)
        record = dict(record)
        record["choice"] = public_config(record.get("choice"))
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            temporary = path.with_suffix(".tmp")
            temporary.write_text(json.dumps(record, ensure_ascii=False, sort_keys=True, indent=1), encoding="utf-8")
            os.replace(temporary, path)


async def _internet_reachable() -> bool:
    """True when a hosted AI's address resolves within two seconds. No request is sent."""
    loop = asyncio.get_running_loop()
    try:
        await asyncio.wait_for(loop.getaddrinfo("api.openai.com", 443), timeout=2.0)
        return True
    except (OSError, asyncio.TimeoutError):
        return False


async def _launcher_option() -> Optional[Dict[str, Any]]:
    """The PubCast launcher's own model (run_smollm.py: Gemma 4 E2B by default) when it is running
    and answers. Found live on 2026-12-02: without this, OK reported "No AI is available" while the
    launcher's Gemma was up, because local discovery only looks for Ollama."""
    from .local_model_config import configured_url, default_provider, local_api_key
    try:
        base = configured_url()
    except ValueError:
        return None
    if not base:
        return None
    try:
        import httpx
        async with httpx.AsyncClient(timeout=3.0) as client:
            response = await client.get(base + "/models", headers={"Authorization": "Bearer " + local_api_key(base)})
        if response.status_code != 200:
            return None
    except Exception:
        return None
    try:
        return default_provider()
    except ValueError:
        return None


async def _discover_local() -> List[Dict[str, Any]]:
    from .pubpartner_local_setup import discover
    try:
        found = await discover()
    except Exception:
        return []
    return [choice for choice in found.get("choices", []) if isinstance(choice, dict)]


class AIChoiceService:
    """The user's AI choice, the best-available pick, and switching after a limit."""

    def __init__(
        self,
        data_dir: Path,
        dispatcher: Any = None,
        *,
        internet_check: Optional[Callable[[], Awaitable[bool]]] = None,
        discover_local: Optional[Callable[[], Awaitable[List[Dict[str, Any]]]]] = None,
        discover_launcher: Optional[Callable[[], Awaitable[Optional[Dict[str, Any]]]]] = None,
        clock: Callable[[], float] = time.time,
        internet_cache_seconds: float = 30.0,
    ) -> None:
        self.store = AIChoiceStore(data_dir)
        self.dispatcher = dispatcher
        self._internet_check = internet_check or _internet_reachable
        self._discover_local = discover_local or _discover_local
        self._discover_launcher = discover_launcher or _launcher_option
        self._clock = clock
        self._internet_cache: Tuple[float, Optional[bool]] = (0.0, None)
        self._internet_cache_seconds = internet_cache_seconds

    # ── state ────────────────────────────────────────────────────────────────────────────────
    def state(self, user_id: str) -> Dict[str, Any]:
        record = self.store.get(user_id)
        choice = record.get("choice")
        return {
            "choice": choice,
            "choice_label": label(choice) if choice else None,
            "chosen_by": record.get("chosen_by"),
            "needs_choice": choice is None,
            "notice": NOTICE if choice is None else None,
            "auto_switch": bool(record.get("auto_switch", True)),
            "cooling": self._active_cooldowns(record),
            "last_switch": record.get("last_switch"),
            "last_pick": record.get("last_pick"),
        }

    def chosen_config(self, user_id: str) -> Optional[Dict[str, Any]]:
        return public_config(self.store.get(user_id).get("choice"))

    def set_choice(self, user_id: str, config: Any, *, chosen_by: str = "user") -> Dict[str, Any]:
        clean = public_config(config)
        if clean is None:
            raise ValueError("Choose a provider.")
        record = self.store.get(user_id)
        record.update({"choice": clean, "chosen_by": chosen_by, "updated_at": _now_iso(self._clock)})
        # A fresh choice gets a fresh start: an old cooldown on it should not block it.
        record["cooldowns"].pop(candidate_key(clean), None)
        self.store.save(user_id, record)
        return self.state(user_id)

    def set_auto_switch(self, user_id: str, enabled: bool) -> Dict[str, Any]:
        record = self.store.get(user_id)
        record["auto_switch"] = bool(enabled)
        self.store.save(user_id, record)
        return self.state(user_id)

    # ── what is available ─────────────────────────────────────────────────────────────────────
    async def internet(self) -> bool:
        checked_at, value = self._internet_cache
        now = self._clock()
        if value is not None and now - checked_at < self._internet_cache_seconds:
            return value
        try:
            value = bool(await self._internet_check())
        except Exception:
            value = False
        self._internet_cache = (now, value)
        return value

    async def options(self, user_id: str) -> Dict[str, Any]:
        """Every AI this program can reach for this user right now, best first."""
        internet = await self.internet()
        found: List[Dict[str, Any]] = []
        found.extend(await self._hosted_options(user_id))
        try:
            launcher = await self._discover_launcher()
        except Exception:
            launcher = None
        if launcher:
            clean = public_config(launcher)
            if clean:
                found.append({"config": clean, "source": "local"})
        for config in await self._discover_local():
            clean = public_config(config)
            if clean:
                # Local discovery names Ollama's address base_url; the Ollama dispatcher reads host.
                if clean["provider"] == "ollama" and clean.get("base_url") and not clean.get("host"):
                    clean["host"] = clean.pop("base_url")
                found.append({"config": clean, "source": "local"})
        record = self.store.get(user_id)
        cooling = self._active_cooldowns(record)
        rows: List[Dict[str, Any]] = []
        seen = set()
        for item in found:
            config = item["config"]
            key = candidate_key(config)
            if key in seen:
                continue
            seen.add(key)
            provider = config["provider"]
            kind = _kind(provider)
            needs_internet = kind in {"subscription", "pay_per_use"}
            available, reason = True, "ready"
            if needs_internet and not internet:
                available, reason = False, "no internet"
            elif key in cooling:
                available, reason = False, f"paused: {REASON_WORDS.get(cooling[key]['reason'], cooling[key]['reason'])}"
            rows.append({"key": key, "label": label(config), "provider": provider, "config": config,
                         "kind": kind, "needs_internet": needs_internet, "available": available,
                         "reason": reason, "source": item["source"]})
        rows.sort(key=lambda row: self._rank(row, internet))
        return {"internet": internet, "options": rows}

    async def _hosted_options(self, user_id: str) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []
        dispatcher = self.dispatcher
        if dispatcher is None:
            return rows
        try:
            account = await dispatcher.status("chatgpt_plan")
        except Exception:
            account = {}
        models = [m for m in (account.get("models") or []) if isinstance(m, str) and m]
        if models:
            rows.append({"config": {"provider": "chatgpt_plan", "model": models[0]}, "source": "account"})
        manager = getattr(dispatcher, "byok_manager", None)
        saved_providers = set()
        if manager is not None:
            try:
                stored = manager.list_user_models(user_id)
            except Exception:
                stored = []
            for row in stored:
                provider = canonical_provider(str(row.get("provider") or ""))
                if provider not in _HOSTED or str(row.get("status") or "") == "error":
                    continue
                saved_providers.add(provider)
                rows.append({"config": {"provider": provider, "model": str(row.get("model_name") or ""),
                                        "credential_model_id": str(row.get("model_id") or "")},
                             "source": "saved_key"})
        # A host-wide key in the environment counts too, when its model is known.
        for provider in HOSTED_ORDER:
            if provider == "chatgpt_plan" or provider in saved_providers:
                continue
            capability = provider_capability(provider)
            env_name = capability.credential_env if capability else ""
            if not env_name or not os.getenv(env_name, "").strip():
                continue
            model = os.getenv("PUBCAST_GEMINI_MODEL", "").strip() if provider == "gemini" else ""
            if provider == "gemini" and not model:
                continue  # Gemini needs an explicit model; the program never guesses one.
            rows.append({"config": {"provider": provider, **({"model": model} if model else {})},
                         "source": "host_key"})
        return rows

    @staticmethod
    def _rank(row: Dict[str, Any], internet: bool) -> Tuple[int, int, int, int]:
        provider = row["provider"]
        if provider in _HOSTED:
            group = 0 if internet else 2
            within = HOSTED_ORDER.index(provider)
        elif row["config"].get("provider") == "openai_compatible" and row["source"] == "local":
            group, within = (1, 0) if internet else (0, 0)
        elif provider == "ollama":
            model = str(row["config"].get("model") or "").lower()
            group, within = (1, 1 if "gemma" in model else 2) if internet else (0, 1 if "gemma" in model else 2)
        else:
            group, within = 3, 0
        source_order = {"account": 0, "saved_key": 0, "host_key": 1, "local": 0}.get(row["source"], 2)
        return (0 if row["available"] else 1, group, within, source_order)

    # ── OK: pick the best available ───────────────────────────────────────────────────────────
    async def pick_best(self, user_id: str) -> Dict[str, Any]:
        found = await self.options(user_id)
        ready = [row for row in found["options"] if row["available"]]
        record = self.store.get(user_id)
        if not ready:
            report = {
                "picked": None, "label": None, "internet": found["internet"], "backups": [],
                "message": ("No AI is available right now" + ("" if found["internet"] else " and there's no internet")
                            + ". Add a key, link your ChatGPT account, or start the local model in Connections, "
                              "then press OK again."),
            }
            record["last_pick"] = {**report, "at": _now_iso(self._clock)}
            self.store.save(user_id, record)
            return {**report, "state": self.state(user_id), "options": found["options"]}
        best = ready[0]
        why = self._why(best, found["internet"])
        backups = [row["label"] for row in ready[1:]]
        message = f"Picked {best['label']}. {why}"
        if backups:
            message += " If it hits a limit, the next in line is " + ", then ".join(backups[:3]) + "."
        report = {"picked": best["config"], "label": best["label"], "internet": found["internet"],
                  "why": why, "backups": backups, "message": message}
        record.update({"choice": best["config"], "chosen_by": "best_available",
                       "updated_at": _now_iso(self._clock), "last_pick": {**report, "at": _now_iso(self._clock)}})
        self.store.save(user_id, record)
        return {**report, "state": self.state(user_id), "options": found["options"]}

    @staticmethod
    def _why(row: Dict[str, Any], internet: bool) -> str:
        if row["kind"] == "subscription":
            return "There's internet and your ChatGPT plan is linked, so replies use the plan you already pay for."
        if row["kind"] == "pay_per_use":
            return "There's internet and you have a key saved for it. It's billed per use to that account."
        if not internet:
            return "There's no internet, so it uses the AI on this device. It's private and free."
        return "No online AI is set up, so it uses the AI on this device. It's private and free."

    # ── switching after a failure ─────────────────────────────────────────────────────────────
    def _active_cooldowns(self, record: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
        now = self._clock()
        return {key: value for key, value in (record.get("cooldowns") or {}).items()
                if isinstance(value, dict) and float(value.get("until") or 0) > now}

    def _cool(self, user_id: str, config: Dict[str, Any], kind: str) -> Dict[str, Any]:
        record = self.store.get(user_id)
        key = candidate_key(config)
        previous = record["cooldowns"].get(key) if isinstance(record["cooldowns"].get(key), dict) else {}
        strikes = int(previous.get("strikes") or 0) + 1 if previous.get("reason") == kind else 1
        seconds = COOLDOWN_SECONDS.get(kind, 120)
        if kind == "limit":
            seconds = min(MAX_LIMIT_COOLDOWN, seconds * (2 ** (strikes - 1)))
        until = self._clock() + seconds
        record["cooldowns"][key] = {"until": until, "reason": kind, "strikes": strikes, "label": label(config),
                                    "until_iso": datetime.fromtimestamp(until, timezone.utc).isoformat()}
        self.store.save(user_id, record)
        return record["cooldowns"][key]

    async def dispatch(self, user_id: str, turn: Dict[str, Any], config: Any, dispatcher: Any = None):
        """Run one turn on the requested AI; on a limit (or no key, no internet, no answer) try the
        next available AI and say so. Returns (provider_result, switch_report or None)."""
        dispatcher = dispatcher or self.dispatcher
        requested = public_config(config) or {}
        full_config = dict(config) if isinstance(config, dict) else dict(requested)
        record = self.store.get(user_id)
        if not record.get("auto_switch", True) or not requested:
            return await dispatcher.dispatch(turn, full_config), None
        cooling = self._active_cooldowns(record)
        key = candidate_key(requested)
        tried: List[Dict[str, Any]] = []
        if key in cooling:
            reason = cooling[key]["reason"]
            tried.append({"label": label(requested), "reason": reason, "skipped": True,
                          "until": cooling[key].get("until_iso")})
            result = None
        else:
            result = await dispatcher.dispatch(turn, full_config)
            if result.ok:
                return result, None
            reason = classify_failure(result.error)
            if reason not in SWITCHABLE:
                return result, None
            self._cool(user_id, requested, reason)
            tried.append({"label": label(requested), "reason": reason, "error": str(result.error)[:300]})
        found = await self.options(user_id)
        attempted = {key}
        for row in found["options"]:
            if len(tried) > MAX_SWITCH_ATTEMPTS:
                break
            if not row["available"] or row["key"] in attempted:
                continue
            attempted.add(row["key"])
            backup_result = await dispatcher.dispatch(turn, dict(row["config"]))
            if backup_result.ok:
                report = self._switch_report(requested, row["config"], reason, tried, ok=True)
                backup_result.warnings.append(report["message"])
                self._remember_switch(user_id, report)
                return backup_result, report
            backup_reason = classify_failure(backup_result.error)
            if backup_reason in SWITCHABLE:
                self._cool(user_id, row["config"], backup_reason)
            tried.append({"label": row["label"], "reason": backup_reason, "error": str(backup_result.error)[:300]})
            result = backup_result
        report = self._switch_report(requested, None, reason, tried, ok=False)
        self._remember_switch(user_id, report)
        if result is None:
            # The chosen AI was paused and nothing else answered: try it anyway rather than give up.
            result = await dispatcher.dispatch(turn, full_config)
            if result.ok:
                return result, None
        return result, report

    def _switch_report(self, requested, used, reason, tried, *, ok: bool) -> Dict[str, Any]:
        first = label(requested)
        words = REASON_WORDS.get(reason, "couldn't answer")
        if ok:
            message = f"{first} {words}, so {label(used)} answered instead."
        else:
            message = f"{first} {words}, and no other AI could answer."
        paused = next((row.get("until") for row in tried if row.get("skipped")), None)
        if paused:
            message = f"{first} is paused because it {words}. " + (
                f"{label(used)} answered instead." if ok else "No other AI could answer.")
        return {"switched": ok, "from": first, "to": label(used) if used else None, "reason": reason,
                "message": message, "tried": tried, "at": _now_iso(self._clock)}

    def _remember_switch(self, user_id: str, report: Dict[str, Any]) -> None:
        record = self.store.get(user_id)
        record["last_switch"] = report
        self.store.save(user_id, record)


def chosen_or_default(data_dir: Path, user_id: str) -> Dict[str, Any]:
    """The provider settings a program should send for this user: their saved choice, else the local
    launcher default (modules/local_model_config.default_provider), exactly as before there was a choice.
    Raises ValueError, as default_provider does, when neither exists and the launcher is misconfigured."""
    chosen = public_config(AIChoiceStore(data_dir).get(user_id).get("choice"))
    if chosen:
        return chosen
    from .local_model_config import default_provider
    return default_provider()


__all__ = ["AIChoiceService", "AIChoiceStore", "NOTICE", "SWITCHABLE", "HOSTED_ORDER",
           "classify_failure", "public_config", "candidate_key", "label", "chosen_or_default"]
