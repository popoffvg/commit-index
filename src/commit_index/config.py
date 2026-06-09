"""Configuration for commit-index.

Resolution order (highest first):
  1. Environment variables (COMMIT_INDEX_*) — settable via Claude settings.json `env`.
  2. A JSON config file at $COMMIT_INDEX_CONFIG, else ~/.config/commit-index/config.json.
  3. Built-in defaults.

Repos are the one required setting. Specify either:
  - env: COMMIT_INDEX_REPOS="name:/abs/path,other:/abs/path2"
  - config file: {"repos": [{"name": "pl", "path": "/abs/path"}, ...]}
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path

DEFAULT_MODEL = "Snowflake/snowflake-arctic-embed-xs"
DEFAULT_MAX_COMMITS = 2000
# models exposing ['query','document'] prompt names (arctic, nomic-v1.5)
_PROMPTED_MODELS = ("nomic", "arctic")


def _state_home() -> Path:
    return Path(os.environ.get("XDG_STATE_HOME", Path.home() / ".local/state"))


def _cache_home() -> Path:
    return Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))


@dataclass
class Repo:
    name: str
    path: Path


@dataclass
class Config:
    repos: list[Repo]
    model: str = DEFAULT_MODEL
    max_commits: int = DEFAULT_MAX_COMMITS
    dump_dir: Path = field(default_factory=lambda: _cache_home() / "commit-index")
    db_dir: Path = field(default_factory=lambda: _state_home() / "commit-index/db")

    def repo_path(self, name: str) -> Path | None:
        return next((r.path for r in self.repos if r.name == name), None)

    @property
    def prompted(self) -> bool:
        return any(m in self.model.lower() for m in _PROMPTED_MODELS)

    def embed_params(self, side: str) -> dict:
        """side: 'index' | 'query'. Maps to the model's prompt_name."""
        if self.prompted:
            return {"prompt_name": "document" if side == "index" else "query"}
        return {}


def _parse_repos_env(value: str) -> list[Repo]:
    repos = []
    for chunk in value.split(","):
        chunk = chunk.strip()
        if not chunk:
            continue
        if ":" not in chunk:
            raise ValueError(f"COMMIT_INDEX_REPOS entry must be name:path, got {chunk!r}")
        name, _, path = chunk.partition(":")
        repos.append(Repo(name=name.strip(), path=Path(os.path.expanduser(path.strip()))))
    return repos


def _config_file_path() -> Path:
    env = os.environ.get("COMMIT_INDEX_CONFIG")
    if env:
        return Path(os.path.expanduser(env))
    return Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "commit-index/config.json"


def load() -> Config:
    file_data: dict = {}
    cf = _config_file_path()
    if cf.is_file():
        file_data = json.loads(cf.read_text())

    # repos: env wins, else file
    repos: list[Repo] = []
    if os.environ.get("COMMIT_INDEX_REPOS"):
        repos = _parse_repos_env(os.environ["COMMIT_INDEX_REPOS"])
    elif file_data.get("repos"):
        repos = [Repo(name=r["name"], path=Path(os.path.expanduser(r["path"])))
                 for r in file_data["repos"]]
    if not repos:
        raise SystemExit(
            "commit-index: no repos configured. Set COMMIT_INDEX_REPOS=\"name:/path,...\" "
            f"or add a 'repos' list to {cf}."
        )

    def pick(env_key: str, file_key: str, default, cast=lambda x: x):
        if os.environ.get(env_key):
            return cast(os.environ[env_key])
        if file_key in file_data:
            return cast(file_data[file_key])
        return default

    cfg = Config(repos=repos)
    cfg.model = pick("COMMIT_INDEX_MODEL", "model", DEFAULT_MODEL)
    cfg.max_commits = pick("COMMIT_INDEX_MAX", "max_commits", DEFAULT_MAX_COMMITS, int)
    cfg.dump_dir = pick("COMMIT_INDEX_DUMP", "dump_dir", cfg.dump_dir,
                        lambda x: Path(os.path.expanduser(str(x))))
    cfg.db_dir = pick("COMMIT_INDEX_DB", "db_dir", cfg.db_dir,
                      lambda x: Path(os.path.expanduser(str(x))))
    return cfg
