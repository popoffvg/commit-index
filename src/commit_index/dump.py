"""Dump first-parent commits to per-commit JSON files.

One JSON per commit under <dump_dir>/<repo>/<sha>.json. Idempotent: a commit
whose JSON already exists is skipped. Done in Python (not shell) to avoid the
git-format parsing pitfalls:
  - merge subjects/bodies span newlines and use NUL separators here;
  - merge-commit file lists need `git log -1 --first-parent --name-only`
    (`git show`/`diff-tree --first-parent` yield nothing on merges).
"""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from .config import Config, Repo

_TRAILER = re.compile(
    r"^(Co-authored-by|Signed-off-by|Reviewed-by):.*$", re.IGNORECASE | re.MULTILINE
)
_REC = "\x1e"  # record separator
_FLD = "\x1f"  # field separator
_FORMAT = f"%H{_FLD}%an{_FLD}%aI{_FLD}%s{_FLD}%b{_REC}"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True
    ).stdout


def _default_branch(repo: Path) -> str:
    ref = _git(repo, "symbolic-ref", "--short", "refs/remotes/origin/HEAD").strip()
    return ref.split("/", 1)[-1] if ref else "main"


def _clean_body(body: str) -> str:
    body = _TRAILER.sub("", body)
    return "\n".join(ln for ln in body.splitlines() if ln.strip()).strip()


def dump_repo(cfg: Config, repo: Repo) -> tuple[int, int]:
    """Return (new, existing) counts for one repo."""
    if not (repo.path / ".git").is_dir():
        print(f"[skip] {repo.name}: not a git repo at {repo.path}")
        return (0, 0)
    out_dir = cfg.dump_dir / repo.name
    out_dir.mkdir(parents=True, exist_ok=True)
    branch = _default_branch(repo.path)

    raw = _git(repo.path, "log", "--first-parent", branch,
               f"-n{cfg.max_commits}", f"--format={_FORMAT}")
    new = existing = 0
    for rec in raw.split(_REC):
        rec = rec.strip("\n")
        if not rec:
            continue
        parts = rec.split(_FLD)
        if len(parts) < 5:
            continue
        sha, author, date, subject, body = parts[0], parts[1], parts[2], parts[3], parts[4]
        if not sha:
            continue
        f = out_dir / f"{sha}.json"
        if f.exists():
            existing += 1
            continue
        files = _git(repo.path, "log", "-1", "--first-parent",
                     "--name-only", "--format=", sha).splitlines()
        doc = {
            "repo": repo.name, "sha": sha, "author": author, "date": date,
            "subject": subject, "body": _clean_body(body),
            "files": [x for x in files if x.strip()][:50],
        }
        f.write_text(json.dumps(doc))
        new += 1
    print(f"[dump] {repo.name}: +{new} new, {existing} existing -> {out_dir}")
    return (new, existing)


def dump_all(cfg: Config) -> int:
    total_new = 0
    for repo in cfg.repos:
        total_new += dump_repo(cfg, repo)[0]
    return total_new
