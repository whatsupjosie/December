"""Real-server proof for the character memory fix (2026-12-12).

Run from the repository root:  python tools/probe_character_memory.py .
Starts `uvicorn main:app` twice on one temporary data folder with sign-in enforced, the
same way tests/test_two_player_world.py does. Checks, through the real API:
  1. a memory for a character outside the startup five comes back after a restart;
  2. Pete's memory still comes back;
  3. a person's personal-AI memory never makes them a character, before or after restart,
     and stays readable by that person only;
  4. the character memory routes refuse callers with no token (401) and signed-in
     non-staff (403), and answer the owner.
Prints plain results; exits non-zero if any check fails.
"""
from __future__ import annotations

import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(sys.argv[1]).resolve()
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

import httpx  # noqa: E402

from modules import memory_engine
from modules import auth as auth_module  # noqa: E402
from modules.auth import create_access_token  # noqa: E402

RESULTS: list = []


def check(label: str, ok: bool, detail: str = "") -> None:
    RESULTS.append(ok)
    print(("PASS " if ok else "FAIL ") + label + (f"  [{detail}]" if detail else ""))


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start(data: Path, tag: str):
    port = free_port()
    env = dict(os.environ, PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1",
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, PYTHONUNBUFFERED="1")
    log = open(data / f"host_{tag}.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "info"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    deadline = time.time() + 180
    while time.time() < deadline:
        if proc.poll() is not None:
            raise SystemExit("host exited during startup:\n" + (data / f"host_{tag}.log").read_text()[-3000:])
        try:
            if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                return proc, base
        except httpx.RequestError:
            pass
        time.sleep(0.3)
    proc.kill()
    raise SystemExit("host did not come up")


def stop(proc) -> None:
    proc.terminate()
    try:
        proc.wait(20)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait(5)


def signed_in(user: str, role: str) -> dict:
    return {"Authorization": "Bearer " + create_access_token({"sub": user, "role": role})}


OWNER = signed_in("probe-owner", "owner")
ANN = signed_in("ann", "viewer")
BOB = signed_in("bob", "viewer")


def main() -> int:
    data = Path(tempfile.mkdtemp(prefix="character_memory_fix_"))
    stamp = int(time.time())
    pete_line = f"pete-{stamp} the green room lamp flickers before every take"
    new_line = f"newcast-{stamp} likes the blue stage light"
    ann_line = f"ann-{stamp} prefers the late show and short cold opens"

    proc, base = start(data, "first")
    try:
        r = httpx.post(base + "/api/memory/store", headers=OWNER, timeout=15,
                       json={"character_id": "pete", "content": pete_line, "memory_type": "episodic", "importance": 0.8})
        check("owner stores a memory for Pete", r.status_code == 200, str(r.status_code))
        r = httpx.post(base + "/api/memory/store", headers=OWNER, timeout=15,
                       json={"character_id": "newcast_character", "content": new_line, "memory_type": "episodic", "importance": 0.8})
        check("owner stores a memory for a character outside the startup five", r.status_code == 200, str(r.status_code))
        r = httpx.post(base + "/api/memory/store", headers=ANN, timeout=15,
                       json={"character_id": "ann", "content": "I am a character now"})
        check("a signed-in non-staff person cannot add character memories", r.status_code == 403, str(r.status_code))
        r = httpx.post(base + "/api/personal-memory/write", headers=ANN, timeout=15,
                       json={"content": ann_line, "memory_type": "preference", "importance": 0.9})
        check("Ann saves a personal-AI memory", r.status_code == 200 and r.json().get("accepted") is True, r.text[:160])
        r = httpx.get(base + "/api/memory/pete/recent", timeout=15)
        check("no token: Pete's memories are refused", r.status_code == 401, str(r.status_code))
        r = httpx.get(base + "/api/memory/pete/search", params={"query": "lamp"}, headers=BOB, timeout=15)
        check("signed-in non-staff: Pete's memories are refused", r.status_code == 403, str(r.status_code))
        r = httpx.get(base + "/api/memory/ann/recent", headers=BOB, timeout=15)
        check("Bob cannot read under Ann's id", r.status_code == 403, str(r.status_code))
        r = httpx.get(base + "/api/memory/ann/recent", headers=OWNER, timeout=15)
        check("Ann has no character bank (owner sees nothing under her id)",
              r.status_code == 200 and r.json()["count"] == 0 and ann_line not in r.text, r.text[:160])
    finally:
        stop(proc)

    # Simulate a row left by the pre-repair character-bank writer.
    legacy_line = f"legacy-ann-{stamp} misfiled room memory"
    memory_engine.record_event(data, session_id="persistent", project_id="pubcast",
                               user_id="ann", room_id="character_ann", feature_id="live_room",
                               event_type="episodic", summary=legacy_line)
    before_restart = memory_engine.recent_for_user(data, user_id="ann", limit=100)
    check("mixed identity excluded from discovery", "ann" not in memory_engine.character_memory_ids(data))
    check("mixed identity excluded from direct SQL reader",
          not memory_engine.recent_character_memories(data, character_id="ann"))

    proc, base = start(data, "second")
    try:
        r = httpx.get(base + "/api/memory/pete/search", params={"query": "green room lamp"}, headers=OWNER, timeout=15)
        check("AFTER RESTART: Pete's memory came back", r.status_code == 200 and pete_line in r.text, str(r.status_code))
        r = httpx.get(base + "/api/memory/newcast_character/search", params={"query": "blue stage light"}, headers=OWNER, timeout=15)
        check("AFTER RESTART: the new character's memory came back", r.status_code == 200 and new_line in r.text, r.text[:160])
        r = httpx.get(base + "/api/memory/ann/recent", headers=OWNER, timeout=15)
        check("AFTER RESTART: Ann still has no character bank", r.status_code == 200 and r.json()["count"] == 0, r.text[:160])
        r = httpx.get(base + "/api/personal-memory/recent", headers=ANN, timeout=15)
        check("AFTER RESTART: Ann still reads her own personal memory", r.status_code == 200 and ann_line in r.text, str(r.status_code))
        r = httpx.get(base + "/api/personal-memory/recent", headers=BOB, timeout=15)
        check("AFTER RESTART: Bob cannot see Ann's personal memory", r.status_code == 200 and ann_line not in r.text, str(r.status_code))
        r = httpx.get(base + "/api/memory/pete/recent", timeout=15)
        check("AFTER RESTART: no token is still refused", r.status_code == 401, str(r.status_code))
        log = (data / "host_second.log").read_text(encoding="utf-8")
        registered = [ln.split("registered character:")[-1].strip() for ln in log.splitlines() if "registered character:" in ln]
        check("conductor registered the new character at startup", "newcast_character" in registered, ", ".join(registered))
        check("conductor did NOT register Ann as a character", "ann" not in registered)
        check("legacy and personal rows remain on disk", all(row in memory_engine.recent_for_user(data, user_id="ann", limit=100) for row in before_restart))
        for line in log.splitlines():
            if "persisted character memories" in line:
                print("host log:", line.strip()[:200])
    finally:
        stop(proc)

    print("data folder:", data)
    passed = sum(RESULTS)
    print(f"RESULT: {passed}/{len(RESULTS)} checks passed")
    return 0 if all(RESULTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
