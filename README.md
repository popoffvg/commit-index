# commit-index

Semantic search over your git history. Given a task ("add a transactional
endpoint", "extract routing into a package"), it finds the past commits that did
similar work so you can read their diffs and mimic the structure — cutting the
"where does this land / how is it done here" part of planning.

- **`search_commits`** MCP tool — query → ranked commits (message + changed files
  + a ready-to-run `git show`). Diffs are read via git, not stored.
- **`find-commit-examples`** skill — teaches the agent the workflow: search →
  `git show` → score each hit → mimic.
- Indexes **first-parent (merged-PR) commits** across the repos you configure.
- Local embeddings (sentence-transformers), local SQLite vec0 store. No API keys.

## Install

### Via marketplace (recommended)

```
/plugin marketplace add ~/Documents/git/commit-index      # or the git URL
/plugin install commit-index@commit-index-marketplace
```

### Set up the Python environment (once)

The plugin runs in its own isolated venv. Requires [`uv`](https://docs.astral.sh/uv/).

```
bash ~/.claude/plugins/<...>/commit-index/scripts/setup.sh
```

(After install, the plugin path is shown by `/plugin`. You can also run
`scripts/setup.sh` from a clone.)

## Configure which repos to index

Two ways (env wins over file):

**A. Claude settings / environment** — set in `~/.claude/settings.json` under
`"env"`, or export in your shell:

```json
{ "env": { "COMMIT_INDEX_REPOS": "backend:~/code/backend,web:~/code/web" } }
```

**B. Config file** — `~/.config/commit-index/config.json` (or point
`COMMIT_INDEX_CONFIG` at one). See `config.example.json`.

| Setting | Env var | Default |
|---|---|---|
| repos (required) | `COMMIT_INDEX_REPOS="name:path,..."` | — |
| embedding model | `COMMIT_INDEX_MODEL` | `Snowflake/snowflake-arctic-embed-xs` |
| max commits/repo | `COMMIT_INDEX_MAX` | `2000` |
| dump dir | `COMMIT_INDEX_DUMP` | `~/.cache/commit-index` |
| index db dir | `COMMIT_INDEX_DB` | `~/.local/state/commit-index/db` |

## Build the index

```
.venv/bin/python -m commit_index refresh      # dump new commits + (re)build index
```

The plugin also runs `refresh` in the background at every session start (idempotent
and fast when nothing changed), so the index stays fresh automatically.

## CLI

```
python -m commit_index refresh                 # dump + index (usual command)
python -m commit_index search "add a migration" -k 5 [--repo backend] [--since 2026-01-01]
python -m commit_index config                  # show resolved config
python -m commit_index serve                   # run the MCP server (used by the plugin)
```

## How it works

1. `dump` walks `git log --first-parent` per repo and writes one JSON per commit
   (subject, cleaned body, author, date, first-parent changed-file list). Merge
   file lists use `git log -1 --first-parent --name-only` (plain `git show` is
   empty on merges). Idempotent: existing commits are skipped.
2. `index` is a [cocoindex](https://cocoindex.io/) flow: localfs JSON source →
   embed `subject + body + file paths` → SQLite `vec0` table, partitioned by repo.
   Incremental (memoized) — re-runs only embed new commits.
3. `search_commits` embeds the query and runs a vec0 KNN (or a full scan when
   `since` is set, since vec0 forbids WHERE on auxiliary columns in KNN).

## Notes

- Quality vs speed: `arctic-embed-xs` is tiny and fast (good for thousands of
  commits on CPU). Set `COMMIT_INDEX_MODEL` to a larger model for better matching
  if you can afford the embedding time.
- The similarity score ranks loosely — the skill instructs the agent to read each
  diff and classify it (`template` / `orientation` / `false-positive`) rather than
  trust the raw ranking.
