# Microsoft Agent Framework — Python starter

Clean layout for an app built with the [Microsoft Agent Framework](https://learn.microsoft.com/en-us/agent-framework/) (Python, preview on PyPI). It uses `OllamaChatClient` against a local [Ollama](https://ollama.com/) server (no cloud API key), function tools, optional streamable HTTP MCP, and chat middleware.

## Layout

- `src/agent/` — application package (`main`, `config`, `tools/`, `handlers/`)
- `tests/` — pytest tests
- `pyproject.toml` — project metadata and dependencies
- `requirements.txt` — same stack for plain `pip install -r`
- `.env.example` — copy to `.env` and set secrets locally

## Prerequisites

- Python 3.10+
- [Ollama](https://ollama.com/) installed and running locally (default `http://localhost:11434`). No API key is required.

Pull and run a chat model (example: `llama3`, matching the default `OLLAMA_MODEL` in `.env.example`):

```bash
ollama pull llama3
ollama run llama3
```

(`ollama run` is optional; it opens a REPL to verify the model. The starter talks to Ollama via HTTP while `ollama serve` is running.)

## Setup

```bash
cd microsoft-agent-starter
python -m venv .venv
.\.venv\Scripts\activate          # Windows
# source .venv/bin/activate       # macOS / Linux

pip install -e ".[dev]" --pre
copy .env.example .env            # then edit .env
```

> **Note:** Agent Framework packages are pre-release; keep `--pre` when installing with pip.

## Run

```bash
python -m agent.main --check     # load .env + config only
ms-agent                         # console script from pyproject
python -m agent                  # same entry point
```

With Ollama serving your model (see `OLLAMA_MODEL` / `OLLAMA_HOST` in `.env.example`), the app starts an interactive loop. Use `AGENT_STARTUP_PROMPT` in `.env` for a single non-interactive turn (smoke test).

## Optional MCP (HTTP)

Set `MCP_SERVER_URL` to a streamable HTTP MCP endpoint. If the server needs auth, set `MCP_AUTHORIZATION_HEADER` (full header value, e.g. `Bearer <token>`). See [Using MCP tools with Agents](https://learn.microsoft.com/en-us/agent-framework/agents/tools/local-mcp-tools).

## Optional Azure / Foundry

Install extras and follow Microsoft Learn for `FoundryChatClient` or `AzureAIAgentClient`:

```bash
pip install -e ".[azure]" --pre
```

## Step 6: Host on Azure Functions (durable)

Host the same agent (local **Ollama** chat client — no API key — plus tools, memory providers, middleware) via [Azure Functions integration](https://learn.microsoft.com/en-us/agent-framework/integrations/azure-functions).

### Install hosting packages

```bash
pip install agent-framework-azurefunctions agent-framework-ollama --pre
```

Or use the bundled extra (includes Ollama integration):

```bash
pip install -e ".[hosting]" --pre
```

### Ollama (local LLM)

1. Install [Ollama](https://ollama.com/) and pull the model matching `OLLAMA_MODEL` (default `llama3`):

```bash
ollama pull llama3
```

2. Keep the API server running while you use the Functions host:

```bash
ollama serve
```

(`ollama serve` is the default when Ollama is installed as an app; use it explicitly if you need the HTTP API in the foreground.)

### Configure local settings

1. Install [Azure Functions Core Tools](https://learn.microsoft.com/en-us/azure/azure-functions/functions-run-local) and (for local storage) [Azurite](https://learn.microsoft.com/en-us/azure/storage/common/storage-use-azurite), or point `AzureWebJobsStorage` at a real Azure Storage connection string.
2. Copy `src/host/local.settings.sample.json` to `src/host/local.settings.json` if needed, and set:
   - `OLLAMA_MODEL` — e.g. `llama3` (must be pulled in Ollama).
   - `OLLAMA_HOST` — default `http://localhost:11434`; change if Ollama runs elsewhere.
   - `PYTHONPATH` — keep `..` so the worker can import the `agent` package from `src`.

Override the HTTP route segment with `HOST_AGENT_NAME` (default **`StarterAgent`** → `/api/agents/StarterAgent/run`).

### Run locally

```bash
cd src/host
func start
```

Invoke the agent (plain text body, as in Microsoft Learn):

```bash
curl -X POST http://localhost:7071/api/agents/StarterAgent/run ^
     -H "Content-Type: text/plain" ^
     -d "Hello from Ollama agent!"
```

Example follow-up:

```bash
curl -X POST http://localhost:7071/api/agents/StarterAgent/run \
     -H "Content-Type: text/plain" \
     -d "Tell me a short joke about cloud computing."
```

Structured JSON logs from the host module include `hosting_function_app_ready` and `hosting_create_agent_*`. Enable DEBUG on `agent_framework.azurefunctions` for per-request traces from the framework.

### Smoke test (hosted agent)

With `func start` and Ollama serving your model, the POST above should return HTTP 200 and a natural-language reply. For an automated check (starts `func`, requires Azurite/storage, Ollama, and the pulled model), run:

```bash
set RUN_AZURE_HOSTING_E2E=1
pytest tests/test_hosting.py -m integration -s
```

## Tests

```bash
pytest
```

## References

- [Agent Framework overview](https://learn.microsoft.com/en-us/agent-framework/overview/agent-framework-overview)
- [Your first agent (Python)](https://learn.microsoft.com/en-us/agent-framework/get-started/your-first-agent?tabs=python)
- [GitHub: microsoft/agent-framework](https://github.com/microsoft/agent-framework)
