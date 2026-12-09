"""Run an explicitly selected final audit group and preserve its exact evidence."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess


ROOT = Path('/workspace/scratch/7b1ba44565f8')
REPO = ROOT / 'PubCast-day-audit-2026-12-09'
EVIDENCE = ROOT / 'day-audit-evidence'
PYTHON = ROOT / 'day-audit-env/bin/python'


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('group', choices=('source-host', 'source-continuity', 'browser'))
    parser.add_argument('--label', required=True)
    parser.add_argument('--renderer-profile', choices=('debug', 'release'), default='release')
    args = parser.parse_args()
    if not args.label or any(ch not in 'abcdefghijklmnopqrstuvwxyz0123456789-_' for ch in args.label):
        parser.error('label must contain only lowercase letters, digits, hyphens and underscores')
    label = args.label
    log_path = EVIDENCE / f'{label}.txt'
    command_path = EVIDENCE / f'{label}-command.json'
    if log_path.exists() or command_path.exists():
        raise RuntimeError(f'evidence already exists for {label}; choose a new label')
    groups = {
        'source-host': ['tests/test_native_recording_host_integration.py'],
        'source-continuity': ['tests/test_rust_program_recorder.py::test_records_continuous_program_through_cuts_and_a_gap'],
        'browser': ['tests/test_2i_typewriter_embedded_browser.py', 'tests/test_rust_native_director_browser.py'],
    }
    tests = groups[args.group]
    renderer = (
        ROOT / 'day-audit-env/rust-target' / args.renderer_profile / 'ws_renderer'
        if args.group.startswith('source-')
        else REPO / 'bin/ws_renderer'
    )
    environment = {
        'PUBCAST_DATA_DIR': str(EVIDENCE / f'{label}-data'),
        'PUBCAST_ASSETS_DIR': str(EVIDENCE / f'{label}-assets'),
        'PUBCAST_TEST_RENDERER': str(renderer),
        'PUBCAST_RENDERER_BINARY': str(renderer),
        'PLAYWRIGHT_BROWSERS_PATH': str(ROOT / 'day-audit-env/browsers'),
    }
    command = [
        str(PYTHON), '-m', 'pytest', '-q', '-rs', *tests,
        '--basetemp', str(EVIDENCE / f'{label}-work'),
        '--junitxml', str(EVIDENCE / f'{label}.xml'),
        '--browser', 'chromium', '--tracing', 'retain-on-failure',
        '--screenshot', 'only-on-failure', '--output', str(EVIDENCE / f'{label}-browser-artifacts'),
    ]
    prior = json.loads((REPO / 'handoffs/evidence/recording-reconciliation-2026-12-09/consolidated-command.json').read_text())
    relevant = set(prior['files_sha256']) | {name.split('::')[0] for name in tests} | {
        'modules/rust_stage.py', 'modules/rust_camera_routes.py',
        'modules/recording_modes.py',
        'static/studio25d_remote_feed.js', '2i/2i-assets/studio-desk.css',
        'tests/test_2i_hosted_layout.py', 'static/director_switcher.html',
    }
    rust_build = None
    if args.group.startswith('source-'):
        rust_build = json.loads((EVIDENCE / 'rust-build-command.json').read_text())
        mismatches = [
            name for name, value in rust_build['source_sha256'].items()
            if sha256(REPO / 'rust_crate' / name) != value
        ]
        if mismatches:
            raise RuntimeError(f'source-built executable no longer matches current Rust source: {mismatches}')
        relevant.update('rust_crate/' + name for name in rust_build['source_sha256'])
    hashes = {name: sha256(REPO / name) for name in sorted(relevant)}
    record = {
        'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'group': args.group, 'cwd': str(REPO), 'command': command,
        'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
        'environment': environment, 'files_sha256': hashes,
        'renderer': {'path': str(renderer), 'sha256': sha256(renderer), 'bytes': renderer.stat().st_size},
    }
    if rust_build is not None:
        record['renderer_source_matches_current_repository'] = True
        record['renderer_source_commit'] = rust_build['source_commit']
    command_path.write_text(json.dumps(record, indent=2))
    with log_path.open('w') as output:
        result = subprocess.run(command, cwd=REPO, env={**os.environ, **environment}, stdout=output, stderr=subprocess.STDOUT, timeout=600)
    record['exit_code'] = result.returncode
    record['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    record['changed_during_run'] = [name for name, value in hashes.items() if sha256(REPO / name) != value]
    record['renderer_unchanged'] = sha256(renderer) == record['renderer']['sha256']
    command_path.write_text(json.dumps(record, indent=2))
    print(json.dumps({key: value for key, value in record.items() if key != 'files_sha256'}, indent=2))
    print(log_path.read_text()[-7000:])
    return result.returncode


if __name__ == '__main__':
    raise SystemExit(main())
