"""Direct MCP client over Streamable HTTP (official ``mcp`` SDK).

Use this module when *your code* (not only the LLM) must list or invoke MCP tools.
The Microsoft Agent Framework :class:`MCPStreamableHTTPTool` is separate: it exposes
server tools to the model inside ``agent.run``. This client is for imperative calls
such as diagnostics, admin scripts, or hybrid workflows.

Reconnection: transient failures trigger a teardown and fresh ``streamable_http_client``
+ ``ClientSession`` handshake, with exponential backoff between attempts.
"""

from __future__ import annotations

import asyncio
import logging
from contextlib import AsyncExitStack
from typing import Any, Awaitable, Callable, TypeVar

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.shared._httpx_utils import create_mcp_http_client
from mcp.shared.exceptions import McpError
from mcp.types import CallToolResult, Tool

from agent.config import Settings
from agent_framework import Agent

_LOG = logging.getLogger(__name__)

T = TypeVar("T")


def build_mcp_http_headers(settings: Settings) -> dict[str, str] | None:
    """Merge auth and optional vendor headers for ``httpx.AsyncClient``.

    Precedence: ``mcp_authorization_header`` wins over ``mcp_api_key`` (Bearer).
    ``firestore_project_id`` adds ``X-Firebase-Project-Id`` for servers that expect it.
    """

    headers: dict[str, str] = {}
    if settings.mcp_authorization_header:
        headers["Authorization"] = settings.mcp_authorization_header
    elif settings.mcp_api_key:
        headers["Authorization"] = f"Bearer {settings.mcp_api_key}"
    if settings.firestore_project_id:
        headers["X-Firebase-Project-Id"] = settings.firestore_project_id
    return headers or None


class MCPClient:
    """Streamable-HTTP MCP client with explicit connect/disconnect and retry logic."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._stack: AsyncExitStack | None = None
        self._session: ClientSession | None = None
        self._lock = asyncio.Lock()

    @property
    def is_connected(self) -> bool:
        return self._session is not None

    async def __aenter__(self) -> MCPClient:
        await self.connect()
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: object,
    ) -> None:
        await self.disconnect()

    async def connect(self) -> None:
        """Open HTTP transport, start :class:`ClientSession`, and ``initialize``."""

        async with self._lock:
            await self._connect_unlocked()

    async def disconnect(self) -> None:
        """Tear down session and transport (idempotent)."""

        async with self._lock:
            await self._disconnect_unlocked()

    async def _connect_unlocked(self) -> None:
        if self._session is not None:
            return
        url = self._settings.mcp_server_url
        if not url:
            raise ValueError("MCP_SERVER_URL is not set; cannot connect.")

        stack = AsyncExitStack()
        await stack.__aenter__()
        try:
            hdrs = build_mcp_http_headers(self._settings)
            http = create_mcp_http_client(headers=hdrs) if hdrs else create_mcp_http_client()
            await stack.enter_async_context(http)
            read, write, _ = await stack.enter_async_context(
                streamable_http_client(
                    url,
                    http_client=http,
                    terminate_on_close=True,
                ),
            )
            session = ClientSession(read, write)
            entered = await stack.enter_async_context(session)
            await entered.initialize()
            self._stack = stack
            self._session = entered
            _LOG.info("MCP connected url=%s", url)
        except Exception:
            await stack.aclose()
            self._stack = None
            self._session = None
            _LOG.exception("MCP connect failed")
            raise

    async def _disconnect_unlocked(self) -> None:
        if self._stack is not None:
            await self._stack.aclose()
        self._stack = None
        self._session = None
        _LOG.debug("MCP disconnected")

    async def _reconnect_unlocked(self) -> None:
        await self._disconnect_unlocked()
        await self._connect_unlocked()

    async def list_tools(self) -> list[Tool]:
        """Return tools advertised by the server (``tools/list``)."""

        async def _inner() -> list[Tool]:
            assert self._session is not None
            result = await self._session.list_tools()
            return list(result.tools)

        return await self._with_resilience("list_tools", _inner)

    async def call_tool(self, name: str, arguments: dict[str, Any] | None = None) -> CallToolResult:
        """Invoke ``tools/call`` on the server."""

        async def _inner() -> CallToolResult:
            assert self._session is not None
            return await self._session.call_tool(name, arguments)

        return await self._with_resilience("call_tool", _inner)

    async def _with_resilience(self, op_name: str, op: Callable[[], Awaitable[T]]) -> T:
        """Run ``op`` with reconnect + exponential backoff on transport/MCP errors."""

        max_attempts = max(1, self._settings.mcp_max_reconnect_attempts + 1)
        delay = self._settings.mcp_reconnect_delay_seconds
        last_exc: BaseException | None = None

        for attempt in range(max_attempts):
            async with self._lock:
                try:
                    if self._session is None:
                        await self._connect_unlocked()
                    return await op()
                except (
                    McpError,
                    httpx.HTTPError,
                    httpx.TransportError,
                    ConnectionError,
                    TimeoutError,
                ) as exc:
                    last_exc = exc
                    _LOG.warning(
                        "MCP %s failed (attempt %s/%s): %s",
                        op_name,
                        attempt + 1,
                        max_attempts,
                        exc,
                    )
                    try:
                        await self._reconnect_unlocked()
                    except Exception as reconnect_exc:
                        _LOG.error("MCP reconnect after failure raised: %s", reconnect_exc)
                        last_exc = reconnect_exc

            if attempt < max_attempts - 1:
                sleep_for = delay * (2**attempt)
                await asyncio.sleep(sleep_for)

        assert last_exc is not None
        raise last_exc


class AgentWithMCP:
    """Thin proxy: forwards to :class:`agent_framework.Agent` and adds ``call_mcp_tool``."""

    def __init__(self, agent: Agent, mcp: MCPClient | None) -> None:
        self._agent = agent
        self._mcp = mcp

    def __getattr__(self, name: str) -> Any:
        return getattr(self._agent, name)

    async def call_mcp_tool(
        self,
        name: str,
        args: dict[str, Any] | None = None,
    ) -> CallToolResult:
        """Invoke a remote MCP tool by name (same server as :class:`MCPClient`)."""

        if self._mcp is None:
            raise RuntimeError(
                "MCP is not configured (set MCP_SERVER_URL) or client failed to connect.",
            )
        return await self._mcp.call_tool(name, args)


# --- Module-level API (functional style for scripts and tests) ---


async def connect_to_mcp(settings: Settings) -> MCPClient:
    """Connect and return a ready :class:`MCPClient`."""

    client = MCPClient(settings)
    await client.connect()
    return client


async def list_tools(client: MCPClient) -> list[Tool]:
    """List tools from an existing client (alias for :meth:`MCPClient.list_tools`)."""

    return await client.list_tools()


async def call_tool(client: MCPClient, name: str, args: dict[str, Any] | None = None) -> CallToolResult:
    """Call a tool (alias for :meth:`MCPClient.call_tool`)."""

    return await client.call_tool(name, args)


def format_tool_names(tools: list[Tool]) -> str:
    """Human-readable tool names for banners and logging."""

    return ", ".join(t.name for t in tools) if tools else "(none)"


def summarize_call_tool_result(result: CallToolResult) -> str:
    """Flatten :class:`CallToolResult` for printing (tests and CLI)."""

    if result.isError:
        return f"Error: {result.content!r}"
    parts: list[str] = []
    for block in result.content:
        text = getattr(block, "text", None)
        parts.append(text if isinstance(text, str) else str(block))
    joined = "\n".join(p for p in parts if p).strip()
    return joined or repr(result.content)
