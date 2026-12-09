# Using local-agent-tools-mcp in Cherry Studio

Cherry Studio can launch MCP servers as local processes (STDIO). Menu labels vary between versions; the idea is always the same: *command + arguments*.

## 1. Install

```bash
git clone https://github.com/shapenlone/local-agent-tools-mcp.git
cd local-agent-tools-mcp
python -m venv .venv
.venv/bin/pip install -e .          # Windows: .venv\Scripts\pip install -e .
```

Check it starts: `.venv/bin/python -m local_agent_tools --help`.

## 2. Add the server

Settings → MCP Servers → Add, type **STDIO**:

| Field | Value |
|---|---|
| Name | `local-agent-tools` |
| Command | absolute path of the venv Python, e.g. `/home/me/local-agent-tools-mcp/.venv/bin/python` or `C:\Users\me\local-agent-tools-mcp\.venv\Scripts\python.exe` |
| Arguments | `-m local_agent_tools` |

JSON form (for "import from JSON"):

```json
{
  "mcpServers": {
    "local-agent-tools": {
      "command": "C:\\Users\\me\\local-agent-tools-mcp\\.venv\\Scripts\\python.exe",
      "args": ["-m", "local_agent_tools"]
    }
  }
}
```

(Backslashes must be doubled in JSON.) Enable the server; Cherry Studio should list three tools: `web_search`, `fetch_url`, `calculator`.

If you prefer `uv`: `command: uvx`, `args: ["--from", "git+https://github.com/shapenlone/local-agent-tools-mcp", "local-agent-tools-mcp"]`.

## 3. Use it with a local model

1. Add your local endpoint as an OpenAI-compatible provider, e.g. KoboldCpp at `http://localhost:5001/v1` (any API key string).
2. Make sure the model supports **function calling** and that Cherry Studio knows (model settings → capabilities). Without this, the model never sees the tools.
3. In the chat, enable the `local-agent-tools` MCP server for the conversation.
4. Try: *"Search the web for the latest ROCm release and tell me the version."* or *"What is 17.5% of 2480?"*

## Troubleshooting

- **Server shows as failed:** run the exact command and arguments in a terminal; use an absolute path to the venv Python.
- **Model ignores the tools:** model/template without tool-calling support, or capability not enabled. For llama.cpp start the server with `--jinja`. Smaller models are unreliable at tool calling.
- **`fetch_url` says "private/local addresses":** by design. Set the environment variable `LAT_ALLOW_PRIVATE=1` for the server process if you really need it.
- **Search fails:** DuckDuckGo may rate-limit or be unreachable from your network; check your proxy settings.
