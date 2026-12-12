#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
PY="${PYTHON:-python3}"
"$PY" scripts/bootstrap_dependencies.py
"$PY" run_pubpartner.py --preflight
printf '\nPubPartner is starting (inside PubCast if PubCast is running; otherwise on its own at the address shown below)\n'
printf 'Keep this terminal open. Press Ctrl+C to stop PubPartner.\n\n'
"$PY" run_pubpartner.py
