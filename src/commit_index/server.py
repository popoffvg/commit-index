"""MCP server exposing `search_commits` over the commit-example index.

One tool: given a task description, return the most similar past commits across
the configured repos (message + metadata + a ready-to-run `git show`). The
caller reads the diffs via git — diffs are not stored. The embedder is loaded
once and kept warm across calls.
"""

from __future__ import annotations

import asyncio
import json

import mcp.types as types
from mcp.server import Server
from mcp.server.stdio import stdio_server

from . import flow
from .config import load

app = Server("commit-index")
_cfg = None
_embedder = None


def _ensure():
    global _cfg, _embedder
    if _cfg is None:
        _cfg = load()
        _embedder = flow._make_embedder(_cfg)
    return _cfg, _embedder


@app.list_tools()
async def list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="search_commits",
            description=(
                "Find past commits semantically similar to a task description, to use "
                "as concrete examples. Returns commit message + metadata + changed files "
                "+ a ready-to-run `git show` per hit. Read the diff yourself via the "
                "returned `show` command — diffs are not included. Use BEFORE implementing "
                "a task to find and mimic prior work."
            ),
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string",
                              "description": "Task description / intent to match against commit messages."},
                    "top_k": {"type": "integer", "default": 5, "minimum": 1, "maximum": 25},
                    "repo": {"type": "string",
                             "description": "Restrict to one configured repo name. Omit for all."},
                    "since": {"type": "string",
                              "description": "ISO date (YYYY-MM-DD); only commits on/after it."},
                },
                "required": ["query"],
            },
        )
    ]


@app.call_tool()
async def call_tool(name: str, arguments: dict) -> list[types.TextContent]:
    if name != "search_commits":
        raise ValueError(f"unknown tool: {name}")
    cfg, embedder = _ensure()
    try:
        hits = await flow.search(
            query=arguments["query"],
            k=int(arguments.get("top_k", 5)),
            repo=arguments.get("repo"),
            since=arguments.get("since"),
            cfg=cfg, embedder=embedder,
        )
        payload = json.dumps(hits, indent=2)
    except FileNotFoundError as e:
        payload = json.dumps({"error": str(e)})
    return [types.TextContent(type="text", text=payload)]


async def _main() -> None:
    async with stdio_server() as (read, write):
        await app.run(read, write, app.create_initialization_options())


def main() -> None:
    asyncio.run(_main())


if __name__ == "__main__":
    main()
