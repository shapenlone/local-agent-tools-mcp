"""Web search through DuckDuckGo using the `ddgs` library (no API key needed)."""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional

MAX_RESULTS_LIMIT = 10


def format_results(results: List[Dict[str, Any]]) -> str:
    """Format ddgs-style result dicts (title / href / body) as numbered plain text."""
    if not results:
        return "No results found."
    blocks = []
    for i, r in enumerate(results, 1):
        title = (r.get("title") or "").strip()
        url = (r.get("href") or r.get("url") or "").strip()
        snippet = " ".join((r.get("body") or "").split())
        blocks.append(f"{i}. {title}\n   {url}\n   {snippet}")
    return "\n".join(blocks)


def _default_search(query: str, max_results: int, region: str) -> List[Dict[str, Any]]:
    from ddgs import DDGS  # imported lazily so tests / --help don't need network

    return list(DDGS().text(query, region=region, max_results=max_results))


def web_search(query: str, max_results: int = 5, region: str = "wt-wt",
               search_fn: Optional[Callable[[str, int, str], List[Dict[str, Any]]]] = None) -> str:
    """Search the web. `region` examples: wt-wt (worldwide), cn-zh, us-en."""
    query = (query or "").strip()
    if not query:
        raise ValueError("query must not be empty")
    max_results = max(1, min(int(max_results), MAX_RESULTS_LIMIT))
    results = (search_fn or _default_search)(query, max_results, region)
    return format_results(results[:max_results])
