"""Exercise the recovered manifest CLI against a prepared package."""
import json
import subprocess
import sys
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"


def test_manifest_verifies_package_without_claiming_prior_validation(tmp_path):
    package = tmp_path / "PubPartner package"
    package.mkdir()
    payload = package / "program.py"
    payload.write_text("print('start')\n", encoding="utf-8")
    build = [sys.executable, str(SCRIPTS / "build_release_manifest.py"), str(package)]
    verify = [sys.executable, str(SCRIPTS / "verify_release_manifest.py"), str(package)]

    missing_version = subprocess.run(build, capture_output=True, text=True)
    assert missing_version.returncode == 2
    assert "Pass --version" in missing_version.stderr

    subprocess.run([*build, "--version", "packaging-check"], capture_output=True, check=True)
    manifest_path = package / "RELEASE_MANIFEST.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert manifest["name"] == package.name
    assert manifest["version"] == "packaging-check"
    assert "validation" not in manifest
    assert json.loads(subprocess.check_output(verify))["ok"]

    payload.write_text("print('other')\n", encoding="utf-8")
    changed = subprocess.run(verify, capture_output=True, text=True)
    assert changed.returncode == 1
    assert "hash: program.py" in json.loads(changed.stdout)["errors"]

    (package / "VERSION").write_text("legacy-version\n", encoding="utf-8")
    subprocess.run(build, capture_output=True, check=True)
    assert json.loads(manifest_path.read_text(encoding="utf-8"))["version"] == "legacy-version"
    assert json.loads(subprocess.check_output(verify))["ok"]
