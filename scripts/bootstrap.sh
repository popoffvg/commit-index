#!/usr/bin/env bash
# bootstrap.sh — make the plugin ready to use with zero manual steps.
# Wired to SessionStart. Returns IMMEDIATELY; all heavy work is backgrounded.
#
#   - venv missing      -> create it + install deps (background, once).
#   - venv present      -> refresh the index (background, if repos configured).
#
# Idempotent: never runs two setups/refreshes at once; logs to a temp file.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"
LOG="${TMPDIR:-/tmp}/commit-index.log"
LOCK="$ROOT/.venv/.setup.lock"

# --- venv present: just refresh (fast no-op when nothing changed) ---
if [[ -x "$PY" ]]; then
  if ! pgrep -f "commit_index refresh" >/dev/null 2>&1; then
    nohup "$PY" -m commit_index refresh >"$LOG" 2>&1 &
    disown || true
  fi
  exit 0
fi

# --- venv missing: bootstrap it once, in the background ---
if [[ -f "$LOCK" ]] || pgrep -f "commit-index/scripts/setup.sh" >/dev/null 2>&1; then
  exit 0   # setup already in progress
fi
if ! command -v uv >/dev/null 2>&1; then
  echo "commit-index: 'uv' not found — install https://docs.astral.sh/uv/ then restart, or run scripts/setup.sh." >"$LOG"
  exit 0
fi

(
  mkdir -p "$(dirname "$LOCK")" 2>/dev/null || true
  : >"$LOCK"
  echo "commit-index: first-run setup (creating venv + installing deps)…" >"$LOG"
  if bash "$ROOT/scripts/setup.sh" >>"$LOG" 2>&1; then
    echo "commit-index: setup done; building index…" >>"$LOG"
    "$ROOT/.venv/bin/python" -m commit_index refresh >>"$LOG" 2>&1 || true
  fi
  rm -f "$LOCK" 2>/dev/null || true
) &
disown || true
exit 0
