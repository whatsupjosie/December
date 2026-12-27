"""Release identity cannot be reused after changing or incompletely extracting source."""
import hashlib

import pytest

from modules import jeremy_source as source, jeremy_cases as cases


@pytest.fixture
def package(tmp_path, monkeypatch):
    monkeypatch.delenv('PUBCAST_BUILD', raising=False)
    monkeypatch.setattr(cases, '_BUILD', None)
    monkeypatch.setattr(cases, '__file__', str(tmp_path / 'modules' / 'jeremy_cases.py'))
    inventory = {}
    for name in source.CORE:
        file = tmp_path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(name.encode())
        inventory[name] = hashlib.sha256(file.read_bytes()).hexdigest()
    (tmp_path / source.INVENTORY).write_bytes(source.inventory_bytes(inventory))
    return tmp_path


def test_packaged_source_id_changes_with_revision(package, monkeypatch):
    before = cases.current_build()
    assert before.startswith('z') and len(before) == 10
    file = package / 'main.py'
    file.write_text('revision')
    monkeypatch.setattr(cases, '_BUILD', None)
    assert cases.current_build() == 'unknown'
    updated = {name: hashlib.sha256((package / name).read_bytes()).hexdigest() for name in source.CORE}
    (package / source.INVENTORY).write_bytes(source.inventory_bytes(updated))
    monkeypatch.setattr(cases, '_BUILD', None)
    assert cases.current_build() not in ('unknown', before)


@pytest.mark.parametrize('change', ['extra', 'missing', 'invalid', 'absent', 'traversal'])
def test_bad_inventory_is_unknown(package, change):
    file = package / source.INVENTORY
    if change == 'extra':
        (package / 'modules' / 'extra.py').write_text('extra')
    if change == 'missing':
        (package / 'run_reach.py').unlink()
    if change == 'invalid':
        file.write_bytes(b'{')
    if change == 'absent':
        file.unlink()
    if change == 'traversal':
        import json
        entries = json.loads(file.read_text())
        entries['../outside'] = '0'*64
        file.write_bytes(source.inventory_bytes(entries))
    assert cases.current_build() == 'unknown'


def test_explicit_build_still_wins(package, monkeypatch):
    monkeypatch.setenv('PUBCAST_BUILD', 'explicit')
    assert cases.current_build() == 'explicit'
