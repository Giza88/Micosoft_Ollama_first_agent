"""MCP client tests and optional integration script.

Run integration checks (network required)::

    set MCP_SERVER_URL=https://learn.microsoft.com/api/mcp
    pytest tests/test_mcp.py -k integration -s

Or as a script::

    python tests/test_mcp.py
"""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import pytest
from dotenv import load_dotenv

# Ensure src/ is on path when executing this file directly
_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT / "src") not in sys.path:
    sys.path.insert(0, str(_ROOT / "src"))

from agent.config import Settings, load_settings
from agent.mcp_client import (
    MCPClient,
    build_mcp_http_headers,
    call_tool,
    format_tool_names,
    list_tools,
    summarize_call_tool_result,
)


def test_build_mcp_http_headers_prefers_full_authorization() -> None:
    s = Settings(
        llm_provider="ollama",
        ollama_model="x",
        ollama_host="http://localhost:11434",
        openai_api_key=None,
        openai_model_id="gpt-4o-mini",
        log_level="INFO",
        mcp_server_url="https://example.com",
        mcp_server_label="m",
        mcp_authorization_header="Bearer from_header",
        mcp_api_key="from_key",
        mcp_max_reconnect_attempts=2,
        mcp_reconnect_delay_seconds=1.0,
        firestore_project_id="proj-1",
        agent_startup_prompt=None,
        agent_files_root=Path("."),
        email_provider="none",
        gmail_client_secrets_path=Path("."),
        gmail_token_path=Path("."),
        outlook_client_id=None,
        outlook_token_cache_path=Path("."),
        email_summarization_count=10,
    )
    h = build_mcp_http_headers(s)
    assert h is not None
    assert h["Authorization"] == "Bearer from_header"
    assert h["X-Firebase-Project-Id"] == "proj-1"


def test_build_mcp_http_headers_bearer_from_api_key() -> None:
    s = Settings(
        llm_provider="ollama",
        ollama_model="x",
        ollama_host="http://localhost:11434",
        openai_api_key=None,
        openai_model_id="gpt-4o-mini",
        log_level="INFO",
        mcp_server_url="https://example.com",
        mcp_server_label="m",
        mcp_authorization_header=None,
        mcp_api_key="secret-token",
        mcp_max_reconnect_attempts=2,
        mcp_reconnect_delay_seconds=1.0,
        firestore_project_id=None,
        agent_startup_prompt=None,
        agent_files_root=Path("."),
        email_provider="none",
        gmail_client_secrets_path=Path("."),
        gmail_token_path=Path("."),
        outlook_client_id=None,
        outlook_token_cache_path=Path("."),
        email_summarization_count=10,
    )
    h = build_mcp_http_headers(s)
    assert h is not None
    assert h["Authorization"] == "Bearer secret-token"


@pytest.mark.asyncio
@pytest.mark.integration
async def test_mcp_connect_list_and_sample_tool() -> None:
    """Live MCP call; skipped unless ``MCP_SERVER_URL`` is set."""

    url = os.environ.get("MCP_SERVER_URL", "").strip()
    if not url:
        pytest.skip("Set MCP_SERVER_URL for integration test (e.g. https://learn.microsoft.com/api/mcp)")

    load_dotenv()

    settings = load_settings()
    assert settings.mcp_server_url

    async with MCPClient(settings) as client:
        tools = await list_tools(client)
        print("MCP tools:", format_tool_names(tools))
        assert isinstance(tools, list)

        if not tools:
            pytest.skip("Server returned no tools")

        # Prefer Microsoft Learn search when present; else call the first tool with minimal args.
        name = "microsoft_docs_search" if any(t.name == "microsoft_docs_search" for t in tools) else tools[0].name
        args: dict = {"query": "Agent Framework"} if name == "microsoft_docs_search" else {}

        result = await call_tool(client, name, args or None)
        summary = summarize_call_tool_result(result)
        print("call_tool result summary:\n", summary)
        assert summary


async def _script_main() -> None:
    """Manual: ``python tests/test_mcp.py`` from repo root."""

    load_dotenv()
    settings = load_settings()
    if not settings.mcp_server_url:
        print("Set MCP_SERVER_URL in the environment or .env, then retry.")
        return

    async with MCPClient(settings) as client:
        tools = await client.list_tools()
        print("Connected. Tools:", format_tool_names(tools))
        if not tools:
            return
        name = "microsoft_docs_search" if any(t.name == "microsoft_docs_search" for t in tools) else tools[0].name
        args: dict = {"query": "MCP"} if name == "microsoft_docs_search" else {}
        result = await client.call_tool(name, args or None)
        print(summarize_call_tool_result(result))


if __name__ == "__main__":
    asyncio.run(_script_main())
