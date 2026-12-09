"""Example: an OpenAI-compatible tool-calling loop against a local model (KoboldCpp, llama.cpp, Ollama, ...).

It starts this package's MCP server over stdio, exposes its tools to the model in OpenAI
`tools` format, executes whatever tool calls the model makes, and feeds the results back
until the model answers in plain text.

    local-agent-demo "What is 17.5% of 2480, and what's the latest stable Python version?" \
        --base-url http://localhost:5001/v1

Tool calling must be supported by your model/server (e.g. llama.cpp with --jinja, KoboldCpp
with a tool-capable model and chat template, Ollama with a tools-capable model).
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from typing import Any, Awaitable, Callable, Dict, List, Optional

import httpx

SYSTEM_PROMPT = (
    "You are a helpful assistant with tools. Use calculator for any arithmetic, web_search for "
    "current information, and fetch_url to read a page found via search. Answer concisely."
)

ChatFn = Callable[[List[Dict[str, Any]], List[Dict[str, Any]]], Awaitable[Dict[str, Any]]]
ToolFn = Callable[[str, Dict[str, Any]], Awaitable[str]]


def mcp_tools_to_openai(tools: List[Any]) -> List[Dict[str, Any]]:
    """Convert MCP Tool objects (name / description / input_schema) to OpenAI `tools` entries."""
    out = []
    for t in tools:
        schema = getattr(t, "input_schema", None) or getattr(t, "inputSchema", None) or {"type": "object", "properties": {}}
        out.append({"type": "function",
                    "function": {"name": t.name, "description": t.description or "", "parameters": schema}})
    return out


async def run_agent(question: str, chat: ChatFn, call_tool: ToolFn, tools: List[Dict[str, Any]],
                    max_steps: int = 6, system: str = SYSTEM_PROMPT,
                    log: Optional[Callable[[str], None]] = None) -> str:
    """The tool-calling loop. `chat` and `call_tool` are injected so the loop is easy to test."""
    log = log or (lambda _m: None)
    messages: List[Dict[str, Any]] = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    for step in range(max_steps):
        msg = await chat(messages, tools)
        calls = msg.get("tool_calls") or []
        messages.append({"role": "assistant", "content": msg.get("content") or "", **({"tool_calls": calls} if calls else {})})
        if not calls:
            return (msg.get("content") or "").strip()
        for call in calls:
            fn = call.get("function", {})
            name = fn.get("name", "")
            raw = fn.get("arguments") or "{}"
            try:
                args = json.loads(raw) if isinstance(raw, str) else dict(raw)
                if not isinstance(args, dict):
                    raise ValueError("arguments must be a JSON object")
                log(f"[step {step + 1}] tool call: {name}({json.dumps(args, ensure_ascii=False)})")
                result = await call_tool(name, args)
            except Exception as exc:  # bad JSON or a failing tool: tell the model, let it recover
                result = f"Tool error: {type(exc).__name__}: {exc}"
            log(f"[step {step + 1}] result: {result[:200]!r}")
            messages.append({"role": "tool", "tool_call_id": call.get("id", name), "content": result})
    return "(stopped: reached the maximum number of tool-calling steps)"


def make_http_chat(base_url: str, model: str, api_key: Optional[str] = None, timeout: float = 300.0,
                   temperature: float = 0.2) -> ChatFn:
    url = base_url.rstrip("/") + "/chat/completions"
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    async def chat(messages, tools):
        payload = {"model": model, "messages": messages, "tools": tools, "temperature": temperature}
        async with httpx.AsyncClient(timeout=timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
        return resp.json()["choices"][0]["message"]

    return chat


async def _main_async(args) -> int:
    from mcp import Client
    from mcp.client.stdio import StdioServerParameters

    params = StdioServerParameters(command=sys.executable, args=["-m", "local_agent_tools"], env=dict(os.environ))
    async with Client(params) as client:
        tools = mcp_tools_to_openai((await client.list_tools()).tools)

        async def call_tool(name: str, arguments: Dict[str, Any]) -> str:
            result = await client.call_tool(name, arguments)
            return "\n".join(getattr(c, "text", "") for c in result.content)

        chat = make_http_chat(args.base_url, args.model, args.api_key)
        try:
            answer = await run_agent(args.question, chat, call_tool, tools, max_steps=args.max_steps,
                                     log=lambda m: print(m, file=sys.stderr))
        except httpx.HTTPError as exc:
            print(f"error talking to {args.base_url}: {exc}", file=sys.stderr)
            return 2
    print(answer)
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    p = argparse.ArgumentParser(prog="local-agent-demo", description="Tool-calling loop: local model + MCP tools.")
    p.add_argument("question")
    p.add_argument("--base-url", default="http://localhost:5001/v1", help="OpenAI-compatible base URL (default: KoboldCpp)")
    p.add_argument("--model", default="default")
    p.add_argument("--api-key", default=os.environ.get("OPENAI_API_KEY"))
    p.add_argument("--max-steps", type=int, default=6)
    args = p.parse_args(argv)
    return asyncio.run(_main_async(args))


if __name__ == "__main__":
    sys.exit(main())
