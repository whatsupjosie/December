"""Jeremy's identity vessel (modules/jeremy_vessel.py), wired 2026-12-14.

His wardrobe file is checked, put into his own vessel, read back as the identity he wears, and BotManager adds it
after his own prompt on every model call without touching data/bots/jeremy.json.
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
    wear_jeremy_identity,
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


def test_bot_manager_wears_it_over_his_own_prompt_without_saving_it(data_dir):
    worn = {}
    fake = SimpleNamespace(wear_identity=lambda bot_id, text: worn.setdefault(bot_id, text))
    result = wear_jeremy_identity(data_dir, fake)
    assert result["ok"] and result["identity_chars"] > 100 and "jeremy" in worn
    holder = SimpleNamespace(_worn_identity={})
    BotManager.wear_identity(holder, "jeremy", worn["jeremy"])
    cfg = BotConfig(bot_id="jeremy", name="Jeremy Cricket", provider=BotProvider.OLLAMA, model="m",
                    api_key_env="", system_prompt="You are Jeremy Cricket, the orchestrator.")
    worn_cfg = BotManager._wearing(holder, cfg)
    assert worn_cfg.system_prompt.startswith("You are Jeremy Cricket, the orchestrator.\n\nFrom your identity vessel")
    assert cfg.system_prompt == "You are Jeremy Cricket, the orchestrator."          # the stored config is unchanged
    assert BotManager._wearing(holder, worn_cfg).system_prompt == worn_cfg.system_prompt   # never twice
    other = cfg.model_copy(update={"bot_id": "pete"})
    assert BotManager._wearing(holder, other).system_prompt == cfg.system_prompt


def test_running_app_wears_jeremys_vessel(main_module):
    state = main_module.app.state.jeremy_vessel
    assert state["ok"], state
    bm = main_module.bot_manager
    assert "conversational conscience" in bm._worn_identity["jeremy"]
    saved = json.loads((ROOT / "data" / "bots" / "jeremy.json").read_text(encoding="utf-8"))
    assert "identity vessel" not in saved["system_prompt"]
