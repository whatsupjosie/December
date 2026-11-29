"""Bring an authored PubPartner cartridge's character into every live turn.

Source: pre-dec ``feat/pubpartner-cartridge-context-2026-11-22`` (7b8c7ea), blob fdf5d30,
reconciled with December's PubPartner on 2026-11-29.

The cartridge's YAML files are the authority for who the character is (identity), how they
talk (voice) and how they look (appearance). This bridge reads those three files fresh on
each turn, so an edit to the cartridge reaches the model on the next message, and returns a
bounded summary that goes into the FCP1 packet as ``cartridge``.

What this bridge deliberately does not do:

* It does not read the cartridge's memories. December's ``PubPartnerSpine._owned_cartridge_memories``
  is the one path for those, and it gives them only to the cartridge's creator, on a private
  turn, after checking the creator in both the friend profile and ``appearance.yaml``.
  The pre-dec bridge had a second memory path with a weaker check (profile only); it was
  left out so there is one rule and one place that enforces it.
* It does not open ``memories.db`` (``load_cartridge`` would create and seed it), so reading
  a character never writes to the cartridge.
* It does not learn from conversations. Verbatim text, lessons, project notes and the user's
  relationship memory already have their own stores and rules.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from pubpartner.schema import Appearance, CartridgeValidationError, Identity, VoiceProfile

_CARTRIDGE_ID = re.compile(r"^[a-z0-9][a-z0-9_-]{1,47}$")
_MAX_FILE_BYTES = 64 * 1024
_MAX_NAME = 80
_MAX_SUMMARY = 480
_MAX_FIELD = 240
_MAX_ITEMS = 16
_CHARACTER_FILES = ("character.yaml", "voice_profile.yaml", "appearance.yaml")


class CartridgeContextError(RuntimeError):
    """A registered cartridge is broken, unsafe, or its files cannot be read."""


def _clip_list(items: Any) -> List[str]:
    return [str(v)[:_MAX_FIELD] for v in list(items or ())[:_MAX_ITEMS]]


class CartridgeContextBridge:
    """Read-only character context for a cartridge registered as a PubPartner friend."""

    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir).resolve()
        self.root = (self.data_dir / "pubpartner" / "cartridges").resolve()
        self.profile_root = (self.data_dir / "pubpartner" / "profiles" / "friends").resolve()

    def _registration(self, friend_id: str) -> Optional[Dict[str, Any]]:
        """The friend profile's cartridge record, or None when the friend is not a cartridge."""
        if not _CARTRIDGE_ID.fullmatch(friend_id):
            return None
        path = self.profile_root / f"{friend_id}.json"
        if path.is_symlink():
            raise CartridgeContextError("registered friend profile is a symlink")
        if not path.is_file():
            return None
        if path.stat().st_size > _MAX_FILE_BYTES:
            raise CartridgeContextError("registered friend profile is too large")
        try:
            profile = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, ValueError) as exc:
            raise CartridgeContextError("registered friend profile is unreadable") from exc
        if not isinstance(profile, dict):
            raise CartridgeContextError("registered friend profile must be an object")
        registration = profile.get("cartridge")
        if registration is None:
            return None
        if not isinstance(registration, dict):
            raise CartridgeContextError("friend profile's cartridge record must be an object")
        if registration.get("id") != friend_id or registration.get("format") != "pubpartner-cartridge":
            raise CartridgeContextError("friend-to-cartridge registration mismatch")
        if registration.get("path") != f"pubpartner/cartridges/{friend_id}":
            raise CartridgeContextError("friend cartridge path is not canonical")
        return registration

    def _read_yaml(self, path: Path, *, required: bool) -> Dict[str, Any]:
        if path.is_symlink():
            raise CartridgeContextError(f"cartridge contains symlink: {path.name}")
        if not path.is_file():
            if required:
                raise CartridgeContextError(f"cartridge is missing {path.name}")
            return {}
        if path.stat().st_size > _MAX_FILE_BYTES:
            raise CartridgeContextError(f"cartridge file exceeds allowed size: {path.name}")
        try:
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        except (OSError, UnicodeError, yaml.YAMLError) as exc:
            raise CartridgeContextError(f"{path.name} is not readable YAML") from exc
        if not isinstance(data, dict):
            raise CartridgeContextError(f"{path.name} must hold a mapping")
        return data

    def resolve(self, friend_id: str) -> Optional[Dict[str, Any]]:
        """Return the character's FCP1 block, or None when ``friend_id`` is not a cartridge.

        Raises ``CartridgeContextError`` when a registered cartridge is missing, unsafe or invalid,
        so the turn can report it instead of quietly talking to a character without its definition.
        """
        friend_id = str(friend_id or "")
        if self._registration(friend_id) is None:
            return None
        folder = self.root / friend_id
        if folder.is_symlink() or not folder.is_dir() or folder.resolve().parent != self.root:
            raise CartridgeContextError("registered cartridge folder is missing or unsafe")
        character = self._read_yaml(folder / "character.yaml", required=True)
        voice_data = self._read_yaml(folder / "voice_profile.yaml", required=True)
        appearance_data = self._read_yaml(folder / "appearance.yaml", required=False)
        try:
            identity = Identity.from_dict(character)
            voice = VoiceProfile.from_dict(voice_data)
            appearance = Appearance.from_dict(appearance_data)
        except CartridgeValidationError as exc:
            raise CartridgeContextError(f"cartridge did not validate: {exc}") from exc
        return {
            "id": friend_id,
            "name": identity.name[:_MAX_NAME],
            "summary": identity.summary[:_MAX_SUMMARY],
            "values": _clip_list(identity.values),
            "boundaries": _clip_list(identity.boundaries),
            "tendencies": _clip_list(identity.tendencies),
            "voice": {
                "cadence": voice.cadence[:_MAX_FIELD],
                "vocabulary": voice.vocabulary[:_MAX_FIELD],
                "verbal_tics": _clip_list(voice.verbal_tics),
                "sentence_length": voice.sentence_length[:_MAX_FIELD],
                "formality": voice.formality[:_MAX_FIELD],
            },
            "appearance": {
                "description": appearance.description[:_MAX_SUMMARY],
                "details": _clip_list(appearance.details),
            },
            "rule": ("This is the character you are. Speak as them in this voice. Their memories come only "
                     "from m entries with src=cartridge_memory; never invent others."),
        }

    @staticmethod
    def enrich_friend(friend: Dict[str, Any], cartridge: Dict[str, Any]) -> Dict[str, Any]:
        """Add the cartridge's values, tendencies, boundaries and voice to the friend profile.

        Authored profile entries are kept and come first; nothing the profile says is replaced.
        The full character also travels separately as FCP1 ``cartridge``; merging here reaches
        provider prompts that read only ``f``.
        """
        out = dict(friend)
        if not (out.get("self_concept") or out.get("identity")):
            out["self_concept"] = cartridge["summary"]
        if not (out.get("display_name") or out.get("name")):
            out["display_name"] = cartridge["name"]

        def merged(existing: Any, additions: List[str]) -> List[str]:
            items = [str(v) for v in list(existing or [])]
            seen = {v.casefold() for v in items}
            for entry in additions:
                if entry and entry.casefold() not in seen:
                    items.append(entry)
                    seen.add(entry.casefold())
            return items[:_MAX_ITEMS]

        out["principles"] = merged(out.get("principles") or out.get("law"),
                                   [f"Value: {v}" for v in cartridge["values"]]
                                   + [f"Tendency: {v}" for v in cartridge["tendencies"]])
        out["boundaries"] = merged(out.get("boundaries") or out.get("bound"), list(cartridge["boundaries"]))
        voice = cartridge["voice"]
        out["cadence"] = merged(out.get("cadence") or out.get("cad"),
                                [voice["cadence"], f"vocabulary: {voice['vocabulary']}" if voice["vocabulary"] else ""])
        return out


__all__ = ["CartridgeContextBridge", "CartridgeContextError"]
