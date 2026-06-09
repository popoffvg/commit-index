"""cocoindex 1.x flow (index) + vec0 search over commit dumps.

Pipeline: per-commit JSON (dump.py) -> cocoindex localfs source
  -> embed(subject + body + changed-file paths) -> SQLite vec0 (partitioned by repo).

The diff is NOT stored — search returns sha + metadata + a ready-to-run
`git show`; the caller reads the diff via git.

API validated against cocoindex 1.0.2 (reactive runtime: App/Environment/
ContextProvider/mount_each/@coco.fn — NOT the 0.x flow_def API).
"""

from __future__ import annotations

import asyncio
import json
import sqlite3
from dataclasses import dataclass
from typing import Annotated

import numpy as np
import numpy.typing as npt

import cocoindex as coco
from cocoindex.connectors import localfs, sqlite as coco_sqlite
from cocoindex.connectors.sqlite import Vec0TableDef
from cocoindex.ops.sentence_transformers import SentenceTransformerEmbedder
from cocoindex.resources.file import PatternFilePathMatcher

from .config import Config, load

TABLE = "commits_vec"

EMBEDDER = coco.ContextKey[SentenceTransformerEmbedder]("embedder", detect_change=True)
SQLITE_DB = coco.ContextKey[coco_sqlite.ManagedConnection]("index_db")
DUMP_DIR_CTX = coco.ContextKey["object"]("dump_dir")
CFG_CTX = coco.ContextKey["object"]("cfg")


@dataclass
class CommitDoc:
    id: int
    repo: str
    sha: str
    author: str
    date: str
    subject: str
    files: str
    embedding: Annotated[npt.NDArray[np.float32], EMBEDDER]


@coco.fn(memo=True)
async def process_commit(file: localfs.File, table: coco_sqlite.TableTarget[CommitDoc]) -> None:
    embedder = coco.use_context(EMBEDDER)
    cfg: Config = coco.use_context(CFG_CTX)
    d = json.loads(await file.read_text())
    files_str = " ".join(d.get("files", []))
    passage = f"{d['subject']}\n{d.get('body', '')}\n{files_str}".strip()
    table.declare_row(
        row=CommitDoc(
            id=int(d["sha"][:15], 16),
            repo=d["repo"], sha=d["sha"], author=d["author"], date=d["date"],
            subject=d["subject"], files=files_str,
            embedding=await embedder.embed(passage, **cfg.embed_params("index")),
        )
    )


@coco.fn
async def index_main() -> None:
    table = await coco_sqlite.mount_table_target(
        db=SQLITE_DB,
        table_name=TABLE,
        table_schema=await coco_sqlite.TableSchema.from_class(CommitDoc, primary_key=["id"]),
        virtual_table_def=Vec0TableDef(
            partition_key_columns=["repo"],
            auxiliary_columns=["sha", "author", "date", "subject", "files"],
        ),
    )
    matcher = PatternFilePathMatcher(included_patterns=["**/*.json"], excluded_patterns=[])
    files = localfs.walk_dir(DUMP_DIR_CTX, recursive=True, path_matcher=matcher)
    await coco.mount_each(
        coco.component_subpath(coco.Symbol("process_commit")),
        process_commit, files.items(), table,
    )


def _make_embedder(cfg: Config) -> SentenceTransformerEmbedder:
    return SentenceTransformerEmbedder(cfg.model, trust_remote_code=True)


def _build_app(cfg: Config, embedder):
    cfg.db_dir.mkdir(parents=True, exist_ok=True)
    settings = coco.Settings.from_env(str(cfg.db_dir / "cocoindex.db"))
    ctx = coco.ContextProvider()
    ctx.provide(DUMP_DIR_CTX, cfg.dump_dir)
    ctx.provide(CFG_CTX, cfg)
    ctx.provide(SQLITE_DB, coco_sqlite.connect(str(cfg.db_dir / "target.db"), load_vec=True))
    ctx.provide(EMBEDDER, embedder)
    env = coco.Environment(settings, context_provider=ctx)
    return coco.App(coco.AppConfig(name="CommitIndex", environment=env), index_main)


async def run_index(cfg: Config | None = None) -> None:
    cfg = cfg or load()
    if not cfg.dump_dir.exists():
        raise SystemExit(f"dump dir not found: {cfg.dump_dir} (run `commit-index refresh` first)")
    app = _build_app(cfg, _make_embedder(cfg))
    last = None
    async for snap in app.update().watch():
        st = snap.stats.by_component.get("process_commit")
        if st is not None:
            last = st
    if last is not None:
        print(f"[index] adds={last.num_adds} unchanged={last.num_unchanged} "
              f"deletes={last.num_deletes} errors={last.num_errors}")
    else:
        print("[index] no commits processed (empty dump dir?)")


async def search(query: str, k: int = 5, repo: str | None = None, since: str | None = None,
                 cfg: Config | None = None, embedder=None) -> list[dict]:
    cfg = cfg or load()
    db_path = cfg.db_dir / "target.db"
    if not db_path.exists():
        raise FileNotFoundError(f"index not found: {db_path} (run `commit-index refresh` first)")
    embedder = embedder or _make_embedder(cfg)
    vec = (await embedder.embed(query, **cfg.embed_params("query"))).astype("float32").tobytes()

    conn = sqlite3.connect(str(db_path))
    conn.enable_load_extension(True)
    import sqlite_vec
    sqlite_vec.load(conn)
    base = "repo, sha, author, date, subject, files"
    if since:
        # vec0 forbids WHERE on auxiliary cols (date) in a KNN MATCH -> full scan
        where, params = ["date >= ?"], [since]
        if repo:
            where.append("repo = ?"); params.append(repo)
        rows = conn.execute(
            f"SELECT {base}, vec_distance_L2(embedding, ?) AS distance FROM {TABLE} "
            f"WHERE {' AND '.join(where)} ORDER BY distance LIMIT ?", [vec, *params, k],
        ).fetchall()
    else:
        where, params = ["embedding MATCH ?", "k = ?"], [vec, k]
        if repo:
            where.append("repo = ?"); params.append(repo)
        rows = conn.execute(
            f"SELECT {base}, distance FROM {TABLE} WHERE {' AND '.join(where)} ORDER BY distance",
            params,
        ).fetchall()
    conn.close()

    hits = []
    for repo_, sha, author, date, subject, files, dist in rows:
        rp = cfg.repo_path(repo_)
        hits.append({
            "repo": repo_, "sha": sha, "author": author, "date": date,
            "subject": subject, "score": round(1.0 - dist * dist / 2.0, 4),
            "changed_files": files.split()[:15],
            "show": f"git -C {rp} show {sha}" if rp else f"git show {sha}",
        })
    return hits


def run_search(query: str, k: int, repo: str | None, since: str | None) -> None:
    print(json.dumps(asyncio.run(search(query, k, repo, since)), indent=2))
