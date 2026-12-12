"""BlackBox-lite PubPartner receipt chain.

This is not the full Oubliette/BlackBox runtime. It is a deterministic custody
ledger for PubPartner live turns so later integration has something real to
verify instead of vibes.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any, Dict, List

from .pubpartner_durable import append_row, chain_rows, last_chain_hash, torn_warning
from .pubpartner_names import id_stem


def _hash_payload(payload: Dict[str, Any]) -> str:
    core = dict(payload)
    core.pop("receipt_chain_hash", None)
    return hashlib.sha256(json.dumps(core, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()


class PubPartnerReceiptStore:
    def __init__(self, data_dir: Path):
        self.root = Path(data_dir) / "pubpartner" / "receipts"
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, user_id: str, session_id: str) -> Path:
        # One folder per user, one file per session; names from pubpartner_names.id_stem never collide
        # (the old "<user>_<session>.jsonl" name let two people share one chain).
        return self.root / id_stem(user_id or "anon") / f"{id_stem(session_id or 'default', 'default')}.jsonl"

    def last_hash(self, user_id: str, session_id: str) -> str:
        # A row torn by a crash is passed over, so the next receipt links to the last one written whole.
        return last_chain_hash(self._path(user_id, session_id), "receipt_chain_hash")

    def append(self, *, user_id: str, session_id: str, receipt: Dict[str, Any]) -> Dict[str, Any]:
        payload = dict(receipt or {})
        payload.setdefault("event", "pubpartner.turn.live")
        payload.setdefault("ts", time.time())
        payload["user_id"] = user_id or "anon"
        payload["session_id"] = session_id or "default"
        payload["prev_receipt_hash"] = self.last_hash(user_id, session_id)
        payload["receipt_chain_hash"] = _hash_payload(payload)
        path = self._path(user_id, session_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        append_row(path, json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n")
        return payload

    def list(self, *, user_id: str, session_id: str, limit: int = 50) -> Dict[str, Any]:
        path = self._path(user_id, session_id)
        rows: List[Dict[str, Any]] = []
        if path.exists():
            for line in path.read_text(encoding="utf-8").split("\n"):
                if line.strip():
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        rows.append({"error": "invalid receipt row"})
        return {"ok": True, "receipts": rows[-max(1, min(500, int(limit))):], "verify": self.verify(user_id=user_id, session_id=session_id)}

    def verify(self, *, user_id: str, session_id: str) -> Dict[str, Any]:
        """Check every receipt links to the one before it. Fails closed on any break.

        One narrow allowance (Josie's decision, 2026-11-30, debugging item B): a row that cannot be read at all is
        what a write cut short by a crash or power cut leaves behind. It is skipped and reported in
        ``torn_rows`` when the rows on both sides of it still link to each other, so a power cut no longer blocks
        every later turn of the session. A readable row whose hash or link is wrong still fails, and so does an
        unreadable row that hides a gap (the next row would not link).
        """
        path = self._path(user_id, session_id)
        if not path.exists():
            return {"ok": True, "entries": 0, "last_hash": "GENESIS"}
        prev = "GENESIS"
        entries = 0
        torn: List[int] = []
        for lineno, payload in chain_rows(path):
            if payload is None:
                torn.append(lineno)
                continue
            if payload.get("prev_receipt_hash") != prev:
                return {"ok": False, "line": lineno, "error": "receipt chain break", "expected_prev": prev}
            expected = _hash_payload(payload)
            if payload.get("receipt_chain_hash") != expected:
                return {"ok": False, "line": lineno, "error": "receipt hash mismatch"}
            prev = str(payload.get("receipt_chain_hash"))
            entries += 1
        result: Dict[str, Any] = {"ok": True, "entries": entries, "last_hash": prev}
        if torn:
            result["torn_rows"] = torn
            result["warning"] = torn_warning(torn)
        return result
