import pytest

from local_agent_tools.search import format_results, web_search


def test_format_results():
    out = format_results([{"title": "A", "href": "https://a.example", "body": "alpha\n  beta"},
                          {"title": "B", "href": "https://b.example", "body": ""}])
    assert out.splitlines()[0] == "1. A"
    assert "https://a.example" in out and "alpha beta" in out and "2. B" in out
    assert format_results([]) == "No results found."


def test_web_search_uses_injected_backend_and_clamps():
    seen = {}

    def fake(query, n, region):
        seen.update(query=query, n=n, region=region)
        return [{"title": f"T{i}", "href": f"https://x/{i}", "body": "b"} for i in range(n)]

    out = web_search("  rocm mi300x  ", max_results=99, region="us-en", search_fn=fake)
    assert seen == {"query": "rocm mi300x", "n": 10, "region": "us-en"}
    assert out.count("https://x/") == 10
    assert web_search("q", max_results=0, search_fn=fake).count("https://x/") == 1


def test_empty_query_rejected():
    with pytest.raises(ValueError):
        web_search("   ", search_fn=lambda *a: [])
