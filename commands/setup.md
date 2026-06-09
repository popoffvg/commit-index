---
description: Set up (or repair) the commit-index plugin venv and build the index
allowed-tools: Bash(bash:*), Bash(*/.venv/bin/python:*)
---

Set up the commit-index plugin so its tools are ready to use.

Do the following, reporting concisely at each step:

1. Run `bash ${CLAUDE_PLUGIN_ROOT}/scripts/setup.sh` to create the isolated venv
   and install dependencies (idempotent; safe to re-run). This can take a minute
   on first run (it downloads the embedding/model deps).
2. Show the resolved configuration:
   `${CLAUDE_PLUGIN_ROOT}/.venv/bin/python -m commit_index config`
   - If it reports no repos configured, tell the user to set `COMMIT_INDEX_REPOS`
     in `~/.claude/settings.json` under `"env"` (e.g.
     `"COMMIT_INDEX_REPOS": "backend:~/code/backend"`), or create
     `~/.config/commit-index/config.json` (see the plugin's `config.example.json`).
     Then stop — there is nothing to index until repos are set.
3. If repos are configured, build the index:
   `${CLAUDE_PLUGIN_ROOT}/.venv/bin/python -m commit_index refresh`
   and report the dump/index counts.

Finally, tell the user the `search_commits` tool and `find-commit-examples` skill
are ready (a Claude Code restart may be needed for the MCP server to register).
