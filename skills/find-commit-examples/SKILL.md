---
name: find-commit-examples
description: >
  Find prior commits in the indexed repositories to use as concrete examples
  before implementing a task. Use BEFORE writing code for any feature, fix, or
  refactor — e.g. "add an API handler", "add a DB migration", "extract a module",
  "add a model field". Trigger on implement/add/fix/refactor requests. Surfaces
  how similar work was done so you can mimic the structure, file layout, and tests.
---

# find-commit-examples

Retrieve past commits semantically similar to the current task, then read their
diffs to use as a template. Backed by the `search_commits` MCP tool over an index
of first-parent (merged-PR) commits in the configured repositories.

## Workflow

1. **Search.** Call `mcp__commit-index__search_commits` with the task intent as
   `query`, phrased like a commit subject ("add transactional list endpoint",
   "extract routing into a public package"). Optionally pass `repo` to narrow,
   `top_k`, or `since` (YYYY-MM-DD).

2. **Read the diffs.** Each hit includes a ready-to-run `show` command. Run the
   top few:

   ```
   git -C <repo-path> show <sha>
   ```

   The index stores message + changed-file list only — the diff is NOT indexed,
   so you must `git show` to see the code.

3. **Score each hit** (see below) — the similarity score alone is unreliable.

4. **Mimic.** Use the hits you scored `template` for which files to touch, naming,
   test layout, and where the change lands. Cross-check against current code
   (files may have moved since the example commit).

## Scoring a hit — DO NOT trust the similarity score's ranking

The cosine score ranks by message/path *prose* similarity, and hits often cluster
tightly (e.g. 0.57–0.64), so #1 vs #4 is near-meaningless. After `git show`,
classify each hit yourself, judged on the diff:

- **`template`** — the diff touches the *same files/subsystem* you're about to
  change AND demonstrates the *same kind of change* (new handler, extract-to-
  package, migration, attach path…). Copy its structure + test layout.
- **`orientation`** — right subsystem, different change. Tells you *where* work
  lands and *how it's tested here*, but not a copy source.
- **`false-positive`** — high score, unrelated diff (matched on a shared word, or
  a huge dir-restructure commit). Discard.

Judge `template`-worthiness in priority order:
1. **File overlap** — does it edit the files your task will edit? (strongest signal)
2. **Change shape** — same operation kind, not just same nouns.
3. **Test harness** — does it add tests in the harness you'll use? Often the
   biggest time-saver.
4. **Recency** — newer reflects current conventions; prefer it on ties.

Report the tier per hit (e.g. `96bb73f4 — template`, `9ef7a9f3 — false-positive`)
so the human sees your judgement, not raw scores. If the best you find is
`orientation` (no `template`), say so plainly — a novel change shape often has no
prior template, and that absence is itself useful signal.

## Notes

- Scores are cosine similarity (higher = closer). Below ~0.25 is weak — treat as
  loose inspiration, not a template.
- If no relevant hit, fall back to your normal code search.
- Index freshness: rebuilt by the plugin's `refresh` (auto-run in the background
  at session start). Very recent commits may be absent until the next refresh.
