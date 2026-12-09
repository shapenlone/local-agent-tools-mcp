"""End-to-end tests of the MCP server through an in-process MCP client (no network)."""

import asyncio
import json
import subprocess
import sys

from mcp import Client

from local_agent_tools import server as srv
from local_agent_tools.agent_demo import mcp_tools_to_openai, run_agent


def _text(result):
    return "".join(getattr(c, "text", "") for c in result.content)


def test_lists_three_tools_and_calls_calculator():
    async def go():
        async with Client(srv.mcp) as client:
            tools = (await client.list_tools()).tools
            names = sorted(t.name for t in tools)
            ok = _text(await client.call_tool("calculator", {"expression": "(1 + 2) * 7"}))
            bad = _text(await client.call_tool("calculator", {"expression": "__import__('os')"}))
            blocked = _text(await client.call_tool("fetch_url", {"url": "http://127.0.0.1:9/"}))
            return tools, names, ok, bad, blocked

    tools, names, ok, bad, blocked = asyncio.run(go())
    assert names == ["calculator", "fetch_url", "web_search"]
    assert ok == "21"
    assert bad.startswith("Calculator error")
    assert blocked.startswith("Fetch failed") and "private" in blocked
    openai_tools = mcp_tools_to_openai(tools)
    assert {t["function"]["name"] for t in openai_tools} == set(names)
    calc = next(t for t in openai_tools if t["function"]["name"] == "calculator")
    assert "expression" in calc["function"]["parameters"]["properties"]


def test_web_search_tool_reports_backend_failure(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("network down")

    monkeypatch.setattr(srv, "_web_search", boom)
    out = asyncio.run(_call("web_search", {"query": "x"}))
    assert out.startswith("Search failed: RuntimeError")


async def _call(name, args):
    async with Client(srv.mcp) as client:
        return _text(await client.call_tool(name, args))


def test_agent_loop_with_scripted_model():
    """A scripted 'model' asks for the calculator, then answers using the tool result."""
    script = [
        {"content": None, "tool_calls": [{"id": "c1", "type": "function",
         "function": {"name": "calculator", "arguments": json.dumps({"expression": "17.5/100*2480"})}}]},
        {"content": "17.5% of 2480 is 434."},
    ]
    seen_messages = []

    async def chat(messages, tools):
        seen_messages.append(list(messages))
        return script[len(seen_messages) - 1]

    async def call_tool(name, args):
        return await _call(name, args)

    answer = asyncio.run(run_agent("what is 17.5% of 2480?", chat, call_tool, tools=[]))
    assert answer == "17.5% of 2480 is 434."
    tool_msg = seen_messages[1][-1]
    assert tool_msg["role"] == "tool" and tool_msg["content"] == "434" and tool_msg["tool_call_id"] == "c1"


def test_agent_loop_recovers_from_bad_arguments_and_caps_steps():
    bad_call = {"content": "", "tool_calls": [{"id": "x", "function": {"name": "calculator", "arguments": "{not json"}}]}
    msgs = []

    async def chat(messages, tools):
        msgs.append(messages)
        return bad_call

    async def call_tool(name, args):
        raise AssertionError("should not be called with invalid JSON")

    answer = asyncio.run(run_agent("q", chat, call_tool, tools=[], max_steps=2))
    assert "maximum number of tool-calling steps" in answer
    assert msgs[1][-1]["content"].startswith("Tool error")


def test_cli_help_starts():
    for cmd in (["local_agent_tools", "--help"], ["local_agent_tools.agent_demo", "--help"]):
        out = subprocess.run([sys.executable, "-m", cmd[0], *cmd[1:]], capture_output=True, text=True, timeout=60)
        assert out.returncode == 0 and "usage" in out.stdout.lower()


def test_stdio_subprocess_end_to_end():
    """Launch the real server as a subprocess over stdio, the way Cherry Studio does."""
    from mcp.client.stdio import StdioServerParameters

    async def go():
        params = StdioServerParameters(command=sys.executable, args=["-m", "local_agent_tools"])
        async with Client(params) as client:
            names = sorted(t.name for t in (await client.list_tools()).tools)
            result = _text(await client.call_tool("calculator", {"expression": "2 ** 8"}))
            return names, result

    names, result = asyncio.run(asyncio.wait_for(go(), timeout=60))
    assert names == ["calculator", "fetch_url", "web_search"] and result == "256"
