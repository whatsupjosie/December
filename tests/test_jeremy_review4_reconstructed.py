"""Recreated from the retained December 19 review4-adversarial.log.

The original /tmp test file was not supplied. Each function body below follows
the statements visible in that log; this is a reconstruction, not a recovered
original file. The shared mounted-router fixture is the existing production-
path fixture. Keep these regressions alongside the newer recovery cases.
"""
import pytest

from tests.test_jeremy_pending_intake import setup  # noqa: F401


def test_retry_normalized_action(setup):
    client, intake, cases, path, identity = setup
    body = {'course': 'Repair', 'result': 'green', 'action': 'unregistered-action'}
    assert client.post(path + '/tried', json=body).status_code == 200
    assert client.post(path + '/tried', json=body).status_code == 200


def test_new_fault_not_swallowed(setup, monkeypatch):
    client, intake, cases, path, identity = setup
    original = intake.done

    def fail(*a):
        raise OSError('injected')

    monkeypatch.setattr(intake, 'done', fail)
    with pytest.raises(OSError):
        client.post(path + '/tried', json={'course': 'Repair', 'result': 'green'})
    monkeypatch.setattr(intake, 'done', original)
    new = intake.raise_item('e_pete', 'test fault', 'critical', 'fault recurred after repair')
    client.get('/api/cricket/jeremy')
    assert intake.get(new['id'])['status'] == 'waiting'


def test_undone_green_not_closed(setup):
    client, intake, cases, path, identity = setup
    item = path.rsplit('/', 1)[1]
    case = cases.open_case('intake', item, 'fault')
    attempt = cases.record_try(case['id'], 'Repair', 'green')
    cases.undone(attempt['id'], 'owner', 'reversed repair')
    client.get('/api/cricket/jeremy')
    assert intake.get(item)['status'] == 'waiting'
