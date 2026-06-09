"""CLI: python -m commit_index {refresh|dump|index|search|serve|config}

  refresh   dump new commits then (re)build the index   (the usual command)
  dump      dump new commits to JSON only
  index     (re)build the cocoindex index from existing dumps
  search    query the index:  search "<query>" [-k N] [--repo NAME] [--since YYYY-MM-DD]
  serve     run the MCP stdio server
  config    print resolved config (repos, model, paths)
"""

from __future__ import annotations

import argparse
import asyncio
import json

from .config import load
from . import dump, flow, server


def main() -> None:
    ap = argparse.ArgumentParser(prog="commit-index")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("refresh")
    sub.add_parser("dump")
    sub.add_parser("index")
    sub.add_parser("serve")
    sub.add_parser("config")
    s = sub.add_parser("search")
    s.add_argument("query")
    s.add_argument("-k", type=int, default=5)
    s.add_argument("--repo", default=None)
    s.add_argument("--since", default=None)
    args = ap.parse_args()

    if args.cmd == "refresh":
        cfg = load()
        dump.dump_all(cfg)
        asyncio.run(flow.run_index(cfg))
    elif args.cmd == "dump":
        dump.dump_all(load())
    elif args.cmd == "index":
        asyncio.run(flow.run_index())
    elif args.cmd == "search":
        flow.run_search(args.query, args.k, args.repo, args.since)
    elif args.cmd == "serve":
        server.main()
    elif args.cmd == "config":
        cfg = load()
        print(json.dumps({
            "repos": [{"name": r.name, "path": str(r.path)} for r in cfg.repos],
            "model": cfg.model, "max_commits": cfg.max_commits,
            "dump_dir": str(cfg.dump_dir), "db_dir": str(cfg.db_dir),
        }, indent=2))


if __name__ == "__main__":
    main()
