"""Jeremy's identity vessel (modules/jeremy_vessel.py), wired 2026-12-14.

His wardrobe file is checked, put into his own vessel and read back. Since 2026-12-15 Jeremy is not a chat bot, so
nothing wears it over a model prompt.
Written by Claude Opus 5.5 (AI, Anthropic), 2026-12-14.
"""
import io
import json
import shutil
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest

from modules.bots import BotManager
from modules.jeremy_vessel import (
    WardrobeError, ensure_jeremy_vessel, identity_text, read_wardrobe, vessel_path, wardrobe_path,
    keep_jeremy_identity,
)
from modules.models import BotConfig, BotProvider
from modules.pubpartner_vessel import VesselStore

ROOT = Path(__file__).resolve().parents[1]
WARDROBE = ROOT / "data" / "pubpartner" / "wardrobes" / "jeremy.ppwear"


@pytest.fixture
def data_dir(tmp_path):
    target = wardrobe_path(tmp_path)
    target.parent.mkdir(parents=True)
    shutil.copyfile(WARDROBE, target)
    return tmp_path


def _rezip(raw: bytes, change: dict) -> bytes:
    src = zipfile.ZipFile(io.BytesIO(raw))
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name in src.namelist():
            z.writestr(name, change.get(name, src.read(name)))
    return out.getvalue()


def test_her_wardrobe_file_is_kept_as_she_made_it():
    import hashlib
    assert hashlib.sha256(WARDROBE.read_bytes()).hexdigest() == \
        "7f014fcfb6c9b31938d74e55455d8cb2a291ab6424ec2e7b4e2376b1c1a6169c"
    w = read_wardrobe(WARDROBE.read_bytes())
    assert w["manifest"]["agent_id"] == "jeremy" and "identity.md" in w["checked_files"]


def test_a_changed_or_foreign_wardrobe_is_refused():
    raw = WARDROBE.read_bytes()
    with pytest.raises(WardrobeError, match="checksum"):
        read_wardrobe(_rezip(raw, {"identity.md": b"# Jeremy\n\nSomeone else entirely.\n"}))
    manifest = json.loads(zipfile.ZipFile(io.BytesIO(raw)).read("manifest.json"))
    manifest["agent_id"] = "alex"
    with pytest.raises(WardrobeError):
        read_wardrobe(_rezip(raw, {"manifest.json": json.dumps(manifest).encode()}))
    with pytest.raises(WardrobeError, match="zip"):
        read_wardrobe(b"not a zip")


def test_wardrobe_goes_into_his_own_vessel_and_reads_back(data_dir):
    first = ensure_jeremy_vessel(data_dir)
    assert first["ok"] and first["created"]
    assert vessel_path(data_dir).name == "jeremy.pubpartner"
    assert not (data_dir / "pubpartner" / "vessels" / "alex.pubpartner").exists()   # Alex's vessel untouched
    store = VesselStore.open(vessel_path(data_dir), read_only=True)
    values = store.identity_values()
    assert "conversational conscience and context broker" in values["wardrobe.identity.md"]
    assert values["wardrobe.manifest"]["owner"] == "Curtsy"
    alex = store.relationship("alex")
    assert alex["entity"]["display_name"] == "Alex"
    assert alex["relationships"][0]["state"]["notes"] == "Jeremy does not replace Alex's role."
    assert store.get_asset(values["wardrobe.sha256"])["byte_length"] == WARDROBE.stat().st_size
    assert store.verify_audit()["ok"]
    again = ensure_jeremy_vessel(data_dir)
    assert again["ok"] and not again["created"] and not again["updated"]
    text = identity_text(data_dir)
    for words in ("Who you are: Jeremy Cricket is PubCast's system-level conversational conscience and context broker.",
                  "Your voice: Clear, factual, continuity-aware, practical, and honest.",
                  "Hear Alex. Integrate truth/history/context.",
                  "Jeremy integrates factual history, practical context"):
        assert words in text


def test_a_bad_wardrobe_is_reported_not_fatal(tmp_path):
    target = wardrobe_path(tmp_path)
    target.parent.mkdir(parents=True)
    target.write_bytes(b"broken")
    result = ensure_jeremy_vessel(tmp_path)
    assert not result["ok"] and "zip" in result["reason"]
    assert identity_text(tmp_path) == ""
    assert ensure_jeremy_vessel(tmp_path / "nowhere")["ok"] is False


def test_keeping_it_reports_the_identity_and_needs_no_bot_manager(data_dir):
    result = keep_jeremy_identity(data_dir)
    assert result["ok"] and result["identity_chars"] > 100
    assert "conversational conscience" in identity_text(data_dir)


def test_running_app_keeps_jeremys_vessel(main_module):
    state = main_module.app.state.jeremy_vessel
    assert state["ok"] and state["identity_chars"] > 100, state
    assert main_module.bot_manager.get_config("jeremy") is None          # not a chat bot (2026-12-15)
    assert not (ROOT / "data" / "bots" / "jeremy.json").exists()


def test_package_is_initialization_only(tmp_path):
    result = keep_jeremy_identity(tmp_path, packaged=WARDROBE)
    assert result['ok'] and result['created']
    assert not wardrobe_path(tmp_path).exists()
    store = VesselStore.open(vessel_path(tmp_path))
    store.set_identity('wardrobe.sha256', 'personal-version', authority='owner')
    assert not keep_jeremy_identity(tmp_path, packaged=WARDROBE)['ok']
    assert store.identity_values()['wardrobe.sha256'] == 'personal-version'
    local = wardrobe_path(tmp_path)
    local.parent.mkdir(exist_ok=True, parents=True)
    local.write_bytes(b'incomplete local edit')
    assert not keep_jeremy_identity(tmp_path, packaged=WARDROBE)['ok']
    assert local.read_bytes() == b'incomplete local edit'
