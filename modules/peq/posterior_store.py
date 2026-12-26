"""PEQ-internal retention of computed state distributions, not a public memory API.

The existing watcher owns ``peq/people``. Store one bounded last-assessment
record for each source scope alongside its notes. Do not load historical
probabilities as priors or publish stale signals; weighting past observations
and the private/room sharing decision belong to the approved behavioral design.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import stat
import tempfile
from pathlib import Path
from typing import Mapping, Sequence

SCHEMA = "pubcast.peq.posterior.v1"
SOURCE_SCOPES = {
    "observer:pubpartner_page": "private",
    "observer:pub_partner": "private",
    "observer:room_log": "room",
}
MAX_RECORD_BYTES = 8192


def _number(value: object) -> float:
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError("invalid posterior number")
    return float(value)


def _distribution(value: object, states: Sequence[str]) -> dict[str, float]:
    if not isinstance(value, Mapping) or set(value) != set(states):
        raise ValueError("invalid posterior states")
    clean = {state: _number(value[state]) for state in states}
    if any(not 0 <= v <= 1 for v in clean.values()) or not math.isclose(
        sum(clean.values()), 1.0, rel_tol=0, abs_tol=0.00001
    ):
        raise ValueError("invalid posterior distribution")
    return clean


class PosteriorStore:
    """Only the broker calls this store, after a real successful assessment.

    Writes are serialized by the broker. The application's existing data-folder
    lock prevents competing host processes. A previous valid record is read
    from disk before each replacement, so delayed observations cannot erase a
    more recent retained assessment even after the broker is restarted.
    """

    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir).resolve()
        self.root = self.data_dir / "peq" / "people"

    def _path(self, subject_id: str, scope: str) -> Path:
        # Same per-person folder identity used by the existing PEQ watcher.
        if not isinstance(subject_id, str) or not subject_id or scope not in SOURCE_SCOPES.values():
            raise ValueError("invalid posterior identity")
        folder = self.root / hashlib.sha256(subject_id.encode("utf-8")).hexdigest()[:16]
        path = folder / f"posterior-{scope}.json"
        if any(p.is_symlink() for p in (self.data_dir / "peq", self.root, folder, path)):
            raise OSError("linked PEQ store path")
        return path

    @staticmethod
    def inspect_record(path: Path, scope: str, states: Sequence[str]) -> float | None:
        try:
            if not stat.S_ISREG(path.lstat().st_mode):
                raise OSError("unexpected posterior file type")
            with path.open("rb") as handle:
                raw = handle.read(MAX_RECORD_BYTES + 1)
        except FileNotFoundError:
            return None
        if len(raw) > MAX_RECORD_BYTES:
            raise ValueError("oversized posterior record")
        value = json.loads(raw)
        if (not isinstance(value, dict) or set(value) != {"schema", "scope", "source", "observed_at", "assessed_at", "posterior_distribution"}
                or value.get("schema") != SCHEMA
                or value.get("scope") != scope or SOURCE_SCOPES.get(value.get("source")) != scope):
            raise ValueError("invalid saved posterior record")
        _distribution(value.get("posterior_distribution"), states)
        observed_at = _number(value.get("observed_at"))
        if observed_at < 0:
            raise ValueError("invalid saved observation time")
        if _number(value.get("assessed_at")) < 0:
            raise ValueError("invalid saved assessment time")
        return observed_at

    def retain(self, *, subject_id: str, source: str, observed_at: object,
               assessed_at: float, distribution: object, states: Sequence[str]) -> bool:
        scope = SOURCE_SCOPES.get(source)
        # No invented timestamp or provenance for an observation outside this saved-chat path.
        if scope is None or observed_at is None:
            return False
        observed = _number(observed_at)
        if observed < 0:
            raise ValueError("invalid observation time")
        clean = _distribution(distribution, states)
        path = self._path(subject_id, scope)
        previous = self.inspect_record(path, scope, states)
        if previous is not None and observed < previous:
            return False
        record = {
            "schema": SCHEMA, "scope": scope, "source": source,
            "observed_at": observed, "assessed_at": _number(assessed_at),
            "posterior_distribution": clean,
        }
        path.parent.mkdir(parents=True, exist_ok=True)
        # Recheck known paths after directory creation. Never follow a pre-existing linked store.
        self._path(subject_id, scope)
        tmp: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                    dir=path.parent, prefix=".posterior-", suffix=".tmp", delete=False) as handle:
                tmp = Path(handle.name)
                json.dump(record, handle, allow_nan=False, separators=(",", ":"))
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp, path)
            if os.name != "nt":
                # Match the existing EQ persistence contract: best-effort directory fsync.
                try:
                    fd = os.open(path.parent, os.O_RDONLY)
                    try:
                        os.fsync(fd)
                    finally:
                        os.close(fd)
                except OSError:
                    pass
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)
        return True
