"""Run the frozen recording audit selection with independent data and evidence."""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile
import xml.etree.ElementTree as ET


ROOT = Path('/workspace/scratch/7b1ba44565f8')
REPO = ROOT / 'PubCast-day-audit-2026-12-09'
EVIDENCE = ROOT / 'day-audit-evidence'


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--label', required=True)
    parser.add_argument('--prepare-only', action='store_true')
    args = parser.parse_args()
    if not args.label or any(ch not in 'abcdefghijklmnopqrstuvwxyz0123456789-_' for ch in args.label):
        parser.error('label must contain only lowercase letters, digits, hyphens and underscores')
    label = args.label
    prior = json.loads((REPO / 'handoffs/evidence/recording-reconciliation-2026-12-09/consolidated-command.json').read_text())
    selected = [name for name in prior['command'] if name.startswith('tests/') and name.endswith('.py')]
    selected += [
        'tests/test_capture_start_lifecycle.py',
        'tests/test_performer_streamer_lifecycle.py',
        'tests/test_recording_mode_start_lifecycle.py',
        'tests/test_capture_report_portability.py',
        'tests/test_native_recording_lifecycle_audit.py',
        'tests/test_recording_mode_failure_lifecycle.py',
        'tests/test_recording_modes_e2e.py',
        'tests/test_recording_faults_e2e.py',
        'tests/test_pubpartner_bootstrap_dependencies.py',
        'tests/horizon_ref_reconciliation_release_hygiene.py',
        'tests/horizon_ref_epete_voxel_bridge_pass_1.py',
        'tests/test_pubpartner_menus_browser.py::test_workspace_import_restores_appearance_and_rejects_partial_layout',
    ]
    node_files = [
        'tests/test_studio25d_confidence.cjs',
        'tests/test_production25d_capture.cjs',
        'tests/test_capture_browser_contracts_node.js',
        'tests/test_operator_recording_controls_node.js',
        'tests/test_operator_recording_session_node.js',
    ]
    runtime_root = (Path('/tmp') / 'allocated-at-run' if args.prepare_only else
                    Path(tempfile.mkdtemp(prefix=f'pubcast-full-{label}-')))
    if not args.prepare_only:
        for name in ('data', 'assets', 'xdg'):
            (runtime_root / name).mkdir(mode=0o700)
    environment = {
        'PUBCAST_DATA_DIR': str(runtime_root / 'data'),
        'PUBCAST_ASSETS_DIR': str(runtime_root / 'assets'),
        'XDG_RUNTIME_DIR': str(runtime_root / 'xdg'),
        'PUBCAST_TEST_RENDERER': str(REPO / 'bin/ws_renderer'),
        'PUBCAST_RENDERER_BINARY': str(REPO / 'bin/ws_renderer'),
        'PLAYWRIGHT_BROWSERS_PATH': str(ROOT / 'day-audit-env/browsers'),
    }
    command = [
        str(ROOT / 'day-audit-env/bin/python'), '-m', 'pytest', '-q', '-rs', *selected,
        '--browser', 'chromium', '--tracing', 'retain-on-failure', '--screenshot', 'only-on-failure',
        '--output', str(EVIDENCE / f'{label}-browser-artifacts'),
        '--basetemp', str(runtime_root / 'work'),
        '--junitxml', str(EVIDENCE / f'{label}.xml'),
    ]
    node_command = ['node', '--test', *node_files]
    plan = {'cwd': str(REPO), 'command': command, 'node_command': node_command, 'environment': environment, 'runtime_root': str(runtime_root)}
    if args.prepare_only:
        (EVIDENCE / f'{label}-plan.json').write_text(json.dumps(plan, indent=2))
        print(json.dumps({'prepared_only': True, 'pytest_selections': len(selected), 'node_files': len(node_files), 'plan': str(EVIDENCE / f'{label}-plan.json')}, indent=2))
        return 0
    log = EVIDENCE / f'{label}.txt'
    record_file = EVIDENCE / f'{label}-command.json'
    if log.exists() or record_file.exists():
        raise RuntimeError(f'evidence already exists for {label}; choose another label')
    relevant = set(prior['files_sha256']) | {name.split('::')[0] for name in selected} | set(node_files)
    relevant.update({
        'modules/recording_modes.py', 'modules/rust_stage.py', 'modules/rust_camera_routes.py',
        'static/production25d_app.js', 'static/production25d_capture.js',
        'static/production25d_sources.js', 'static/production25d_storage.js',
        'static/studio25d_remote_feed.js', 'scripts/bootstrap_dependencies.py', 'scripts/sanitize_release.py',
        'tests/test_production25d_browser.py', 'bin/ws_renderer',
    })
    hashes = {name: digest(REPO / name) for name in sorted(relevant)}
    record = {
        **plan, 'started_utc': datetime.datetime.now(datetime.timezone.utc).isoformat(),
        'head': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=REPO, text=True).strip(),
        'status_at_start': subprocess.check_output(['git', 'status', '--short'], cwd=REPO, text=True),
        'files_sha256': hashes,
        'note': 'Expanded prior 24-file audit plus lifecycle, persistence, mode/fault and concurrent-target regression selection. Skips are recorded separately, never treated as acceptance.',
    }
    record_file.write_text(json.dumps(record, indent=2))
    with log.open('w') as output:
        result = subprocess.run(command, cwd=REPO, env={**os.environ, **environment}, stdout=output, stderr=subprocess.STDOUT, timeout=1200)
    record['pytest_exit_code'] = result.returncode
    with (EVIDENCE / f'{label}-node.txt').open('w') as output:
        node = subprocess.run(node_command, cwd=REPO, env={**os.environ, **environment}, stdout=output, stderr=subprocess.STDOUT, timeout=180)
    record['node_exit_code'] = node.returncode
    record['finished_utc'] = datetime.datetime.now(datetime.timezone.utc).isoformat()
    record['changed_during_run'] = [name for name, sha in hashes.items() if digest(REPO / name) != sha]
    junit = EVIDENCE / f'{label}.xml'
    if junit.exists():
        cases = ET.parse(junit).getroot().findall('.//testcase')
        record['junit'] = {
            'total': len(cases),
            'failed': sum(case.find('failure') is not None for case in cases),
            'errors': sum(case.find('error') is not None for case in cases),
            'skipped': [{'test': case.get('classname', '') + '::' + case.get('name', ''), 'reason': case.find('skipped').get('message', '')} for case in cases if case.find('skipped') is not None],
        }
        record['junit']['passed'] = len(cases) - record['junit']['failed'] - record['junit']['errors'] - len(record['junit']['skipped'])
    record_file.write_text(json.dumps(record, indent=2))
    print(json.dumps({key: value for key, value in record.items() if key not in {'files_sha256', 'command', 'node_command'}}, indent=2))
    print(log.read_text()[-10000:])
    print((EVIDENCE / f'{label}-node.txt').read_text()[-3500:])
    return result.returncode or node.returncode


if __name__ == '__main__':
    raise SystemExit(main())
