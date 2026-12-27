"""E-Pete's durable observations must not become permanent foreground assignments.

The renderer measurements and machine load are controlled at their boundaries.
The monitor, incident ledger, intake, review engine and case stores are real.
"""
from types import SimpleNamespace

import psutil

from modules import jeremy_curiosity as cur
from modules.epete_incidents import SOURCE
from modules.jeremy_cases import JeremyCases
from modules.jeremy_queue import JeremyIntake
from tests.test_epete_incident_identity import Measurements, make_monitor, check
from tests.host_lifespan_helpers import run_isolated_host


def test_identified_monitor_observation_yields_but_emergency_and_work_preempt(tmp_path, monkeypatch):
    now = [1000.0]
    monkeypatch.setattr(psutil, 'cpu_percent', lambda interval: 10)
    monkeypatch.setattr(psutil, 'virtual_memory', lambda: SimpleNamespace(percent=30))
    context = {'systems': [{'system': 'recording', 'reason': 'state_read', 'facts': {'active_session_count': 0}}]}
    cases = JeremyCases(tmp_path / 'cases.db', lambda: now[0])
    cur.shelve(cases, 'Revisit stage lighting', 'active')
    now[0] += cur.ACTIVE
    measurements = Measurements('critical')
    pete, intake, received = make_monitor(tmp_path, measurements)
    check(pete)
    observation, = intake.waiting()
    assert observation['incident_source'] == SOURCE
    assert observation['incident_ref'] and observation['report_id']
    assert observation['urgency'] == 'important'
    assert not intake.has_foreground_work()
    # Reopen the stores: the observation is retained, not dismissed or relabelled.
    intake = JeremyIntake(intake.path)
    pete, _, _ = make_monitor(tmp_path, measurements, intake, received)
    check(pete)
    assert intake.waiting()[0]['incident_ref'] == observation['incident_ref']
    assert cur.review(cases, context, 1, foreground=intake.has_foreground_work)
    assert cur.entries(cases)[0]['checked'] == now[0]
    assert intake.get(observation['id'])['status'] == 'waiting'
    assert not cases.recent()  # no repair case or outcome fabricated by the review

    cur.shelve(cases, 'Revisit camera switching', 'active')
    now[0] += cur.ACTIVE
    before = cur.entries(cases)
    assignment = intake.raise_item('e_pete', 'Recording needed', 'important', 'Check assigned work')
    assert intake.has_foreground_work()
    assert not cur.review(cases, context, 2, foreground=intake.has_foreground_work)
    assert cur.entries(cases) == before
    intake.done(assignment['id'], 'owner', 'Assignment complete')
    assert not intake.has_foreground_work()

    measurements.health = 'emergency'
    check(pete)
    urgent = intake.get(observation['id'])
    assert urgent['incident_ref'] == observation['incident_ref']
    assert urgent['urgency'] == 'critical'
    assert intake.has_foreground_work()
    assert not cur.review(cases, context, 2, foreground=intake.has_foreground_work)
    assert cur.entries(cases) == before
    # A later non-emergency report cannot downgrade a retained urgent assignment.
    measurements.health = 'critical'
    check(pete)
    assert intake.get(observation['id'])['urgency'] == 'critical'
    assert intake.has_foreground_work()


def test_unrelated_or_unproved_reports_remain_foreground(tmp_path):
    intake = JeremyIntake(tmp_path / 'intake.db')
    legacy = intake.raise_item('e_pete', 'twin engine health', 'important', 'legacy standing observation')
    assert not intake.has_foreground_work()
    other = intake.raise_item('e_pete', 'twin engine health', 'important', 'other producer',
                              report_id='report-a', incident_source='other.monitor', incident_ref='other-episode')
    assert intake.has_foreground_work()
    intake.done(other['id'], 'owner', 'Reviewed')
    assert not intake.has_foreground_work()
    unproved = intake.raise_item('e_pete', 'twin engine health', 'important', 'no producer report',
                                 incident_source=SOURCE, incident_ref='unknown-episode')
    assert intake.has_foreground_work()
    intake.done(unproved['id'], 'owner', 'Reviewed')
    assert not intake.has_foreground_work()
    urgent = intake.raise_item('e_pete', 'twin engine health', 'critical', 'emergency')
    assert urgent['id'] == legacy['id'] and intake.has_foreground_work()


def test_mounted_monitor_intake_and_curiosity_consumer(tmp_path):
    run_isolated_host(r'''
import os
import time
import psutil
os.environ["PUBCAST_ENABLE_RUST_CAMERA_CONTROL"] = "0"
os.environ["PUBCAST_AUTO_START_RUST_RENDERER"] = "0"
from starlette.testclient import TestClient
from modules.auth import create_access_token
from modules.epete_incidents import SOURCE
from modules.pete_enhanced import TwinEngineMetrics
from modules.jeremy_cases import JeremyCases
from modules import jeremy_curiosity as cur
import main

# Controlled hardware/load boundaries, not a replaced monitor or scheduler.
class ObservedRuntime(main.PeteEnhanced):
    async def _collect_twin_engine_metrics(self):
        return TwinEngineMetrics(rust_engine_alive=True, observation_valid=True)
main.PeteEnhanced = ObservedRuntime
psutil.cpu_percent = lambda interval=None, percpu=False: 10 if not percpu else [10]
# Preserve all other memory fields used by startup; only the sampled load is controlled.
real_memory = psutil.virtual_memory
psutil.virtual_memory = lambda: real_memory()._replace(percent=30)
owner = {'Authorization': 'Bearer ' + create_access_token({'sub':'focus-owner','role':'owner'})}
with TestClient(main.app) as client:
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        rows = [row for row in main.jeremy_intake.waiting() if row['incident_source'] == SOURCE]
        if rows and main.jeremy_cases.find('intake', rows[0]['id']): break
        time.sleep(.1)
    else: raise AssertionError('No actual identified monitor report reached the case library')
    observation = rows[0]
    assert observation['urgency'] == 'important' and observation['report_id']
    assert not main.jeremy_intake.has_foreground_work()
    assert not main.cadet_corps.has_orders()
    assert cur.spare(main._jeremy_operating_context())
    # Do not call review ourselves: the mounted host's real 30-second idle
    # scheduler must reach the due project while the report stays open.
    due = JeremyCases(main.jeremy_cases.path, lambda: time.time() - cur.ACTIVE - 5)
    cur.shelve(due, 'Follow up on stage lighting', 'active')
    def bookmark():
        return next(row for row in cur.entries(main.jeremy_cases) if row['situation']=='Follow up on stage lighting')
    assert bookmark()['checked'] is None
    deadline = time.monotonic() + 34
    while time.monotonic() < deadline and bookmark()['checked'] is None:
        time.sleep(.2)
    assert bookmark()['checked'] is not None
    response = client.get('/api/cricket/jeremy', headers=owner)
    assert response.status_code == 200, response.text
    visible = next(row for row in response.json()['items'] if row['id']==observation['id'])
    assert visible['status']=='waiting' and visible['incident_ref']==observation['incident_ref']
    assert not main.jeremy_cases.find('intake', observation['id'])['tries']
''', tmp_path, timeout=90)
