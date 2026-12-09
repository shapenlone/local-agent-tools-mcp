# local-agent-tools-mcp

A small [MCP](https://modelcontextprotocol.io) server that gives **local LLMs** (KoboldCpp, llama.cpp, Ollama, …) three practical tools:

| Tool | What it does |
|---|---|
| `web_search` | DuckDuckGo search through the [`ddgs`](https://pypi.org/project/ddgs/) library — **no API key needed** |
| `fetch_url` | Downloads a page and returns readable plain text (scripts/menus stripped, size-limited) |
| `calculator` | Exact arithmetic via a restricted `ast` evaluator (no `eval`) |

It works with any MCP client (Cherry Studio, Claude Desktop, …) over stdio or streamable HTTP, and ships an example **OpenAI-compatible tool-calling loop** that connects a local model endpoint to these tools.

Built on the official Python [`mcp` SDK](https://pypi.org/project/mcp/) (v2.x, `MCPServer`).

## Install

Requires Python ≥ 3.10.

```bash
git clone https://github.com/shapenlone/local-agent-tools-mcp.git
cd local-agent-tools-mcp
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
local-agent-tools-mcp --help
```

Run the server manually (stdio is what most desktop clients use):

```bash
local-agent-tools-mcp                                  # stdio
local-agent-tools-mcp --transport streamable-http --port 8765   # http://127.0.0.1:8765/mcp
```

## Use with Cherry Studio

1. Install the package into a venv as above and note the Python path, e.g. `/home/me/local-agent-tools-mcp/.venv/bin/python` (Windows: `C:\...\.venv\Scripts\python.exe`).
2. In Cherry Studio open **Settings → MCP Servers → Add**, choose type **STDIO** (menu names may differ slightly between versions), and fill in:
   - **Command:** the Python path from step 1
   - **Arguments:** `-m local_agent_tools` (one argument per line if the UI asks)
   
   or import this JSON:

   ```json
   {
     "mcpServers": {
       "local-agent-tools": {
         "command": "/home/me/local-agent-tools-mcp/.venv/bin/python",
         "args": ["-m", "local_agent_tools"]
       }
     }
   }
   ```
3. Enable the server, then in a chat with your local model enable the MCP server for that conversation. The model must support **tool/function calling** and be marked as such in Cherry Studio's model settings, otherwise it will never call the tools.

Details and troubleshooting: [docs/cherry-studio.md](docs/cherry-studio.md).

## Tool-calling loop against a local endpoint

`local-agent-demo` starts the MCP server itself, converts the tools to OpenAI `tools` format, sends your question to an OpenAI-compatible endpoint, executes the model's tool calls and loops until it answers.

```bash
# KoboldCpp (default http://localhost:5001/v1)
local-agent-demo "What is 17.5% of 2480?" --base-url http://localhost:5001/v1

# llama.cpp server (start it with --jinja so tool calls work) / Ollama
local-agent-demo "Search for the latest ROCm release and summarise it" --base-url http://localhost:8080/v1
local-agent-demo "What is sqrt(2)*pi?" --base-url http://localhost:11434/v1 --model llama3.1
```

Tool calling needs a model and chat template that support it, and a server that exposes the OpenAI `tools` API (llama.cpp with `--jinja`, recent KoboldCpp, Ollama). Small models may call tools unreliably — that's a model limitation, not something this loop can fix. The loop code is in [`src/local_agent_tools/agent_demo.py`](src/local_agent_tools/agent_demo.py) (~50 lines in `run_agent`) and is easy to copy into your own agent.

## Safety notes

- **Calculator:** only numbers, `+ - * / // % **`, a whitelist of math functions and constants. Exponent/size limits stop things like `9**9**9`. No names, attributes or imports.
- **fetch_url:** only `http(s)`; refuses localhost/private/link-local addresses and re-checks every redirect hop, so a model (or a prompt-injected web page) can't probe your LAN or cloud metadata endpoints. Set `LAT_ALLOW_PRIVATE=1` to allow private targets deliberately. Responses are limited to ~2 MB and 100k characters. Hostnames that resolve into `198.18.0.0/15` (the "fake-IP" range used by Clash-style proxies) are accepted because the real address is resolved remotely by the proxy.
- Fetched web pages are **untrusted text**; a model may follow instructions embedded in them. Keep that in mind when combining tools with ones that have side effects.
- `web_search` depends on DuckDuckGo via `ddgs`, which can rate-limit or change; failures are returned to the model as text rather than crashing the server.

## Development

```bash
pip install -e ".[dev]"
pytest
```

Tests cover the calculator (including rejected malicious inputs), URL validation and HTML-to-text, search formatting (with an injected backend, no network), the MCP server through an in-process client and a real stdio subprocess, and the tool-calling loop with a scripted model. No network or GPU is needed.

## Roadmap

- [ ] Optional `read_file` tool restricted to a configured directory
- [ ] Result caching for search/fetch
- [ ] Try the tools with larger models on AMD ROCm hardware (e.g. vLLM on MI300X) — *planned, not done yet*
- [ ] More search backends

## License

[MIT](LICENSE)

---

## 中文说明

**local-agent-tools-mcp** 是一个小型 MCP 服务器，给本地大模型（KoboldCpp、llama.cpp、Ollama 等）提供三个实用工具：

| 工具 | 功能 |
|---|---|
| `web_search` | 通过 `ddgs` 库使用 DuckDuckGo 搜索，**不需要 API Key** |
| `fetch_url` | 抓取网页并转成纯文本（去掉脚本、菜单，限制长度） |
| `calculator` | 安全计算器（基于 `ast` 白名单，不使用 `eval`） |

基于官方 Python `mcp` SDK（2.x），支持 stdio 和 streamable-http，可用于 Cherry Studio 等 MCP 客户端。仓库还附带一个**对接本地 OpenAI 兼容接口的工具调用循环示例**。

### 安装

```bash
git clone https://github.com/shapenlone/local-agent-tools-mcp.git
cd local-agent-tools-mcp
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -e .
```

### 在 Cherry Studio 中使用

1. 按上面方式安装到虚拟环境，记下 Python 路径（Windows 例：`C:\...\.venv\Scripts\python.exe`）。
2. 设置 → MCP 服务器 → 添加，类型选 **STDIO**（不同版本菜单名称可能略有不同）：
   - 命令：上一步的 Python 路径
   - 参数：`-m local_agent_tools`
3. 启用该 MCP 服务器，并在对话里为当前对话打开它。**所用模型必须支持工具/函数调用**，并在 Cherry Studio 的模型设置里勾选对应能力，否则模型不会调用工具。

更多说明见 [docs/cherry-studio.md](docs/cherry-studio.md)。

### 用本地模型跑工具调用示例

```bash
# KoboldCpp 默认地址 http://localhost:5001/v1
local-agent-demo "2480 的 17.5% 是多少？" --base-url http://localhost:5001/v1
```

需要模型和聊天模板支持工具调用（llama.cpp 需加 `--jinja`；较新的 KoboldCpp、Ollama 也可）。小模型调用工具可能不稳定，这是模型本身的限制。

### 安全说明

- 计算器只允许数字、四则运算和白名单函数，并限制了指数和结果大小。
- `fetch_url` 只允许 http/https，拒绝访问本机/内网/链路本地地址（包括重定向后的地址），防止模型或网页里的提示注入去探测内网；如确需访问内网，设置环境变量 `LAT_ALLOW_PRIVATE=1`。Clash 等代理的 fake-IP 段（198.18.0.0/15）按域名解析到时会被放行。
- 抓取到的网页内容属于**不可信文本**，模型可能被其中的指令误导。

### 路线图

- 计划：在 AMD ROCm 硬件（如 MI300X + vLLM）上用更大的模型试用这些工具（**尚未完成**）
- 其他：受限目录的文件读取工具、搜索/抓取缓存、更多搜索后端

### 许可证

MIT
