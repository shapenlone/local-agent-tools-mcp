"""MCP server exposing web_search, fetch_url and calculator."""

from __future__ import annotations

import argparse
from typing import Optional, Sequence

from mcp.server.mcpserver import MCPServer

from . import __version__
from .calc import CalcError, calculate
from .fetch import DEFAULT_MAX_CHARS, FetchError, fetch_text
from .search import web_search as _web_search

mcp = MCPServer(
    "local-agent-tools",
    instructions=(
        "Tools for local models: web_search (DuckDuckGo), fetch_url (page as plain text) and calculator "
        "(exact arithmetic - use it instead of doing maths in your head)."
    ),
)


@mcp.tool()
def web_search(query: str, max_results: int = 5, region: str = "wt-wt") -> str:
    """Search the web with DuckDuckGo. Returns numbered results with title, URL and snippet.

    Args:
        query: What to search for.
        max_results: Number of results, 1-10.
        region: Region code, e.g. wt-wt (worldwide), cn-zh (China), us-en.
    """
    try:
        return _web_search(query, max_results, region)
    except Exception as exc:  # search backends fail in many ways; report instead of crashing
        return f"Search failed: {type(exc).__name__}: {exc}"


@mcp.tool()
def fetch_url(url: str, max_chars: int = DEFAULT_MAX_CHARS) -> str:
    """Download a web page and return its readable text (scripts, menus and styling removed).

    Args:
        url: An http:// or https:// URL. Private/local addresses are blocked.
        max_chars: Maximum characters to return (200-100000).
    """
    try:
        return fetch_text(url, max_chars)
    except FetchError as exc:
        return f"Fetch failed: {exc}"


@mcp.tool()
def calculator(expression: str) -> str:
    """Evaluate an arithmetic expression exactly, e.g. "(3.5 + 2) * sqrt(16) / 7".

    Supports + - * / // % ** (or ^), parentheses, pi, e, and sqrt, sin, cos, tan, log, ln, exp,
    abs, round, floor, ceil, min, max, factorial.
    """
    try:
        return calculate(expression)
    except CalcError as exc:
        return f"Calculator error: {exc}"


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="local-agent-tools-mcp", description="MCP server with search, fetch and calculator tools.")
    p.add_argument("--version", action="version", version=f"local-agent-tools-mcp {__version__}")
    p.add_argument("--transport", choices=["stdio", "streamable-http"], default="stdio",
                   help="stdio (default; used by Cherry Studio etc.) or streamable-http")
    p.add_argument("--host", default="127.0.0.1", help="bind address for streamable-http")
    p.add_argument("--port", type=int, default=8765, help="port for streamable-http")
    return p


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = build_parser().parse_args(argv)
    if args.transport == "stdio":
        mcp.run("stdio")
    else:
        mcp.run("streamable-http", host=args.host, port=args.port)


if __name__ == "__main__":
    main()
