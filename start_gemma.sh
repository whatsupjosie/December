#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
exec python3 setup_smollm.py --model gemma4-e2b "$@"
