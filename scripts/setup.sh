#!/usr/bin/env bash
# setup.sh — create a self-contained venv for the plugin and install deps.
# Run once after installing the plugin (or after pulling updates).
#   bash scripts/setup.sh
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$ROOT/.venv"

if ! command -v uv >/dev/null 2>&1; then
  echo "commit-index setup: 'uv' is required (https://docs.astral.sh/uv/). Install it and re-run." >&2
  exit 1
fi

echo "commit-index: creating venv at $VENV (python 3.11)"
uv venv "$VENV" --python 3.11

echo "commit-index: installing the package + deps into the venv"
uv pip install --python "$VENV/bin/python" -e "$ROOT"

echo "commit-index: done."
echo "Next: configure repos, then run:  $VENV/bin/python -m commit_index refresh"
"$VENV/bin/python" -m commit_index config >/dev/null 2>&1 \
  && echo "Config OK." \
  || echo "No repos configured yet — set COMMIT_INDEX_REPOS or create a config.json (see README)."
