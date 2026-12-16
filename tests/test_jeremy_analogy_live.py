"""Jeremy learning from alike matters, on the real running program (uvicorn main:app, sign-in enforced, real HTTP).

The data folder is made the way a working copy would leave it: E-Pete reported the twin engine in an emergency three
times, and each time restarting the twin engine was the green light. Then the program starts, and the real E-Pete
finds no renderer on this machine and reports the twin engine's runtime incomplete (the same kind of matter, a
different symptom) through the real intake and Jeremy's real first look. A Cadet has also stopped on a missing camera
(nothing alike). Written by Claude
Opus 5.5 (AI, Anthropic), 2026-12-16.
"""
from __future__ import annotations

import os
import shutil
import sqlite3
import subprocess
import sys
import time

import httpx
import pytest

from modules import auth as auth_module
from modules.jeremy_cases import GREEN, JeremyCases, detail_for_intake, situation_for_intake
from modules.jeremy_queue import JeremyIntake
from tests.test_cricket_line_live import api
from tests.test_jeremy_analogy import EMERGENCY
from tests.test_two_player_world import ROOT, _free_port

CADET = ("Cadet Kip could not finish an order", "Step 2 (preview cam_q): camera cam_q is not there")


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    data = tmp_path_factory.mktemp("jeremy_analogy")
    (data / "pubpartner" / "wardrobes").mkdir(parents=True)
    shutil.copyfile(ROOT / "data" / "pubpartner" / "wardrobes" / "jeremy.ppwear",
                    data / "pubpartner" / "wardrobes" / "jeremy.ppwear")
    intake = JeremyIntake(data / "crickets" / "jeremy_intake.db")
    cases = JeremyCases(data / "system" / "system_memory.db")
    for _ in range(3):
        old = intake.raise_item("e_pete", EMERGENCY["subject"], "critical", EMERGENCY["summary"])
        case = cases.open_case("intake", old["id"], situation_for_intake(old), detail=detail_for_intake(old))
        cases.record_try(case["id"], "Restarted the twin engine", GREEN, "the owner's account", "josie")
        intake.done(old["id"], "josie", "Restarted the twin engine")
    stopped = intake.raise_item("jeremy_cricket", CADET[0], "important", CADET[1])
    # Shapes are dropped, as in a store from before 2026-12-16: the program fills them in when it starts.
    db = sqlite3.connect(data / "system" / "system_memory.db")
    db.execute("DROP TABLE case_shapes")
    db.commit()
    db.close()

    port = _free_port()
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")}
    env.update(PUBCAST_DATA_DIR=str(data), PUBCAST_ENFORCE_AUTH="1", PUBCAST_MANUAL=str(ROOT / "USER_MANUAL.md"),
               PUBCAST_JWT_SECRET=auth_module._SECRET_KEY, OLLAMA_HOST="http://127.0.0.1:9", PYTHONUNBUFFERED="1")
    log = open(data / "host.log", "w", encoding="utf-8")
    proc = subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "127.0.0.1", "--port", str(port),
                             "--log-level", "info"], cwd=str(ROOT), env=env, stdout=log, stderr=subprocess.STDOUT)
    base = f"http://127.0.0.1:{port}"
    try:
        deadline = time.time() + 120
        while time.time() < deadline:
            if proc.poll() is not None:
                log.flush()
                raise AssertionError("PubCast exited during startup:\n" + (data / "host.log").read_text()[-3000:])
            try:
                if httpx.get(base + "/health", timeout=0.5).status_code == 200:
                    break
            except httpx.RequestError:
                pass
            time.sleep(0.3)
        else:
            raise AssertionError("PubCast did not come up")
        waiting = None
        deadline = time.time() + 90
        while waiting is None and time.time() < deadline:       # the real E-Pete's own report
            out = api(base, "GET", "/api/cricket/jeremy", "josie", "owner").json()["items"]
            waiting = next((i for i in out if i["from"] == "E-Pete" and i["status"] == "waiting"), None)
            time.sleep(1.0)
        if waiting is None:
            pytest.skip("E-Pete raised nothing on this machine (its twin engine was healthy), so there is no live report")
        yield base, data, waiting, stopped
    finally:
        proc.terminate()
        try:
            proc.wait(15)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(5)
        log.close()


def item(base, item_id):
    out = api(base, "GET", "/api/cricket/jeremy", "josie", "owner")
    assert out.status_code == 200, out.text
    return [i for i in out.json()["items"] if i["id"] == item_id][0]


def test_the_real_report_learns_from_the_emergencies_and_says_why(host):
    base, data, waiting, _ = host
    now = item(base, waiting["id"])
    got = now["suggest"]
    top = got["courses"][0]
    assert top["course"] == "Restarted the twin engine" and top["worked"] == 3
    if detail_for_intake(now) != detail_for_intake(EMERGENCY):          # E-Pete's own symptom here: near, not the same
        assert got["basis"] == "similar matters" and top["on_similar"] == 3
        assert top["check"]["do"] in ("ask", "check first")                # near results are not leaned on
        assert top["alike"] and "% alike" in top["alike"][0]["said"] and "same who" in top["alike"][0]["said"]
    assert "Restarted the twin engine" in got["said"]
    # Jeremy's real first look kept the program's own account with the case
    db = sqlite3.connect(data / "system" / "system_memory.db")
    kept = db.execute("SELECT s.detail FROM case_shapes s JOIN cases c ON c.id = s.case_id "
                      "WHERE c.source = 'intake' AND c.ref = ?", (waiting["id"],)).fetchone()
    db.close()
    assert kept is not None and kept[0] == detail_for_intake(item(base, waiting["id"]))


def test_a_cadet_on_a_missing_camera_is_not_told_to_restart_the_engine(host):
    base, _, _, stopped = host
    got = item(base, stopped["id"])["suggest"]
    assert "Restarted the twin engine" not in [c["course"] for c in got["courses"]]


def test_shapes_were_filled_in_at_start_and_a_failed_try_goes_last(host):
    base, data, waiting, _ = host
    db = sqlite3.connect(data / "system" / "system_memory.db")
    shaped, cases_n = (db.execute("SELECT COUNT(*) FROM case_shapes").fetchone()[0],
                       db.execute("SELECT COUNT(*) FROM cases").fetchone()[0])
    db.close()
    assert shaped == cases_n and shaped > 3                                   # the starting library too
    out = api(base, "POST", f"/api/cricket/jeremy/{waiting['id']}/tried", "josie", "owner",
              json={"course": "Restarted the twin engine", "result": "red"})
    assert out.status_code == 200, out.text
    after = item(base, waiting["id"])["suggest"]
    assert after["courses"][-1]["course"] == "Restarted the twin engine" and after["courses"][-1]["here"] == "didn't work"


def test_the_library_page_still_answers(host):
    base, *_ = host
    out = api(base, "GET", "/api/cricket/jeremy/library", "josie", "owner")
    assert out.status_code == 200, out.text
    assert any(s["situation"] == "e_pete: twin engine health" for s in out.json()["situations"])
