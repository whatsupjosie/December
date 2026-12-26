"""Jeremy Cricket's identity: his wardrobe file, worn as his cartridge in his own vessel.

Josie's file ``data/pubpartner/wardrobes/jeremy.ppwear`` (a PubPartner memory wardrobe, format 1.1) is Jeremy's
identity. It is kept exactly as she made it. At start-up it is checked (format mark and every file's sha256 against
its own checksums.json) and put into Jeremy's vessel, ``data/pubpartner/vessels/jeremy.pubpartner``, the same
SQLite identity vessel the program already uses for Alex (modules/pubpartner_vessel):

  * identity records: who he is, his voice, skills, working rules, wearing instructions, the model notes, the
    manifest, his facts and journal, each as written in the wardrobe, with ``owner`` authority;
  * Alex as an entity, and the relationship the wardrobe describes;
  * the wardrobe file itself, byte for byte, as an asset, so the vessel carries its own source.

The vessel is the authority (blueprint section 9.7: "every mind is a cartridge in the vessel"). Jeremy is not a chat
bot and makes no model call (the user, 2026-12-15: "He's not a chatbot. He talks to the system."), so the identity is
kept, read by the program (``identity_text``) and shown on the status page; nothing wears it over a model prompt.
The vessel also holds each person's case record (modules/person_cases.py).

Alex's vessel (``alex.pubpartner``) is never opened here. Nothing is deleted. A changed wardrobe file updates the
records (each record keeps its version count and the vessel's audit trail records the change).

No AI. No network. Built by Claude Opus 5.5 (AI, Anthropic), 2026-12-14.
"""
from __future__ import annotations

import hashlib
import io
import json
import logging
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from .pubpartner_vessel import VesselStore

logger = logging.getLogger("jeremy.vessel")

MAGIC_FILE = "PUBPARTNER_MEMORY_WARDROBE.v1"
MAGIC = "PUBPARTNER_MEMORY_WARDROBE"
AGENT_ID = "jeremy"
TEXT_PARTS = ("identity.md", "voice.md", "skills.md", "working_rules.md", "wearing_instructions.md")
LOCAL_ADAPTER = "model_adapters/local_pubcast_agent.md"
# Scopes the wardrobe's own privacy rules let Jeremy himself read.
SELF_SCOPES = {"public", "agent_private", "internal_only", "owner_private", "shared_with_jeremy", "shared_with_alex"}


class WardrobeError(ValueError):
    """The wardrobe file is not a PubPartner memory wardrobe, or a part of it does not match its checksum."""


def wardrobe_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "pubpartner" / "wardrobes" / "jeremy.ppwear"


def vessel_path(data_dir: Path | str) -> Path:
    return Path(data_dir) / "pubpartner" / "vessels" / "jeremy.pubpartner"


def _jsonl(text: str) -> List[Dict[str, Any]]:
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def read_wardrobe(raw: bytes) -> Dict[str, Any]:
    """Open a .ppwear, check its mark and every checksum, and return its parts. Raises WardrobeError."""
    try:
        archive = zipfile.ZipFile(io.BytesIO(raw))
    except zipfile.BadZipFile as exc:
        raise WardrobeError("not a wardrobe: the file is not a zip archive") from exc
    names = set(archive.namelist())
    if MAGIC_FILE not in names or "checksums.json" not in names or "manifest.json" not in names:
        raise WardrobeError("not a wardrobe: the format mark, checksums or manifest is missing")
    mark = archive.read(MAGIC_FILE).decode("utf-8", "replace")
    if not mark.startswith(MAGIC):
        raise WardrobeError("not a wardrobe: the format mark is wrong")
    sums = json.loads(archive.read("checksums.json"))
    if str(sums.get("algorithm", "")).lower() != "sha256":
        raise WardrobeError("the wardrobe's checksums are not sha256")
    files: Dict[str, bytes] = {}
    for name, expected in (sums.get("files") or {}).items():
        if name not in names:
            raise WardrobeError(f"the wardrobe lists {name} but does not contain it")
        data = archive.read(name)
        if hashlib.sha256(data).hexdigest() != expected:
            raise WardrobeError(f"{name} does not match its checksum")
        files[name] = data
    manifest = json.loads(archive.read("manifest.json"))
    if manifest.get("agent_id") != AGENT_ID:
        raise WardrobeError(f"this wardrobe is for {manifest.get('agent_id')!r}, not Jeremy")
    text = {n: files[n].decode("utf-8") for n in files if n.endswith(".md")}
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "mark": mark,
        "manifest": manifest,
        "text": text,
        "facts": _jsonl(files.get("facts.jsonl", b"").decode("utf-8")),
        "relationships": _jsonl(files.get("relationships.jsonl", b"").decode("utf-8")),
        "journal": _jsonl(files.get("journal.jsonl", b"").decode("utf-8")),
        "privacy": json.loads(files["privacy_rules.json"]) if "privacy_rules.json" in files else {},
        "checked_files": sorted(files),
    }


def ensure_jeremy_vessel(data_dir: Path | str, *, packaged: Path | None = None) -> Dict[str, Any]:
    """Put the wardrobe into Jeremy's vessel (made if missing). Returns what happened; never raises."""
    data_dir = Path(data_dir)
    source, path = wardrobe_path(data_dir), vessel_path(data_dir)
    # Bootstrap from the shipped wardrobe only when the profile has no local
    # source. A local directory, broken link or malformed file needs attention.
    using_package = packaged is not None and not source.exists() and not source.is_symlink()
    if using_package:
        source = packaged
        if source.is_symlink() or path.is_symlink():
            return {"ok": False, "worn": False, "reason": "Cannot bootstrap through a symbolic link"}
    if not source.is_file():
        return {"ok": False, "worn": False, "reason": f"no wardrobe file at {source}"}
    try:
        raw = source.read_bytes()
        wardrobe = read_wardrobe(raw)
    except Exception as exc:
        logger.error("Jeremy's wardrobe could not be read and was not put in his vessel: %s", exc)
        return {"ok": False, "worn": False, "reason": str(exc)}
    try:
        if path.exists():
            store = VesselStore.open(path)
            created = False
        else:
            store = VesselStore.create(path, display_name="Jeremy Cricket", vessel_id="jeremy",
                                       metadata={"kind": "system_character", "source": "jeremy.ppwear"})
            created = True
        current = store.identity_values()
        if not created and current.get("wardrobe.sha256") == wardrobe["sha256"]:
            return {"ok": True, "worn": True, "created": False, "updated": False, "vessel": str(path),
                    "wardrobe_sha256": wardrobe["sha256"]}
        if using_package and not created:
            return {"ok": False, "worn": False, "reason": "Existing vessel preserved. Restore its local wardrobe."}
        for name in TEXT_PARTS + (LOCAL_ADAPTER,):
            if name in wardrobe["text"]:
                store.set_identity(f"wardrobe.{name}", wardrobe["text"][name], authority="owner")
        for name, body in wardrobe["text"].items():
            if name.startswith("model_adapters/") and name != LOCAL_ADAPTER:
                store.set_identity(f"wardrobe.{name}", body, authority="owner")
        store.set_identity("wardrobe.manifest", wardrobe["manifest"], authority="owner")
        store.set_identity("wardrobe.facts", wardrobe["facts"], authority="owner")
        store.set_identity("wardrobe.journal", wardrobe["journal"], authority="owner")
        store.set_identity("wardrobe.privacy_rules", wardrobe["privacy"], authority="owner")
        for rel in wardrobe["relationships"]:
            subject = str(rel.get("subject") or "").strip()
            if not subject:
                continue
            entity_id = subject.lower().replace(" ", "_")
            store.upsert_entity(entity_id, entity_type="pubpartner", display_name=subject)
            store.upsert_relationship(entity_id, relationship_type="colleague", visibility="private_relationship",
                                      state={k: v for k, v in rel.items() if k != "subject"})
        asset = store.put_asset(raw, media_type="application/x-pubpartner-wardrobe",
                                provenance={"file": "jeremy.ppwear", "owner": wardrobe["manifest"].get("owner")})
        store.set_identity("wardrobe.asset_sha256", asset.get("sha256", wardrobe["sha256"]), authority="owner")
        store.set_identity("wardrobe.sha256", wardrobe["sha256"], authority="owner")
        store.validate()
        logger.info("Jeremy's wardrobe %s into his vessel %s", "put" if created else "updated", path)
        return {"ok": True, "worn": True, "created": created, "updated": not created, "vessel": str(path),
                "wardrobe_sha256": wardrobe["sha256"]}
    except Exception as exc:
        logger.error("Jeremy's vessel could not be written: %s", exc)
        return {"ok": False, "worn": False, "reason": f"{type(exc).__name__}: {exc}"}


def _strip_heading(text: str) -> str:
    return "\n".join(line for line in text.strip().splitlines() if not line.startswith("# ")).strip()


def identity_text(data_dir: Path | str) -> str:
    """The identity Jeremy wears, read from his vessel, in the wardrobe's own words. Empty if there is none."""
    path = vessel_path(data_dir)
    if not path.is_file():
        return ""
    try:
        values = VesselStore.open(path, read_only=True).identity_values()
    except Exception as exc:
        logger.error("Jeremy's vessel could not be read: %s", exc)
        return ""
    parts = []
    labels = (("identity.md", "Who you are"), ("voice.md", "Your voice"), ("skills.md", "Your skills"),
              ("working_rules.md", "Your working rules"), ("wearing_instructions.md", "How to wear this"),
              (LOCAL_ADAPTER, "On this local model"))
    for name, label in labels:
        body = _strip_heading(values.get(f"wardrobe.{name}") or "")
        if body:
            parts.append(f"{label}: {body}")
    facts = [f["fact"] for f in values.get("wardrobe.facts") or []
             if f.get("fact") and str(f.get("scope", "agent_private")) in SELF_SCOPES]
    if facts:
        parts.append("What you know: " + " ".join(facts))
    if not parts:
        return ""
    return "From your identity vessel (your own wardrobe, worn over your role, not replacing it):\n" + "\n".join(parts)


def keep_jeremy_identity(data_dir: Path | str, *, packaged: Path | None = None) -> Dict[str, Any]:
    """Make sure the vessel holds the wardrobe, and say how much identity it holds. No model, no chat bot."""
    result = ensure_jeremy_vessel(data_dir, packaged=packaged)
    result["identity_chars"] = len(identity_text(data_dir)) if result.get("ok") else 0
    return result
