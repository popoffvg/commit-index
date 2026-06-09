#!/usr/bin/env bash
# refresh-bg.sh — fire-and-forget refresh for the SessionStart hook.
# Returns immediately; never blocks session start. Idempotent (skips if running).
# No-op if the venv isn't set up yet, so a fresh install doesn't error on startup.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
LOG="${TMPDIR:-/tmp}/commit-index-refresh.log"

[[ -x "$PY" ]] || exit 0
if pgrep -f "commit_index refresh" >/dev/null 2>&1; then
  exit 0
fi
nohup "$PY" -m commit_index refresh >"$LOG" 2>&1 &
disown || true
exit 0
