#!/usr/bin/env bash
# refresh.sh — dump new commits + (re)build the index, using the plugin venv.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"

if [[ ! -x "$PY" ]]; then
  echo "commit-index: venv missing. Run: bash $ROOT/scripts/setup.sh" >&2
  exit 1
fi
exec "$PY" -m commit_index refresh
