#!/usr/bin/env python3
"""Sequential, offline-capable acceptance driver; never installs or deploys.

Run in a dedicated clean checkout with disposable HOME and application data.
A successful driver exit is not certification of manual or unmeasured gates.
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
PY = sys.executable
BASELINE = "7ae8a02898224b59b291a7cd29827e605773e420"

# Each set exercises an actual user-facing subsystem or failure boundary.
SUITES = {
    "boot-authority": [
        "test_00_integrity.py", "test_01_startup.py", "test_02_routing.py",
        "test_03_health.py", "test_04_websockets.py", "test_05_services.py",
        "test_full_host_route_authority.py", "test_route_inventory.py",
        "test_dependency_and_entrypoint_authority.py", "test_main_route_authorization_parity.py",
        "test_security_authority.py", "test_websocket_cookie_auth.py",
        "test_foresight_airgapped_ui.py", "test_workbench_preflight.py",
    ],
    "avatar-world": [
        "test_avatar_imports.py", "test_avatar_rerig.py", "test_walking_girl_animations.py",
        "test_character_art_lesson.py", "test_world_walk_host_integration.py",
        "test_world_walk_glb_browser.py", "test_touch_navigation_browser.py",
        "test_avatar_from_picture_browser.py", "test_two_player_world.py",
        "test_world_pet_browser.py", "test_bella_faux_pas_launch_acceptance.py",
    ],
    "studio-control-media": [
        "test_control_page_end_to_end.py", "test_camera_pool_browser.py",
        "test_shared_studio_switchers.py", "test_production25d_browser.py",
        "test_director_dock_browser.py", "test_program_audio_contract.py",
        "test_participant_audio_browser.py", "test_admitted_guest_recording_browser.py",
        "test_live_sources_e2e.py", "test_clacker_recording_browser.py",
        "test_recording_modes_e2e.py", "test_recording_pipeline_e2e.py",
        "test_studio25d_archive_browser.py", "test_reconstruction_e2e.py",
        "test_recording_portable_bundle.py", "test_recording_integrity_audit.py",
        "test_capture_engine_safety.py", "test_studio_pete_speech.py",
    ],
    "writers-room": [
        "test_2i_claude_functionality_browser.py", "test_2i_format_matrix.py",
        "test_2i_rich_surface_stress_browser.py", "test_2i_save_freshness_browser.py",
        "test_2i_reload_restores_solo_text.py", "test_2i_adversarial_rich_saves.py",
        "test_2i_offline_launcher.py", "test_2i_speech_wiring.py",
        "test_writers_room_real_http.py",
    ],
    "partner-ai-memory": [
        "test_pubpartner_menus_browser.py", "test_pubpartner_calibration.py",
        "test_pubpartner_cartridge_memory_wiring.py", "test_pubpartner_backup_isolation.py",
        "test_pubpartner_shared_auth_authority.py", "test_alex_memory_reach.py",
        "test_eq_broker_and_presence.py", "test_ai_runtime_slots.py",
        "test_offline_brain.py", "test_smollm_lifecycle.py", "test_install_local_model.py",
        "test_speech_host_acceptance.py", "test_pete_character_offline.py",
    ],
    "recovery-and-archive": [
        "test_restart_persistence_e2e.py", "test_saves_survive_restart.py",
        "test_data_checkpoint_host_recovery.py", "test_blackbox_capture_disconnect.py",
        "test_blackbox_real_http.py", "test_blackbox_retention_policy.py",
        "test_recording_integrity_audit.py", "test_recreate_bundle_contract.py",
        "test_foresight_reload_lifecycle.py", "test_foresight_file_workspace.py",
        "conversation_ownership/test_archive_package.py",
    ],
    "primp": ["test_primp_host_integration.py", "primp_chromium/test_mirror.py"],
}

def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT).decode("utf-8", "replace").strip()

def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()

def write_json(path, value):
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(value, indent=2), encoding="utf-8")
    os.replace(temporary, path)

def junit_summary(path):
    if not path.is_file():
        return None
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    issues = []
    counts = dict(passed=0, failed=0, errors=0, skipped=0)
    for case in cases:
        status = "passed"
        for tag, label in [("error", "errors"), ("failure", "failed"), ("skipped", "skipped")]:
            child = case.find(tag)
            if child is not None:
                status = label
                issues.append({
                    "test": case.get("classname", "") + "::" + case.get("name", ""),
                    "status": label, "message": child.get("message", ""),
                })
                break
        counts[status] += 1
    return {**counts, "total": len(cases), "issues": issues}

def inventory(out):
    # Git inventory, not a proof of dynamic reachability. Do not treat an
    # unreferenced name as permission to delete a source or an archive.
    tracked = subprocess.check_output(["git", "ls-files", "--stage", "-z"], cwd=ROOT)
    records = []
    for entry in tracked.split(b"\0"):
        if not entry:
            continue
        header, filename = entry.split(b"\t", 1)
        mode, blob, stage = header.decode("ascii").split()
        records.append((filename.decode("utf-8", "surrogateescape"), mode, blob, stage))
    with (out / "source-inventory.csv").open("w", newline="", encoding="utf-8", errors="backslashreplace") as f:
        writer = csv.writer(f)
        writer.writerow(["path", "git_mode", "git_object", "index_stage", "classification",
                         "entry_point_or_caller", "retention_purpose", "test_or_trace_evidence",
                         "decision", "review_status"])
        for path, mode, blob, stage in records:
            low = path.lower()
            first = low.split("/")[0]
            if first in {"recovery", "handoffs", "evidence", "saved-workflows-inactive"}:
                kind = "archive/evidence candidate"
            elif first == "tests" or low.startswith("tools/acceptance/"):
                kind = "verification"
            elif first in {"modules", "runtime", "static", "2i", "2i-backend", "pubpartner",
                           "foresight", "code_collector", "iteration_wallet", "launcher", "rust_crate"} or low == "main.py":
                kind = "runtime/source candidate"
            else:
                kind = "asset/config/document/other"
            writer.writerow([path, mode, blob, stage, kind, "", "", "", "",
                             "unreviewed; confirm actual caller or retention purpose"])
    return len(records)

def terminate_tree(proc):
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
        if proc.poll() is None:
            proc.kill()
    else:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    proc.wait()

def run_stage(out, name, argv, *, cwd=ROOT, seconds=1800, env=None, xml=None):
    started = time.monotonic()
    log = out / (name + ".log")
    print("RUN", name, flush=True)
    result = {"name": name, "command": [str(x) for x in argv], "cwd": str(cwd),
              "started_utc": now(), "log": str(log), "status": "UNKNOWN"}
    try:
        with log.open("w", encoding="utf-8") as f:
            options = {"creationflags": subprocess.CREATE_NEW_PROCESS_GROUP} if os.name == "nt" else {"start_new_session": True}
            proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT, **options)
            try:
                result["exit_code"] = proc.wait(timeout=seconds)
                result["status"] = "PASS" if proc.returncode == 0 else "FAIL"
            except subprocess.TimeoutExpired:
                terminate_tree(proc)
                result.update(status="TIMEOUT", exit_code=proc.returncode)
            except BaseException:
                terminate_tree(proc)
                raise
    except OSError as e:
        result.update(status="BLOCKED", error=str(e))
    if xml:
        try:
            result["junit"] = junit_summary(xml)
            if result["status"] == "PASS":
                summary = result["junit"]
                if not summary or not summary["total"]:
                    result["status"] = "BLOCKED"
                elif summary["failed"] or summary["errors"]:
                    result["status"] = "FAIL"
                elif summary["skipped"]:
                    result["status"] = "PASS_WITH_SKIPS"
        except (OSError, ET.ParseError) as e:
            result.update(status="BLOCKED", error="Unreadable JUnit evidence: " + str(e))
    if not xml and result["status"] == "PASS":
        # TAP and Jest expose skipped test counts. Legacy standalone scripts may
        # have no test-count protocol; a zero exit is supporting evidence only.
        output = log.read_text(encoding="utf-8", errors="replace")
        skipped = re.search(r"(?mi)^#\s*skipped?\s+[1-9]\d*\b|\b[1-9]\d* skipped\b|#\s*SKIP\b", output)
        if skipped:
            result["status"] = "PASS_WITH_SKIPS"
        elif not re.search(r"(?mi)^#\s*tests\s+[1-9]\d*\b|^Tests:\s+.*[1-9]\d* passed\b", output):
            result["status"] = "PASS_EXIT_ONLY_REVIEW_REQUIRED"
    result["duration_seconds"] = round(time.monotonic() - started, 3)
    result["finished_utc"] = now()
    print(result["status"], name, result["duration_seconds"], "s", flush=True)
    return result

def build_plan(profile, suites, out, node_paths):
    plan = []
    def pytest_stage(name, paths, limit, settings=None):
        stage = out / name
        xml = out / (name + ".xml")
        plan.append(dict(name=name, argv=[PY, "-m", "pytest", "-ra", *paths,
                         "--junitxml=" + str(xml), "--basetemp=" + str(stage / "pytest-temp")],
                         seconds=limit, xml=xml, settings=settings or {}, kind="pytest"))
    for name in suites:
        pytest_stage(name, ["tests/" + p for p in SUITES[name]], 3600)
    if profile in ("full", "release"):
        pytest_stage("full-python-suite", ["tests"], 10800)
        pytest_stage("acceptance-extras", ["tools/acceptance/test_finishing_transfer.py",
                     "tools/acceptance/test_measure_recorded_clacker.py",
                     "tools/acceptance/test_render_and_mobile_boundaries.py",
                     "tools/acceptance/test_virtual_peer_timing.py"], 3600)
        for path in node_paths:
            # Execute each file in a fresh process, including standalone legacy assertion scripts.
            name = "node-" + Path(path).name.replace(".", "-")
            plan.append(dict(name=name, argv=["node", path], seconds=300, kind="node", settings={}))
        plan.append(dict(name="code-collector-jest", argv=["npm.cmd" if os.name == "nt" else "npm", "test"],
                         cwd=ROOT / "code_collector", seconds=1800, kind="node", settings={}))
        pytest_stage("collector-extractor", ["code_collector/extractors/test_conversation.py"], 600)
    if profile == "release":
        pytest_stage("program-30min", ["tools/acceptance/studio_long_take.py"], 3000,
                     {"PUBCAST_LONG_TAKE_MINUTES": "30"})
        pytest_stage("two-peer-30min", ["tools/acceptance/test_recording_endurance.py"], 3600,
                     {"PUBCAST_ENDURANCE_SECONDS": "1800"})
    elif profile == "smoke":
        pytest_stage("program-2min", ["tools/acceptance/studio_long_take.py"], 900,
                     {"PUBCAST_LONG_TAKE_MINUTES": "2"})
        pytest_stage("two-peer-2min", ["tools/acceptance/test_recording_endurance.py"], 900,
                     {"PUBCAST_ENDURANCE_SECONDS": "120"})
    return plan

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=["smoke", "full", "release"], default="smoke")
    parser.add_argument("--suite", choices=sorted(SUITES), action="append",
                        help="Select targeted suites instead of all; full/release still runs its additional stages")
    parser.add_argument("--out", type=Path, required=True, help="New evidence directory outside checkout")
    parser.add_argument("--plan-only", action="store_true", help="Inventory and print commands; no tests")
    parser.add_argument("--confirm-disposable-checkout", action="store_true",
                        help="Required for execution; not for plan-only")
    args = parser.parse_args()
    out = args.out.resolve()
    if out == ROOT or ROOT in out.parents:
        parser.error("Evidence directory must be outside the checkout")
    if out.exists():
        parser.error("Choose a NEW evidence directory; never overwrite previous evidence")
    if not args.plan_only and not args.confirm_disposable_checkout:
        parser.error("Use a dedicated disposable checkout and explicitly confirm it")
    revision = git("rev-parse", "HEAD")
    dirty = git("status", "--porcelain", "--untracked-files=normal")
    if dirty and not args.plan_only:
        parser.error("Checkout is not clean; use a fresh disposable checkout")
    out.mkdir(parents=True, exist_ok=False)
    report = {"revision": revision, "design_baseline": BASELINE, "profile": args.profile,
              "started_utc": now(), "python": sys.version, "platform": sys.platform,
              "dirty_checkout": bool(dirty),
              "prerequisites": {"node": shutil.which("node"), "npm": shutil.which("npm"),
                                "ffmpeg": shutil.which("ffmpeg"), "ffprobe": shutil.which("ffprobe"),
                                "pytest": importlib.util.find_spec("pytest") is not None,
                                "playwright": importlib.util.find_spec("playwright") is not None,
                                "pytest_playwright": importlib.util.find_spec("pytest_playwright") is not None},
              "stages": [], "manual_gates": [
                  "physical camera/microphone and real multi-device guest",
                  "Windows native application packaging and phone touch usability",
                  "three recording modes over production-length take with export/reconstruction",
                  "offline fallback actually answering with network disabled",
                  "full UI menu/action inventory and archive reachability/retention review",
                  "promotional show rehearsal and owner visual/operational approval",
              ]}
    report["tracked_paths"] = inventory(out)
    nodes = sorted(str(p.relative_to(ROOT)).replace(os.sep, "/") for p in (ROOT / "tests").iterdir()
                   if p.is_file() and (re.fullmatch(r"test_.*\.(js|cjs)", p.name)
                                      or p.name in {"production25d.test.cjs", "wiring_smoke_node.js", "smollm_browser_dom.cjs"}))
    plan = build_plan(args.profile, args.suite or list(SUITES), out, nodes)
    report["plan"] = [{**p, "argv": p["argv"]} for p in plan]
    # JSON conversion of Path values in the internal plan.
    report["plan"] = [{k: str(v) if isinstance(v, Path) else v for k, v in p.items()} for p in report["plan"]]
    write_json(out / "report.json", report)
    if args.plan_only:
        for p in plan:
            print(p["name"], subprocess.list2cmdline(p["argv"]))
        report["status"] = "PLAN_ONLY"
        write_json(out / "report.json", report)
        return 0
    if importlib.util.find_spec("pytest") is None:
        report["status"] = "BLOCKED: pytest not installed"
        write_json(out / "report.json", report)
        return 2
    # Separate application data and scratch directories; do not read or alter
    # the user's real data. The repository's pytest fixtures also isolate host state.
    env = dict(os.environ)
    for k in list(env):
        if k.startswith(("PUBCAST_", "OPENAI_", "ANTHROPIC_", "GEMINI_", "GOOGLE_API_", "GROQ_", "OPENROUTER_", "MISTRAL_", "AZURE_OPENAI_")):
            env.pop(k, None)
    env.update(PYTHONUNBUFFERED="1", PYTHONDONTWRITEBYTECODE="1", PUBCAST_DATA_DIR=str(out / "runtime-data"))
    (out / "runtime-data").mkdir()
    try:
        for p in plan:
            folder = out / p["name"]
            folder.mkdir()
            stage_env = {**env, **p["settings"], "PUBCAST_EVIDENCE_DIR": str(folder)}
            result = run_stage(out, p["name"], p["argv"], cwd=p.get("cwd", ROOT),
                               seconds=p["seconds"], env=stage_env, xml=p.get("xml"))
            report["stages"].append(result)
            write_json(out / "report.json", report)
    except KeyboardInterrupt:
        report["status"] = "INTERRUPTED"
        write_json(out / "report.json", report)
        return 130
    report["finished_utc"] = now()
    report["checkout_changes_after_run"] = git("status", "--porcelain", "--untracked-files=normal")
    statuses = [s["status"] for s in report["stages"]]
    report["status"] = ("AUTOMATED_PASS_MANUAL_GATES_PENDING" if statuses and all(s == "PASS" for s in statuses)
                        and not report["checkout_changes_after_run"] else "REVIEW_REQUIRED")
    write_json(out / "report.json", report)
    # A manifest hashes the collected evidence; it is not a release signature.
    with (out / "evidence-sha256.txt").open("w", encoding="utf-8") as f:
        for p in sorted(out.rglob("*")):
            if p.is_file() and not p.is_symlink() and p.name != "evidence-sha256.txt":
                h = hashlib.sha256()
                with p.open("rb") as stream:
                    for chunk in iter(lambda: stream.read(1024 * 1024), b""):
                        h.update(chunk)
                f.write(h.hexdigest() + "  " + p.relative_to(out).as_posix() + "\n")
    print("Result:", report["status"], "Evidence:", out)
    return 0 if report["status"].startswith("AUTOMATED_PASS") else 1

if __name__ == "__main__":
    raise SystemExit(main())
