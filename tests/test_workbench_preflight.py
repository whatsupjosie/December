"""Keep the packaged offline preflight runnable and non-destructive."""
from pathlib import Path
import os
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def test_preflight_checks_real_reach_routes_and_assets():
    # The preflight starts a real host. Without PUBCAST_DATA_DIR it makes its own disposable folder, as it does for
    # a person running it; inheriting the test session's folder would put two hosts on one folder while the
    # session's own host is open, which the data-folder lock (modules/data_folder_lock.py) rightly refuses.
    env = {key: value for key, value in os.environ.items() if key != 'PUBCAST_DATA_DIR'}
    result = subprocess.run([sys.executable, str(ROOT / 'tools/workbench_preflight.py')],
                            cwd=ROOT, env=env, capture_output=True, text=True, timeout=90)
    assert result.returncode == 0, (result.stdout + '\n' + result.stderr)[-4000:]
    assert 'PREFLIGHT PASS' in result.stdout
    assert 'Reach page /writers-room' in result.stdout
    assert 'Reach page /pubpartner' in result.stdout
    for name in ('pete', 'repeat', 'sir_purfluous'):
        assert 'PASS  First-run bot config ' + name in result.stdout
    assert 'PASS  Jeremy excluded from room bots' in result.stdout
    assert 'PASS  Jeremy case and intake services' in result.stdout
    assert 'PASS  Jeremy findings reject unsigned access' in result.stdout
