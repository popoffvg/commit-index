#!/usr/bin/env bash
# mcp.sh — launch the commit-index MCP server using the plugin's own venv.
# Referenced by .mcp.json via ${CLAUDE_PLUGIN_ROOT}.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT/.venv/bin/python"

if [[ ! -x "$PY" ]]; then
  echo "commit-index: venv missing. Run: bash $ROOT/scripts/setup.sh" >&2
  exit 1
fi
exec "$PY" -m commit_index serve
